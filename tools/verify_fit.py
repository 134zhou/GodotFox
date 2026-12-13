"""Targeted white-body and clothing contact checks in the verification window."""
from harness import BASELINES, advance, capture, check_dir, grid, strip, running_player, ROOT
from PIL import Image, ImageChops
import numpy as np
import json

out=check_dir('fit')
styles=['niangaohu','cocoa','peach_tea']

def dye(im):
    a=np.asarray(im)
    return (a[:,:,0]>170)&(a[:,:,1]<90)&(a[:,:,2]>170)

def inspect(p,colour=False,socks=True,shoes=True):
    p.command('inspect_fit',dye=colour,socks=socks,shoes=shoes)

def legs(im):
    return im.crop((219,571,406,952)).resize((374,762))

for side in 'rl':
    a,b=[Image.open(ROOT/'art/mannequin'/f'{prefix}leg-{side}.png').getchannel('A') for prefix in ('','skin-')]
    assert not ImageChops.difference(a,b).getbbox(),side

with running_player(verify=True) as (p,_):
    p.set_appearance('niangaohu')
    p.command('model_view',white=True,fox=False)
    poses=[]
    for shift,knee in [(0,0),(.85,0),(0,.68)]:
        p.set_pose(ParamBodyShiftX=shift,ParamKneeR=knee)
        advance(p,.4)
        poses.append(legs(capture(p)))
    strip(poses,['站立','换重心','屈膝']).save(out/'poses.png')
    strip([legs(Image.open(BASELINES/'fit/before.png')),poses[0]],['原白模','新白模']).save(out/'legs.png')
    p.set_pose(ParamBodyShiftX=0,ParamKneeR=0)
    p.command('model_view',white=False,fox=True)
    for side in ['left','right']:p.set_item('sock_'+side,'cocoa_long')
    shoes=[]
    for socks,shod in [(False,False),(True,False),(True,True)]:
        inspect(p,False,socks,shod)
        shoes.append(legs(capture(p)).crop((0,390,374,762)))
    strip(shoes,['裸足','可可长袜','原装鞋']).save(out/'foot.png')
    strip([legs(Image.open(BASELINES/'fit/old-socks.png')).crop((0,390,374,762)),shoes[-1]],
          ['原脚踝','新脚踝']).save(out/'ankle.png')
    inspect(p,True,True,False)
    bare=capture(p).crop((205,730,410,951))
    bare.save(out/'stocking.png')
    data={'stocking':int(dye(bare).sum())}
    inspect(p,True)
    plates=[]
    for style in styles:
        p.set_item('top',style)
        for arm in (0,.3,.6,1):
            p.set_pose(ParamArmR=arm)
            advance(p,1)
            im=capture(p).crop((0,184,640,562))
            data[f'{style}/{arm}']=int(dye(im).sum())
            plates.append(im)
    grid(plates,4).save(out/'arms.png')
    old=Image.open(BASELINES/'fit/old-arm.png')
    pairs=[]
    for j,name in enumerate(['年糕狐','可可','桃花茶会']):
        a=old.crop((450,j*210,900,j*210+210))
        b=plates[4*j+1].crop((90,46,540,256))
        pairs.append(strip([a,b],[name+'  ·  原版漏出标红',name+'  ·  新版同机位染色']))
    grid(pairs,1).save(out/'compare.png')
    p.set_pose(ParamArmR=0)
    feet=[]
    for sh in styles:
        p.set_item('shoes',sh)
        for knee in (0,.75):
            p.set_pose(ParamKneeR=knee)
            advance(p,.25)
            im=capture(p).crop((205,615,410,950))
            feet.append(im)
            data[f'shoes/{sh}/{knee}']=int(dye(im)[round(140-121*knee):].sum())
    grid(feet,2).save(out/'shoes.png')
    p.set_pose(ParamKneeR=0)
    p.set_item('shoes','niangaohu')
    variants=[]
    for sock in ['niangaohu','cocoa_short','peach_tea','cocoa_long']:
        for side in ['left','right']:p.set_item('sock_'+side,sock)
        im=capture(p).crop((206,713,413,949))
        variants.append(im)
        data['socks/'+sock]=int(dye(im)[110:].sum())
    grid(variants,4).save(out/'variants.png')
    p.set_pose(ParamKneeR=0,ParamArmR=.3)
    p.set_item('shoes','niangaohu')
    p.set_item('top','niangaohu')
    advance(p,.7)
    normal=capture(p)
    p.command('widen_fit')
    p.set_item('top','niangaohu')
    for side in ['left','right']:p.set_item('sock_'+side,'cocoa_long')
    wide=capture(p)
    strip([im.crop((40,258,590,947)) for im in [normal,wide]],['正常','上臂和小腿加宽 18%']).save(out/'wide.png')
    for label,box in [('arm',(0,186,640,559)),('leg',(205,730,410,950))]:
        data['wide/'+label]=int(dye(wide.crop(box)).sum())
        assert ImageChops.difference(normal.crop(box),wide.crop(box)).getbbox(),label
    (out/'results.json').write_text(json.dumps(data,indent=2))
    print(data,flush=True)

    assert not any(data.values()),data
