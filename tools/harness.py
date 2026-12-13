"""验收与渲染脚本共享的工程根注入、截帧、推进、拼图与量测。"""
import base64
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from client import ROOT, SLOTS, engine_path, running_player  # noqa: E402  各脚本从本模块转出这几个名字

# 所有带标签的对照图共用一种观感。
BASELINES = ROOT / "tools" / "baselines"
BAND = 26
BAND_FILL = "#29323a"
LABEL_INK = "white"
LABEL_AT = (8, 4)


@lru_cache
def font(size=15):
    return ImageFont.truetype("msyh.ttc", size)


def check_dir(*parts):
    path = ROOT.joinpath("checks", *parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def capture(player):
    return Image.open(BytesIO(base64.b64decode(player.command("capture")["png"]))).convert("RGB")


def advance(player, seconds):
    return player.command("advance", seconds=seconds)


def grid(images, columns):
    """等尺寸图按列数铺成一张无标签拼图。"""
    w, h = images[0].size
    sheet = Image.new("RGB", (w * columns, h * -(-len(images) // columns)))
    for i, image in enumerate(images):
        sheet.paste(image, (w * (i % columns), h * (i // columns)))
    return sheet


def strip(images, labels):
    """等尺寸图横排一行，每格上方一条标题。"""
    w, h = images[0].size
    board = Image.new("RGB", (w * len(images), h + BAND), BAND_FILL)
    pen = ImageDraw.Draw(board)
    for i, (image, label) in enumerate(zip(images, labels, strict=True)):
        board.paste(image, (w * i, BAND))
        pen.text((w * i + LABEL_AT[0], LABEL_AT[1]), label, font=font(), fill=LABEL_INK)
    return board


def two_speeds(folder, name, frames, slow):
    """同一组帧导出原速与慢放两份 GIF。"""
    for suffix, duration in (("normal", 100), ("slow", slow)):
        frames[0].save(folder / f"{name}-{suffix}.gif", save_all=True,
                       append_images=frames[1:], duration=duration, loop=0)


def sole_point(image, box, threshold):
    """裁框内最低一排暖色像素的横向中位数与底缘行号。"""
    rgb = np.asarray(image.crop(box)).astype(int)
    y, x = np.where(rgb[:, :, 0] - rgb[:, :, 2] > threshold)
    bottom = y.max()
    return np.array([np.median(x[y >= bottom - 2]), bottom])
