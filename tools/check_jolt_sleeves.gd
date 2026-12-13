extends SceneTree
# godot --max-fps 60 --script res://tools/check_jolt_sleeves.gd -- --verify --port=0
const OUT="res://checks/jolt/"
var scene
var rig
var tube
var report:Dictionary={}
var perf:Array[float]=[]
var projection_cost:Array[float]=[]
var exposure_errors:=0
var projected_skin_samples:=0
var seam_peak:=0.
var first_hold:=Vector2.ZERO
var deep_samples:=0
var failing_frames:Dictionary={}
var stage_label:=""

func _initialize():
	run.call_deferred()

func reset(gravity:float):
	if scene:
		root.remove_child(scene)
		scene.free()
	scene=load("res://player.tscn").instantiate()
	root.add_child(scene)
	rig=scene.rig
	tube=rig.wardrobe.tubes.R
	for sleeve in rig.wardrobe.tubes.values():sleeve.gravity_strength=gravity

func advance(n:int,arm:float,wrist:=0.):
	scene.command({"cmd":"set_pose","params":{"ParamArmR":arm,"ParamPalmR":1,"ParamWristR":wrist}})
	var until:int=scene.completed_steps+n
	scene.command({"cmd":"advance","seconds":n/120.})
	while scene.completed_steps<until:await physics_frame
	await RenderingServer.frame_post_draw

func viewport_image()->Image:
	return root.get_texture().get_image()

func observe(image:Image):
	var start:Vector2=rig.bones.Elbow.global_position
	var end:Vector2=rig.bones.Wrist.global_position
	var axis:=start.direction_to(end)
	var nearest:=INF
	var rim:=PackedVector2Array()
	var lower:=Vector2.ZERO
	for k in tube.AROUND:
		var v:Vector2=rig.to_global(tube.art(tube.simulated[tube.rim_start+k]))
		rim.append(Vector2((v-start).dot(axis),(v-start).dot(axis.orthogonal())))
		nearest=minf(nearest,(v-end).dot(-axis))
		if v.y>lower.y:lower=v
	for k in tube.AROUND:
		var p:Vector2=tube.art(tube.rest[k])
		var weights:Array=tube.root_weights[k]
		var target:=Vector2.ZERO
		var names:=["Shoulder","Pelvis","Spine","Chest"]
		for j in 4:target+=(tube.skin_transform(names[j])*p)*float(weights[j])
		seam_peak=maxf(seam_peak,rig.to_global(tube.art(tube.simulated[k])).distance_to(rig.to_global(target)))
	# An angled opening projects to an area. Sample the covered side of
	# its proximal rim separately for each transverse ray through the arm.
	for off in [-6.,0.,6.]:
		var opening:=INF
		for k in rim.size():
			var a:=rim[k]
			var b:=rim[(k+1)%rim.size()]
			if (a.y>off)==(b.y>off):continue
			opening=minf(opening,lerpf(a.x,b.x,inverse_lerp(a.y,b.y,off)))
		if opening==INF:opening=(end-start).length()-nearest
		var covered:=minf((end-start).length(),opening)-5.
		for i in 12:
			if covered<=0:break
			var pt:=start+axis*(covered*(i+.5)/12.)+axis.orthogonal()*float(off)
			deep_samples+=1
			var col:=image.get_pixelv(Vector2i(pt))
			if col.r>.90 and col.g>.69 and col.b>.62 and col.r>col.b+.08:
				projected_skin_samples+=1
				# A folded mouth can lie entirely above the elbow. Verify coverage
				# against the actual 3D surfaces at the pixel centre.
				var center:=Vector2(Vector2i(pt))+Vector2(.5,.5)
				if not tube.contacts.covers(tube.v3(rig.to_local(center))):continue
				exposure_errors+=1
				failing_frames[stage_label]=int(failing_frames.get(stage_label,0))+1
	return {"exposure":nearest/start.distance_to(end),"free_corner":[lower.x,lower.y]}

