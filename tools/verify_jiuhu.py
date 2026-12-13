"""Capture both appearances, the paused round trip, the sleeve revision and both shoulder ruffles."""
import json
from math import dist, sin, tau
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import nullcontext

from PIL import Image, ImageChops

from harness import BASELINES, ROOT, advance, capture, check_dir, grid, running_player, strip
from debug_ui import DebugPanel, main  # harness 先把工程根放进 sys.path

out = check_dir("jiuhu")
revision = check_dir("jiuhu-revision")
shoulder = check_dir("jiuhu-shoulder")
POSES = (("站姿", 0), ("半举", .5), ("举手", 1))
RUFFLE_BOX = (165, 260, 468, 380)
CELL = (456, 181)


def arm_pose(p, arm):
    p.set_pose(ParamArmR=arm, ParamPalmR=arm, ParamWristR=.5*arm)
    advance(p, .6)


def wide(im):
    return im.resize(CELL, Image.Resampling.LANCZOS)


def check_default(state):
    assert state["appearance"] == "jiuhu", state
    assert len(state["outfit"]) == 6 and set(state["outfit"].values()) == {"jiuhu"}, state


def inspect_panel(root, player):
    panel = DebugPanel(root, player)
    check_default(player.command("debug_state"))
    assert panel.appearance.get() == "酒狐", panel.appearance.get()
    assert all(combo.get().endswith(" · jiuhu") for combo in panel.combos.values())
    root.after_idle(root.destroy)


with running_player(verify=True) as (panel_player, _), \
     patch("debug_ui.shared_player", return_value=nullcontext(panel_player)), \
     patch("debug_ui.DebugPanel", inspect_panel):
    main()

