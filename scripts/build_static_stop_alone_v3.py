#!/usr/bin/env python3
"""MinoxShop static v3 — sharp real photo + clean type bar.

No logo. No product paste. No text floating on the scalp (AI/ad tell).
Photo stays honest; Hebrew sits in a clean bottom plate.
1080×1350 feed + 1080×1920 story.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-stop-alone-v3"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (250, 247, 240)
SOFT = (190, 184, 172)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover_sharp(im: Image.Image, tw: int, th: int, fx: float, fy: float) -> Image.Image:
    im = im.convert("RGB")
    # slight overscale then crop — keeps detail
    scale = max(tw / im.width, th / im.height) * 1.04
    nw, nh = max(tw + 2, int(im.width * scale)), max(th + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    crop = r.crop((x, y, x + tw, y + th))
    # honest grade — no heavy cinema wash
    crop = ImageEnhance.Contrast(crop).enhance(1.08)
    crop = ImageEnhance.Sharpness(crop).enhance(1.25)
    crop = ImageEnhance.Color(crop).enhance(0.98)
    # light local detail, not AI-smooth
    crop = crop.filter(ImageFilter.UnsharpMask(radius=1.4, percent=95, threshold=3))
    return crop


def natural_grain(im: Image.Image, amt: float = 2.4) -> Image.Image:
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(5).normal(0, amt, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def draw_he(d: ImageDraw.ImageDraw, text: str, *, y: int, w: int, size: int, fill, bold=True) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    d.text(((w - tw) // 2 - bb[0], y - bb[1]), text, font=fnt, fill=fill, language="he")
    return th


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Photo zone ~ top 72% — text never sits on the balding swirl
    bar_h = int(h * (0.30 if story else 0.28))
    photo_h = h - bar_h

    # Tight on the crown (punchy), keep a hint of desk so it stays "real room"
    photo = cover_sharp(
        Image.open(ASSETS / "mphl.jpg"),
        w,
        photo_h,
        fx=0.50,
        fy=0.12 if story else 0.10,
    )
    photo = natural_grain(photo, 2.2)

    canvas = Image.new("RGB", (w, h), (10, 10, 12))
    canvas.paste(photo, (0, 0))

    # Clean charcoal type bar — editorial, not CapCut-on-face
    bar = Image.new("RGB", (w, bar_h), (12, 12, 14))
    # subtle top edge light so it doesn't look pasted flat
    barr = np.array(bar, dtype=np.float32)
    yy = np.linspace(0, 1, bar_h, dtype=np.float32)[:, None, None]
    barr += np.array((18, 18, 22), np.float32) * (1.0 - yy) * 0.55
    bar = Image.fromarray(np.clip(barr, 0, 255).astype(np.uint8), "RGB")
    canvas.paste(bar, (0, photo_h))

    # Hairline rule
    d = ImageDraw.Draw(canvas)
    d.line([(0, photo_h), (w, photo_h)], fill=(198, 161, 91), width=2)

    # Copy — sharp, short, spoken
    y = photo_h + (48 if story else 36)
    y += draw_he(d, "זה לא נעצר לבד.", y=y, w=w, size=52 if story else 48, fill=BONE) + (16 if story else 12)
    y += draw_he(d, "ואתה כבר רואה את זה.", y=y, w=w, size=32 if story else 30, fill=SOFT, bold=False) + (
        28 if story else 22
    )
    draw_he(d, "הקישור בתגובה", y=y, w=w, size=26 if story else 24, fill=BONE, bold=True)

    return canvas


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    src = ROOT / "reels" / "yt-ugc-stock-real-v1" / "assets" / "raw" / "mphl.jpg"
    shutil.copy2(src, ASSETS / "mphl.jpg")

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_stop_alone_v3_FEED.jpg"
    story_p = OUT / "MinoxShop_static_stop_alone_v3_STORY.jpg"
    feed.save(feed_p, quality=94, optimize=True, subsampling=0)
    story.save(story_p, quality=94, optimize=True, subsampling=0)

    for src_p, name in (
        (feed_p, "static-stop-alone-v3-feed.jpg"),
        (story_p, "static-stop-alone-v3-story.jpg"),
        (feed_p, "static-stop-alone-feed.jpg"),
        (story_p, "static-stop-alone-story.jpg"),
        (feed_p, "static-stop-alone-v2-feed.jpg"),
        (story_p, "static-stop-alone-v2-story.jpg"),
    ):
        shutil.copy2(src_p, SOCIAL / name)

    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-stop-alone-v3-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-stop-alone-v3-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_stop_alone_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_stop_alone_STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_stop_alone_v3_FEED.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
