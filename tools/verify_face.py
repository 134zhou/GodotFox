"""Check hair ordering, eyelid occlusion, head turn and the three cuff pivots."""
import math
import re
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageChops, ImageDraw

import ora
from harness import ROOT, advance, capture, check_dir, grid, running_player, strip

out = check_dir("face")
HEAD = (143, 1, 484, 310)
TILT = (120, 0, 505, 478)

# Source and runtime draw order: both back locks sit behind the torso, the face
# in front of it, both chest locks in front of the face, the fringe in front of all.
scene = (ROOT/"art"/"niangaohu"/"layers.tscn").read_text()
runtime = {name: int(order) for order, name in
           re.findall(r'z_index = (\d+)[^\[]*?metadata/layer_name = "([^"]+)"', scene)}
short = ["side hair-r", "side hair-l"]
long = ["back hair-r", "back hair-l"]
for name in ("NianGaoHu.ora", "peach-tea.ora"):
    with ZipFile(ROOT/"source"/name) as src:
        layers = ora.stacked_layers(src.read("stack.xml"))
        authored = {l.get("name"): i for i, l in enumerate(layers)}
        for order in (runtime, authored):
            assert max(order[n] for n in long) < order["torso"] < order["face"] < min(order[n] for n in short), name
            assert max(order[n] for n in short) < order["front hair"], name
        if name == "NianGaoHu.ora":
            cells = []
            for group in ([long, short, ["front hair"]]):
                flat = ora.composite(src.read, layers, lambda l, g=group: l.get("name") in g)
                piece = flat.crop((247, 75, 747, 675)).resize((250, 300), Image.Resampling.LANCZOS)
                cell = Image.new("RGB", piece.size, "#526a73")
                cell.paste(piece, (0, 0), piece)
                cells.append(cell)
            strip(cells, ["后 · 身后长发", "中 · 胸前短发", "前 · 刘海"]).save(out/"hair-pieces.png")

