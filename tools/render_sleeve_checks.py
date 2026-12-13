from PIL import Image, ImageOps
import numpy as np

from harness import check_dir, strip

p = check_dir("jolt")
crop = (0, 157, 281, 549)
CELL = (300, 385)
PAPER = "#e9e6e1"


def load(path):
    return Image.open(path).convert("RGB")


def board(items, name):
    cells = []
    for _, image in items:
        fit = ImageOps.contain(image, CELL)
        cell = Image.new("RGB", CELL, PAPER)
        cell.paste(fit, ((CELL[0]-fit.width)//2, (CELL[1]-fit.height)//2))
        cells.append(cell)
    strip(cells, [title for title, _ in items]).save(p/name)


items = []
for pose, title in [("horizontal", "水平停稳"), ("raised", "举手停稳")]:
    overlay = np.array(load(p/f"fast-{pose}.png"))
    outlines = []
    for layer, color in [("cloth", (4,123,177)), ("skin", (232,126,12))]:
        raw = np.asarray(load(p/f"fast-{pose}-{layer}.png")).astype(float)
        mask = np.max(abs(raw-raw[0,0]), axis=-1)>24
        outlines.append(mask)
        interior = mask.copy()
        for axis in (0, 1):
            for n in (-1, 1):
                interior &= np.roll(mask, n, axis)
        overlay[mask & ~interior] = color
    if pose == "horizontal":
        # Compare the upper skin and fabric silhouettes over the supported forearm.
        runs, current = [], []
        for x in range(90, 163):
            ys = [np.flatnonzero(mask[367:454, x]) for mask in outlines]
            if all(len(y) for y in ys) and abs(ys[0][0]-ys[1][0]) <= 1:
                current.append((x, int(ys[0][0])+367))
            else:
                runs.append(current)
                current = []
        longest = max(runs+[current], key=len)
        for x, y in longest:
            overlay[y-1:y+2,x] = (19,157,61)
        print("Contiguous horizontal support within one pixel:", len(longest), longest[:1], longest[-1:])
    items.append((title+" · 橙为裸臂，蓝为袖边", Image.fromarray(overlay).crop(crop)))
board(items, "contact.png")


def animation(paths, name, label):
    frames = [strip([load(path).crop(crop)], [label(int(path.stem))]) for path in paths]
    frames[0].save(p/name, save_all=True, append_images=frames[1:], duration=80, loop=0, disposal=2)


def phase(i):
    fast = i >= 190
    j = i-190 if fast else i
    n = 10 if fast else 40
    stages = [(n,"抬至水平"), (n+25,"水平保持"), (2*n+25,"继续举手"), (2*n+45,"急停保持"),
              (2*n+65,"摆腕"), (2*n+85,"举手保持"), (1000,"放下")]
    return ("快抬 · " if fast else "慢抬 · ")+next(s for end, s in stages if j<end)


animation(sorted((p/"reversals").glob("*.png")), "reversals.gif", lambda i: "快速反向抬落与摆腕" if i<48 else "急停保持")
animation(sorted((p/"frames").glob("*.png"))[:320:2], "motion.gif", phase)
