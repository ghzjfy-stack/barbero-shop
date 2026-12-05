#!/usr/bin/env python3
"""MinoxShop static — premium foam still life (no balding crown).

AI product-beauty foam on slate + sharp Hebrew overlay.
Leaves crown close-ups and AI-hand apply shots. 1080×1350 + 1080×1920.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-foam-ritual-v1"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (255, 252, 246)
GOLD = (220, 178, 96)
SOFT = (210, 200, 186)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover(im: Image.Image, tw: int, th: int, fx: float, fy: float, zoom: float = 1.0) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height) * zoom
    nw, nh = max(tw + 2, int(im.width * scale)), max(th + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    return r.crop((x, y, x + tw, y + th))


def polish(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.08)
    im = ImageEnhance.Color(im).enhance(1.05)
    im = ImageEnhance.Sharpness(im).enhance(1.18)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(7).normal(0, 1.6, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def bottom_plate(canvas: Image.Image, *, start: float) -> Image.Image:
    arr = np.array(canvas, dtype=np.float32)
    h = arr.shape[0]
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    fade = np.clip((yy - start) / max(1e-6, 1.0 - start), 0, 1) ** 0.75
    strength = np.clip(0.35 + 0.62 * fade, 0, 0.96)[..., None]
    dark = np.array((10, 8, 7), np.float32)
    arr = arr * (1.0 - strength) + dark * strength
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def draw_he(d, text, *, y, w, size, fill, bold=True, stroke: int = 0) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    x = (w - tw) // 2 - bb[0]
    py = y - bb[1]
    kwargs: dict = {"font": fnt, "fill": fill, "language": "he"}
    if stroke:
        kwargs["stroke_width"] = stroke
        kwargs["stroke_fill"] = (0, 0, 0)
    d.text((x, py), text, **kwargs)
    return th


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Still-life foam — clean product beauty, no hands / no scalp
    base = polish(
        cover(
            Image.open(ASSETS / "still.jpg"),
            w,
            h,
            fx=0.50,
            fy=0.28 if story else 0.22,
            zoom=1.12 if story else 1.08,
        )
    )
    canvas = bottom_plate(base, start=0.50 if story else 0.48)
    d = ImageDraw.Draw(canvas)
    y = int(h * (0.64 if story else 0.62))

    hs = 64 if story else 58
    y += draw_he(d, "30 שניות בבוקר", y=y, w=w, size=hs, fill=BONE, stroke=1) + (
        22 if story else 18
    )
    y += draw_he(
        d, "זה כל מה שצריך", y=y, w=w, size=36 if story else 34, fill=SOFT, bold=False
    ) + (36 if story else 28)

    y += draw_he(d, "קצף מקורי | עד הבית", y=y, w=w, size=28 if story else 26, fill=GOLD) + (
        18 if story else 14
    )
    draw_he(d, "הקישור בתגובה", y=y, w=w, size=24 if story else 22, fill=SOFT, bold=False)
    return canvas


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_foam_ritual_v1_FEED.jpg"
    story_p = OUT / "MinoxShop_static_foam_ritual_v1_STORY.jpg"
    feed.save(feed_p, quality=95, optimize=True, subsampling=0)
    story.save(story_p, quality=95, optimize=True, subsampling=0)

    shutil.copy2(feed_p, SOCIAL / "static-foam-ritual-v1-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-foam-ritual-v1-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-foam-ritual-v1-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-foam-ritual-v1-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_foam_ritual_v1_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_foam_ritual_v1_STORY.jpg")
    shutil.copy2(feed_p, ART / "static-foam-ritual-v1-feed.jpg")
    shutil.copy2(story_p, ART / "static-foam-ritual-v1-story.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