# A stopped hand can be fully inside the sleeve. Test its tip against
# the closed volume as well as testing the real bent limb through the mouth.
func hand_enclosure()->String:
	var vs:PackedVector3Array=tube.simulated
	var rim:int=tube.rim_start
	for k in range(1,tube.AROUND-1):
		for bone in 3:
			if Geometry3D.segment_intersects_triangle(tube.shaft_start[bone],tube.shaft_end[bone],
					vs[rim],vs[rim+k],vs[rim+k+1])!=null:return "through_mouth"
	var tip:Vector3=tube.shaft_end[2]
	var ray:=tip+Vector3(.137,.291,2.)
	var hits:=0
	for f in tube.faces:
		if Geometry3D.segment_intersects_triangle(tip,ray,vs[f[0]],vs[f[1]],vs[f[2]])!=null:hits+=1
	for cap:int in [0,rim]:
		for k in range(1,tube.AROUND-1):
			if Geometry3D.segment_intersects_triangle(tip,ray,vs[cap],vs[cap+k],vs[cap+k+1])!=null:hits+=1
	return "tip_inside" if hits%2 else "outside"

func diagnostic(label:String):
	
	var panels:Array=rig.wardrobe.items.top.panels
	var saved:Dictionary={}
	for id in rig.layers:
		saved[id]=rig.layers[id].visible
		rig.layers[id].visible=id=="arm-r" or id=="hand-palm-r"
	rig.wardrobe.hide()
	await RenderingServer.frame_post_draw
	viewport_image().save_png(OUT+label+"-skin.png")
	rig.body_layers.hide()
	rig.wardrobe.show()
	for slot in rig.wardrobe.items:rig.wardrobe.items[slot].node.visible=slot=="top"
	for panel in panels:panel.mesh.visible=panel.p.id in ["sleeve-r","lining-r"]
	await RenderingServer.frame_post_draw
	viewport_image().save_png(OUT+label+"-cloth.png")
	for panel in panels:panel.mesh.show()
	for slot in rig.wardrobe.items:rig.wardrobe.items[slot].node.show()
	for id in saved:rig.layers[id].visible=saved[id]
	rig.body_layers.show()

func run():
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT+"frames"))
	var frame:=0
	for name in ["slow","fast","zero"]:
		reset(0. if name=="zero" else 9.8)
		await advance(120,0)
		var count:=40 if name=="slow" else 10
		var stages:Array=[[0.,.39,count],[.39,.39,25],[.39,1.,count],[1.,1.,60],[1.,0.,25]]
		for j in stages.size():
			var row:Array=stages[j]
			for i in range(1,row[2]+1):
				var a:=lerpf(row[0],row[1],float(i)/row[2])
				var w:=sin(TAU*(i-20.)/20.) if j==3 and i>=20 and i<=40 else 0.
				await advance(4,a,w)
				var image:=viewport_image()
				stage_label="%s-%s-%s"%[name,j,i]
				var measured:Dictionary=observe(image)
				projection_cost.append((tube.step_us+rig.wardrobe.tubes.L.step_us)*.001)
				perf.append(Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)*1000.)
				if name!="zero" and Engine.max_fps==60:
					image.save_png(OUT+"frames/%03d.png"%frame)
					frame+=1
				if j==2 and i==row[2]:first_hold=tube.corner
				if i==row[2] and j in [1,3]:
					var label:String=name+("-horizontal" if j==1 else "-raised")
					measured["after_stop_px"]=rig.to_global(tube.corner).distance_to(rig.to_global(first_hold)) if j==3 else 0.
					report[label]=measured
					image.save_png(OUT+label+".png")
					if name=="fast":await diagnostic(label)
	perf.sort()
	projection_cost.sort()
	report["projection_ms_median"]=projection_cost[projection_cost.size()/2]
	report["peak_seam_px"]=seam_peak
	report["skin_samples"]=deep_samples
	report["skin_hits"]=exposure_errors
	report["skin_under_projected_rim"]=projected_skin_samples
	report["frames_with_skin_hits"]=failing_frames
	var reaches_elbow:=true
	for stage in ["slow-raised","fast-raised"]:
		var fraction:float=report[stage].exposure
		reaches_elbow=reaches_elbow and fraction>=2./3. and fraction<=.75
	report["raised_exposure_in_range"]=reaches_elbow
	report["physics_frame_ms_median"]=perf[perf.size()/2]
	report["physics_frame_ms_p95"]=perf[int(perf.size()*.95)]
	var f:=FileAccess.open(OUT+"report-%d.json"%Engine.max_fps,FileAccess.WRITE)
	f.store_string(JSON.stringify(report,"  "))
	print(report)
	quit(0 if exposure_errors==0 and seam_peak<=1. and reaches_elbow else 1)

