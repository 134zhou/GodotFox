extends RefCounted

# Binding points are local PNG coordinates. Geometry stays in skeleton rest space.
static func build(p:Dictionary,rig,texture:Texture2D)->void:
	var b:Dictionary=p.binding
	var left:bool=b.part.ends_with("-l")
	var suffix:="L" if left else ""
	p.side="L" if left else "R"
	var origin:Vector2=rig.rest_position[b.bone+suffix]-Vector2(b.point[0],b.point[1])
	var arm:bool=p.kind=="sleeve"
	var leg:bool=b.part.begins_with("leg-")
	var sock:bool=p.id.begins_with("sock_")
	var sleeve:bool=p.id.begins_with("sleeve-")
	var size:=texture.get_size()
	var cols:=ceili(size.x/(5. if sock else 12.))
	var rows:=ceili(size.y/(2. if sleeve or sock else 10.))
	var bones:Array=["Shoulder","Elbow","Wrist"] if arm else ["Hip","Knee","Ankle","Ball"]
	if not arm and not leg:bones=["Pelvis","Spine","Chest"]
	p.weights={}
	for bone:String in bones:p.weights[bone+suffix]=PackedFloat32Array()
	p.uv=[]
	p.vertices=[]
	p.influence=[]
	p.triangles=[]
	p.cuts=[]
	var body:Dictionary=rig.sections[b.part] if arm or leg else {}
	var cap:=float(body.keys()[0]) if sleeve else 0.
	var tip:=float(body.keys()[-1]) if sock else 0.
	var fabric:Dictionary={}
	var first:=0.
	var toe:=0.
	if sleeve or sock:
		fabric=rig.contour(texture.get_image(),Vector2i(origin))
		first=fabric.keys()[0]
		toe=fabric.keys()[-1]
	for j in rows+1:
		var v:=size.y*j/rows
		var y:=origin.y+v
		var edge:Vector2=fabric.get(roundi(y),Vector2.ZERO)
		if b.has("rim"):
			y+=maxf(0.,b.rim-origin.y)*(1.-smoothstep(origin.y,1415.,y))
		if sleeve:
			for dy in [-2,-1,1,2]:
				var near:Vector2=fabric.get(roundi(y)+dy,edge)
				edge=Vector2(maxf(edge.x,near.x),minf(edge.y,near.y))
			# Take the cap up to the dome; return to registered fabric by the biceps.
			var allowance:=clampf((first-cap)*.85,5.,23.)
			y-=maxf(first-cap+allowance,0.)*(1.-smoothstep(first,cap+112.,y))
		elif sock:
			# Keep the final translucent texels from being extrapolated across the sole.
			if toe>tip and y>toe-3.:edge=fabric[int(toe)-3]
			y+=(tip+4.-toe)*smoothstep(1360.,toe,y)
		var weights:Array
		if arm or leg:
			weights=rig.limb_weights(y,arm)
		else:
			var low:=smoothstep(542,670,y)
			var high:=1.-smoothstep(490,600,y)
			weights=[0.,0.,1.] if p.kind=="bow" else [low,(1-low)*(1-high),(1-low)*high]
		if sleeve or sock:
			p.cuts.append([j*(cols+1),cols+1,edge,y])
		for i in cols+1:
			var u:=size.x*i/cols
			var x:=origin.x+u
			if b.has("instep"):
				var throat:Vector2=body[1406]
				var forefoot:Vector2=body[1460]
				var to_foot:=smoothstep(1395.,1460.,y)
				var mouth_x:=remap(u,b.instep[0],b.instep[1],throat.x-4.,throat.y+4.)
				var ball_x:=remap(u,b.ball[0],b.ball[1],forefoot.x-12.,forefoot.y+12.)
				x=lerpf(mouth_x,ball_x,to_foot)
			p.uv.append([u,v])
			var inset:=0.
			if b.has("rim"):
				var outer:=u/size.x if left else 1.-u/size.x
				inset=8.*smoothstep(.54,.88,outer)*(1.-smoothstep(b.rim,b.rim+24.,y))
			p.vertices.append([x,y+inset])
			for k in bones.size():p.weights[bones[k]+suffix].append(weights[k])
			if arm:
				var along:=(Vector2(x,y)-Vector2(rig.rest_position["Elbow"+suffix])).dot(Vector2(97 if left else -97,164).normalized())
				p.influence.append([smoothstep(530,708,y)*(1.-smoothstep(715,768,y)),smoothstep(15,133,along)])
			elif p.kind=="bow":
				p.influence.append([smoothstep(12,100,Vector2(x,y).distance_to(Vector2(503,488)))])
			else:p.influence.append([])
			if i<cols and j<rows:
				var k:=j*(cols+1)+i
				p.triangles.append([k,k+1,k+cols+2])
				p.triangles.append([k,k+cols+2,k+cols+1])

