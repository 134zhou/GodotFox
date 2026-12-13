"""Sweep the moving cuffs, then verify old items and live replacement textures."""
from harness import advance,capture,check_dir,grid,running_player,ROOT,BASELINES
from PIL import ImageChops
import numpy as np
import json

out=check_dir("fit")
with running_player(verify=True) as (p,_):
    assert p.command('debug_state')['outfit']['top']=='jiuhu'
    p.set_appearance('niangaohu')
    assert p.load_item(BASELINES/'plum-ribbon')['outfit']['top']=='plum_ribbon'
    p.set_item('sock_right','cocoa_long')
    before=capture(p)
    p.load_item_png('sock_right','cocoa_long',ROOT/'templates/sock_right.diamonds.png')
    after=capture(p)
    assert ImageChops.difference(before,after).getbbox()
    assert not ImageChops.difference(before.crop((320,620,440,940)),after.crop((320,620,440,940))).getbbox()
    p.command("inspect_fit",dye=True,shoes=True,socks=True)
    frames=[]
    exposed={}
    for style in ['niangaohu','cocoa','peach_tea']:
        p.set_item('top',style)
        row=[]
        for i in range(21):
            p.set_pose(ParamArmR=i/20)
            advance(p,.06)
            a=p.command('anchors')
            seam=np.linalg.norm(np.array(a['cuff'])-np.array(a['inner']))
            assert seam<1,(style,i,seam)
            im=capture(p).crop((0,181,640,547))
            rgb=np.asarray(im)
            count=int(((rgb[:,:,0]>170)&(rgb[:,:,1]<90)&(rgb[:,:,2]>170)).sum())
            if count:im.save(out/f'leak-{style}-{i}.png')
            exposed[f'{style}/{i}']=count
            row.append(im.resize((442,253)))
        frames.append(row)
        print(style,max(list(exposed.values())[-21:]),flush=True)
        p.set_pose(ParamArmR=0)
        advance(p,1)
    gif=[grid(list(ims),1) for ims in zip(*frames)]
    gif[0].save(out/'motion.gif',save_all=True,append_images=gif[1:]+gif[-2:0:-1],duration=85,loop=0)
    (out/'motion.json').write_text(json.dumps(exposed,indent=2))
    assert not any(exposed.values()),exposed