with running_player(verify=True) as (p, _), TemporaryDirectory() as td:
    start = p.command("debug_state")
    check_default(start)

    # Three portraits; the straw hat must not disturb anything below the head.
    portraits = [capture(p)]
    assert portraits[0].size == (640, 960)
    changed = p.set_item("headwear", "jiuhu_straw_hat")
    assert changed["outfit"] == dict(start["outfit"], headwear="jiuhu_straw_hat")
    portraits.append(capture(p))
    assert ImageChops.difference(*portraits).crop((0, 300, 640, 960)).getbbox() is None
    p.set_appearance("niangaohu")
    portraits.append(capture(p))
    for name, picture in zip(("jiuhu", "straw-hat", "niangaohu"), portraits):
        picture.save(out/(name+".png"))
    grid(portraits, 3).save(out/"appearances.png")

    # Swapping appearance while paused must not move the clock, pose or pixels.
    p.set_appearance("jiuhu")
    p.play_action("wave_right")
    advance(p, .75)
    p.command("debug_clock", paused=True)
    p.set_pose(ParamHeadYaw=.65, ParamEyeLOpen=.25, ParamTailWag=.7)
    before = p.command("debug_state")
    held = capture(p)
    frames = [held]
    for name in ("niangaohu", "jiuhu"):
        reply = p.set_appearance(name)
        state = p.command("debug_state")
        for key in ("time", "action", "paused", "manual", "pose", "tracks"):
            assert state[key] == before[key], (key, before[key], state[key])
        assert reply["appearance"] == name and set(reply["outfit"].values()) == {name}
        frames.append(capture(p))
    assert ImageChops.difference(held, frames[-1]).getbbox() is None, "paused round trip changed pixels"
    p.set_pose(ParamEyeLOpen=0)
    frames.append(capture(p))
    p.set_pose(ParamEyeLOpen=None, ParamHeadYaw=None)
    p.set_item("headwear", "jiuhu_straw_hat")
    for yaw in (-1, -.5, 0, .5, 1):
        p.set_pose(ParamHeadYaw=yaw)
        frames.append(capture(p))
    p.play_action("knee_raise_right")
    for _ in range(13):
        advance(p, .15)
        frames.append(capture(p))

    # One sock from another style leaves the opposite leg untouched.
    left = capture(p)
    p.set_item("sock_left", "peach_tea")
    right = capture(p)
    assert ImageChops.difference(left, right).getbbox()
    assert ImageChops.difference(left, right).crop((0, 0, 305, 960)).getbbox() is None
    reply = p.set_item("top", "original")
    assert reply["outfit"]["top"] == "niangaohu" and reply["appearance"] == "jiuhu"
    small = [im.resize((400, 600), Image.Resampling.LANCZOS) for im in frames]
    grid([small[i].resize((200, 300)) for i in (0, 3, 8, 15)], 4).save(out/"motion-keyframes.png")
    small[0].save(out/"motion.gif", save_all=True, append_images=small[1:],
                  duration=[700]*3 + [170]*(len(small)-3), loop=0)

    # Back to the registered jiuhu fitting for the revision plates.
    p.command("debug_clock", paused=False)
    p.stop_action()
    p.set_item("sock_left", "jiuhu")
    p.set_item("headwear", "jiuhu")
    p.set_item("top", "jiuhu")
    p.set_pose(ParamHeadYaw=None, ParamTailWag=None, ParamEyeLOpen=None)
    advance(p, 3)
    neutral = capture(p)
    was = Image.open(BASELINES/"jiuhu-revision/before.png").convert("RGB")
    strip([was, neutral], ["修订前", "修订后"]).save(revision/"full-comparison.png")
    columns = [grid([im.crop(box).resize((390, 216)) for box in ((53, 449, 248, 557), (156, 260, 351, 368))], 1)
               for im in (was, neutral)]
    strip(columns, ["修订前", "修订后"]).save(revision/"cuff-shoulder.png")

    # Inner and outer cuff share one seam through a turn and a wave.
    turn = [neutral]
    for i in range(1, 33):
        if i == 9:
            p.play_action("wave_right")
        p.set_pose(ParamHeadYaw=sin(tau*i/32))
        advance(p, .08)
        anchors = p.command("anchors")
        assert dist(anchors["cuff"], anchors["inner"]) < .01, (i, anchors)
        turn.append(capture(p))
    for wrist in (-1, 1):
        p.set_pose(ParamArmR=1, ParamPalmR=1, ParamWristR=wrist)
        advance(p, .6)
        turn.append(capture(p))
    grid([turn[i].resize((256, 384), Image.Resampling.LANCZOS) for i in (0, 8, 12, 20, 34)], 5).save(
        revision/"pose-check.png")
    clip = [im.resize((400, 600), Image.Resampling.LANCZOS) for im in turn]
    clip[0].save(revision/"turn-wave.gif", save_all=True, append_images=clip[1:],
                 duration=[400]+[90]*32+[420]*2, loop=0)
    p.set_pose(ParamHeadYaw=None, ParamArmR=None, ParamPalmR=None, ParamWristR=None)

    # Hiding either lace layer must change both shoulders in all three poses.
    top = ROOT/"items/top/jiuhu"
    meta = json.loads((top/"item.json").read_text())
    folders = {}
    for hide in ("ruffle-front-", "ruffle-back-"):
        folder = Path(td)/hide
        folder.mkdir()
        pieces = [q for q in meta["pieces"] if not q["id"].startswith(hide)]
        for q in pieces:
            shutil.copyfile(top/q["image"], folder/q["image"])
        (folder/"item.json").write_text(json.dumps(dict(meta, style=hide, pieces=pieces)), encoding="utf8")
        folders[hide] = folder
    revisions, layers = [], []
    for i, (label, arm) in enumerate(POSES):
        arm_pose(p, arm)
        complete = capture(p).crop(RUFFLE_BOX)
        tests = []
        for hide, folder in folders.items():
            p.load_item(folder)
            part = capture(p).crop(RUFFLE_BOX)
            delta = ImageChops.difference(part, complete)
            for half in ((0, 0, 145, 120), (155, 0, 303, 120)):
                assert delta.crop(half).getbbox(), (label, hide, half)
            tests.append(part)
            p.set_item("top", "jiuhu")
        revisions.append(strip([wide(Image.open(BASELINES/f"jiuhu-shoulder/before-{i}.png")), wide(complete)],
                               [f"{label} · 修订前", f"{label} · 修订后"]))
        layers.append(strip([wide(im) for im in tests],
                            [f"{label} · 单独保留后花边", f"{label} · 单独保留前花边"]))
    grid(revisions, 1).save(shoulder/"shoulder-comparison.png")
    grid(layers, 1).save(shoulder/"shoulder-layers.png")
print("PASS: panel startup, three portraits, paused round trip, mixed wardrobe, cuff seam, both shoulder laces")
