extends Node

const WAVE_TIMES=[0,.18,.45,.66,.82,1,1.18,1.36,1.58,1.86,2.1]
const ARM=[0,.15,.65,1,1,1,1,1,.85,.38,0]
const WRIST=[0,0,-.3,-.75,.8,-.8,.8,-.65,0,0,0]
const KNEE_TIMES=[0,.22,.68,.95,1.55,1.85,2.2]
const KNEE=[0,0,.72,1,1,.59,0]
@onready var rig=$Character
const STEP:=1.0/120.0
var remainder:=0.0
var pending_steps:=0
var stepped:=false
var step_fraction:=0.0
var solver_rate:=1
var solved_substep:=false
var redraw_pending:=false
var step_client:Dictionary={}
var completed_steps:=0
var tracks:Dictionary={}
var manual:Dictionary={}
var agent_pose:Dictionary={}
var action_agent:=false
var effective:Dictionary={}
var extra_values:Dictionary={}
var server:=TCPServer.new()
var clients:Array[Dictionary]=[]
var action:=""
var elapsed:=0.0
var body:=Vector3.ZERO
var palm:=0.0
var start_palm:=0.0
var returning:=false
var start_pose:=Vector3.ZERO
var test_clock:=false
var playback_speed:=1.0
var playback_paused:=false
const LIMBS={"ParamArmR":0.0,"ParamWristR":0.0,"ParamKneeR":0.0,"ParamPalmR":0.0}

func _ready() -> void:
	var port:=48261
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--port="):port=int(arg.trim_prefix("--port="))
		if arg=="--verify":test_clock=true
	var err:=server.listen(port,"127.0.0.1")
	if err!=OK:
		push_error("127.0.0.1:%s %s"%[port,error_string(err)])
		get_tree().quit(1)
		return
	DisplayServer.window_set_title("酒狐 / 年糕狐 | W 招手   K 抬膝 H 移重 N 点头 T/Y 换装   1–3 右袜   M 张嘴   B 眨眼   S 收势")
	apply_channels(0,true)
	print("READY ",server.get_local_port())

func sample_curve(t:float,times:Array,values:Array,eased:=false)->float:
	for i in range(1,times.size()):
		if t<=times[i]:
			var u:=inverse_lerp(times[i-1],times[i],t)
			return lerpf(values[i-1],values[i],smoothstep(0,1,u) if eased else u)
	return values.back()

func update_pose(dt:float)->void:
	remainder+=dt
	while remainder+1e-9>=STEP:
		tick(STEP)
		remainder-=STEP
	apply_channels(0,true)

func apply_channels(dt:float,draw_meshes:bool)->void:
	effective=rig.DEFAULTS.duplicate()
	effective.merge(extra_values,true)
	effective.merge({"ParamArmR":body.x,"ParamWristR":body.y,"ParamKneeR":body.z,"ParamPalmR":palm})
	for k:String in agent_pose.keys():
		var job:Dictionary=agent_pose[k]
		job.t+=dt
		var remaining:float=job.transition+job.hold+job.release-job.t
		if remaining<=1.e-9:
			agent_pose.erase(k)
			continue
		if job.t<job.transition:
			effective[k]=lerpf(job.start,job.target,smoothstep(0.,job.transition,job.t))
		elif remaining>job.release:
			effective[k]=job.target
		else:
			effective[k]=lerpf(effective[k],job.target,smoothstep(0.,job.release,remaining))
	effective.merge(manual,true)
	for k:String in rig.DEFAULTS:rig.pose[k]=effective[k]
	rig.apply(effective.ParamArmR,effective.ParamWristR,effective.ParamKneeR,effective.ParamPalmR,dt,draw_meshes)

