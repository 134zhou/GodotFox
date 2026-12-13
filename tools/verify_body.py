"""Render the body performance in Godot and measure contacts, follow-through and swaps."""
import itertools
import json
import math
from pathlib import Path
import tempfile
import time

import numpy as np
from PIL import Image, ImageChops

import ora
from harness import ROOT, advance, capture, check_dir, grid, running_player, sole_point, strip, two_speeds

OUT = check_dir("body")


def publish(name, frames, keys):
    grid([frames[i] for i in keys], len(keys)).save(OUT / f"{name}-keys.png")
    two_speeds(OUT, name, frames, 240)


def soles(image, boxes=((245, 315), (315, 382))):
    return np.array([sole_point(image, (a, 868, b, 945), 50) for a, b in boxes])


def reduced(image):
    return image.resize((240, 360), Image.Resampling.LANCZOS)


def same(a, b, label):
    bounds = ImageChops.difference(a, b).getbbox()
    assert bounds is None, (label, bounds)


report = {"hem_changed_pixels_after_stop": {}, "max_sole_drift_px": 0.0}
outfits, details = [], []
for top, bottom in itertools.product(("niangaohu", "cocoa"), repeat=2):
    with running_player(verify=True) as (p, _):
        p.set_appearance("niangaohu")
        p.set_item("top", top)
        p.set_item("bottom", bottom)
        start = capture(p)
        assert start.size == (640, 960), start.size
        reference = soles(start)
        sequence = [reduced(start)]
        for i in range(1, 25):
            weight = min(i/5, 1)
            p.set_pose(ParamBodyShiftX=.95*weight, ParamBodyLean=.85*weight,
                       ParamHeadYaw=-.8*(1-weight), ParamHeadRoll=-.25*weight,
                       ParamBreath=.45*weight)
            advance(p, .1)
            image = capture(p)
            drift = float(np.abs(soles(image)-reference).max())
            assert drift <= 1, (top, bottom, i, drift)
            report["max_sole_drift_px"] = max(report["max_sole_drift_px"], drift)
            sequence.append(reduced(image))
            if i == 5:
                stopped = image
            if i == 8:
                hem = (220, 533, 454, 624)
                changed = np.any(np.array(stopped.crop(hem)) != np.array(image.crop(hem)), axis=2)
                assert changed.sum() > 100, (top, bottom, changed.sum())
                report["hem_changed_pixels_after_stop"][f"{top}/{bottom}"] = int(changed.sum())
                # The visible white tip is clear of both skirts at this scale.
                tip = (508, 580, 610, 756)
                assert ImageChops.difference(stopped.crop(tip), image.crop(tip)).getbbox(), "passive tail frozen"
                waist = (292, 421, 378, 435)
                belt = ImageChops.difference(stopped.crop(waist), image.crop(waist))
                if (top, bottom) == ("niangaohu", "niangaohu"):
                    stopped.save(OUT / "shift-stop.png")
                assert not belt.getbbox(), ("waist moved during hold", top, bottom, belt.getextrema())
        advance(p, 1)
        settled = capture(p)
        advance(p, .5)
        residual = ImageChops.difference(settled, capture(p))
        assert not residual.getbbox(), ("residual motion after settling", residual.getextrema())
        details.append(grid([settled.crop(box).resize((180, 150)) for box in
                             [(264, 271, 438, 370), (259, 396, 411, 468),
                              (117, 448, 218, 533), (178, 524, 482, 638)]], 4))
        outfits.append(sequence)
publish("outfits", [grid(list(group), 2) for group in zip(*outfits)], [0, 5, 9, 24])
grid(details, 1).save(OUT / "garment-details.png")

