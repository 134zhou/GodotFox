extends Node2D

const IRIS = preload("res://iris.gdshader")
const DEFAULTS = {"ParamMouthOpenY":0.0, "ParamMouthForm":0.0, "ParamEyeROpen":1.0, "ParamEyeLOpen":1.0,
	"ParamBodyShiftX":0.0,"ParamBodyLean":0.0,"ParamBreath":0.0,"ParamHeadYaw":0.0,
	"ParamHeadPitch":0.0,"ParamHeadRoll":0.0,"ParamTailWag":0.0,"ParamEarR":0.0,"ParamEarL":0.0}
const SIGNED=["ParamMouthForm","ParamBodyShiftX","ParamBodyLean","ParamHeadYaw","ParamHeadPitch","ParamHeadRoll","ParamEarR","ParamEarL"]
var wardrobe=preload("res://wardrobe.gd").new()
var springs := {}
var tail_angles := PackedFloat64Array([0,0,0,0])
var tail_speeds := PackedFloat64Array([0,0,0,0])
var phase:=0.0
const NIANGAOHU_TAIL = [Vector2(523,949),Vector2(566,1092),Vector2(690,1206),Vector2(819,1142)]
var tail_offsets:=PackedVector2Array(NIANGAOHU_TAIL)
var tail_tip:=Vector2(885,947)
var appearance:=""
var body_layers:Node2D
var mannequin:Dictionary
const SOCKS = ["niangaohu", "cocoa_short", "cocoa_long"]
# Midpoint of the original sleeve opening in the approved drawing.
const CUFF_ANCHOR := Vector2(236.5,806.5)
const NIANGAOHU_LOCKS := {"side hair-r":Vector2(375,379),"side hair-l":Vector2(633,379),"back hair-r":Vector2(353,371),"back hair-l":Vector2(651,371)}
var lock_roots:=NIANGAOHU_LOCKS.duplicate()
var lock_angles := {}
const HAND_AXIS := Vector2(-.79,.61)
var white_model := Node2D.new()
var white_parts := {}
var white_head := {}
var ear_bindings := {}
var ears := {"r":{"angle":0., "speed":0., "tip":0., "velocity":0.},
	"l":{"angle":0., "speed":0., "tip":0., "velocity":0.}}
var ear_time := -4.5
var twitch_side := "r"
var ear_rng := RandomNumberGenerator.new()
var head_lag := 0.
var lag_speed := 0.
var sections := {}
var show_fox := true
var pose := DEFAULTS.duplicate()
var bones := {}
var layers := {}
var points := {}
var sources := {}
var rest_position := {}
var facial_previous := []
@onready var skeleton: Skeleton2D = $Skeleton

func bone(id: String, parent_id: String, at: Vector2) -> void:
	var node := Bone2D.new()
	node.name = id
	node.set_autocalculate_length_and_angle(false)
	node.length = 40
	if parent_id == "":
		skeleton.add_child(node)
		node.position = at
	else:
		bones[parent_id].add_child(node)
		node.position = at - Vector2(rest_position[parent_id])
	node.rest = node.transform
	bones[id] = node
	rest_position[id] = at

