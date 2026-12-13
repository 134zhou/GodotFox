extends Node2D
const Binding=preload("res://binding.gd")

const SLOTS=["top","bottom","sock_left","sock_right","shoes","headwear"]
var outfit:Dictionary={}
var items:Dictionary={}
var folders:Dictionary={}
var textures:Dictionary={}
var tubes:Dictionary={}
var slide={"R":Vector2.ZERO,"L":Vector2.ZERO}
@onready var rig=get_parent()

func vec(pair:Array)->Vector2:
	return Vector2(pair[0],pair[1])

func pairs(data:Array)->PackedVector2Array:
	var result:=PackedVector2Array()
	for p:Array in data:result.append(vec(p))
	return result

func equip(slot:String,style:String)->String:
	if style=="original":style="niangaohu"
	return load_folder(folders.get(slot+"/"+style,"res://items/"+slot+"/"+style),slot,style)

func texture_file(path:String,expected:Vector2i)->Dictionary:
	if not FileAccess.file_exists(path):return {"error":path+" missing PNG"}
	var im:=Image.new()
	var err:=im.load_png_from_buffer(FileAccess.get_file_as_bytes(path))
	if err!=OK:return {"error":path+" "+error_string(err)}
	if im.get_size()!=expected:return {"error":"%s: expected %s, actual %s"%[path,expected,im.get_size()]}
	return {"texture":ImageTexture.create_from_image(im)}

func validate_piece(p:Dictionary)->String:
	for key in ["id","kind","size","vertices","uv","weights","triangles","influence","side","z","image"]:
		if not p.has(key):return "missing "+key
	for key in ["size","vertices","uv","triangles","influence"]:
		if not p[key] is Array:return key+" expected array"
	if p.size.size()!=2 or not p.weights is Dictionary or p.weights.is_empty():return "expected size [width,height] and bone weights"
	if not p.image is String or not p.id is String or p.side not in ["L","R"]:return "expected image, piece ID and side"
	var n:int=p.vertices.size()
	if n<3 or p.uv.size()!=n or p.influence.size()!=n:return "vertex/uv/influence count expected "+str(n)
	if p.kind not in ["bow","skirt","skirt_back","sleeve","fixed","headwear"]:return "unknown kind "+str(p.kind)
	var count:int={"bow":1,"skirt":5,"skirt_back":5,"sleeve":2,"fixed":0,"headwear":1}[p.kind]
	for i in n:
		for key in ["vertices","uv","influence"]:
			var expected:=count if key=="influence" else 2
			if not p[key][i] is Array or p[key][i].size()!=expected:return "%s[%d] expected %d values"%[key,i,expected]
			for value in p[key][i]:
				if typeof(value) not in [TYPE_INT,TYPE_FLOAT]:return "%s[%d] expected number"%[key,i]
	for b:String in p.weights:
		if not rig.bones.has(b) or not p.weights[b] is Array or p.weights[b].size()!=n:return "bone/weight count "+b+" expected "+str(n)
	for tri in p.triangles:
		if not tri is Array or tri.size()!=3:return "invalid triangle "+str(tri)
		for index in tri:
			if typeof(index) not in [TYPE_INT,TYPE_FLOAT] or index!=int(index) or index<0 or index>=n:return "invalid triangle "+str(tri)
	return ""

