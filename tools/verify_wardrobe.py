"""Exercise every built-in and external garment at fixed simulation times."""
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageChops, ImageDraw

import ora
from harness import (BASELINES, ROOT, SLOTS, advance, capture, check_dir, grid,
                     running_player, sole_point, two_speeds)

out = check_dir("wardrobe")
peach = check_dir("peach_tea")
SOLE = (315, 897, 380, 946)
STYLES = ["niangaohu", "cocoa"]
SOCKS = ["niangaohu", "cocoa_short", "cocoa_long"]
WORN = ["top", "bottom", "sock_left", "sock_right", "shoes"]


def external(tmp, slot, style, new, keep):
    folder = Path(tmp)/new
    shutil.copytree(ROOT/"items"/slot/style, folder)
    m = json.loads((folder/"item.json").read_text())
    m["style"] = new
    m["pieces"] = [p for p in m["pieces"] if keep(p)]
    (folder/"item.json").write_text(json.dumps(m))
    return folder


def crop2(image, box):
    piece = image.crop(box)
    return piece.resize((piece.width*2, piece.height*2))


def small(im):
    return im.resize((320, 480), Image.Resampling.LANCZOS)


# Peach Tea is registered in the layered master; show the pieces it hides.
with ZipFile(ROOT/"source/peach-tea.ora") as z:
    layers = ora.stacked_layers(z.read("stack.xml"))
    for label, hide, box in [("headwear", lambda n: n.startswith("headwear."), (240, 0, 765, 450)),
                             ("sleeves", lambda n: ".sleeve-" in n or ".lining-" in n, (125, 437, 890, 860)),
                             ("bow", lambda n: n.endswith(".bow"), (380, 428, 627, 683)),
                             ("front-skirt", lambda n: n == "bottom.peach_tea", (230, 657, 775, 1030))]:
        shown = lambda l, hide=hide: l.get("visibility") == "visible" and not hide(l.get("name"))
        ora.composite(z.read, layers, shown, background="#d1dbe0").crop(box).save(peach/f"hidden-{label}.png")

    def green_sleeves(layer):
        # Show the peach bodice against the original sleeves and skirt.
        name = layer.get("name")
        if ".sleeve-" in name or ".lining-" in name or name.startswith("bottom."):
            return ".niangaohu" in name
        return layer.get("visibility") == "visible"
    ora.composite(z.read, layers, green_sleeves, background="#d1dbe0").crop(
        (124, 432, 889, 905)).save(peach/"bodice-green-sleeves.png")

