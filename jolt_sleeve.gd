extends RefCounted
# One open, welded material tube. Jolt positions are in metres, art in pixels.
const UNIT:=1./800.
const AROUND:=28
const DEFAULTS := {
	"mass": 3., "stiffness": 0.05, "damping": 1., "iterations": 16,
	"pressure": .05, "friction": 1., "gravity": 9.8, "gravity_angle": 0.
}
var world:World3D
var body:RID
var cloth_mesh:=ArrayMesh.new()
var rig
var side:String
var pattern:Dictionary
var rest:=PackedVector3Array()
var simulated:=PackedVector3Array()
var faces:Array=[]
var contacts=ClassDB.instantiate("SleeveContactSolver")
var peak_penetration:=0.
var breached_faces:=0
var total_breaches:=0
var max_depth:=0.
var sweep_path:=PackedVector2Array()
var solve_us:=0
var colliders:Array=[]
var shape_resources:Array=[]
var hull_meshes:Array[ArrayMesh]=[]
var hull_points:Array=[]
var hull_indices:Array=[]
var hull_nodes:Array[MeshInstance3D]=[]
var hull_transforms:Array[Transform3D]=[]
var depth_view:SubViewport
var root_weights:Array=[]
var samples:=0
var rim_start:int
var corner:Vector2
var step_us:=0
var gravity_strength:float=DEFAULTS.gravity
var gravity_angle:float=DEFAULTS.gravity_angle
var projected:Mesh
var projected_sample:=-1
var pattern_uv:=PackedVector2Array()
var mesh_revision:=0
var sampled_chest:=Transform2D.IDENTITY
var projected_pose:Array=[]

func v3(p:Vector2,z:=0.)->Vector3:
	return Vector3(p.x,-p.y,z)*UNIT

func art(p:Vector3)->Vector2:
	return Vector2(p.x,-p.y)/UNIT

func skin_transform(name:String)->Transform2D:
	return rig.global_transform.affine_inverse()*rig.bones[name].global_transform*Transform2D(0,-Vector2(rig.rest_position[name]))