func prepare_folder(folder:String,expected_slot:="",expected_style:="")->Dictionary:
	if folder.is_relative_path():
		folder=ProjectSettings.globalize_path("res://").path_join(folder).simplify_path()
	var path:=folder.path_join("item.json")
	var m=JSON.parse_string(FileAccess.get_file_as_string(path))
	if not m is Dictionary or m.get("skeleton")!="niangao-v1":return {"error":path+" expected skeleton niangao-v1"}
	if m.get("slot") not in SLOTS or not m.get("style") is String or not m.get("pieces") is Array or m.pieces.is_empty():return {"error":path+" invalid slot/style/pieces"}
	if m.style=="original":m.style="niangaohu"
	if expected_slot!="" and (expected_slot!=m.slot or expected_style!=m.style):return {"error":path+" slot/style mismatch"}
	if not m.get("physics") is Dictionary or typeof(m.physics.get("rate")) not in [TYPE_FLOAT,TYPE_INT] or typeof(m.physics.get("slide")) not in [TYPE_FLOAT,TYPE_INT]:return {"error":path+" expected numeric physics.rate and slide"}
	var prepared:Array=[]
	var ids:Dictionary={}
	for p in m.pieces:
		if not p is Dictionary:return {"error":path+" expected piece object"}
		var error:="" if p.has("binding") else validate_piece(p)
		if error!="":return {"error":path+" "+str(p.get("id","piece"))+" "+error}
		if ids.has(p.id):return {"error":path+" duplicate "+p.id}
		ids[p.id]=true
		var result:=texture_file(folder.path_join(p.image),Vector2i(vec(p.size)))
		if result.has("error"):return result
		prepared.append(result.texture)
	return {"folder":folder,"item":m,"textures":prepared}

func load_folder(folder:String,expected_slot:="",expected_style:="")->String:
	var fitted:=prepare_folder(folder,expected_slot,expected_style)
	if fitted.has("error"):return fitted.error
	install(fitted)
	return ""

func install(fitted:Dictionary)->void:
	var folder:String=fitted.folder
	var m:Dictionary=fitted.item
	var prepared:Array=fitted.textures
	var group:=Node2D.new()
	add_child(group)
	var panels:Array=[]
	# The 3D sleeve tube resolves its own contact against the arm, so only the
	# flat panels are grown over the body here.
	var flat:bool=not (m.slot=="top" and m.physics.has("sleeve_tube"))
	for i in m.pieces.size():
		var p:Dictionary=m.pieces[i]
		var mesh:=Polygon2D.new()
		group.add_child(mesh)
		mesh.texture=textures.get(folder+"/"+p.id,prepared[i])
		mesh.z_index=int(p.z)
		if p.has("binding"):Binding.build(p,rig,mesh.texture)
		var rest:=pairs(p.vertices)
		# The bodice shoulder covers the arm cap, so it grows too. A bow hangs
		# free of the body and is left alone.
		if flat and not p.has("binding") and p.kind in ["sleeve","fixed"]:rest=expand_over_limb(rest,p,mesh.texture)
		mesh.polygon=rest
		mesh.uv=pairs(p.uv)
		var tris:Array[PackedInt32Array]=[]
		for t:Array in p.triangles:tris.append(PackedInt32Array(t))
		mesh.polygons=tris
		mesh.skeleton=mesh.get_path_to(rig.skeleton)
		for b:String in p.weights:mesh.add_bone(rig.skeleton.get_path_to(rig.bones[b]),PackedFloat32Array(p.weights[b]))
		var panel:={"mesh":mesh,"rest":rest,"p":p,"last":[]}
		panels.append(panel)
		if p.has("binding") and p.binding.has("rim"):
			# Reuse the lower leather as the inside rear wall, behind the foot.
			var back:=mesh.duplicate() as Polygon2D
			group.add_child(back)
			back.z_index=9
			back.modulate=Color(.50,.42,.44)
			var uv:=mesh.uv
			var wall:=rest.duplicate()
			var opening:Vector2=rig.sections[p.binding.part][1406]
			var rim:float=p.binding.rim+11.
			var inset:=.84 if m.style=="peach_tea" else 1.
			for k in uv.size():
				var u:float=uv[k].x/p.size[0]
				var v:float=uv[k].y/p.size[1]
				uv[k].y=lerpf(.55,.67,v)*p.size[1]
				uv[k].x=lerpf(.12,.88,u)*p.size[0]
				wall[k].x=lerpf(opening.x-5.-6.*v,opening.y+5.+6.*v,.5+(u-.5)*inset)
				wall[k].y=lerpf(rim+15.*u*(1.-u),1454.,v)
			back.uv=uv
			back.polygon=wall
			back.clear_bones()
			var index:=0
			for bone:String in p.weights:
				var weights:=PackedFloat32Array()
				for pt in wall:weights.append(rig.limb_weights(pt.y,false)[index])
				back.add_bone(rig.skeleton.get_path_to(rig.bones[bone]),weights)
				index+=1
		if p.has("binding") and m.slot.begins_with("sock_"):
			var fitted_verts:=rest.duplicate()
			Binding.fit(panel,rig,fitted_verts)
			mesh.polygon=fitted_verts
	if items.has(m.slot):
		var previous:Node2D=items[m.slot].node
		previous.hide()
		previous.queue_free()
	items[m.slot]={"node":group,"panels":panels,"physics":m.physics}
	outfit[m.slot]=m.style
	folders[m.slot+"/"+m.style]=folder
	if m.slot=="top" and m.physics.has("sleeve_tube"):
		for side:String in m.physics.sleeve_tube:
			var shell_path:String=folder.path_join(m.physics.sleeve_tube[side].texture)
			var shell:=ImageTexture.create_from_image(Image.load_from_file(shell_path))
			group.set_meta("tube_tex_"+("L" if side=="L" else ""),shell)
			if not tubes.has(side):
				tubes[side]=preload("res://jolt_sleeve.gd").new(rig,side,m.physics.sleeve_tube[side])
		for tube in tubes.values():PhysicsServer3D.space_set_active(tube.world.space,false)
	if m.slot=="top":
		for s:String in slide:
			slide[s].x=clampf(slide[s].x,0,m.physics.slide)