func _ready() -> void:
	bone("Root","",Vector2.ZERO)
	bone("Pelvis","Root",Vector2(503,848))
	bone("Spine","Pelvis",Vector2(503,670))
	bone("Chest","Spine",Vector2(503,532))
	bone("Neck","Chest",Vector2(503,465))
	bone("Head","Neck",Vector2(503,448))
	bone("ShoulderL","Chest",Vector2(610,503))
	bone("ElbowL","ShoulderL",Vector2(696,667))
	bone("WristL","ElbowL",Vector2(782,809))
	bone("HipL","Pelvis",Vector2(541,852))
	bone("KneeL","HipL",Vector2(561,1128))
	bone("AnkleL","KneeL",Vector2(562,1406))
	bone("BallL","AnkleL",Vector2(558,1465))
	for i in 4:bone("Tail"+str(i),"Pelvis" if i==0 else "Tail"+str(i-1),tail_offsets[i])
	bone("Shoulder", "Chest", Vector2(396,503))
	bone("Elbow","Shoulder",Vector2(310,667))
	bone("Wrist","Elbow",CUFF_ANCHOR)
	bone("Hip","Pelvis",Vector2(465,852))
	bone("Knee","Hip",Vector2(445,1128))
	bone("Ankle","Knee",Vector2(444,1406))
	bone("Ball","Ankle",Vector2(448,1465))
	mannequin = JSON.parse_string(FileAccess.get_file_as_string("res://art/mannequin/pieces.json"))
	ear_rng.seed=503
	add_child(white_model)
	white_model.hide()
	for id:String in mannequin:
		if id.begins_with("skin-"):continue
		var piece:Dictionary=mannequin[id]
		var sprite:=Sprite2D.new()
		sprite.texture=load("res://art/mannequin/"+id+".png")
		sprite.position=Vector2(piece.position[0],piece.position[1])
		sprite.z_index=int(piece.z)
		white_model.add_child(sprite)
		white_parts[id]=make_mesh(sprite,id,id.begins_with("arm-") or id.begins_with("hand-"),id.begins_with("leg-"),false,true)
	for id:String in ["arm-r","arm-l","leg-r","leg-l"]:
		var image:Image=white_parts[id].texture.get_image()
		if image.is_compressed():image.decompress()
		var origin:Array=mannequin[id].position
		sections[id]=contour(image,Vector2i(origin[0],origin[1]))
	add_child(wardrobe)
	var error:=set_appearance("jiuhu")
	assert(error=="",error)
	apply(0,0,0,0)

func set_appearance(id_name:String)->String:
	if id_name not in ["jiuhu","niangaohu"]:return "未知外观 "+id_name
	var garments:Array[Dictionary]=[]
	for slot:String in wardrobe.SLOTS:
		var fitted:Dictionary=wardrobe.prepare_folder("res://items/%s/%s"%[slot,id_name],slot,id_name)
		if fitted.has("error"):return fitted.error
		garments.append(fitted)
	if appearance!=id_name:
		if body_layers:
			body_layers.free()
			white_parts.tail.free()
		layers.clear()
		sources.clear()
		points.clear()
		facial_previous.clear()
		appearance=id_name
		var golden:=appearance=="jiuhu"
		var previous_locks:=lock_roots
		var previous_tail:=tail_offsets[0]
		tail_offsets=PackedVector2Array([Vector2(512,1025),Vector2(389,975),Vector2(232,901),Vector2(118,853)]) if golden else PackedVector2Array(NIANGAOHU_TAIL)
		tail_tip=Vector2(116,705) if golden else Vector2(885,947)
		lock_roots={"side hair-r":Vector2(389,385),"side hair-l":Vector2(614,385),"back hair":Vector2(503,194)} if golden else NIANGAOHU_LOCKS.duplicate()
		# Move each spring's world-space mass with its new attachment.
		for id:String in lock_roots:
			if previous_locks.has(id) and springs.has(id):
				var delta:=head_point(lock_roots[id],1.25)-head_point(previous_locks[id],1.25)
				springs[id].p+=bones.Head.global_transform.basis_xform(delta)
		if springs.has("tail"):
			springs.tail.p+=bones.Pelvis.global_transform.basis_xform(tail_offsets[0]-previous_tail)
		for t in 4:
			var key:="Tail"+str(t)
			var parent_at:Vector2=rest_position.Pelvis if t==0 else tail_offsets[t-1]
			var rest:=Transform2D(0,tail_offsets[t]-parent_at)
			bones[key].rest=rest
			bones[key].transform=rest
			rest_position[key]=tail_offsets[t]
		load_body_layers()
		set_model_view(white_model.visible,show_fox)
	for fitted in garments:wardrobe.install(fitted)
	return ""

