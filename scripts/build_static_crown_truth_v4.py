#!/usr/bin/env python3
"""MinoxShop static v4 — clearly different layout.

Phone-share look: dark field, real crown photo in a white frame (no logo,
no product paste, no text on scalp). One sharp line. New filenames.
1080×1350 feed + 1080×1920 story.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-crown-truth-v4"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (252, 250, 245)
SOFT = (168, 162, 150)
INK = (14, 14, 16)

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


def honest(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.1)
    im = ImageEnhance.Sharpness(im).enhance(1.35)
    im = ImageEnhance.Color(im).enhance(0.97)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=110, threshold=2))
    # tiny grain — photo, not AI smooth
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(9).normal(0, 2.0, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def draw_he(d, text, *, y, w, size, fill, bold=True) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    d.text(((w - tw) // 2 - bb[0], y - bb[1]), text, font=fnt, fill=fill, language="he")
    return th


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Atmosphere — dark slate, slight vignette spot
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:] = (16, 16, 18)
    yy, xx = np.mgrid[0:h, 0:w]
    spot = np.clip(
        1.1 - np.sqrt(((xx - w * 0.5) / (w * 0.75)) ** 2 + ((yy - h * 0.38) / (h * 0.55)) ** 2),
        0,
        1,
    )
    arr += np.array((28, 28, 32), np.float32) * spot[..., None] ** 1.3
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # Framed photo — clearly different from full-bleed overlays
    pad = 56 if story else 48
    frame = 14
    photo_w = w - pad * 2
    photo_h = int(h * (0.58 if story else 0.56))
    # Extreme crown punch
    photo = honest(
        cover(
            Image.open(ASSETS / "mphl.jpg"),
            photo_w,
            photo_h,
            fx=0.50,
            fy=0.08,
            zoom=1.55,  # much tighter than before
        )
    )

    # white phone-share frame
    outer_w, outer_h = photo_w + frame * 2, photo_h + frame * 2
    frame_im = Image.new("RGB", (outer_w, outer_h), (245, 243, 238))
    frame_im.paste(photo, (frame, frame))

    ox = (w - outer_w) // 2
    oy = 72 if story else 56
    # soft shadow under frame
    shad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 6, oy + 10, ox + outer_w + 6, oy + outer_h + 10],
        4,
        fill=(0, 0, 0, 100),
    )
    shad = shad.filter(ImageFilter.GaussianBlur(18))
    base = canvas.convert("RGBA")
    base.alpha_composite(shad)
    base.paste(frame_im, (ox, oy))

    # Type below frame — huge single hook
    d = ImageDraw.Draw(base)
    y = oy + outer_h + (48 if story else 36)
    y += draw_he(d, "זה לא נעצר לבד.", y=y, w=w, size=56 if story else 52, fill=BONE) + (
        18 if story else 14
    )
    y += draw_he(d, "ואתה כבר רואה את זה.", y=y, w=w, size=32 if story else 30, fill=SOFT, bold=False) + (
        34 if story else 26
    )
    draw_he(d, "הקישור בתגובה", y=y, w=w, size=26 if story else 24, fill=BONE, bold=True)

    return base.convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    shutil.copy2(
        ROOT / "reels" / "yt-ugc-stock-real-v1" / "assets" / "raw" / "mphl.jpg",
        ASSETS / "mphl.jpg",
    )

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_crown_truth_v4_FEED.jpg"
    story_p = OUT / "MinoxShop_static_crown_truth_v4_STORY.jpg"
    feed.save(feed_p, quality=94, optimize=True, subsampling=0)
    story.save(story_p, quality=94, optimize=True, subsampling=0)

    # NEW filenames so nothing is cached as the old post
    shutil.copy2(feed_p, SOCIAL / "static-crown-truth-v4-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-crown-truth-v4-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-crown-truth-v4-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-crown-truth-v4-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_crown_truth_v4_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_crown_truth_v4_STORY.jpg")

    print("FEED", feed_p, feed_p.stat().st_size)
    print("STORY", story_p, story_p.stat().st_size)


if __name__ == "__main__":
    main()
