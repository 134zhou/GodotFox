"""Compare the ear/crown cut in real viewport frames at fixed head poses."""
import numpy as np
from PIL import Image
from harness import BASELINES, capture, check_dir, grid, strip, advance, running_player

out = check_dir("head", "seam")

def roots(im, offsets):
    # Five window rows across each diagonal cut. The three sets of offsets
    # are measured in the registered front, left/up and right/down frames.
    x = np.arange(369, 396)
    y = np.round(114 - (x - 369) * .46)
    dx, other, dy = offsets
    cols = ((np.stack((x + dx, 1000 - x + other))) * .625 - 145).astype(int)
    rows = ((y + dy) * .625).astype(int)[:, None] + np.arange(-2, 3)
    return np.asarray(im)[rows, cols[:, :, None]]

def frame():
    return capture(p).crop((145, 0, 485, 148))

poses = [(0, 0, (0, 0, 0)), (-1, 1, (-5, -7, 15)), (1, -1, (9, 4, -15))]
rows = []
movies = []
with running_player(verify=True) as (p, _):
    p.set_appearance("niangaohu")
    for style in ["niangaohu", "peach_tea"]:
        p.set_item("headwear", style)
        for yaw, pitch, offsets in poses:
            p.set_pose(ParamHeadYaw=yaw, ParamHeadPitch=pitch)
            samples = []
            for v in [0, -1, 1]:
                p.set_pose(ParamEarR=v, ParamEarL=v)
                advance(p, 1)
                im = frame()
                samples.append(im)
                if v == 0:
                    ref = roots(im, offsets)
                changed = np.count_nonzero(np.any(roots(im, offsets) != ref, axis=-1))
                assert changed == 0, (style, yaw, pitch, v, changed)
            rows.append(grid(samples, 3))
            if yaw == 0:
                frames = []
                for i in range(36):
                    if i in (0, 10, 19, 26):
                        r, l = {0:(-1,-1), 10:(1,-1), 19:(-1,1), 26:(None,None)}[i]
                        p.set_pose(ParamEarR=r, ParamEarL=l)
                    advance(p, .05)
                    im = frame()
                    assert np.array_equal(roots(im, offsets), ref), (style, i)
                    frames.append(im)
                assert frames[0].tobytes() != frames[9].tobytes()
                movies.append(frames)
after = grid(rows, 1)
after.save(out/"after.png")
before = Image.open(BASELINES/"head/seam/before.png")
pairs = []
for top in (0, 444):
    box = (340, top, 680, top+132)
    pairs.append(strip([im.crop(box).resize((680,264)) for im in (before,after)], ["修复前","修复后"]))
grid(pairs, 1).save(out/"comparison.png")
frames = [grid(pair, 1) for pair in zip(*movies)]
frames[0].save(out/"motion.webp", save_all=True, append_images=frames[1:], duration=50, loop=0, lossless=True)
print("PASS: 18 held poses, 72 moving frames, both ear roots stationary")