func tick(dt:float)->void:
	extra_values.clear()
	if rig.ear_time>0:
		var u:float=rig.ear_time/.36
		extra_values["ParamEar"+rig.twitch_side.to_upper()]=-.48*sin(TAU*u)*sin(PI*u)
	for name:String in tracks.keys():
		var track:Dictionary=tracks[name]
		track.t+=dt
		var t:float=track.t
		var gain:=1.0
		if track.release>=0:
			track.release+=dt
			gain=1-smoothstep(0,.24,track.release)
		if name=="shift_weight":
			var v:=sample_curve(t,[0,.48,.96,1.72,2.22,2.9],[0,.88,.88,-.85,-.85,0],true)*gain
			extra_values.ParamBodyShiftX=v
			extra_values.ParamBodyLean=v*.72
		else:
			extra_values.ParamHeadPitch=sample_curve(t,[0,.28,.48,.75,1.03],[0,.9,.85,-.15,0],true)*gain
		if gain==0 or t>=(2.9 if name=="shift_weight" else 1.03):tracks.erase(name)

	elapsed+=dt
	if returning:
		var fraction:=smoothstep(0,.24,elapsed)
		body=start_pose.lerp(Vector3.ZERO,fraction)
		palm=start_palm*(1-fraction)
		if fraction>=1:returning=false
	elif action=="wave_right":
		body=Vector3(sample_curve(elapsed,WAVE_TIMES,ARM),sample_curve(elapsed,WAVE_TIMES,WRIST,true),0)
		palm=smoothstep(.30,.41,elapsed)*(1-smoothstep(1.82,1.94,elapsed))
		if elapsed>=2.1:action=""
	elif action=="knee_raise_right":
		body=Vector3(0,0,sample_curve(elapsed,KNEE_TIMES,KNEE))
		palm=0.0
		if elapsed>=2.2:action=""
	apply_channels(dt,false)