func load_body_layers()->void:
	body_layers=load("res://art/%s/layers.tscn"%appearance).instantiate()
	add_child(body_layers)
	for sprite: Sprite2D in body_layers.get_children():
		var id: String = sprite.get_meta("layer_name")
		if appearance=="niangaohu" and mannequin.has("skin-"+id):
			var skin: Dictionary = mannequin["skin-"+id]
			sprite.position=Vector2(skin.position[0],skin.position[1])
			sprite.texture=load("res://art/mannequin/skin-"+id+".png")
		if id.begins_with("ears-"):
			var folder:="res://art/%s/"%appearance
			var data:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(folder+id+".json"))
			sprite.texture=load(folder+data.image)
			bind_ear(id,sprite.position,data.binding)
		layers[id] = sprite
		sources[id] = sprite.texture
	for id: String in layers.keys():
		var arm := id.begins_with("arm-") or id.begins_with("hand-")
		var leg := id.begins_with("leg-")
		var face := id.begins_with("eye") or id.begins_with("irides") or id.begins_with("lowereye") or id in ["mouth close","mouth open","tongue","lower lip line"]
		rest_position[id]=layers[id].position
		layers[id]=make_mesh(layers[id],id,arm,leg,face)
	for white:String in ["eyewhite-r","eyewhite-l"]:
		var img:Image=sources[white].get_image()
		var profile:=Image.create_empty(img.get_width(),1,false,Image.FORMAT_RGBA8)
		var h:=float(img.get_height())
		for x in img.get_width():
			var top:=0
			var bottom:=img.get_height()-1
			while top<bottom and img.get_pixel(x,top).a<.25:top+=1
			while bottom>top and img.get_pixel(x,bottom).a<.25:bottom-=1
			if img.get_pixel(x,top).a<.25:
				top=roundi(h*.35)
				bottom=top
			profile.set_pixel(x,0,Color(top/h,(bottom+1)/h,0))
		var texture:=ImageTexture.create_from_image(profile)
		for id:String in [white,white.replace("eyewhite","irides")]:
			var mat:=ShaderMaterial.new()
			mat.shader=IRIS
			mat.set_shader_parameter("iris",id!=white)
			mat.set_shader_parameter("opening",sources[white])
			mat.set_shader_parameter("lid_profile",texture)
			mat.set_shader_parameter("relative_offset",(Vector2(rest_position[id])-Vector2(rest_position[white])) / Vector2(sources[white].get_size()))
			mat.set_shader_parameter("relative_scale",Vector2(sources[id].get_size()) / Vector2(sources[white].get_size()))
			layers[id].material=mat
	var tail_sprite:=Sprite2D.new()
	tail_sprite.texture=sources.tail
	tail_sprite.position=rest_position.tail
	tail_sprite.z_index=layers.tail.z_index
	white_model.add_child(tail_sprite)
	white_parts.tail=make_mesh(tail_sprite,"tail",false,false,false,true)
	build_limb_mask()

# Garments are fitted to whichever body is loaded, so record that body's limb
# silhouette in rest canvas pixels and let the panels be pushed out over it.
const MASK_SIZE := Vector2i(1024,1536)
const LIMB_PARTS := ["arm-r","arm-l","hand-relax-r","hand-relax-l","hand-palm-r","hand-palm-l"]
var limb_mask := PackedByteArray()

func build_limb_mask() -> void:
	limb_mask.resize(MASK_SIZE.x*MASK_SIZE.y)
	limb_mask.fill(0)
	for id:String in LIMB_PARTS:
		var image:Image=sources[id].get_image()
		if image.is_compressed():image.decompress()
		image.convert(Image.FORMAT_RGBA8)
		var data:=image.get_data()
		var width:=image.get_width()
		var at:Vector2=rest_position[id]
		for y in image.get_height():
			var row:int=int(at.y)+y
			if row<0 or row>=MASK_SIZE.y:continue
			for x in width:
				if data[(y*width+x)*4+3]<128:continue
				var column:int=int(at.x)+x
				if column<0 or column>=MASK_SIZE.x:continue
				limb_mask[row*MASK_SIZE.x+column]=1

func limb_covers(p:Vector2) -> bool:
	var x:=int(round(p.x))
	var y:=int(round(p.y))
	if x<0 or x>=MASK_SIZE.x or y<0 or y>=MASK_SIZE.y:return false
	return limb_mask[y*MASK_SIZE.x+x]==1

# Direction away from the shoulder along the nearest arm segment, and the
# point on that segment. A panel edge may grow across the limb or back up it,
# never further down it, and a sleeve only ever grows away from the bone.
func limb_segment(p:Vector2,side:String) -> Array:
	var chain:Array=[Vector2(rest_position["Shoulder"+side]),Vector2(rest_position["Elbow"+side]),
		Vector2(rest_position["Wrist"+side])]
	var best:=INF
	var axis:=Vector2.DOWN
	var foot:Vector2=chain[0]
	for i in chain.size()-1:
		var a:Vector2=chain[i]
		var d:Vector2=chain[i+1]-a
		var u:=clampf((p-a).dot(d)/d.length_squared(),0,1)
		var distance:=p.distance_squared_to(a+u*d)
		if distance<best:
			best=distance
			axis=d.normalized()
			foot=a+u*d
	return [axis,foot]