func _init(owner_rig,which:String,data:Dictionary):
	rig=owner_rig
	side="L" if which=="L" else ""
	pattern=data
	world=World3D.new()
	var indices:=PackedInt32Array()
	var rings:Array=[]
	for j in data.rails.size()-1:
		for fraction in [0.,1./3.,2./3.]:
			var pair:Array=[]
			for edge in 2:
				var a:Array=data.rails[j][edge]
				var b:Array=data.rails[j+1][edge]
				pair.append([lerpf(a[0],b[0],fraction),lerpf(a[1],b[1],fraction)])
			rings.append(pair)
	rings.append(data.rails[-1])
	for j:int in rings.size():
		var row:Array=rings[j]
		var left:=Vector2(row[0][0],row[0][1])
		var right:=Vector2(row[1][0],row[1][1])
		for k in AROUND:
			var angle:=TAU*k/AROUND
			var p:=left.lerp(right,(1.-cos(angle))*.5)
			pattern_uv.append(p)
			var depth:=lerpf(36.,55.,float(j)/(rings.size()-1))
			var pleat:=1.+.12*sin(j*1.9+.45*cos(angle))*sin(PI*j/(rings.size()-1))

			var axis:=Vector2(data.skin[-1][0][0]-data.skin[0][0][0],data.skin[-1][0][1]-data.skin[0][0][1]).normalized()
			var gather:=axis*24.*float(j)/(rings.size()-1)
			rest.append(v3((left+right)*.5-gather+(p-(left+right)*.5)*pleat,depth*sin(angle)*pleat))
			if j==0:
				var seam:=621. if which=="L" else 384.
				var outward:float=(p.x-seam)*(1 if which=="L" else -1)
				var arm:=maxf(smoothstep(3,69,outward),smoothstep(576,666,p.y))
				var waist:=smoothstep(542,670,p.y)
				var chest:=1.-smoothstep(490,600,p.y)
				root_weights.append([arm,(1-arm)*waist,(1-arm)*(1-waist)*(1-chest),(1-arm)*(1-waist)*chest])
			if j==0:continue
			var a:int=(j-1)*AROUND+k
			var b:int=(j-1)*AROUND+(k+1)%AROUND
			for tri in [[a,b,a+AROUND],[b,b+AROUND,a+AROUND]]:
				faces.append(tri)
				indices.append_array(PackedInt32Array(tri))
	rim_start=rest.size()-AROUND
	var arrays:=[]
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX]=rest
	arrays[Mesh.ARRAY_INDEX]=indices
	cloth_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	body=PhysicsServer3D.soft_body_create()
	PhysicsServer3D.soft_body_set_space(body,world.space)
	PhysicsServer3D.soft_body_set_total_mass(body,DEFAULTS.mass)
	PhysicsServer3D.soft_body_set_linear_stiffness(body,DEFAULTS.stiffness)
	PhysicsServer3D.soft_body_set_pressure_coefficient(body,DEFAULTS.pressure)
	PhysicsServer3D.soft_body_set_damping_coefficient(body,DEFAULTS.damping)
	PhysicsServer3D.soft_body_set_simulation_precision(body,DEFAULTS.iterations)
	PhysicsServer3D.soft_body_set_mesh(body,cloth_mesh.get_rid())
	for k in AROUND:PhysicsServer3D.soft_body_pin_point(body,k,true)
	simulated=rest.duplicate()
	corner=art(rest[rim_start])
	sampled_chest=skin_transform("Chest")
	# Consecutive elliptical cross-sections of the painted limb form convex
	# frusta; overlapping end sections close the elbow during flexion.
	for group in [[0,10,"Shoulder"],[9,21,"Elbow"]]:
		var points:=PackedVector3Array()
		var rows:Array=data.skin.slice(group[0],group[1]+1)
		if group[2]=="Shoulder":rows=data.shoulder_skin+rows
		for idx in rows.size():
			var l:=Vector2(rows[idx][0][0],rows[idx][0][1])
			var r:=Vector2(rows[idx][1][0],rows[idx][1][1])
			var center:=(l+r)*.5
			var span:=(r-l)*.5
			for k in 16:
				var angle:=TAU*k/16.
				points.append(v3(center-span*cos(angle),span.length()*.76*sin(angle)))
			# Hemispherical caps overlap at the elbow and under the palm.
			if idx in [0,rows.size()-1]:
				var axis:=Vector2(-span.y,span.x).normalized()*(1 if idx==rows.size()-1 else -1)
				for j in range(1,5):
					var lat:=.5*PI*j/4.
					for k in 12:
						var ang:=TAU*k/12.
						points.append(v3(center+axis*span.length()*sin(lat)-span*cos(lat)*cos(ang),span.length()*.76*cos(lat)*sin(ang)))
		add_collider(points,group[2]+side)
	var palm:=PackedVector3Array()
	for row in data.hand_sections:
		var l:=Vector2(row[0][0],row[0][1])
		var r:=Vector2(row[1][0],row[1][1])
		var half_depth:=clampf(l.distance_to(r)*.23,2.,13.)
		for k in 12:
			var angle:=TAU*k/12.
			palm.append(v3(l.lerp(r,.5-.5*cos(angle)),half_depth*sin(angle)))
	add_collider(palm,"Wrist"+side)
	# Continue the limb into the shoulder girdle. A capped upper arm alone
	# leaves a free end inside the character that a loose sleeve can roll over.
	var chest:=PackedVector3Array()
	for row in data.chest:
		var radius:float=(row[1]-row[0])*.5
		for k in 20:
			var angle:=TAU*k/20.
			chest.append(v3(Vector2(row[0]+radius+radius*cos(angle),row[2]),radius*.58*sin(angle)))
	var joint:=Vector2(rig.rest_position["Shoulder"+side])
	for j in range(-3,4):
		var latitude:=PI*j/6.
		for k in 16:
			var angle:=TAU*k/16.
			chest.append(v3(joint+Vector2(20*cos(angle)*cos(latitude),18*sin(latitude)),24*sin(angle)*cos(latitude)))
	add_collider(chest,"Chest")
	var tip:Array=data.hand_sections.back()
	distal_point=(Vector2(tip[0][0],tip[0][1])+Vector2(tip[1][0],tip[1][1]))*.5
	for i in range(rim_start,rest.size()):
		contact_spacing=minf(contact_spacing,rest[i].distance_to(rest[rim_start+(i+1)%AROUND])/UNIT)
	contacts.configure(body,rest,AROUND,indices,hull_points,hull_indices)
	shoulder_cut.resize(AROUND)
	prepare()
	submit(1.)

