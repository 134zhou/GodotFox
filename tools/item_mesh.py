"""Build portable textured clothing meshes in the character's rest coordinates."""
import math
def smooth(a,b,v):
    u=max(0,min(1,(v-a)/(b-a)))
    return u*u*(3-2*u)

# Registered armholes in canvas pixels, ordered shoulder to armpit.
ARMHOLE_Y = (486, 494, 504, 516, 528, 540, 552, 564, 576)
ARMHOLE_X = {'R': (375,378,379,381,382,383,383,384,384),
             'L': (623,625,624,623,622,621,622,622,621)}

def armhole_x(side, y):
    xs = ARMHOLE_X[side]
    for i, bottom in enumerate(ARMHOLE_Y[1:], 1):
        if y <= bottom:
            u = max(0, (y-ARMHOLE_Y[i-1])/(bottom-ARMHOLE_Y[i-1]))
            return xs[i-1] + (xs[i]-xs[i-1])*u
    return xs[-1]

def panel_rows(x, y, w, h, cell, seams):
    rows = math.ceil(h/cell)
    ys = [round(h*j/rows,4) for j in range(rows+1)]
    if seams:
        ys = sorted([v for v in ys if not ARMHOLE_Y[0]<=y+v<=ARMHOLE_Y[-1]]
                    + [py-y for py in ARMHOLE_Y])
    edges = [[0]+[armhole_x(side,y+v)-x for side in seams]+[w] for v in ys]
    counts = [math.ceil(max(row[i+1]-row[i] for row in edges)/cell)
              for i in range(len(seams)+1)]
    for v, row in zip(ys,edges):
        us = [round(a+(b-a)*i/n,4) for a,b,n in zip(row,row[1:],counts)
              for i in range(n)]
        yield v, us+[w]

