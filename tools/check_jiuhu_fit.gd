extends SceneTree
# godot --script res://tools/check_jiuhu_fit.gd -- --verify --port=0
const OUT = "res://checks/jiuhu-fit/"
var rig
var pieces := {}

func _initialize():
	run.call_deferred()

func screen_vertex(panel:Dictionary,index:int)->Vector2:
	var mesh:Polygon2D=panel.mesh
	var local:=mesh.polygon[index]
	var screen:=Vector2.ZERO
	for i in mesh.get_bone_count():
		var bone:Bone2D=rig.skeleton.get_node(mesh.get_bone_path(i))
		var weight:=mesh.get_bone_weights(i)[index]
		screen+=bone.to_global(local-Vector2(rig.rest_position[str(bone.name)]))*weight
	return screen

func corner_vertex(panel:Dictionary)->int:
	var image:Image=panel.mesh.texture.get_image()
	var best:=INF
	var found:=-1
	for i in panel.rest.size():
		var uv:=Vector2i(panel.mesh.uv[i])
		if not Rect2i(Vector2i.ZERO,image.get_size()).has_point(uv) or image.get_pixelv(uv).a<.9:continue
		var distance:=Vector2(panel.rest[i]).distance_to(Vector2(114,788))
		if distance<best:
			best=distance
			found=i
	return found

func run():
	var scene=load("res://player.tscn").instantiate()
	root.add_child(scene)
	scene.set_process(false)
	rig=scene.rig
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT+"frames"))
	for panel in rig.wardrobe.items.top.panels:pieces[panel.p.id]=panel
	var corner:=corner_vertex(pieces["sleeve-r"])
	var peak_gap:=0.0
	var held: Array[Vector2]=[]
	var neutral_color:=RenderingServer.get_default_clear_color()
	var leaks:=0
	var exposed:={}
	for frame in 80:
		# Raise over .4 s, hold two seconds, lower, then settle.
		var arm:=minf(frame/10.,1.)*(1.-clampf((frame-60.)/12.,0,1))
		var wrist:=sin(TAU*(frame-35)/24.) if frame>=35 and frame<59 else 0.
		scene.command({"cmd":"set_pose","params":{"ParamArmR":arm,"ParamPalmR":1,"ParamWristR":wrist}})
		scene.command({"cmd":"advance","seconds":.04})
		while scene.pending_steps>0 or scene.stepped:await physics_frame
		await RenderingServer.frame_post_draw
		var image:=root.get_texture().get_image()
		image.save_png(OUT+"frames/%03d.png"%frame)
		if frame>=10 and frame<=60:
			held.append(rig.bones.Elbow.to_local(rig.to_global(rig.wardrobe.tubes.R.corner))*rig.global_scale.x)
		rig.body_layers.hide()
		for slot in rig.wardrobe.items:
			if slot!="top":rig.wardrobe.items[slot].node.hide()
		for id in pieces:pieces[id].mesh.visible=id in ["bodice","sleeve-r","sleeve-l"]
		RenderingServer.set_default_clear_color(Color.MAGENTA)
		await RenderingServer.frame_post_draw
		image=root.get_texture().get_image()
		if frame in [0,5,10]:image.save_png(OUT+"seam-%02d.png"%frame)
		if frame in [41,53,60]:
			var at:Vector2=rig.bones.Wrist.global_position
			var direction:Vector2=rig.bones.Elbow.global_position-at
			for id in ["lining-r","sleeve-r"]:
				for k in pieces:pieces[k].mesh.visible=k==id
				await RenderingServer.frame_post_draw
				var cloth:=root.get_texture().get_image()
				var nearest:=INF
				for y in range(cloth.get_height()):
					for x in range(cloth.get_width()):
						var color:=cloth.get_pixel(x,y)
						if color.g>.04 or color.b<.85:
							nearest=minf(nearest,(Vector2(x+.5,y+.5)-at).dot(direction)/direction.length_squared())
				exposed["%s/%s"%[frame,id]]=nearest
		for side in ["R","L"]:
			var sleeve:Dictionary=pieces["sleeve-"+side.to_lower()]
			var indices:Array=sleeve.p.armholes[side]
			var previous:=Vector2.ZERO
			for j in indices.size():
				var v:=screen_vertex(sleeve,indices[j])
				var counterpart:=screen_vertex(pieces.bodice,pieces.bodice.p.armholes[side][j])
				peak_gap=maxf(peak_gap,v.distance_to(counterpart))
				for sample in 5:
					var pt:=v if j==0 else previous.lerp(v,sample*.25)
					var c:=image.get_pixelv(Vector2i(pt))
					if c.r>.92 and c.g<.12 and c.b>.9:leaks+=1
				previous=v
		for id in pieces:pieces[id].mesh.show()
		for slot in rig.wardrobe.items:rig.wardrobe.items[slot].node.show()
		rig.body_layers.show()
		RenderingServer.set_default_clear_color(neutral_color)
	var travel:=0.0
	var residual:=0.0
	for v in held:travel=maxf(travel,v.distance_to(held[0]))
	for v in held.slice(-6):residual=maxf(residual,v.distance_to(held[-1]))
	scene.command({"cmd":"set_pose","params":{"ParamArmR":1,"ParamPalmR":1,"ParamWristR":0}})
	rig.wardrobe.hide()
	for id in rig.layers:rig.layers[id].visible=id=="hand-palm-r"
	for id in rig.white_parts:rig.white_parts[id].visible=id=="hand-palm-r"
	for white in [false,true]:
		rig.body_layers.visible=not white
		rig.white_model.visible=white
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(OUT+("palm-white.png" if white else "palm-jiuhu.png"))
	for white in [false,true]:
		rig.layers["arm-r"].show()
		rig.white_parts["arm-r"].show()
		rig.body_layers.visible=not white
		rig.white_model.visible=white
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(OUT+("forearm-white.png" if white else "forearm-jiuhu.png"))
	var report:={"frames":80,"seam_max_px":peak_gap,"exposed_background_samples":leaks,"forearm_exposed":exposed,
		"cuff_after_stop_px":travel,"last_200ms_drift_px":residual,"cuff_rest":str(pieces["sleeve-r"].rest[corner])}
	var file:=FileAccess.open(OUT+"results.json",FileAccess.WRITE)
	file.store_line(JSON.stringify(report,"  "))
	print(report)
	var nearest:float=exposed.values().min()
	quit(0 if nearest>0 and peak_gap<=1 and leaks==0 and travel>2 and residual<.5 else 1)