func set_model_view(white:bool,fox:bool) -> void:
	white_model.visible=white
	body_layers.visible=not white
	wardrobe.visible=not white
	show_fox=fox
	for id in ["tail","ear-base-l","ear-base-r"]:white_parts[id].visible=fox

# Horizontal cuts in the bind pose. Skinning the row turns it with the bone.
func contour(image:Image, origin:Vector2i)->Dictionary:
	var rows:={}
	for y in image.get_height():
		var start:=0
		var best:=Vector2.ZERO
		for x in image.get_width()+1:
			if x<image.get_width() and image.get_pixel(x,y).a>=.83:continue
			if x-start>best.y-best.x:best=Vector2(start,x)
			start=x+1
		if best.y-best.x>=2:rows[origin.y+y]=best+Vector2.ONE*origin.x
	return rows

func limb_weights(y:float, arm:bool)->Array:
	if arm:
		var elbow:=smoothstep(633,698,y)
		return [1-elbow,elbow,0.]
	var knee:=smoothstep(1068,1188,y)
	var ankle:=smoothstep(1382,1430,y)
	var ball:=smoothstep(1420,1490,y)
	return [1-knee,knee*(1-ankle),ankle*(1-ball),ankle*ball]

func make_mesh(sprite:Sprite2D, id: String, arm: bool, leg: bool, face: bool, white:=false) -> Polygon2D:
	var mesh:=Polygon2D.new()
	mesh.texture=sprite.texture
	mesh.visible=sprite.visible
	mesh.z_index=sprite.z_index
	sprite.get_parent().add_child(mesh)
	var dims:=mesh.texture.get_size()
	var hand:=id.begins_with("hand-")
	var ear:=id.begins_with("ear")
	var cell:=4.0 if hand else (5.0 if face or arm or leg or ear or id in ["face","head","features"] else 22.0)
	var nx:=maxi(2,ceili(dims.x/cell))
	var ny:=maxi(2,ceili(dims.y/cell))
	var verts:=PackedVector2Array()
	var uv:=PackedVector2Array()
	var triangles:Array[PackedInt32Array]=[]
	var group:Array= ["Shoulder","Elbow","Wrist"] if arm else ["Hip","Knee","Ankle","Ball"]
	var left:=id.ends_with("-l")
	if arm or leg:
		if left:
			for i in group.size():group[i]=str(group[i])+"L"
	elif id=="tail":group=["Tail0","Tail1","Tail2","Tail3"]
	elif id=="torso":group=["Pelvis","Spine","Chest"]
	else:group=["Head"]
	var weights:Dictionary={}
	for b: String in group: weights[b]=PackedFloat32Array()
	for j in range(ny+1):
		for i in range(nx+1):
			var local:=Vector2(dims.x*i/nx,dims.y*j/ny)
			var p:=sprite.position+local
			verts.append(p)
			uv.append(local)
			if hand:
				var axis:=Vector2(-HAND_AXIS.x,HAND_AXIS.y) if left else HAND_AXIS
				var distance:=(p-Vector2(rest_position[group[2]])).dot(axis.normalized())
				var wrist:=smoothstep(-8,12,distance)
				weights[group[0]].append(0.)
				weights[group[1]].append(1-wrist)
				weights[group[2]].append(wrist)
			elif arm or leg:
				var w:=limb_weights(p.y,arm)
				if leg and not white and appearance=="jiuhu":
					var knee:=smoothstep(1010,1130,p.y)
					var ankle:=smoothstep(1240,1320,p.y)
					w=[1-knee,knee*(1-ankle),ankle-w[3],w[3]]
				for t in group.size():weights[group[t]].append(w[t])
			elif id=="tail":
				# Project onto the centre line to blend adjacent tail segments.
				var along:=0.0
				var best:=INF
				var tip:=tail_tip
				for t in 4:
					var end:=tail_offsets[t+1] if t<3 else tip
					var d:=end-tail_offsets[t]
					var u:=clampf((p-tail_offsets[t]).dot(d)/d.length_squared(),0,1)
					var dist:=p.distance_squared_to(tail_offsets[t]+u*d)
					if dist<best:
						best=dist
						along=t+u
				for t in 4:weights[group[t]].append(maxf(0,1-absf(clampf(along-.45,0,3)-t)))
			elif group.size()==3:
				var lower:=smoothstep(542,670,p.y)
				var upper:=1-smoothstep(490,600,p.y)
				weights.Pelvis.append(lower)
				weights.Spine.append((1-lower)*(1-upper))
				weights.Chest.append((1-lower)*upper)
			else:weights[group[0]].append(1)
			if i<nx and j<ny:
				var k:=j*(nx+1)+i
				triangles.append(PackedInt32Array([k,k+1,k+nx+2]))
				triangles.append(PackedInt32Array([k,k+nx+2,k+nx+1]))
	mesh.polygon=verts
	mesh.uv=uv
	mesh.polygons=triangles
	mesh.skeleton=mesh.get_path_to(skeleton)
	for b: String in group:mesh.add_bone(skeleton.get_path_to(bones[b]),weights[b])
	if white and (ear or id in ["head","features"]):
		white_head[id]=verts
		if ear:bind_ear(id,sprite.position,mannequin[id].binding)
	elif not white and not leg and not hand and not id.begins_with("arm-") and id!="tail":points[id]=verts
	sprite.hide()
	sprite.queue_free()
	return mesh