func add_collider(points:PackedVector3Array,bone:String):
	var shape:=ConvexPolygonShape3D.new()
	shape.points=points
	shape.margin=.001
	shape_resources.append(shape)
	var id:=PhysicsServer3D.body_create()
	PhysicsServer3D.body_set_mode(id,PhysicsServer3D.BODY_MODE_KINEMATIC)
	PhysicsServer3D.body_add_shape(id,shape.get_rid())
	PhysicsServer3D.body_set_param(id,PhysicsServer3D.BODY_PARAM_FRICTION,DEFAULTS.friction)
	PhysicsServer3D.body_set_space(id,world.space)
	var debug_mesh:=shape.get_debug_mesh()
	var arrays:=debug_mesh.surface_get_arrays(1)
	var hull:=ArrayMesh.new()
	hull.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	hull_meshes.append(hull)
	hull_points.append(arrays[Mesh.ARRAY_VERTEX])
	hull_indices.append(arrays[Mesh.ARRAY_INDEX])
	hull_transforms.append(Transform3D.IDENTITY)
	colliders.append([id,bone])

# Collision geometry, pins and free vertices share the character coordinate system.
var pose_from:Array=[]
var pose_to:Array=[]
var substeps:=1
var swept:=false
var shoulder_cut:=PackedVector3Array()
var distal_point:=Vector2.ZERO
var contact_spacing:=INF

func current_pose()->Array:
	return [skin_transform("Shoulder"+side),skin_transform("Elbow"+side),skin_transform("Wrist"+side),
		skin_transform("Pelvis"),skin_transform("Spine"),skin_transform("Chest")]

func required_steps(target:Array)->int:
	var elbow:=Vector2(rig.rest_position["Elbow"+side])
	var wrist:=Vector2(rig.rest_position["Wrist"+side])
	var shoulder:=Vector2(rig.rest_position["Shoulder"+side])
	var reach:float=(pose_to[0]*shoulder).distance_to(target[0]*shoulder)
	var lengths:=[shoulder.distance_to(elbow),elbow.distance_to(wrist),wrist.distance_to(distal_point)]
	for i in 3:
		reach+=float(lengths[i])*absf(angle_difference(pose_to[i].get_rotation(),target[i].get_rotation()))
	return maxi(1,ceili(reach/contact_spacing))

func prepare():
	peak_penetration=0.
	breached_faces=0
	solve_us=0
	pose_from=pose_to
	pose_to=current_pose()
	if pose_from.is_empty():pose_from=pose_to
	sweep_path.clear()
	swept=required_steps(pose_from)>1
	var g:=Vector2.DOWN.rotated(deg_to_rad(gravity_angle))
	PhysicsServer3D.area_set_param(world.space,PhysicsServer3D.AREA_PARAM_GRAVITY_VECTOR,Vector3(g.x,-g.y,0))
	PhysicsServer3D.area_set_param(world.space,PhysicsServer3D.AREA_PARAM_GRAVITY,gravity_strength)

var shaft_start:=PackedVector3Array()
var shaft_end:=PackedVector3Array()

func submit(fraction:float):
	var xforms:Array=[]
	for i in pose_to.size():xforms.append(pose_from[i].interpolate_with(pose_to[i],fraction))
	# Rotate each child about its moving parent joint.
	var root_joint:=Vector2(rig.rest_position["Shoulder"+side])
	var start_root:Vector2=pose_from[0]*root_joint
	var root_transform:Transform2D=xforms[0]
	root_transform.origin=start_root.lerp(pose_to[0]*root_joint,fraction)-root_transform.basis_xform(root_joint)
	xforms[0]=root_transform
	for i in [1,2]:
		var pivot:=Vector2(rig.rest_position[("Elbow" if i==1 else "Wrist")+side])
		var xf:Transform2D=xforms[i]
		xf.origin=xforms[i-1]*pivot-xf.basis_xform(pivot)
		xforms[i]=xf
	var shoulder:=Vector2(rig.rest_position["Shoulder"+side])
	var elbow:=Vector2(rig.rest_position["Elbow"+side])
	var wrist:=Vector2(rig.rest_position["Wrist"+side])
	shaft_start=PackedVector3Array([v3(xforms[0]*shoulder),v3(xforms[1]*elbow),v3(xforms[2]*wrist)])
	shaft_end=PackedVector3Array([v3(xforms[0]*elbow),v3(xforms[1]*wrist),v3(xforms[2]*distal_point)])
	if swept:
		sweep_path.append(xforms[2]*wrist)
	for i in colliders.size():
		var xf:Transform2D=xforms[5] if colliders[i][1]=="Chest" else xforms[i]
		var transform:=Transform3D(Basis(Vector3.BACK,-xf.get_rotation()),v3(xf.origin))
		hull_transforms[i]=transform
		PhysicsServer3D.body_set_state(colliders[i][0],PhysicsServer3D.BODY_STATE_TRANSFORM,transform)
	for k in AROUND:
		var p:=art(rest[k])
		var xy:=Vector2.ZERO
		for j in 4:xy+=(xforms[[0,3,4,5][j]]*p)*root_weights[k][j]
		shoulder_cut[k]=v3(xy,rest[k].z/UNIT)
		PhysicsServer3D.soft_body_move_point(body,k,shoulder_cut[k])