func replace_sock(slot:String,style:String,path:String)->String:
	if style=="original":style="niangaohu"
	if path.is_relative_path():
		path=ProjectSettings.globalize_path("res://").path_join(path).simplify_path()
	if slot not in ["sock_right","sock_left"]:return "expected sock_left or sock_right"
	var folder:String=folders.get(slot+"/"+style,"res://items/"+slot+"/"+style)
	var m=JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("item.json")))
	if not m is Dictionary:return folder+" missing item.json"
	var p:Dictionary=m.pieces[0]
	var result:=texture_file(path,Vector2i(vec(p.size)))
	if result.has("error"):return result.error
	textures[folder+"/"+p.id]=result.texture
	if outfit[slot]==style:return load_folder(folder,slot,style)
	return ""

func physics(dt:float)->void:
	var rate:float=items.bottom.physics.rate
	for i in 3:
		var at:=Vector2(390+112*i,685)
		rig.hang(["hemR","hemC","hemL"][i],"Pelvis",at,[265,300,265][i],rate+[.4,0,-.4][i],dt)
	rig.hang("inner","Pelvis",Vector2(503,685),284,rate*.86,dt)
	rate=items.top.physics.rate
	for s:String in slide:
		if items.top.physics.has("sleeve_tube"):
			if dt>0:tubes[s].prepare()
			continue
		var left:=s=="L"
		var bone:String="ElbowL" if left else "Elbow"
		var axis:=Vector2(97 if left else -97,164).normalized()
		var xf:Transform2D=rig.bones[bone].global_transform
		var up:=clampf(-xf.basis_xform(axis).normalized().y,0,1)
		var limit:float=items.top.physics.slide
		var target:=limit*up
		var q:Vector2=slide[s]
		q.y+=(100*(target-q.x)-16*q.y)*dt
		q.x=clampf(q.x+q.y*dt,0,limit)
		if absf(target-q.x)<.001 and absf(q.y)<.005:q=Vector2(target,0)
		slide[s]=q
		rig.hang("sleeve"+s,bone,Vector2(694 if left else 312,660),72,rate+2,dt)
	rig.hang("waist_bow","Pelvis",Vector2(503,709),90,rate+3,dt)
	rig.hang("ribbon","Chest",Vector2(503,480),55,rate+3,dt)

func offset(key:String)->Vector2:
	return Vector2(rig.springs[key].offset).limit_length(80)