func apply(arm: float, wrist: float, knee: float, palm: float, dt:=0.0, draw_meshes:=true) -> void:
	var shift:float=pose.ParamBodyShiftX
	var lean:float=pose.ParamBodyLean
	bones.Pelvis.position=Vector2(503+32*shift,848+4*absf(shift))
	bones.Pelvis.rotation=deg_to_rad(3*lean)
	bones.Spine.rotation=deg_to_rad(4*lean-2*shift)
	bones.Chest.position=bones.Chest.rest.origin+Vector2(0,-4*pose.ParamBreath)
	bones.Chest.rotation=deg_to_rad(2*lean)
	bones.Neck.rotation=deg_to_rad(3*pose.ParamHeadRoll)
	bones.Head.rotation=deg_to_rad(9*pose.ParamHeadRoll)
	for id in ["Hip","Knee","Ankle","HipL","KneeL","AnkleL"]:
		bones[id].transform=bones[id].rest
	var fold:=sin(PI*arm)
	bones.Shoulder.rotation=deg_to_rad(54*arm-19*fold)
	bones.Elbow.rotation=deg_to_rad(77*arm+32*fold)
	bones.Wrist.rotation=deg_to_rad(18*wrist)
	bones.ShoulderL.rotation=-bones.Shoulder.rotation
	bones.ElbowL.rotation=-bones.Elbow.rotation
	bones.WristL.rotation=-bones.Wrist.rotation
	# Project the thigh and shin separately into the frontal drawing. Each
	# segment starts exactly at the projected end of its parent.
	var thigh:=Vector2(1+.025*knee,1-.47*knee)
	var shin:=Vector2(1+.035*knee,1-.16*knee)
	var foot:=Vector2(1+.025*knee,1-.10*knee)
	bones.Hip.scale=thigh
	bones.Knee.scale=shin/thigh
	bones.Ankle.scale=foot/shin
	bones.Hip.rotation=deg_to_rad(2*knee)
	bones.Knee.rotation=deg_to_rad(-4*knee)
	bones.Ankle.rotation=deg_to_rad(2*knee)
	if shift!=0 or lean!=0:
		plant_leg("L",1)
		plant_leg("",1-knee)
	secondary(dt)
	if not draw_meshes:return
	for parts:Dictionary in [layers,white_parts]:
		for side in ["r","l"]:
			parts["hand-relax-"+side].visible=palm<1
			parts["hand-palm-"+side].visible=palm>0
			parts["hand-relax-"+side].modulate.a=1-palm
			parts["hand-palm-"+side].modulate.a=palm
	var expression: Array=[pose.ParamMouthOpenY,pose.ParamMouthForm,pose.ParamEyeLOpen,
		pose.ParamEyeROpen,pose.ParamHeadYaw,pose.ParamHeadPitch]
	wardrobe.draw_cloth(knee)
	for id:String in white_head:
		if id.begins_with("ear"):
			draw_ear(id,white_parts[id],white_head[id])
		elif expression!=facial_previous:
			var head_verts:PackedVector2Array=white_head[id].duplicate()
			for i in head_verts.size():
				head_verts[i]=head_point(head_verts[i],.65 if id=="head" else 1.)
			white_parts[id].polygon=head_verts
	for id: String in points:
		if id.begins_with("ears"):
			draw_ear(id,layers[id],points[id])
			continue
		var lock:=lock_roots.has(id)
		if id=="torso" or (not lock and expression==facial_previous):continue
		var verts:PackedVector2Array=points[id].duplicate()
		var mesh:Polygon2D=layers[id]
		var mouth:=id in ["mouth close","mouth open","lower lip line","tongue"]
		var opened:float=pose.ParamMouthOpenY
		var smile:float=pose.ParamMouthForm
		var eye:float=pose.ParamEyeLOpen if id.ends_with("-l") else pose.ParamEyeROpen
		if mouth and id!="mouth close":mesh.visible=opened>0
		var is_eye:=id.begins_with("eye") or id.begins_with("irides") or id.begins_with("lowereye")
		if is_eye:mesh.visible=eye>0.0 or id.begins_with("eyelash")
		if mesh.material is ShaderMaterial:
			mesh.material.set_shader_parameter("openness",eye)
		if id.begins_with("lowereye"):mesh.modulate.a=smoothstep(0,.22,eye)
		for i in verts.size():
			var p:=verts[i]
			if mouth:
				var edge:=pow((p.x-503)/17,2)
				var seam:=411-3*edge
				p.y=(p.y if id=="mouth close" else lerpf(seam,p.y,opened))-2*opened-2*smile*edge
				p.x=503+(p.x-503)*(1+.18*smile)
			elif id.begins_with("eyelash") and eye<1:
				var white:=id.replace("eyelash","eyewhite")
				var origin:Vector2=rest_position[white]
				var size:Vector2=sources[white].get_size()
				var t:=clampf(2*(p.x-origin.x)/size.x-1,-1.22,1.22)
				var closed:=origin.y+size.y*(.77-.23*t*t)
				var base:=origin.y+size.y*(.05+.25*t*t)
				p.y=lerpf(p.y,closed+.28*(p.y-base),1-eye)
			var depth:=1.0
			if id=="face":depth=.65
			elif "hair" in id or id.begins_with("bell-"):depth=1.25
			var rest_y:=p.y
			p=head_point(p,depth)
			if lock:
				var root:Vector2=lock_roots[id]
				var pivot:=head_point(root,1.25)
				var weight:=smoothstep(root.y,758.0 if id=="back hair" else root.y+270,rest_y)
				p=pivot+(p-pivot).rotated(lock_angles[id].offset*weight)
			verts[i]=p
		mesh.polygon=verts
	facial_previous=expression