func command(msg:Dictionary)->Dictionary:
	match msg.get("cmd",""):
		"set_appearance":
			var error:String=rig.set_appearance(msg.name)
			if error!="":return {"error":error}
		"widen_fit":
			if not test_clock:return {"error":"verification only"}
			for id in ["arm-r","arm-l","leg-r","leg-l"]:
				var arm:bool=id.begins_with("arm")
				var rows:Dictionary=rig.sections[id]
				for mesh:Polygon2D in [rig.layers[id],rig.white_parts[id]]:
					var vertices:=mesh.polygon
					for i in vertices.size():
						var y:=roundi(vertices[i].y)
						if not rows.has(y):continue
						var span:Vector2=rows[y]
						var f:=smoothstep(500,550,y)*(1.-smoothstep(630,685,y)) if arm else smoothstep(1130,1210,y)*(1.-smoothstep(1310,1380,y))
						vertices[i].x+=(vertices[i].x-(span.x+span.y)*.5)*f*.18
					mesh.polygon=vertices
				for y in rows:
					var f:=smoothstep(500,550,y)*(1.-smoothstep(630,685,y)) if arm else smoothstep(1130,1210,y)*(1.-smoothstep(1310,1380,y))
					rows[y]+=Vector2(-1.,1.)*(rows[y].y-rows[y].x)*.09*f
			return {"ok":true}
		"inspect_fit":
			if not test_clock:return {"error":"verification only"}
			for id in ["arm-r","arm-l","leg-r","leg-l"]:
				var mesh:Polygon2D=rig.layers[id]
				if msg.dye:
					var im:Image=rig.sources[id].get_image()
					if im.is_compressed():im.decompress()
					for y in im.get_height():
						for x in im.get_width():
							im.set_pixel(x,y,Color(1,0,1,im.get_pixel(x,y).a))
					mesh.texture=ImageTexture.create_from_image(im)
				else:mesh.texture=rig.sources[id]
			rig.wardrobe.items.shoes.node.visible=msg.shoes
			for slot in ["sock_left","sock_right"]:rig.wardrobe.items[slot].node.visible=msg.socks
			return {"ok":true}
		"model_view":
			rig.set_model_view(msg.white,msg.fox)
			return {"ok":true}
		"tune_sleeves":
			var tubes:Dictionary=rig.wardrobe.tubes
			var values:Dictionary=tubes.R.DEFAULTS if msg.get("reset",false) else msg.params
			for tube in tubes.values():tube.tune(values)
			return {"ok":true,"sleeves":tubes.R.settings()}
		"debug_state":
			var pending:={}
			for k:String in agent_pose:
				var job:Dictionary=agent_pose[k]
				pending[k]={"target":job.target,"remaining":job.transition+job.hold+job.release-job.t}
			var duration:=2.1 if action=="wave_right" else 2.2
			return {"ok":true,"pose":effective,"manual":manual,"agent_pose":pending,
				"pid":OS.get_process_id(),"returning":returning,"action_agent":action_agent and (action!="" or returning),
				"progress":elapsed/duration if action!="" else 0.,"appearance":rig.appearance,"outfit":rig.wardrobe.outfit,
				"action":action,"tracks":tracks,"time":elapsed,"completed_steps":completed_steps,"paused":playback_paused,"speed":playback_speed,"sleeves":rig.wardrobe.tubes.R.settings(),
				"white":rig.white_model.visible,"fox":rig.show_fox}
		"debug_clock":
			if msg.has("speed"):
				if msg.speed not in [.25,.5,1.0,2.0]:return {"error":"播放倍率应为 0.25、0.5、1 或 2"}
				playback_speed=msg.speed
			Engine.time_scale=playback_speed
			Engine.physics_ticks_per_second=roundi(120*playback_speed*solver_rate)
			if msg.has("paused"):playback_paused=msg.paused
			if msg.get("step",false):
				playback_paused=true
				pending_steps+=2
		"play_action","agent_action":
			var agent:bool=msg.cmd=="agent_action"
			if msg.name in ["shift_weight","nod"]:
				if agent and tracks.has(msg.name) and not tracks[msg.name].agent:
					return {"error":"用户正在控制 "+str(msg.name)}
				tracks[msg.name]={"t":0.0,"release":-1.0,"agent":agent}
			elif msg.name in ["wave_right","knee_raise_right"]:
				if agent and action!="" and not action_agent:
					return {"error":"用户正在控制 "+action}
				action_agent=agent
				action=msg.name
				elapsed=0
				returning=false
			else:return {"error":"未知动作 "+str(msg.name)}
		"stop_action","agent_stop":
			var all_actions:bool=msg.cmd=="stop_action"
			for track:Dictionary in tracks.values():
				if all_actions or track.agent:track.release=0.
			if all_actions or (action_agent and action!=""):
				action=""
				start_pose=body
				start_palm=palm
				elapsed=0
				returning=true
			for k:String in agent_pose:
				var job:Dictionary=agent_pose[k]
				if job.t<job.transition+job.hold or job.transition+job.hold+job.release-job.t>.24:
					job.transition=0.
					job.hold=0.
					job.t=0.
					job.target=effective[k]
					job.release=.24
		"set_pose","agent_pose":
			var timed:bool=msg.cmd=="agent_pose"
			if timed and (msg.transition<0 or msg.hold<0 or msg.release<0):
				return {"error":"姿势时间不能为负数"}
			for k: String in msg.params:
				var v=msg.params[k]
				if k not in rig.DEFAULTS and k not in LIMBS:return {"error":"未知参数 "+k}
				if (timed or v!=null) and (typeof(v) not in [TYPE_FLOAT,TYPE_INT] or v>1 or v<(-1 if k in rig.SIGNED or k=="ParamWristR" else 0)):
					return {"error":"参数超出范围 %s=%s"%[k,v]}
			for k: String in msg.params:
				if timed:
					agent_pose[k]={"t":0.,"start":effective[k],"target":msg.params[k],
						"transition":msg.transition,"hold":msg.hold,"release":msg.release}
				elif msg.params[k]==null:manual.erase(k)
				else:manual[k]=msg.params[k]
		"set_item","load_item","load_item_png":
			var error:String
			match msg.cmd:
				"set_item":error=rig.wardrobe.equip(msg.slot,msg.style)
				"load_item":error=rig.wardrobe.load_folder(msg.path)
				"load_item_png":error=rig.wardrobe.replace_sock(msg.slot,msg.style,msg.path)
			if error!="":return {"error":error}
		"advance":
			if not test_clock:return {"error":"需要验收模式"}
			remainder+=float(msg.seconds)
			var steps:=floori((remainder+1.e-9)/STEP)
			pending_steps+=steps
			remainder-=steps*STEP
		"anchors":
			if not test_clock:return {"error":"需要验收模式"}
			var elbow:Bone2D=rig.bones.Elbow
			var wrist:Vector2=rig.bones.Wrist.global_position
			var result:={"wrist":[wrist.x,wrist.y],"slide":rig.wardrobe.slide.R.x}
			if rig.wardrobe.items.top.physics.has("sleeve_tube"):
				var tube=rig.wardrobe.tubes.R
				var rim:Vector2=rig.to_global(tube.corner)
				result.cuff=[rim.x,rim.y]
				result.inner=[rim.x,rim.y]
				var along:Vector2=rig.bones.Wrist.global_position-rig.bones.Elbow.global_position
				var center:Vector2=rig.to_global((tube.corner+tube.art(tube.simulated[tube.rim_start+tube.AROUND/2]))*.5)
				result.slide=(rig.bones.Wrist.global_position-center).dot(along.normalized())/rig.global_scale.x
				result.steps=completed_steps
				result.backend=ProjectSettings.get_setting("physics/3d/physics_engine")
				return result
			# Sample the actual deformed inner and outer triangles at their
			# common seam. Both are fully bound to the forearm at this point.
			for panel:Dictionary in rig.wardrobe.items.top.panels:
				if panel.p.id not in ["sleeve-r","lining-r"]:continue
				var vs:PackedVector2Array=panel.mesh.polygon
				for tri:Array in panel.p.triangles:
					var a:Vector2=panel.rest[tri[0]]
					var ab:Vector2=panel.rest[tri[1]]-a
					var ac:Vector2=panel.rest[tri[2]]-a
					var diff:Vector2=rig.CUFF_ANCHOR-a
					var u:=diff.cross(ac)/ab.cross(ac)
					var v:=ab.cross(diff)/ab.cross(ac)
					if minf(u,v)<-.0001 or u+v>1.0001:continue
					var local:=vs[tri[0]]*(1-u-v)+vs[tri[1]]*u+vs[tri[2]]*v
					var pt:=elbow.to_global(local-Vector2(rig.rest_position.Elbow))
					result["cuff" if panel.p.id=="sleeve-r" else "inner"]=[pt.x,pt.y]
					break
			return result
		_:return {"error":"未知指令 "+str(msg.get("cmd",""))}
	update_pose(0)
	return {"ok":true,"action":action,"time":elapsed,"completed_steps":completed_steps,"pose":effective,"sock":rig.wardrobe.outfit.sock_right,"appearance":rig.appearance,"outfit":rig.wardrobe.outfit,"tracks":tracks}

