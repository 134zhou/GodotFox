extends "res://tools/check_jolt_sleeves.gd"

func run():
	var directory := OUT + "weight-shift/"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(directory))
	var version := OS.get_cmdline_user_args()[-1]
	var worst_seam:=0.
	reset(9.8)
	for arm in [0., .8]:
		await advance(150,arm)
		for i in 6:
			var shift := 1. if i%2 == 0 else -1.
			scene.command({"cmd":"set_pose","params":{"ParamBodyShiftX":shift,"ParamBodyLean":shift*.72}})
			await RenderingServer.frame_post_draw
			if i < 2:viewport_image().save_png(directory+"%s-%d-%d-input.png"%[version,roundi(arm*10),i])
			for panel:Dictionary in rig.wardrobe.items.top.panels:
				if panel.p.kind!="sleeve":continue
				var sleeve=rig.wardrobe.tubes[panel.p.side]
				var displayed:Transform2D=panel.sprite.transform*panel.projection_frame.affine_inverse()
				var vertices:PackedVector3Array=panel.surface.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
				var names:=["Shoulder"+str(sleeve.side),"Pelvis","Spine","Chest"]
				for k in sleeve.AROUND:
					var target:=Vector2.ZERO
					for j in 4:
						target+=sleeve.skin_transform(names[j])*sleeve.art(sleeve.rest[k])*sleeve.root_weights[k][j]
					var actual:Vector2=displayed*sleeve.art(vertices[k])
					worst_seam=maxf(worst_seam,rig.to_global(actual).distance_to(rig.to_global(target)))
			await advance(1,arm)
			if i < 2:viewport_image().save_png(directory+"%s-%d-%d-solved.png"%[version,roundi(arm*10),i])
			for side in ["L","R"]:
				var sleeve=rig.wardrobe.tubes[side]
				assert(sleeve.breached_faces==0)
				for k in sleeve.AROUND:
					assert(sleeve.simulated[k].distance_to(sleeve.shoulder_cut[k])/sleeve.UNIT<1.)
		print("arm ",arm," shoulders ",rig.bones.Shoulder.rotation," ",rig.bones.ShoulderL.rotation)
	print("display seam max px ",worst_seam)
	assert(worst_seam<1.)
	assert(is_equal_approx(rig.bones.Shoulder.rotation,-rig.bones.ShoulderL.rotation))
	scene.command({"cmd":"set_pose","params":{"ParamBodyShiftX":null,"ParamBodyLean":null}})
	scene.command({"cmd":"play_action","name":"shift_weight"})
	for i in 36:
		await advance(10,0.)
		var pic:=viewport_image()
		pic.save_png(directory+"motion-%02d.png"%i)
		for sleeve in rig.wardrobe.tubes.values():
			assert(sleeve.breached_faces==0)
	assert(scene.tracks.is_empty())
	print("PASS six weight reversals per pose and complete shift_weight action")
	quit()