report = {}
with tempfile.TemporaryDirectory() as tmp, running_player(verify=True) as (p, _):
    p.set_appearance("niangaohu")

    # Leaning moves the skirt; the registered plate shows how far.
    for i in range(1, 6):
        w = i/5
        p.set_pose(ParamBodyShiftX=.95*w, ParamBodyLean=.85*w, ParamHeadYaw=-.8*(1-w),
                   ParamHeadRoll=-.25*w, ParamBreath=.45*w)
        advance(p, .1)
    leaned = capture(p)
    box = (252, 578, 410, 664)
    grid([crop2(Image.open(BASELINES/"wardrobe/before.png"), box), crop2(leaned, box)], 2).save(out/"01-skirt-before-after.png")

    # Pieces normally hidden behind others, isolated by loading a trimmed pack.
    p.load_item(external(tmp, "bottom", "niangaohu", "inspection_back", lambda x: x["kind"] == "skirt_back"))
    crop2(capture(p), (175, 425, 485, 650)).save(out/"rear-panel.png")
    p.load_item(external(tmp, "top", "niangaohu", "inspection_placket", lambda x: x["kind"] != "bow"))
    crop2(capture(p), (258, 272, 434, 396)).save(out/"hidden-bow.png")
    p.set_item("top", "niangaohu")
    p.set_item("bottom", "niangaohu")
    for name in ("ParamBodyShiftX", "ParamBodyLean", "ParamHeadRoll", "ParamHeadYaw", "ParamBreath"):
        p.set_pose(**{name: None})

    # Both cuffs slide up the forearm on a wave and settle back.
    slide_report = {}
    cloth = []
    for top in STYLES:
        p.set_item("top", top)
        advance(p, 3)
        p.play_action("wave_right")
        sequence, wrist, slides = [], [], []
        for i in range(25):
            image = capture(p)
            a = p.command("anchors")
            slides.append(a["slide"])
            seam = np.linalg.norm(np.array(a["cuff"])-np.array(a["inner"]))
            assert seam < 1, (top, i, "cuff seam in window pixels", seam)
            if i in (0, 4, 7, 10, 13, 20, 24):
                x, y = map(round, a["wrist"])
                close = crop2(image, (x-48, y-66, x+52, y+53))
                pen = ImageDraw.Draw(close)
                for key, colour in [("wrist", "#008bd1"), ("cuff", "#ce3154")]:
                    cx, cy = a[key]
                    pen.ellipse((2*(cx-x+48)-3, 2*(cy-y+66)-3, 2*(cx-x+48)+3, 2*(cy-y+66)+3), outline=colour, width=2)
                wrist.append(close)
            sequence.append(image.resize((240, 360), Image.Resampling.LANCZOS))
            advance(p, .1)
        assert slides[10] > slides[7] > 2 and slides[-1] < 3, (top, slides)
        slide_report[top] = round(max(slides), 2)
        grid(wrist, 7).save(out/f"wrist-{top}.png")
        cloth.append(sequence)
    two_speeds(out, "sleeves", [grid(list(g), 2) for g in zip(*cloth)], 250)

    # An external folder swaps in mid-action without disturbing the frame.
    p.set_pose(ParamMouthOpenY=.5)
    p.play_action("wave_right")
    advance(p, .72)
    previous = advance(p, 0)
    plum = p.load_item(ROOT/"examples/plum-ribbon")
    assert plum["outfit"]["top"] == "plum_ribbon" and plum["time"] == previous["time"]
    ext = external(tmp, "top", "cocoa", "visitor_blouse", lambda x: True)
    current = p.load_item(ext)
    assert current["outfit"]["top"] == "visitor_blouse"
    assert current["time"] == previous["time"] and current["pose"] == previous["pose"]
    p.set_item("top", "niangaohu")
    p.set_item("top", "visitor_blouse")
    stable = capture(p)
    (ext/"bow.png").write_bytes(b"broken")
    try:
        p.load_item(ext)
    except ValueError as e:
        assert "bow.png" in str(e)
    else:
        raise AssertionError("bad file accepted")
    assert not ImageChops.difference(stable, capture(p)).getbbox(), "failed load changed the frame"
    p.stop_action()
    advance(p, 3)
    p.set_pose(ParamMouthOpenY=None)

    # Every combination renders distinctly, and one sock never disturbs the other leg.
    rendered = 0
    variations = list(itertools.product(STYLES, STYLES, SOCKS, SOCKS, STYLES))
    for pose in ("stand", "shift", "knee"):
        if pose == "shift":
            p.set_pose(ParamBodyShiftX=.85, ParamBodyLean=.7)
        if pose == "knee":
            p.play_action("knee_raise_right")
        advance(p, 1)
        last, seen, right_refs = {}, set(), {}
        for variant in variations:
            for slot, style in zip(WORN, variant):
                if last.get(slot) != style:
                    p.set_item(slot, style)
                    last[slot] = style
            result = advance(p, 0)
            assert result["outfit"] == dict(zip(WORN, variant), headwear="niangaohu")
            im = capture(p)
            seen.add(hashlib.sha256(im.tobytes()).digest())
            key = (variant[0], variant[1], variant[3], variant[4])
            region = im.crop((230, 623, 309, 935)).tobytes()
            if key in right_refs:
                assert right_refs[key] == region, (pose, variant)
            right_refs[key] = region
            rendered += 1
        assert len(seen) == 72, (pose, len(seen))
    report.update(combinations_per_pose=72, rendered_poses=rendered, peak_slide_canvas_px=slide_report,
                  external_folder_hot_swap=True, failed_load_preserves_frame=True)

    # Peach Tea occupies all six slots and keeps the support foot planted.
    p.stop_action()
    p.set_pose(ParamBodyShiftX=None, ParamBodyLean=None)
    advance(p, 3)
    original = capture(p)
    p.set_item("headwear", "peach_tea")
    head_mix = capture(p)
    assert not ImageChops.difference(original.crop((0, 300, 640, 960)),
                                     head_mix.crop((0, 300, 640, 960))).getbbox()
    for slot in SLOTS:
        p.set_item(slot, "peach_tea")
    fitted = capture(p)
    fitted.save(peach/"fitting.png")
    feet = sole_point(fitted, SOLE, 40)
    mixes = [small(original), small(fitted), small(head_mix)]
    for slot, style in [("headwear", "niangaohu"), ("bottom", "cocoa"), ("top", "niangaohu"), ("bottom", "peach_tea")]:
        p.set_item(slot, style)
        if not (slot == "top" and style == "niangaohu"):
            mixes.append(small(capture(p)))
    grid(mixes, 3).save(peach/"mixes.png")

    # The shoe opening shows whatever sock is underneath.
    for slot in SLOTS:
        p.set_item(slot, "peach_tea")
    for style in ("niangaohu", "cocoa_long", "peach_tea"):
        p.set_item("sock_right", style)
        if style == "cocoa_long":
            plain = capture(p)
            plain.crop((239, 840, 316, 940)).resize((154, 200)).save(peach/"shoe-cocoa-plain.png")
            p.load_item_png("sock_right", "cocoa_long", ROOT/"templates/sock_right.diamonds.png")
        im = capture(p)
        if style == "cocoa_long":
            window = (266, 876, 295, 893)
            assert ImageChops.difference(plain.crop(window), im.crop(window)).getbbox(), "no pattern in shoe opening"
        assert not ImageChops.difference(fitted.crop((315, 823, 387, 942)),
                                         im.crop((315, 823, 387, 942))).getbbox()
        im.crop((239, 840, 316, 940)).resize((154, 200)).save(peach/f"shoe-{style}.png")
    grid([Image.open(peach/f"shoe-{s}.png").convert("RGB")
          for s in ("niangaohu", "cocoa-plain", "cocoa_long", "peach_tea")], 4).save(peach/"shoe-windows.png")

    frames, close_ups, drift = [], [], 0
    for i in range(88):
        if i <= 8:
            p.set_pose(ParamHeadYaw=-.8*(1-i/8))
        if i == 8:
            p.play_action("wave_right")
        if i == 17:
            before = advance(p, 0)
            swap = p.set_item("headwear", "niangaohu")
            assert swap["time"] == before["time"] and swap["pose"] == before["pose"]
            p.set_item("headwear", "peach_tea")
        if i == 30:
            p.play_action("shift_weight")
        if i == 64:
            p.play_action("knee_raise_right")
        im = capture(p)
        drift = max(drift, float(abs(sole_point(im, SOLE, 40)-feet).max()))
        frames.append(small(im))
        if i in (0, 16, 36, 75):
            close_ups.append(im.crop([(142, 55, 445, 235), (51, 128, 195, 268),
                                      (224, 386, 439, 579), (203, 557, 433, 851)][len(close_ups)]).resize((240, 220)))
        advance(p, .1)
    assert drift <= 1, drift
    grid(close_ups, 4).save(peach/"motion-details.png")
    grid([frames[i] for i in (0, 16, 36, 59, 75)], 5).save(peach/"keyframes.png")
    two_speeds(peach, "performance", frames, 220)
    report.update(peach_tea_slots=list(SLOTS), peach_tea_sole_drift_px=drift, peach_tea_frames=len(frames))

(out/"results.json").write_text(json.dumps(report, indent=2))
print(report)