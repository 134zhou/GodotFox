extends SceneTree
# Run with --script res://tools/check_yaw_seams.gd -- --verify --port=0.
func _initialize():
	run.call_deferred()

# A single viewport pixel spans 1.6 source pixels. Sample opaque interiors,
# excluding intentional antialiased silhouettes and fine flyaway strands.
func interior(image:Image,at:Vector2i)->bool:
	for dx in [-2,0,2]:
		for dy in [-2,0,2]:
			var v:=at+Vector2i(dx,dy)
			if not Rect2i(Vector2i.ZERO,image.get_size()).has_point(v) or image.get_pixelv(v).a<.96:return false
	return true

func run():
	var scene=load("res://player.tscn").instantiate()
	root.add_child(scene)
	scene.command({"cmd":"set_appearance","name":"niangaohu"})
	scene.set_process(false)
	var rig=scene.rig
	rig.wardrobe.hide()
	RenderingServer.set_default_clear_color(Color.MAGENTA)
	var front:Image=rig.sources["front hair"].get_image()
	var samples:Array[Vector2]=[]
	for side in ["r","l"]:
		var name="side hair-"+side
		var lock:Image=rig.sources[name].get_image()
		var start=samples.size()
		for y in range(286,387,2):
			for x in range(330 if side=="r" else 584,420 if side=="r" else 675,2):
				var pt=Vector2i(x,y)
				var a=pt-Vector2i(rig.rest_position["front hair"])
				var b=pt-Vector2i(rig.rest_position[name])
				if Rect2i(Vector2i.ZERO,front.get_size()).has_point(a) and Rect2i(Vector2i.ZERO,lock.get_size()).has_point(b):
					if interior(front,a) and interior(lock,b):samples.append(Vector2(pt))
		assert(samples.size()>start+30,"missing temple overlap "+side)
		var bell="bell-"+side
		var metal:Image=rig.sources[bell].get_image()
		for y in range(8,metal.get_height()-8,3):
			for x in range(8,metal.get_width()-8,3):
				if interior(metal,Vector2i(x,y)):samples.append(Vector2(rig.rest_position[bell])+Vector2(x,y))
	for step in range(-8,9):
		scene.command({"cmd":"set_pose","params":{"ParamHeadYaw":step/8.0,"ParamHeadRoll":-.7,"ParamEyeROpen":0.0}})
		scene.command({"cmd":"advance","seconds":.1})
		while scene.pending_steps>0 or scene.stepped:await physics_frame
		for id:String in rig.layers:
			rig.layers[id].visible=id=="front hair" or id.begins_with("side hair") or id.begins_with("bell-")
		await RenderingServer.frame_post_draw
		var screen=root.get_texture().get_image()
		for pt in samples:
			var screen_pt=rig.bones.Head.to_global(rig.head_point(pt,1.25)-Vector2(rig.rest_position.Head))
			var color=screen.get_pixelv(Vector2i(screen_pt))
			if color.r>.9 and color.b>.85 and color.g<.2:
				push_error("visible background at yaw %s, rest point %s"%[step/8.0,pt])
				quit(1)
				return
	print("PASS: ",samples.size()," points per pose across 17 yaw poses")
	quit()
