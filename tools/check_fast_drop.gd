extends "res://tools/check_jolt_sleeves.gd"

var folder:String
var rows:Array=[]
var prior_arm:Array=[]

func bone_pixels()->Array:
	var points:Array=[]
	for bone in ["Shoulder","Elbow","Wrist"]:
		var p:Vector2=rig.bones[bone].global_position
		points.append([p.x,p.y])
	return points

func record(label:String, image:Image):
	var arm:=bone_pixels()
	var path:Array=[]
	for local:Vector2 in tube.sweep_path:
		var at:Vector2=rig.to_global(local)
		path.append([at.x,at.y])
	var seam:=0.
	for k in tube.AROUND:seam=maxf(seam,tube.simulated[k].distance_to(tube.shoulder_cut[k])/tube.UNIT*rig.global_scale.x)
	var rings:Array=[]
	for j in tube.simulated.size()/tube.AROUND:
		var ring:Array=[]
		for k in tube.AROUND:
			var p:Vector2=rig.to_global(tube.art(tube.simulated[j*tube.AROUND+k]))
			ring.append([p.x,p.y])
		rings.append(ring)
	var intersections:=0
	# Intersections through lateral triangles, excluding the open hem and shoulder cap.
	for f in tube.faces:
		for i in 2:
			var a:Vector3=tube.v3(rig.to_local(Vector2(arm[i][0],arm[i][1])))
			var b:Vector3=tube.v3(rig.to_local(Vector2(arm[i+1][0],arm[i+1][1])))
			if Geometry3D.segment_intersects_triangle(a,b,tube.simulated[f[0]],tube.simulated[f[1]],tube.simulated[f[2]])!=null:intersections+=1
	var enclosure:=hand_enclosure()
	image.save_png(folder+label+".png")
	rows.append({"label":label,"step":scene.completed_steps,"arm":arm,"wrist_path":path,"seam_px":seam,"total_breaches":tube.total_breaches,"max_depth_px":tube.max_depth/tube.UNIT*rig.global_scale.x,"previous_arm":prior_arm,"rings":rings,"crossings":intersections,"substeps":tube.get("substeps"),"penetration_px":tube.peak_penetration/tube.UNIT*rig.global_scale.x,"face_violations":tube.breached_faces,"contact_ms":tube.solve_us*.001,"threaded":enclosure!="outside","enclosure":enclosure,"pose":scene.manual.ParamArmR})
	prior_arm=arm

func walk(n:int):
	var target:int=scene.completed_steps+n
	scene.command({"cmd":"advance","seconds":n/120.})
	while scene.completed_steps<target:await physics_frame
	await RenderingServer.frame_post_draw

func run():
	var version:="after"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--case="):version=arg.trim_prefix("--case=")
	folder=OUT+"drop/"+version+"/"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(folder))
	for height in [.61,1.]:
		reset(9.8)
		if not version.contains("default"):
			scene.command({"cmd":"tune_sleeves","params":{"mass":3.,"stiffness":.19,"damping":1.,"friction":1.}})
		scene.command({"cmd":"set_pose","params":{"ParamArmR":0.,"ParamWristR":0.,"ParamPalmR":0.}})
		await walk(120)
		for step in 24:
			scene.command({"cmd":"set_pose","params":{"ParamArmR":height*(step+1)/24.}})
			await walk(1)
		for second in 11:
			if second:await walk(120)
			record("%02d-hold-%02d"%[roundi(height*100),second],viewport_image())
		scene.command({"cmd":"set_pose","params":{"ParamArmR":0.}})
		for step in 16:
			await walk(1)
			record("%02d-drop-%02d"%[roundi(height*100),step+1],viewport_image())
		for cycle in 6:
			for a in [height,0.]:
				scene.command({"cmd":"set_pose","params":{"ParamArmR":a}})
				await walk(1)
				record("%02d-reverse-%02d-%d"%[roundi(height*100),cycle,int(a>0)],viewport_image())
	FileAccess.open(folder+"trace.json",FileAccess.WRITE).store_string(JSON.stringify(rows))
	print("recorded ",version," ",rows.size())
	var failures:=0
	for row in rows:
		if not row.threaded or row.total_breaches>0 or row.crossings>0 or row.seam_px>1.:failures+=1
	print("failed geometry checks ",failures)
	quit(1 if failures else 0)