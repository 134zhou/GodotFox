extends "res://tools/check_jolt_sleeves.gd"

func run():
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT+"reversals"))
	reset(9.8)
	await advance(120,0)
	var max_stretch:=1.
	var lost:=0
	var images:=0
	var last_corner:=Vector2.ZERO
	var peak_move:=0.
	var final_drift:=0.
	for i in 120:
		var a:=1.-absf(fmod(float(i),16.)-8.)/8. if i<96 else 1.
		var w:=sin(float(i)*PI*.37) if i<96 else 0.
		await advance(2,a,w)
		var pic:=viewport_image()
		stage_label=str(i)
		observe(pic)
		if hand_enclosure()=="outside":lost+=1
		for f in tube.faces:
			for k in 3:
				var u:int=f[k]
				var v:int=f[(k+1)%3]
				max_stretch=maxf(max_stretch,tube.simulated[u].distance_to(tube.simulated[v])/tube.rest[u].distance_to(tube.rest[v]))
		var corner:Vector2=rig.to_global(tube.corner)
		if i>0:peak_move=maxf(peak_move,corner.distance_to(last_corner))
		if i>=114:final_drift=maxf(final_drift,corner.distance_to(last_corner))
		last_corner=corner
		if i%2==0:
			pic.save_png(OUT+"reversals/%03d.png"%images)
			images+=1
	var result:={"lost_thread_frames":lost,"skin_hits":exposure_errors,"samples":deep_samples,"worst_edge_ratio":max_stretch,"peak_corner_motion_px":peak_move,"last_100ms_per_frame_px":final_drift,"skin_frames":failing_frames}
	FileAccess.open(OUT+"reversals.json",FileAccess.WRITE).store_string(JSON.stringify(result,"  "))
	print(result)
	quit(0 if lost==0 and exposure_errors==0 and seam_peak<=1. else 1)