with running_player(verify=True) as (p, _):
    p.set_appearance("niangaohu")
    neutral = capture(p)
    p.play_action("shift_weight")
    p.play_action("wave_right")
    frames = [reduced(neutral)]
    for i in range(1, 33):
        if i == 14:
            p.play_action("nod")
        p.set_pose(ParamMouthOpenY=.22+.22*math.sin(i), ParamHeadYaw=-.6*math.cos(i/7),
                   ParamTailWag=.65, ParamHeadRoll=.32)
        if i in (16, 18):
            p.set_pose(ParamEyeROpen=int(i == 18), ParamEyeLOpen=int(i == 18))
        advance(p, .1)
        image = capture(p)
        assert np.abs(soles(image)-soles(neutral)).max() <= 1
        frames.append(reduced(image))
    publish("shift-wave-nod", frames, [0, 8, 16, 24, 32])

    # The support foot stays planted while the airborne skirt is swapped.
    p.play_action("knee_raise_right")
    p.set_pose(ParamBodyShiftX=.64, ParamBodyLean=.4)
    frames = []
    for i in range(25):
        if i == 11:
            before = capture(p)
            previous = advance(p, 0)
            response = p.set_item("bottom", "cocoa")
            assert previous["time"] == response["time"] and previous["pose"] == response["pose"]
            after = capture(p)
            assert ImageChops.difference(before, after).getbbox()
            assert not ImageChops.difference(before.crop((0, 0, 640, 385)), after.crop((0, 0, 640, 385))).getbbox()
        image = capture(p)
        assert np.abs(soles(image, [(315, 382)])[0]-soles(neutral)[1]).max() <= 1
        frames.append(reduced(image))
        advance(p, .1)
    publish("knee-skirt-tail", frames, [0, 6, 10, 11, 23])
    p.set_pose(ParamTailWag=0, ParamHeadRoll=.55, ParamHeadYaw=.65, ParamEyeROpen=1, ParamEyeLOpen=1)
    advance(p, 3)
    opened = capture(p)
    p.set_pose(ParamEyeROpen=0, ParamEyeLOpen=0)
    closed = capture(p)
    eyes = ImageChops.difference(opened, closed).getbbox()
    assert eyes and eyes[3] < 320 and eyes[2]-eyes[0] > 60, ("tilted blink", eyes)
    grid([im.crop(eyes).resize(((eyes[2]-eyes[0])*2, (eyes[3]-eyes[1])*2)) for im in (opened, closed)],
         2).save(OUT / "tilted-blink.png")
    p.set_pose(ParamTailWag=.8)
    advance(p, .65)
    tail = ImageChops.difference(closed, capture(p)).getbbox()
    assert tail and tail[1] > 490, ("isolated active tail", tail)