func tune(values:Dictionary):
	var rebuild:=false
	for key in values:
		var value:float=values[key]
		match key:
			"mass":PhysicsServer3D.soft_body_set_total_mass(body,value)
			"stiffness":
				if not is_equal_approx(value,PhysicsServer3D.soft_body_get_linear_stiffness(body)):
					PhysicsServer3D.soft_body_set_linear_stiffness(body,value)
					rebuild=true
			"damping":PhysicsServer3D.soft_body_set_damping_coefficient(body,value)
			"iterations":
				if int(value)!=PhysicsServer3D.soft_body_get_simulation_precision(body):
					PhysicsServer3D.soft_body_set_simulation_precision(body,int(value))
					rebuild=true
			"pressure":PhysicsServer3D.soft_body_set_pressure_coefficient(body,value)
			"friction":
				for collider in colliders:
					PhysicsServer3D.body_set_param(collider[0],PhysicsServer3D.BODY_PARAM_FRICTION,value)
			"gravity":gravity_strength=value
			"gravity_angle":gravity_angle=value

	if rebuild:
		# Jolt uses these settings when it creates the mesh constraints and motion state.
		var held:=PackedVector3Array()
		held.resize(rest.size())
		for i in held.size():held[i]=PhysicsServer3D.soft_body_get_point_global_position(body,i)
		var mesh:=ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,cloth_mesh.surface_get_arrays(0))
		PhysicsServer3D.soft_body_set_mesh(body,mesh.get_rid())
		cloth_mesh=mesh
		for k in AROUND:PhysicsServer3D.soft_body_pin_point(body,k,true)
		for i in held.size():PhysicsServer3D.soft_body_move_point(body,i,held[i])

func settings()->Dictionary:
	return {
		"mass":PhysicsServer3D.soft_body_get_total_mass(body),
		"stiffness":PhysicsServer3D.soft_body_get_linear_stiffness(body),
		"damping":PhysicsServer3D.soft_body_get_damping_coefficient(body),
		"iterations":PhysicsServer3D.soft_body_get_simulation_precision(body),
		"pressure":PhysicsServer3D.soft_body_get_pressure_coefficient(body),
		"friction":PhysicsServer3D.body_get_param(colliders[0][0],PhysicsServer3D.BODY_PARAM_FRICTION),
		"gravity":gravity_strength, "gravity_angle":gravity_angle
	}

func resolve_contacts():
	var start:=Time.get_ticks_usec()
	contacts.solve(hull_transforms)
	peak_penetration=maxf(peak_penetration,contacts.get_residual())
	breached_faces+=contacts.get_violations()
	total_breaches+=contacts.get_violations()
	max_depth=maxf(max_depth,peak_penetration)
	solve_us+=Time.get_ticks_usec()-start

func sample():
	var start:=Time.get_ticks_usec()
	for i in rest.size():simulated[i]=PhysicsServer3D.soft_body_get_point_global_position(body,i)
	sampled_chest=pose_to[5]
	samples+=1
	mesh_revision+=1
	corner=art(simulated[rim_start])
	step_us=Time.get_ticks_usec()-start