# The body is the authority. Where the limb would show past a garment, the
# panel is stretched until it covers it, so a sleeve cut for a slimmer arm is
# widened rather than pierced. What must clear the limb is the *painted* edge
# of the cloth: a panel's mesh outline runs well outside its artwork, so moving
# the outline moves nothing the eye can see. A sleeve is a tube around its
# bone — it may widen away from the bone but never lengthen along it, and never
# inwards across the chest, which keeps a cuff a cuff and leaves the armhole to
# the bodice. The bodice is the torso's own panel and widens toward the limb
# instead, so the two close the armpit from their own sides. Neighbouring
# vertices follow by a normalised average, never a sum, so the panel stretches
# smoothly instead of each edge dragging the whole piece.
const REACH := {"sleeve":28,"fixed":14}
const ALONG := {"sleeve":.4,"fixed":.2}
const RADIAL := .3
const INWARD := -.1
const CENTRE := 503.0
const MARGIN := 2.0
const BLEND := 24.0

func uv_owner(p:Dictionary,size:Vector2i)->PackedInt32Array:
	"""Which triangle covers each texel, in the panel's own texture space."""
	var owner:=PackedInt32Array()
	owner.resize(size.x*size.y)
	owner.fill(-1)
	var uv:=pairs(p.uv)
	for n in p.triangles.size():
		var tri:Array=p.triangles[n]
		var a:Vector2=uv[tri[0]]
		var b:Vector2=uv[tri[1]]
		var c:Vector2=uv[tri[2]]
		var area:=(b-a).cross(c-a)
		if is_zero_approx(area):continue
		var low:=Vector2i(floor(a.min(b).min(c))).clamp(Vector2i.ZERO,size-Vector2i.ONE)
		var high:=Vector2i(ceil(a.max(b).max(c))).clamp(Vector2i.ZERO,size-Vector2i.ONE)
		for y in range(low.y,high.y+1):
			for x in range(low.x,high.x+1):
				var at:=Vector2(x,y)
				var u:=(at-a).cross(c-a)/area
				var v:=(b-a).cross(at-a)/area
				if u<-.0001 or v<-.0001 or u+v>1.0001:continue
				if owner[y*size.x+x]<0:owner[y*size.x+x]=n
	return owner

func expand_over_limb(rest:PackedVector2Array,p:Dictionary,texture:Texture2D)->PackedVector2Array:
	var image:=texture.get_image()
	if image.is_compressed():image.decompress()
	image.convert(Image.FORMAT_RGBA8)
	var size:=image.get_size()
	var data:=image.get_data()
	var solid:=PackedByteArray()
	solid.resize(size.x*size.y)
	for i in solid.size():solid[i]=1 if data[i*4+3]>=128 else 0
	var owner:=uv_owner(p,size)
	var uv:=pairs(p.uv)
	var side:String="" if p.side=="R" else "L"
	var reach:int=REACH[p.kind]
	var along:float=ALONG[p.kind]
	var shifts:PackedVector2Array=[]
	var weights:PackedFloat32Array=[]
	shifts.resize(rest.size())
	weights.resize(rest.size())
	for y in size.y:
		for x in size.x:
			var here:int=y*size.x+x
			if solid[here]==0 or owner[here]<0:continue
			if x>0 and x<size.x-1 and y>0 and y<size.y-1 and solid[here-1]==1 and \
				solid[here+1]==1 and solid[here-size.x]==1 and solid[here+size.x]==1:continue
			# The outward normal of the painted region, from the texels around
			# this one. Transparent neighbours all pull the same way.
			var outward:=Vector2.ZERO
			for dy in range(-2,3):
				for dx in range(-2,3):
					var qx:=x+dx
					var qy:=y+dy
					if qx>=0 and qy>=0 and qx<size.x and qy<size.y and solid[qy*size.x+qx]==1:continue
					outward+=Vector2(dx,dy)
			if outward.length()<1.:continue
			var tri:Array=p.triangles[owner[here]]
			var a:Vector2=uv[tri[0]]
			var basis:=Transform2D(uv[tri[1]]-a,uv[tri[2]]-a,a).affine_inverse()
			var canvas:=Transform2D(rest[tri[1]]-rest[tri[0]],rest[tri[2]]-rest[tri[0]],rest[tri[0]])
			var place:=canvas*basis
			var at:=place*Vector2(x,y)
			if not rig.limb_covers(at):continue
			var normal:=(place.basis_xform(outward)).normalized()
			var segment:Array=rig.limb_segment(at,side)
			if absf(normal.dot(segment[0]))>along:continue
			var radial:Vector2=at-segment[1]
			if p.kind=="sleeve" and (radial.length()<1. or normal.dot(radial.normalized())<RADIAL
				or normal.x*signf(at.x-CENTRE)<INWARD):continue
			# March off the limb. An edge that cannot clear it within reach is
			# left alone: stretching it would cost the garment's shape and
			# still leave the skin showing.
			var step:=at
			var cleared:=false
			for i in reach:
				step+=normal
				if not rig.limb_covers(step):
					step+=normal*MARGIN
					cleared=true
					break
			if not cleared:continue
			var bary:=basis*Vector2(x,y)
			var share:=PackedFloat32Array([1-bary.x-bary.y,bary.x,bary.y])
			for k in 3:
				shifts[tri[k]]+=(step-at)*share[k]
				weights[tri[k]]+=share[k]
	var anchors:PackedVector2Array=[]
	var moves:PackedVector2Array=[]
	var moved:PackedInt32Array=[]
	for i in rest.size():
		if weights[i]<=.000001:continue
		moved.append(i)
		anchors.append(rest[i])
		moves.append(shifts[i]/weights[i])
	if anchors.is_empty():return rest
	var furthest:=0.
	for m:Vector2 in moves:furthest=maxf(furthest,m.length())
	print("EXPAND %s anchors=%d max=%.1f"%[p.id,anchors.size(),furthest])
	var grown:=rest.duplicate()
	for i in rest.size():
		var total:=0.
		var sum:=Vector2.ZERO
		for j in anchors.size():
			var weight:=1.-smoothstep(0.,BLEND,rest[i].distance_to(anchors[j]))
			if weight<=0.:continue
			total+=weight
			sum+=moves[j]*weight
		if total>0.:grown[i]+=sum/total
	# The averaged field alone leaves an edge short of the limb it was measured
	# against, so each pushed vertex keeps its own full clearance.
	for j in moved.size():grown[moved[j]]=anchors[j]+moves[j]
	return grown

