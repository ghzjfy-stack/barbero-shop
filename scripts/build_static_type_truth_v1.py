#!/usr/bin/env python3
"""MinoxShop static — typography truth (no scalp stock photo).

Leaves the desk/crown photo direction. Clean poster:
big Hebrew, dark field, thin gold rule, no logo, no product paste.
1080×1350 feed + 1080×1920 story. New filenames.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-type-truth-v1"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (248, 244, 236)
GOLD = (198, 161, 91)
SOFT = (186, 178, 164)
MUTED = (140, 134, 124)

SERIF = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"
SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def fnt(size: int, *, serif: bool = False, bold: bool = True) -> ImageFont.FreeTypeFont:
    if serif:
        return ImageFont.truetype(SERIF, size)
    return ImageFont.truetype(SANS if bold else SANS_R, size)


def measure(text: str, font: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = font.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_he(d, text, *, y, w, size, fill, serif=False, bold=True) -> int:
    font = fnt(size, serif=serif, bold=bold)
    tw, th, bb = measure(text, font)
    d.text(((w - tw) // 2 - bb[0], y - bb[1]), text, font=font, fill=fill, language="he")
    return th


def field(w: int, h: int) -> Image.Image:
    """Dark atmospheric field — paper grain, not flat, not purple."""
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:] = (11, 11, 13)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # soft center lift
    r = np.sqrt(((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.42) / (h * 0.62)) ** 2)
    arr += np.array((32, 30, 28), np.float32) * np.clip(1.05 - r, 0, 1)[..., None] ** 1.35
    # vertical falloff bottom
    arr *= (1.0 - 0.18 * (yy / h)[..., None] ** 1.4)
    # fine film grain
    rng = np.random.default_rng(17)
    noise = rng.normal(0, 4.5, (h, w))
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + noise, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    # barely-there paper texture via blur of noise layer
    tex = Image.fromarray(
        np.clip(128 + rng.normal(0, 18, (h, w)), 0, 255).astype(np.uint8), "L"
    ).filter(ImageFilter.GaussianBlur(1.2))
    im = Image.blend(im, Image.merge("RGB", (tex, tex, tex)), 0.04)
    return im


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    canvas = field(w, h)
    d = ImageDraw.Draw(canvas)

    # Generous top air
    y = int(h * (0.28 if story else 0.24))

    # Hook — serif display, huge (pure Hebrew; Noto Serif Hebrew has no "." → tofu)
    hs = 92 if story else 84
    y += draw_he(d, "כל שבוע", y=y, w=w, size=hs, fill=BONE, serif=True) + 10
    y += draw_he(d, "קצת יותר דק", y=y, w=w, size=hs, fill=BONE, serif=True) + (
        48 if story else 40
    )

    # Gold rule
    d.line([(w // 2 - 64, y), (w // 2 + 64, y)], fill=GOLD, width=2)
    y += 38 if story else 32

    ss = 44 if story else 40
    y += draw_he(d, "עד שמחליטים", y=y, w=w, size=ss, fill=SOFT, bold=False) + 12
    y += draw_he(d, "לעצור את זה", y=y, w=w, size=ss, fill=SOFT, bold=False) + (
        60 if story else 52
    )

    y += draw_he(d, "קצף מקורי | עד הבית", y=y, w=w, size=30 if story else 28, fill=GOLD) + (
        24 if story else 20
    )
    draw_he(d, "הקישור בתגובה", y=y, w=w, size=26 if story else 24, fill=MUTED, bold=False)

    return canvas


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_type_truth_v1_FEED.jpg"
    story_p = OUT / "MinoxShop_static_type_truth_v1_STORY.jpg"
    feed.save(feed_p, quality=95, optimize=True, subsampling=0)
    story.save(story_p, quality=95, optimize=True, subsampling=0)

    shutil.copy2(feed_p, SOCIAL / "static-type-truth-v1-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-type-truth-v1-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-type-truth-v1-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-type-truth-v1-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_type_truth_v1_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_type_truth_v1_STORY.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