with running_player(verify=True) as (p, _):
    p.set_appearance("niangaohu")
    p.set_pose(ParamEarR=0, ParamEarL=0)  # Freeze idle twitches for pixel comparisons.
    neutral = capture(p)

    # Eyelids close over the white and iris; exposed gold keeps its colour.
    eyes = []
    levels = (1, .75, .5, .25, 0)
    for level in levels:
        p.set_pose(ParamEyeROpen=level, ParamEyeLOpen=level)
        eyes.append(capture(p))
    strip([im.crop((241, 195, 388, 250)).resize((294, 110)) for im in eyes],
          list(map(str, levels))).save(out/"blink.png")
    for x0, x1 in [(269, 286), (344, 361)]:
        roi = (x0, 209, x1, 236)
        before = np.array(eyes[0].crop(roi)).astype(int)
        gold = (before[:, :, 0]-before[:, :, 2] > 90) & (before[:, :, 1] > 105)
        counts = []
        for im in eyes:
            delta = np.max(np.abs(before-np.array(im.crop(roi)).astype(int)), axis=2)
            counts.append(int(np.sum(gold & (delta <= 2))))
        assert counts == sorted(counts, reverse=True) and 0 < counts[2] < counts[0] and counts[-1] == 0, counts
    p.set_pose(ParamEyeROpen=0, ParamEyeLOpen=1, ParamHeadRoll=.65, ParamMouthOpenY=.5)
    wink = capture(p)
    p.set_pose(ParamEyeLOpen=0)
    assert ImageChops.difference(wink, capture(p)).getbbox()[0] > 310, "lids are not independent"
    p.set_pose(ParamEyeROpen=1, ParamEyeLOpen=1, ParamHeadRoll=0, ParamMouthOpenY=0)
    advance(p, 2)

    # Hair swings on tilt and then comes to rest.
    hair = []
    for tilt in (-1, 1, 0):
        p.set_pose(ParamHeadRoll=tilt)
        early = capture(p)
        advance(p, 2)
        held = capture(p)
        hair.append(held)
        if tilt:
            assert ImageChops.difference(early, held).crop((110, 245, 515, 475)).getbbox()
        advance(p, 1)
        drift = np.abs(np.array(held, dtype=int)-np.array(capture(p), dtype=int))
        assert drift.mean() < .04, drift.mean()
    strip([im.crop(TILT).resize((231, 287)) for im in hair],
          ["左倾保持 2 秒", "右倾保持 2 秒", "回正"]).save(out/"held-tilts.png")

    # The wrist pivot stays put while three different cuffs rotate around it.
    p.set_pose(ParamArmR=1, ParamPalmR=1)
    rows = []
    for style, label in (("niangaohu", "原装"), ("cocoa", "可可装"), ("peach_tea", "桃花装")):
        p.set_item("top", style)
        advance(p, 1)
        samples, anchors = [], []
        for angle in (-1, 0, 1):
            p.set_pose(ParamWristR=angle)
            state = p.command("anchors")
            anchors.append(state["wrist"])
            x, y = state["wrist"]
            im = capture(p)
            ImageDraw.Draw(im).ellipse((x-2, y-2, x+2, y+2), outline="#1b8392")
            samples.append(im.crop((round(x)-65, round(y)-80, round(x)+65, round(y)+30)))
        assert anchors[0] == anchors[1] == anchors[2], (style, anchors)
        assert ImageChops.difference(samples[0], samples[-1]).getbbox()
        rows.append(strip(samples, [f"{label} −1", f"{label} 0", f"{label} +1"]))
    grid(rows, 1).save(out/"cuff-pivots.png")
    p.set_item("top", "niangaohu")
    p.set_pose(ParamArmR=None, ParamPalmR=None, ParamWristR=None)
    advance(p, 2)

    # Registered yaw: the extremes differ, the middle is pixel-identical to neutral.
    keys = []
    for yaw in (-1, 0, 1):
        p.set_pose(ParamHeadYaw=yaw)
        advance(p, 2)
        keys.append(capture(p).crop(HEAD))
    assert ImageChops.difference(keys[0], keys[2]).getbbox()
    assert not ImageChops.difference(neutral.crop(HEAD), keys[1]).getbbox()
    strip(keys, ["向画面左转", "正面", "向画面右转"]).save(out/"keyposes.png")
    strip([Image.blend(keys[1], keys[i], .5) for i in (0, 2)],
          ["左转与正面叠图", "右转与正面叠图"]).save(out/"registered-turns.png")
    sweep = []
    for i in range(81):
        p.set_pose(ParamHeadYaw=math.sin(2*math.pi*i/80))
        advance(p, .05)
        sweep.append(capture(p).crop(HEAD))
    sweep[0].save(out/"sweep.webp", save_all=True, append_images=sweep[1:],
                  duration=50, loop=0, lossless=True)

    # Headwear swaps under a held tilt without disturbing the body.
    p.set_pose(ParamHeadYaw=1, ParamHeadRoll=-.7, ParamEyeROpen=0)
    advance(p, 2)
    old = capture(p)
    p.set_item("headwear", "peach_tea")
    new = capture(p)
    assert not ImageChops.difference(old.crop((0, 500, 640, 960)), new.crop((0, 500, 640, 960))).getbbox()
    p.set_pose(ParamEyeROpen=1)
    opened = capture(p)
    assert ImageChops.difference(opened, new).getbbox()
    strip([old.crop(HEAD), new.crop(HEAD), opened.crop(HEAD)],
          ["歪头保持 · 原装", "同姿势换桃花发箍", "睁眼"]).save(out/"combined.png")

    # Fixed-step tilt and blink at 20 exposures per second.
    p.set_item("top", "peach_tea")
    p.set_pose(ParamHeadYaw=0, ParamHeadRoll=0)
    advance(p, 2)
    animation = []
    for i in range(61):
        t = i*.05
        tilt = math.sin(math.pi*min(t/.5, 1)/2) if t < 1.6 else math.cos(math.pi*min((t-1.6)/.55, 1)/2)
        blink = min(1, abs(t-1.1)/.15)
        p.set_pose(ParamHeadRoll=tilt, ParamEyeLOpen=blink, ParamEyeROpen=blink)
        advance(p, .05)
        animation.append(capture(p).crop(TILT).resize((308, 382), Image.Resampling.LANCZOS))
    animation[0].save(out/"tilt-blink.webp", save_all=True, append_images=animation[1:],
                      duration=50, loop=0, lossless=True)

    # Everything released returns to the opening frame.
    p.set_item("top", "niangaohu")
    p.set_item("headwear", "niangaohu")
    p.set_pose(ParamHeadRoll=None, ParamEyeLOpen=None, ParamEyeROpen=None)
    advance(p, 3)
    assert not ImageChops.difference(neutral, capture(p)).getbbox(), "face did not return to neutral"
print("PASS: hair order, independent lids, iris colour, hair settling, cuff pivots, yaw return")