# Authored horizontal key displacements from the left temple to the right,
# in 50 px columns. Each extreme has its own silhouette and far-side compression.
const TURN_LEFT=[8.,5.,-2.,-13.,-23.,-30.,-28.,-22.,-15.,-10.,-7.]
const TURN_RIGHT=[6.,10.,15.,22.,28.,31.,24.,14.,4.,-4.,-8.]

func head_point(p:Vector2,depth:float)->Vector2:
	var pitch:float=pose.ParamHeadPitch
	var yaw:float=pose.ParamHeadYaw
	var result:=p+Vector2(0,pitch*(depth*6-(p.y-355)*.032))
	if yaw==0:return result
	var key:Array=TURN_RIGHT if yaw>0 else TURN_LEFT
	var col:=clampf((p.x-253)/50.,0,10)
	var i:=mini(9,floori(col))
	var dx:float=cubic_interpolate(key[i],key[i+1],key[maxi(0,i-1)],key[mini(i+2,10)],col-i)
	# The visible facial features sit forward of the jaw and cranium.
	# All scalp pieces (including ribbons and metal mounts) share a surface.
	var face_weight:=smoothstep(215,326,p.y)*(1-smoothstep(416,492,p.y))
	var middle:=exp(-pow((p.x-503)/103.,2))
	var direction:=signf(yaw)
	if depth==1.0:
		dx+=direction*middle*face_weight*7.
	elif depth==.65:
		var nose:=exp(-pow((p.y-379)/25.,2))
		dx+=direction*middle*face_weight*(3.+11.*nose)
	elif depth==.25:
		dx*=.72
	else:
		dx*=lerpf(.79,.90,face_weight)
	# Keep the neck attachment quiet and let near/far jaw edges roll under.
	if depth==.65:dx*=1.-.47*smoothstep(401,451,p.y)
	result.x+=absf(yaw)*dx
	result.y+=yaw*clampf((p.x-503)/165.,-1,1)*face_weight*2.4
	return result