func set_solver_rate(rate:int):
	if rate!=solver_rate:
		solver_rate=rate
		Engine.physics_ticks_per_second=roundi(120*playback_speed*rate)
		Engine.max_physics_steps_per_frame=maxi(8,4*rate)

func _physics_process(dt:float)->void:
	var wardrobe=rig.wardrobe
	if solved_substep:
		for tube in wardrobe.tubes.values():tube.resolve_contacts()
		solved_substep=false
	if stepped and step_fraction>=1.-.000001:
		for tube in wardrobe.tubes.values():tube.sample()
		completed_steps+=1
		redraw_pending=true
		if not is_processing():apply_channels(0,true)
		stepped=false
		step_fraction=0.
	if not stepped and pending_steps==0 and not step_client.is_empty():
		step_client.peer.put_data((JSON.stringify(command({"cmd":"debug_state"}))+"\n").to_utf8_buffer())
		step_client.busy=false
		step_client={}
	var running:=stepped or pending_steps>0 or (not test_clock and not playback_paused)
	if not running:
		set_solver_rate(1)
		for tube in wardrobe.tubes.values():PhysicsServer3D.space_set_active(tube.world.space,false)
		return
	if not stepped:
		if pending_steps>0:pending_steps-=1
		tick(STEP)
		if not wardrobe.items.top.physics.has("sleeve_tube"):
			for tube in wardrobe.tubes.values():tube.prepare()
		var subdivisions:=1
		for tube in wardrobe.tubes.values():
			subdivisions=maxi(subdivisions,tube.required_steps(tube.pose_from))
			tube.substeps=0
		set_solver_rate(subdivisions)
		stepped=true
	# Godot latches dt for a render frame. An old-rate callback must never
	# advance these spaces after preparing a different subdivision count.
	var scheduled:=is_equal_approx(dt,STEP/solver_rate)
	for tube in wardrobe.tubes.values():PhysicsServer3D.space_set_active(tube.world.space,scheduled)
	if not scheduled:return
	solved_substep=true
	step_fraction=minf(1.,step_fraction+dt/STEP)
	for tube in wardrobe.tubes.values():
		tube.substeps+=1
		tube.submit(step_fraction)

