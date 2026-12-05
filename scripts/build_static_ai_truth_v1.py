#!/usr/bin/env python3
"""MinoxShop static — AI-generated photoreal crown + clean Hebrew overlay.

Uses Cursor image model for the visual (not free stock), Arimo for Hebrew
(so text stays sharp). Full-bleed photo, bottom gradient, no logo, no product.
1080×1350 feed + 1080×1920 story. New filenames.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-ai-truth-v1"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (252, 250, 245)
GOLD = (208, 172, 98)
SOFT = (198, 190, 176)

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


def punch(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Sharpness(im).enhance(1.28)
    im = ImageEnhance.Color(im).enhance(0.94)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=105, threshold=2))
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(21).normal(0, 2.4, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def bottom_fade(canvas: Image.Image, *, start: float) -> Image.Image:
    w, h = canvas.size
    arr = np.array(canvas, dtype=np.float32)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    # Soft black plate under type — almost solid by lower third
    fade = np.clip((yy - start) / max(1e-6, 1.0 - start), 0, 1) ** 0.85
    strength = np.clip(0.55 + 0.45 * fade, 0, 0.97)[..., None]
    dark = np.array((8, 8, 10), np.float32)
    arr = arr * (1.0 - strength) + dark * strength
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def draw_he(d, text, *, y, w, size, fill, bold=True, stroke: int = 0) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    x = (w - tw) // 2 - bb[0]
    py = y - bb[1]
    if stroke:
        d.text(
            (x, py),
            text,
            font=fnt,
            fill=fill,
            language="he",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0),
        )
    else:
        d.text((x, py), text, font=fnt, fill=fill, language="he")
    return th


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    base = punch(
        cover(
            Image.open(ASSETS / "crown.jpg"),
            w,
            h,
            fx=0.50,
            fy=0.08 if story else 0.05,
            zoom=1.18 if story else 1.14,
        )
    )
    # Crown owns the top; solid-ish plate under type
    canvas = bottom_fade(base, start=0.46 if story else 0.44)

    d = ImageDraw.Draw(canvas)
    y = int(h * (0.64 if story else 0.62))

    hs = 66 if story else 60
    y += draw_he(d, "כל שבוע", y=y, w=w, size=hs, fill=BONE, stroke=1) + 8
    y += draw_he(d, "קצת יותר דק", y=y, w=w, size=hs, fill=BONE, stroke=1) + (
        26 if story else 20
    )

    ss = 36 if story else 34
    y += draw_he(d, "זה לא נעצר לבד", y=y, w=w, size=ss, fill=SOFT, bold=False) + (
        38 if story else 30
    )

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

    feed_p = OUT / "MinoxShop_static_ai_truth_v1_FEED.jpg"
    story_p = OUT / "MinoxShop_static_ai_truth_v1_STORY.jpg"
    feed.save(feed_p, quality=95, optimize=True, subsampling=0)
    story.save(story_p, quality=95, optimize=True, subsampling=0)

    shutil.copy2(feed_p, SOCIAL / "static-ai-truth-v1-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-ai-truth-v1-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-ai-truth-v1-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-ai-truth-v1-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_ai_truth_v1_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_ai_truth_v1_STORY.jpg")
    shutil.copy2(feed_p, ART / "static-ai-truth-v1-feed.jpg")
    shutil.copy2(story_p, ART / "static-ai-truth-v1-story.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
