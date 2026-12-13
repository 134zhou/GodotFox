"""Shared head and ear motion in the real Godot viewport."""
import math
from PIL import Image, ImageChops
from harness import BASELINES, ROOT, advance, capture, check_dir, grid, running_player, strip

out = check_dir("head")
box = (108, 0, 520, 302)

def head():
    return capture(p).crop(box)

def white(enabled, fox=True):
    p.command("model_view", white=enabled, fox=fox)

def movie(name, frames):
    frames[0].save(out/name, save_all=True, append_images=frames[1:], duration=50, loop=0, lossless=True)

with running_player(verify=True) as (p, proc):
    p.set_appearance("niangaohu")
    white(True, False)
    full = capture(p)
    old = Image.open(BASELINES/"fit/approved/new-white.png").convert("RGB")
    assert not ImageChops.difference(old,full).crop((0,285,640,960)).getbbox(), "body changed"
    ref = Image.open(BASELINES/"head/front.png").convert("RGBA").resize(full.size,Image.Resampling.LANCZOS)
    art = Image.new("RGB",full.size,full.getpixel((0,0)))
    art.paste(ref,mask=ref.getchannel("A"))
    crop = (178,35,451,300)
    strip([im.crop(crop) for im in (old,full,art,Image.blend(full,art,.45))],
          ["旧白模","共享白模","归档原画","对位叠图"]).save(out/"registration.png")
    white(True)
    start = head()
    frames = []
    advance(p,4.25)
    for i in range(26):
        advance(p,.05)
        frames.append(head())
    assert ImageChops.difference(start,frames[9]).getbbox(), "idle ear"
    movie("idle.webp",frames)
    rows=[]
    for style in ("white","niangaohu","jiuhu"):
        if style!="white":
            p.set_appearance(style)
            white(False)
        row=[]
        for r,l in [(0,0),(-1,0),(0,-1),(1,1),(-1,-1)]:
            p.set_pose(ParamEarR=r,ParamEarL=l)
            advance(p,.8)
            row.append(head())
        for sample,left in [(row[1],True),(row[2],False)]:
            diff=ImageChops.difference(sample,row[0]).getbbox()
            assert diff and (diff[2]<206 if left else diff[0]>206), (style,diff)
        rows.append(strip(row,[style,"右耳压低","左耳压低","双耳竖起","双耳压低"]))
        grid(rows,1).save(out/"ears.png")
    p.set_appearance("niangaohu")
    p.set_pose(ParamEarR=0,ParamEarL=0)
    extremes=[]
    for roll in [-1,1]:
        p.set_pose(ParamHeadRoll=roll,ParamHeadPitch=-1,ParamEarR=1,ParamEarL=1)
        advance(p,1)
        for w in [True,False]:
            white(w)
            im=head()
            assert len(im.crop((0,0,im.width,1)).getcolors(im.width))==1, ("ear clipped",roll,w)
            extremes.append(im)
    grid(extremes,2).save(out/"limits.png")
    p.set_pose(ParamEarR=0,ParamEarL=0)
    poses=[]
    for yaw,pitch,roll in [(0,0,0),(-1,0,0),(1,0,0),(0,-1,0),(0,1,0),(.75,.4,-1)]:
        p.set_pose(ParamHeadYaw=yaw,ParamHeadPitch=pitch,ParamHeadRoll=roll)
        advance(p,1.4)
        white(True)
        a=head()
        white(False)
        poses.append(grid([a,head()],1))
    grid(poses,3).save(out/"turn.png")
    p.set_pose(ParamHeadYaw=0,ParamHeadPitch=0,ParamHeadRoll=0)
    advance(p,2)
    white(True)
    assert not ImageChops.difference(start,head()).getbbox(), "neutral return"
    frames=[]
    for i in range(81):
        t=i*.05
        yaw=math.sin(math.tau*min(1,t/2))
        if i==38:p.set_pose(ParamEarR=-1)
        if i==49:p.set_pose(ParamEarL=1)
        if i==60:p.set_pose(ParamEarR=-1,ParamEarL=-1)
        if i==69:p.set_pose(ParamEarR=None,ParamEarL=None)
        p.set_pose(ParamHeadYaw=yaw,ParamHeadRoll=.55*yaw)
        advance(p,.05)
        white(True)
        a=head()
        white(False)
        frames.append(grid([a,head()],2))
    movie("motion.webp",frames)
    white(True)
    p.set_pose(ParamEarL=-1,ParamEarR=.7)
    advance(p,.12)
    before=head()
    p.set_appearance("jiuhu")
    assert not ImageChops.difference(before,head()).getbbox(), "appearance reset"
    log=ROOT / proc.args[proc.args.index("--log-file")+1]
    errors=[line for line in log.read_text(encoding="utf8").splitlines() if 'ERROR:' in line]
    assert not errors,errors[:4]
print("PASS: idle, independent ears, neutral return, shared white pose, engine log")