# In a common skinning row, projection onto the posed cross-section is affine.
# Solve there in material coordinates before the GPU applies that transform once.
static func fit(panel:Dictionary,rig,verts:PackedVector2Array)->void:
	var p:Dictionary=panel.p
	var sock:bool=p.id.begins_with("sock_")
	var body:Dictionary=rig.sections[p.binding.part]
	var left:bool=p.side=="L"
	var seam:=Vector2.ZERO
	if not sock:
		# The bodice and the shoulder pivot both follow Chest. Convert the
		# stitched point to sleeve space so the inner edge stays over it.
		var shoulder:Bone2D=rig.bones["ShoulderL" if left else "Shoulder"]
		var pivot:Vector2=rig.rest_position[shoulder.name]
		seam=pivot+Vector2(-23 if left else 23,4).rotated(-shoulder.rotation)
	for cut:Array in p.cuts:
		var start:int=cut[0]
		var count:int=cut[1]
		var edge:Vector2=cut[2]
		var y:float=cut[3]
		var d:=verts[start+count/2]-Vector2(panel.rest[start+count/2])
		# Around the elbow, tangential drift must not move cloth across
		# skinning rows. Only retain the component across the arm.
		if not sock:
			var lock:=1.-smoothstep(697.,752.,y)
			d.x-=d.y*lock*(.56 if left else -.56)
			d.y*=1.-lock
			for i in range(start,start+count):
				verts[i].y=lerpf(verts[i].y,y,lock)
		var row:=roundi(y+d.y)
		if sock and row>1460 and edge.y-edge.x<5.:
			edge=p.cuts[start/count-1][2]
			cut[2]=edge
		if edge.y-edge.x<5.:continue
		if not body.has(row) and not (sock and row>=1485):continue
		var span:Vector2=body[mini(row,1470)]
		var goal:=span+Vector2(-5.,5.)
		if sock:
			var blend:=smoothstep(5.,24.,y-panel.rest[0].y)
			# The first few opaque pixels of a curved hem are not a sock width.
			if y-panel.rest[0].y<26.:blend*=smoothstep(.53,.82,(edge.y-edge.x)/(span.y-span.x))
			if row<1460:
				for delta in [1,2]:
					span+=body[row-delta]+body[row+delta]
				span/=5.
			goal=span+Vector2(-2.4,2.4)
			if row>1460:
				var foot:Vector2=body[1460]
				var t:=clampf((y-1460.)/(body.keys()[-1]+5.5-1460.),0.,.992)
				var big_toe:Vector2=body[body.keys()[-2]]
				var center:=lerpf((foot.x+foot.y)*.5,(big_toe.x+big_toe.y)*.5,t*t*.78)
				var half:=((foot.y-foot.x)*.5+2.4)*sqrt(1.-t*t)
				goal=Vector2(center-half,center+half)
				# Keep the inside of the toe box outside the big toe as it rounds off.
				if body.has(row):
					var toes:Vector2=body[row]
					if left:goal.x=minf(goal.x,toes.x-.5)
					else:goal.y=maxf(goal.y,toes.y+.5)
			goal=edge.lerp(goal,blend)
		else:
			# Extra edge coverage at the shoulder, fading out above the sleeve band.
			var ease:=1.5*(1.-smoothstep(3.,16.,absf(y-Vector2(rig.rest_position.Shoulder).y)))
			if left:goal.y+=ease
			else:goal.x-=ease
			var join:=1.-smoothstep(4.,32.,absf(y-seam.y))
			if left:goal.x=lerpf(goal.x,minf(goal.x,seam.x-3.),join)
			else:goal.y=lerpf(goal.y,maxf(goal.y,seam.x+3.),join)
			goal.x=minf(goal.x,edge.x+d.x)
			goal.y=maxf(goal.y,edge.y+d.x)
		for i in range(start,start+count):
			var x:float=panel.rest[i].x
			var u:=clampf(inverse_lerp(edge.x,edge.y,x),0.,1.)
			if sock and row>1460:
				verts[i].x=remap(x,edge.x,edge.y,goal.x,goal.y)
				continue
			if not sock:
				# Keep disconnected trim from stretching into a thin spike.
				if x<edge.x or x>edge.y:
					var dx:=x-clampf(x,edge.x,edge.y)
					x-=.72*(dx-clampf(dx,-3.,3.))
			verts[i].x=x+lerpf(goal.x-edge.x,goal.y-edge.y,u)