func draw_cloth(knee:float)->void:
	for slot in ["bottom","top","headwear"]:
		for panel:Dictionary in items[slot].panels:
			var p:Dictionary=panel.p
			var values:Array
			match p.kind:
				"headwear":values=[rig.pose.ParamHeadYaw,rig.pose.ParamHeadPitch]
				"skirt","skirt_back":values=[offset("hemR"),offset("hemC"),offset("hemL"),offset("inner"),knee]
				"bow":values=[offset("waist_bow" if slot=="bottom" else "ribbon")]
				"sleeve":
					var cloth:Dictionary=items.top.physics
					if cloth.has("sleeve_tube"):
						tubes[p.side].draw(panel)
						continue
					values=[offset("sleeve"+p.side)*.42,slide[p.side].x,rig.bones.Shoulder.rotation]

				_:continue
			if panel.last==values:continue
			panel.last=values
			var verts:PackedVector2Array=panel.rest.duplicate()
			for i in verts.size():
				var w:Array=p.influence[i]
				match p.kind:
					"headwear":verts[i]=rig.head_point(verts[i],1.25 if p.id in ["ear-r","ear-l"] or is_equal_approx(w[0],.48) else w[0])
					"skirt","skirt_back":
						var hem:=Vector2(values[0]).lerp(values[1],w[0]).lerp(values[2],w[1])
						if p.kind=="skirt_back":hem=hem.lerp(values[3],w[4])
						verts[i]+=hem*.72*w[2]-Vector2.DOWN*61*knee*w[3]
					"bow":verts[i]+=Vector2(values[0])*.42*w[0]
					"sleeve":
						var axis:=Vector2(97 if p.side=="L" else -97,164).normalized()
						verts[i]+=Vector2(values[0])*w[0]
						verts[i]-=axis*float(values[1])*w[1]
			if p.has("binding") and p.kind=="sleeve":Binding.fit(panel,rig,verts)
			panel.mesh.polygon=verts