with running_player(verify=True) as (p, _):
    p.set_appearance("niangaohu")
    # Keep autonomous ear twitches out of full-frame return comparisons.
    p.set_pose(ParamEarR=0, ParamEarL=0)
    neutral = capture(p)
    assert neutral.size == (640, 960), neutral.size

    # The standing frame must still read as the approved illustration.
    ref = ora.merged_reference(ROOT/"source/NianGaoHu.ora", neutral.getpixel((0, 0)), neutral.size)
    grid([ref, neutral], 2).save(OUT / "registration.png")
    err = np.abs(np.asarray(ref, dtype=int)-np.asarray(neutral, dtype=int))
    assert err.mean() < 3, err.mean()
    report["neutral_mean_abs_rgb"] = round(float(err.mean()), 3)

    # The cuff slides along the forearm while the skin stays joined across the crease.
    p.play_action("wave_right")
    wrist_frames = []
    for dt in (81/120, 9/120, 8/120):
        advance(p, dt)
        wrist_frames.append(capture(p))
        anchor = p.command("anchors")["wrist"]
        x, y = map(round, anchor)
        patch = np.asarray(wrist_frames[-1].crop((x-2, y-2, x+3, y+3))).astype(int)
        assert (patch[:, :, 0]-patch[:, :, 2] > 16).all(), ("skin across wrist", anchor)
    delta = ImageChops.difference(wrist_frames[0], wrist_frames[2])
    assert delta.crop((87, 192, 140, 204)).getbbox(), "wrist crease did not bend"
    assert delta.crop((64, 135, 165, 188)).getbbox(), "fingers did not follow palm"
    grid([im.crop((64, 133, 165, 245)).resize((202, 224)) for im in wrist_frames], 3).save(OUT / "wrist-bend.png")

    # Mouth over a wave; the swing never leaves the frame.
    p.play_action("wave_right")
    talk = []
    for i in range(33):
        p.set_pose(ParamMouthOpenY=float(.12+.65*np.sin(i*.48)**2))
        advance(p, .065)
        talk.append(capture(p))
    assert ImageChops.difference(talk[12].crop((45, 100, 230, 497)), neutral.crop((45, 100, 230, 497))).getbbox()
    for im in talk:
        same(im.crop((0, 0, 6, 650)), neutral.crop((0, 0, 6, 650)), "wave stays inside frame")
    small = [im.resize((400, 600), Image.Resampling.LANCZOS) for im in talk]
    small[0].save(OUT / "talk-wave.gif", save_all=True, append_images=small[1:],
                  duration=110, loop=0, disposal=2)
    p.set_pose(ParamMouthOpenY=None)
    advance(p, 3)
    same(capture(p), neutral, "wave return after cloth settles")

    # Each sock style repaints only the lower leg.
    for style in ("cocoa_short", "cocoa_long"):
        p.set_item("sock_right", style)
        changed = ImageChops.difference(neutral, capture(p)).getbbox()
        assert changed and changed[2] < 320 and changed[1] > 590, (style, changed)

    # Swapping the sock texture mid-action repaints only the visible sock.
    p.play_action("knee_raise_right")
    advance(p, 1.1)
    p.set_pose(ParamMouthOpenY=.5, ParamMouthForm=.8)
    before = capture(p)
    baseline = advance(p, 0)
    diamonds = ROOT/"templates/sock_right.diamonds.png"
    assert baseline == p.load_item_png("sock_right", "cocoa_long", diamonds)
    after = capture(p)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        alpha = Image.open(diamonds).getchannel("A")
        probes = []
        for colour in ("white", "black"):
            solid = Image.new("RGBA", alpha.size, colour)
            solid.putalpha(alpha)
            path = tmp/(colour+".png")
            solid.save(path)
            p.load_item_png("sock_right", "cocoa_long", path)
            probes.append(np.asarray(capture(p)))
        visible = np.any(probes[0] != probes[1], axis=-1)
        changed = np.any(np.asarray(before) != np.asarray(after), axis=-1)
        outside = int(np.count_nonzero(changed & ~visible))
        assert outside == 0 and changed.sum() > 200, (outside, changed.sum())
        p.load_item_png("sock_right", "cocoa_long", diamonds)
        wrong = tmp/"wrong.png"
        Image.new("RGBA", (10, 20)).save(wrong)
        try:
            p.load_item_png("sock_right", "cocoa_long", wrong)
        except ValueError as error:
            assert wrong.name in str(error) and "expected" in str(error) and "(10, 20)" in str(error), error
        else:
            raise AssertionError("accepted wrong size")
        same(after, capture(p), "rejected texture")
    report["changed_sock_pixels"] = int(changed.sum())
    report["changed_outside_visible_sock"] = outside

    # Releasing an action eases back and leaves manual channels alone.
    p.play_action("knee_raise_right")
    advance(p, .86)
    p.stop_action()
    advance(p, .1)
    middle = capture(p)
    advance(p, .2)
    standing = capture(p)
    assert ImageChops.difference(middle, standing).getbbox()
    same(standing.crop((292, 245, 332, 268)), after.crop((292, 245, 332, 268)), "mouth during stop")
    p.set_item("sock_right", "niangaohu")
    p.set_pose(ParamMouthOpenY=None, ParamMouthForm=None)
    advance(p, 3)
    same(capture(p), neutral, "final neutral")

    # The white model is a view switch: same clock, pose and wardrobe behind it.
    state = p.command("debug_state")
    p.command("model_view", white=True, fox=True)
    white = capture(p)
    p.command("model_view", white=True, fox=False)
    bare = capture(p)
    assert ImageChops.difference(white, bare).getbbox(), "fox parts did not toggle"
    p.command("model_view", white=False, fox=True)
    same(capture(p), neutral, "returning from the white model changed pixels")
    switched = p.command("debug_state")
    for key in ("time", "manual", "outfit", "pose", "action", "tracks"):
        assert switched[key] == state[key], key
    strip([im.resize((320, 480), Image.Resampling.LANCZOS) for im in (neutral, white, bare)],
          ["DRESSED", "WHITE MODEL", "NO EARS OR TAIL"]).save(OUT / "model-view.png")

# A fixed step must land on the same pixels as the frame clock.
samples = []
for fps in (30, 60):
    with running_player(verify=True) as (p, _):
        p.set_appearance("niangaohu")
        p.set_pose(ParamBodyShiftX=.75, ParamBodyLean=.7, ParamTailWag=.55)
        p.play_action("wave_right")
        series = []
        for i in range(1, fps*2+1):
            if i == fps+1:
                p.set_pose(ParamBodyShiftX=None, ParamBodyLean=None, ParamTailWag=None)
            advance(p, 1/fps)
            if i in (fps//2, fps, 2*fps):
                series.append(capture(p))
        advance(p, 3)
        series.append(capture(p))
        samples.append(series)
for i, (a, b) in enumerate(zip(*samples)):
    assert not ImageChops.difference(a, b).getbbox(), ("30/60 FPS", i)
report["matching_30_60_fps_frames"] = len(samples[0])

# The normal window advances from Godot's frame clock while Python is idle.
with running_player() as (live, _):
    live.set_appearance("niangaohu")
    live.play_action("wave_right")
    time.sleep(.25)
    assert live.set_pose(ParamMouthOpenY=.5)["time"] > .12
    live.play_action("knee_raise_right")
    time.sleep(.25)
    live.set_item("sock_right", "cocoa_long")
    result = live.load_item_png("sock_right", "cocoa_long", ROOT/"templates/sock_right.diamonds.png")
    assert result["action"] == "knee_raise_right" and result["time"] > .12

(OUT / "results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(report)