# Correct the upper-leg transforms by mapping each segment's endpoints. The
# ankle target is expressed in the standing frame, including during body lean.
func plant_leg(side:String, amount:float)->void:
	var hip:Bone2D=bones["Hip"+side]
	var knee:Bone2D=bones["Knee"+side]
	var ankle:Bone2D=bones["Ankle"+side]
	var thigh:=hip.global_transform
	var shin:=knee.global_transform
	var foot:=ankle.global_transform
	var pelvis_motion:Transform2D=bones.Pelvis.global_transform*Transform2D(0,rest_position.Pelvis).affine_inverse()*skeleton.global_transform.affine_inverse()
	var target:=foot.interpolate_with(pelvis_motion.affine_inverse()*foot,amount)
	var delta:=target.origin-foot.origin
	var joint:=shin.origin+delta*.48
	hip.global_transform=map_segment(thigh,shin.origin,joint)
	shin.origin=joint
	knee.global_transform=map_segment(shin,foot.origin+delta*.48,target.origin)
	ankle.global_transform=target

func map_segment(frame:Transform2D,end:Vector2,target:Vector2)->Transform2D:
	var d:=end-frame.origin
	var correction:=(target-end)/d.length_squared()
	return Transform2D(frame.x+correction*d.dot(frame.x),frame.y+correction*d.dot(frame.y),frame.origin)

# Track a hanging point in world axes at a fixed time step. Store both
# fabrics' states so swapping style immediately samples its current motion.
func hang(key:String,b:String,at:Vector2,length:float,omega:float,dt:float)->Vector2:
	var xf:Transform2D=bones[b].global_transform
	var local:Vector2=at-Vector2(rest_position[b])
	var target:=xf*local+Vector2.DOWN*length*global_scale.y
	if not springs.has(key):springs[key]={"p":target,"v":Vector2.ZERO,"offset":Vector2.ZERO}
	var s:Dictionary=springs[key]
	if dt>0:
		s.v+=(omega*omega*(target-Vector2(s.p))-1.32*omega*Vector2(s.v))*dt
		s.p+=s.v*dt
		if target.distance_squared_to(s.p)<.00001 and Vector2(s.v).length_squared()<.0001:
			s.p=target
			s.v=Vector2.ZERO
	s.offset=(xf.affine_inverse()*Vector2(s.p)-local-Vector2.DOWN*length)
	return s.offset

# Project the painted vertices onto the mannequin's normalized ear axis.
func bind_ear(id:String,origin:Vector2,binding:Dictionary)->void:
	var root:=Vector2(binding.root[0],binding.root[1])
	var axis:=Vector2(binding.tip[0],binding.tip[1])-root
	ear_bindings[id]={"side":binding.part.right(1),"root":origin+root,"tip":origin+root+axis,"projection":axis/axis.length_squared()}