func _process(_dt:float)->void:
	if redraw_pending or stepped:
		apply_channels(0,true)
		redraw_pending=false
	while server.is_connection_available():
		clients.append({"peer":server.take_connection(),"buffer":PackedByteArray(),"busy":false})
	for c in clients.duplicate():
		var peer:StreamPeerTCP=c.peer
		peer.poll()
		if peer.get_status()!=StreamPeerTCP.STATUS_CONNECTED:
			clients.erase(c)
			continue
		if c.busy or not step_client.is_empty():continue
		var n:=peer.get_available_bytes()
		if n:c.buffer.append_array(peer.get_data(n)[1])
		var end:int=c.buffer.find(10)
		if end<0:continue
		var raw:PackedByteArray=c.buffer.slice(0,end)
		c.buffer=c.buffer.slice(end+1)
		var msg=JSON.parse_string(raw.get_string_from_utf8())
		if msg is Dictionary and msg.get("cmd")=="capture":
			send_frame(c)
		else:
			var result:Dictionary=command(msg) if msg is Dictionary else {"error":"需要 JSON 对象"}
			if pending_steps>0 and msg is Dictionary and (msg.cmd=="advance" or msg.cmd=="debug_clock"):
				c.busy=true
				step_client=c
			else:
				peer.put_data((JSON.stringify(result)+"\n").to_utf8_buffer())

func send_frame(client:Dictionary)->void:
	client.busy=true
	await RenderingServer.frame_post_draw
	var png:=get_viewport().get_texture().get_image().save_png_to_buffer()
	var reply:=JSON.stringify({"ok":true,"png":Marshalls.raw_to_base64(png)})+"\n"
	client.peer.put_data(reply.to_utf8_buffer())
	client.busy=false

func _unhandled_key_input(event:InputEvent)->void:
	if not event is InputEventKey or not event.pressed or event.echo:return
	match event.keycode:
		KEY_W:command({"cmd":"play_action","name":"wave_right"})
		KEY_K:command({"cmd":"play_action","name":"knee_raise_right"})
		KEY_H:command({"cmd":"play_action","name":"shift_weight"})
		KEY_N:command({"cmd":"play_action","name":"nod"})
		KEY_T,KEY_Y:
			var slot:="top" if event.keycode==KEY_T else "bottom"
			command({"cmd":"set_item","slot":slot,"style":"cocoa" if rig.wardrobe.outfit[slot]=="niangaohu" else "niangaohu"})
		KEY_S:command({"cmd":"stop_action"})
		KEY_1,KEY_2,KEY_3:command({"cmd":"set_item","slot":"sock_right","style":rig.SOCKS[event.keycode-KEY_1]})
		KEY_M:command({"cmd":"set_pose","params":{"ParamMouthOpenY":0 if rig.pose.ParamMouthOpenY else .8}})
		KEY_B:
			var v:=0 if rig.pose.ParamEyeROpen else 1
			command({"cmd":"set_pose","params":{"ParamEyeROpen":v,"ParamEyeLOpen":v}})