def panel(name,z,x,y,size):
    slot,style,*suffix=name.split('.')
    role='.'.join(suffix) or slot
    left=role.endswith('-l') or role=='l' or slot=='sock_left'
    side='L' if left else ''
    sleeve=role.startswith(('lining-','sleeve-'))
    kind=('headwear' if slot=='headwear' else 'sleeve' if sleeve else 'skirt_back' if role=='back' else 'skirt' if slot=='bottom' and role!='bow'
          else 'bow' if role=='bow' else 'fixed')
    if style!='jiuhu' and slot in ('top','sock_left','sock_right','shoes'):
        bone,at=('Chest',(503,532))
        if sleeve:
            bone,at=('Wrist',(782,809)) if left else ('Wrist',(236.5,806.5))
        elif slot!='top':
            bone,at='Ankle',((562,1406) if left else (444,1406))
        part=('arm' if sleeve else 'leg' if slot!='top' else 'torso')
        if part!='torso':part+='-l' if left else '-r'
        binding=dict(part=part,bone=bone,point=[at[0]-x,at[1]-y])
        if slot=='shoes' and style in ('niangaohu','cocoa','peach_tea'):
            throat,width,ball,sole,rim={
                'niangaohu':(450,76,447,103,1377),
                'cocoa':(444,80,445,108,None),
                'peach_tea':(452,80,452,108,1376)
            }[style]
            if left:throat,ball=1001-throat,1001-ball
            binding['instep']=[throat-x-width/2,throat-x+width/2]
            binding['ball']=[ball-x-sole/2,ball-x+sole/2]
            if role in ('l','r') and rim:binding['rim']=rim
        return dict(id=role,image=role+'.png',z=z,size=list(size),kind=kind,binding=binding)
    cell=8 if kind=='bow' else 17
    w,h=size
    golden_top=slot=='top' and style=='jiuhu'
    seams=(['R','L'] if role=='bodice' else ['L' if left else 'R'] if sleeve else []) if golden_top else []
    grid=list(panel_rows(x,y,w if style.startswith("jiuhu") else float(w),h,cell,seams))
    cols,rows=len(grid[0][1])-1,len(grid)-1
    vertices=[]; uv=[]; triangles=[]; weights={}; influence=[]
    for j,(v,us) in enumerate(grid):
        for i,u in enumerate(us):
            px,py=x+u,y+v
            uv.append([u,v]);vertices.append([px,py])
            factors=[]
            if slot=='headwear':
                skin={'Head':1}
                factors=[.25 if role.startswith('ear-') else .48 if role.startswith('tie-') else 1.25]
            elif golden_top and (sleeve or role.startswith('ruffle-')):
                seam=armhole_x('L' if left else 'R',py)
                outward=(px-seam) if left else (seam-px)
                # Across the seam follow the same torso transform as the bodice.
                arm=max(smooth(3,69,outward),smooth(576,666,py) if sleeve else 0)
                if not sleeve:arm*=1-smooth(505,621,py)
                waist=smooth(542,670,py)
                chest=1-smooth(490,600,py)
                elbow=smooth(610,675,py) if sleeve else 0
                skin={'Pelvis':(1-arm)*waist,'Spine':(1-arm)*(1-waist)*(1-chest),
                      'Chest':(1-arm)*(1-waist)*chest,'Shoulder'+side:arm*(1-elbow),
                      'Elbow'+side:arm*elbow}
                if sleeve:
                    factors=[0,0]  # Tube coordinates drive the painted edges.
            elif slot in ('shoes','sock_right','sock_left'):
                k,a,b=smooth(1010,1130,py),smooth(1240,1320,py),smooth(1420,1490,py)
                skin=dict(zip([s+side for s in ('Hip','Knee','Ankle','Ball')],[1-k,k*(1-a),k*a*(1-b),k*a*b]))
            elif slot=='bottom' and role=='bow':
                skin={'Pelvis':1}
                factors=[smooth(12,100,math.hypot(px-503,py-709))]
            elif slot=='bottom':
                skin={'Pelvis':1}
                interior=1-smooth(125,238,abs(px-503))
                factors=[smooth(270,503,px),smooth(503,735,px),smooth(758,990,py),
                         smooth(735,990,py)*(1-smooth(35,220,abs(px-445)))*(1-.92*interior if role=='back' else 1),interior]
            elif kind=='bow':
                skin={'Chest':1}
                center,knot_y={'niangaohu':(503,487),'peach_tea':(501,490)}.get(style,(506,505))
                factors=[smooth(9,60,math.hypot(px-center,py-knot_y))*(.34+.66*smooth(knot_y,knot_y+66,py))]
            else:
                low=smooth(542,670,py);high=1-smooth(490,600,py)
                skin={'Pelvis':low,'Spine':(1-low)*(1-high),'Chest':(1-low)*high}
            for bone,weight in skin.items():weights.setdefault(bone,[]).append(round(weight,6))
            influence.append([round(v,5) for v in factors])
            if i<cols and j<rows:
                k=j*(cols+1)+i
                triangles.extend([[k,k+1,k+cols+2],[k,k+cols+2,k+cols+1]])
    tags={}
    if seams:
        tags['armholes']={s:[vertices.index([armhole_x(s,py),py]) for py in ARMHOLE_Y] for s in seams}
    return dict(**tags,id=role,image=role+'.png',z=z,origin=[x,y],size=list(size),vertices=vertices,uv=uv,
                triangles=triangles,weights=weights,kind=kind,side='L' if left else 'R',influence=influence)


def insert_edge_samples(piece, rails):
    """Split the containing texture triangle at each sewn edge sample."""
    corners=[]
    for row in rails:
        for x,y in row:
            for j,tri in enumerate(piece['triangles']):
                a,b,c=[piece['vertices'][k] for k in tri]
                bx,by=b[0]-a[0],b[1]-a[1]
                cx,cy=c[0]-a[0],c[1]-a[1]
                den=bx*cy-by*cx
                u=((x-a[0])*cy-(y-a[1])*cx)/den
                v=(bx*(y-a[1])-by*(x-a[0]))/den
                if min(u,v,1-u-v)<-1e-8:continue
                bary=(1-u-v,u,v)
                index=len(piece['vertices'])
                piece['vertices'].append([x,y])
                piece['uv'].append([x-piece['origin'][0],y-piece['origin'][1]])
                piece['influence'].append([0,0])
                for weights in piece['weights'].values():
                    weights.append(sum(weights[k]*f for k,f in zip(tri,bary)))
                subs=[[tri[i],tri[(i+1)%3],index] for i in range(3) if bary[(i+2)%3]>1e-8]
                piece['triangles'][j:j+1]=subs
                corners.append(index)
                break
            else:
                raise ValueError((piece['id'],x,y))
    piece['sewn_corners']=corners[-2:]