func draw_ear(id:String,mesh:Polygon2D,rest:PackedVector2Array)->void:
	var binding:Dictionary=ear_bindings[id]
	var state:Dictionary=ears[binding.side]
	var root:Vector2=binding.root
	var pivot:=head_point(root,1.25)
	# The white ear sets the bend needed to clear the upper edge of the canvas.
	if id.begins_with("ear-base"):
		var tip:=pivot+(head_point(binding.tip,.25)-pivot).rotated(state.angle+state.tip)
		var head:Transform2D=bones.Head.global_transform
		var y:float=(head*(tip-Vector2(rest_position.Head))).y
		state.clearance=head.affine_inverse().basis_xform(Vector2.DOWN*maxf(0.,6.-y))
	# The cut against the crown has no overlap. Seat its antialiased
	# edge one viewport pixel into the backing, leaving the tip alone.
	var inset:=Vector2.ZERO
	if layers.has("crown hair") and id.begins_with("ears-"):
		inset=Vector2(binding.projection).normalized()*1.6
	var verts:=rest.duplicate()
	for i in verts.size():
		var u:float=(rest[i]-root).dot(binding.projection)
		# The curved cut against the crown reaches u=.33. Keep the entire
		# seam and its neighbouring mesh cells on the scalp surface.
		var t:=clampf((u-.38)/.62,0.,1.)
		var flex:=t*t*(2.-t)
		var bend:float=state.angle*flex+state.tip*smoothstep(.6,1.,u)
		var surface:=rest[i]-inset*smoothstep(.08,.24,u)*(1.-smoothstep(.33,.5,u))
		var at:=head_point(surface,1.25).lerp(head_point(surface,.25),flex)
		verts[i]=pivot+(at-pivot).rotated(bend)+Vector2(state.clearance)*flex
	mesh.polygon=verts

func move_ears(dt:float)->void:
	var roll:float=bones.Head.global_rotation
	var turn:float=roll+.15*pose.ParamHeadYaw+.045*pose.ParamHeadPitch
	lag_speed+=(210.*(turn-head_lag)-19.*lag_speed)*dt
	head_lag+=lag_speed*dt
	ear_time+=dt
	if ear_time>.36:
		ear_time=-ear_rng.randf_range(4.,10.)
		twitch_side="r" if ear_rng.randf()<.5 else "l"
	for side:String in ears:
		var sign_side:=1. if side=="r" else -1.
		var value:float=pose["ParamEar"+side.to_upper()]
		var angle:=deg_to_rad(value*(13. if value>0 else 26.))*sign_side
		var state:Dictionary=ears[side]
		state.speed+=(625.*(angle-state.angle)-42.*state.speed)*dt
		state.angle+=state.speed*dt
		var goal:float=clampf((head_lag-turn)*.65+roll*.2,-.16,.16)-.008*state.speed
		state.velocity+=(440.*(goal-state.tip)-25.*state.velocity)*dt
		state.tip+=state.velocity*dt
		if absf(angle-state.angle)<.00001 and absf(state.speed)<.0001:
			state.angle=angle
			state.speed=0.
		if absf(state.tip)<.00001 and absf(state.velocity)<.0001:
			state.tip=0.
			state.velocity=0.

func secondary(dt:float)->void:
	if dt>0:move_ears(dt)
	wardrobe.physics(dt)
	var roll:float=bones.Head.global_rotation
	for id:String in lock_roots:
		var root:Vector2=lock_roots[id]
		var vertical:=Vector2.DOWN*180
		var offset:=hang(id,"Head",head_point(root,1.25),180,9,dt)
		var local_gravity:=vertical.angle_to(vertical+offset)
		if not lock_angles.has(id):lock_angles[id]={"world":roll*.18,"speed":0.0,"offset":0.0}
		var state:Dictionary=lock_angles[id]
		var goal:=roll+.82*local_gravity
		state.speed+=(100*(goal-state.world)-15*state.speed)*dt
		state.world+=state.speed*dt
		if absf(goal-state.world)<.00001 and absf(state.speed)<.0001:
			state.world=goal
			state.speed=0.0
		state.offset=clampf(state.world-roll,-.55,.55)
	var lag:=hang("tail","Pelvis",tail_offsets[0],105,7,dt)
	phase=fmod(phase+dt*2.6,TAU)
	var target:=deg_to_rad(10*pose.ParamTailWag*sin(phase))+clampf(lag.x*.005,-.24,.24)
	var parent_angle:=0.0
	for i in 4:
		var rate:=14.0-i*1.65
		tail_speeds[i]+=(rate*rate*(target-tail_angles[i])-1.45*rate*tail_speeds[i])*dt
		tail_angles[i]+=tail_speeds[i]*dt
		if absf(target-tail_angles[i])<.00001 and absf(tail_speeds[i])<.0001:
			tail_angles[i]=target
			tail_speeds[i]=0.0
		var angle:=clampf(tail_angles[i]-parent_angle,-.32,.32)
		bones["Tail"+str(i)].rotation=angle
		parent_angle+=angle
		target=clampf(parent_angle*1.32,-.63,.63)