func draw(panel:Dictionary):
	var chest_delta:=skin_transform("Chest")*sampled_chest.affine_inverse()
	if panel.has("sprite"):
		panel.sprite.transform=chest_delta*panel.projection_frame
	var display_pose:=current_pose()
	if panel.get("sample",-1)==mesh_revision and panel.pose==display_pose:return
	panel.sample=mesh_revision
	panel.pose=display_pose
	var front:bool=panel.p.id.begins_with("sleeve-")
	if not panel.has("surface"):
		var cap:=ShaderMaterial.new()
		cap.shader=preload("res://sleeve_cap.gdshader")
		cap.set_shader_parameter("origin",Vector2(panel.p.origin[0],panel.p.origin[1]))
		cap.set_shader_parameter("slope",pattern.slope)
		cap.set_shader_parameter("elbow_x",pattern.elbow_x)
		panel.mesh.material=cap
		var viewport:=SubViewport.new()
		viewport.size=Vector2i(384,640)
		viewport.transparent_bg=true
		viewport.own_world_3d=true
		viewport.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		panel.mesh.add_child(viewport)
		var camera:=Camera3D.new()
		camera.projection=Camera3D.PROJECTION_ORTHOGONAL
		camera.size=1024.*UNIT
		var x:=768. if side=="L" else 256.
		camera.position=Vector3(x*UNIT,-640.*UNIT,2.)
		viewport.add_child(camera)
		camera.current=true
		if depth_view==null or not is_instance_valid(depth_view):
			depth_view=SubViewport.new()
			depth_view.size=viewport.size
			depth_view.transparent_bg=true
			depth_view.own_world_3d=true
			depth_view.render_target_update_mode=SubViewport.UPDATE_ALWAYS
			rig.add_child(depth_view)
			var depth_camera:=Camera3D.new()
			depth_camera.projection=camera.projection
			depth_camera.size=camera.size
			depth_camera.position=camera.position
			depth_view.add_child(depth_camera)
			depth_camera.current=true
			var depth_material:=ShaderMaterial.new()
			depth_material.shader=preload("res://sleeve_arm_depth.gdshader")
			for hull in hull_meshes:
				var child:=MeshInstance3D.new()
				child.mesh=hull
				child.material_override=depth_material
				depth_view.add_child(child)
				hull_nodes.append(child)
		var surface:=MeshInstance3D.new()
		viewport.add_child(surface)
		panel.surface=surface
		var material:=ShaderMaterial.new()
		material.shader=preload("res://sleeve_surface.gdshader")
		material.set_shader_parameter("near_pass",front)
		material.set_shader_parameter("arm_depth",depth_view.get_texture())
		material.set_shader_parameter("silk",rig.wardrobe.items.top.node.get_meta("tube_tex_"+side))
		surface.material_override=material
		var sprite:=Sprite2D.new()
		sprite.texture=viewport.get_texture()
		sprite.position=Vector2(x,640.)
		sprite.scale=Vector2.ONE*1.6
		panel.mesh.add_child(sprite)
		panel.sprite=sprite
		panel.projection_frame=sprite.transform
		sprite.transform=chest_delta*panel.projection_frame
	if projected_sample!=mesh_revision or projected_pose!=display_pose:
		projected_pose=display_pose
		for i in hull_nodes.size():hull_nodes[i].transform=hull_transforms[i]
		var start:=Time.get_ticks_usec()
		var uv:=PackedVector2Array()
		var colors:=PackedColorArray()
		var indices:=PackedInt32Array()
		var origin:=Vector2(panel.p.origin[0],panel.p.origin[1])
		var size:=Vector2(panel.p.size[0],panel.p.size[1])
		for i in rest.size():
			uv.append((pattern_uv[i]-origin)/size)
			colors.append(Color(float(i/AROUND)/(rim_start/AROUND),0,0,1))
		for f:Array in faces:indices.append_array(PackedInt32Array(f))
		var displayed:=simulated
		if not chest_delta.is_equal_approx(Transform2D.IDENTITY):
			# Keep the rendered shoulder cut sewn to the skinned cap between
			# completed physics steps. Free cloth retains its sampled shape.
			displayed=simulated.duplicate()
			var to_sample:=chest_delta.affine_inverse()
			for k in AROUND:
				var target:=Vector2.ZERO
				for j in 4:
					target+=(display_pose[[0,3,4,5][j]]*art(rest[k]))*root_weights[k][j]
				var correction:=v3(to_sample*target-art(simulated[k]))
				for ring in 4:
					displayed[ring*AROUND+k]+=correction*(1.-smoothstep(0.,4.,ring))
		var normals:=PackedVector3Array()
		normals.resize(simulated.size())
		for f in faces:
			var normal:Vector3=(displayed[f[2]]-displayed[f[0]]).cross(displayed[f[1]]-displayed[f[0]])
			for i:int in f:normals[i]+=normal
		for i in normals.size():normals[i]=normals[i].normalized()
		var arrays:=[]
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX]=displayed
		arrays[Mesh.ARRAY_NORMAL]=normals
		arrays[Mesh.ARRAY_TEX_UV]=uv
		arrays[Mesh.ARRAY_COLOR]=colors
		arrays[Mesh.ARRAY_INDEX]=indices
		projected=ArrayMesh.new()
		projected.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
		projected_sample=mesh_revision
		step_us+=Time.get_ticks_usec()-start
	panel.surface.mesh=projected

func _notification(what:int):
	if what==NOTIFICATION_PREDELETE:
		for collider in colliders:PhysicsServer3D.free_rid(collider[0])
		PhysicsServer3D.free_rid(body)



