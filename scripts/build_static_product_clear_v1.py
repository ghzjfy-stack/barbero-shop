#!/usr/bin/env python3
"""MinoxShop static — clear product post.

Leaves AI abstract foam / bald crown / vague copy.
Real Rogaine pack photo + spoken Hebrew anyone understands.
1080×1350 feed + 1080×1920 story. New filenames.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-product-clear-v1"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

# Soft pharmacy blue — matches Rogaine pack, not purple AI sludge
BG_TOP = (28, 48, 92)
BG_BOT = (12, 20, 40)
BONE = (252, 250, 246)
GOLD = (214, 176, 98)
SOFT = (186, 198, 220)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_he(d, text, *, y, w, size, fill, bold=True) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    d.text(((w - tw) // 2 - bb[0], y - bb[1]), text, font=fnt, fill=fill, language="he")
    return th


def field(w: int, h: int) -> Image.Image:
    arr = np.zeros((h, w, 3), dtype=np.float32)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    top = np.array(BG_TOP, np.float32)
    bot = np.array(BG_BOT, np.float32)
    arr[:] = top * (1.0 - yy[..., None]) + bot * yy[..., None]
    # soft center lift behind product
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    spot = np.exp(-(((xx - 0.5) * 2.2) ** 2 + ((yy - 0.48) * 2.6) ** 2))
    arr += np.array((18, 28, 48), np.float32) * spot[..., None]
    rng = np.random.default_rng(3)
    noise = rng.normal(0, 2.2, (h, w))
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def fit_product(src: Image.Image, max_w: int, max_h: int) -> Image.Image:
    # Keep studio white — sit on a clean plate (no aggressive cutout)
    im = src.convert("RGB")
    scale = min(max_w / im.width, max_h / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    canvas = field(w, h).convert("RGBA")
    d = ImageDraw.Draw(canvas)

    # Spoken Hebrew — short, clear, one idea
    y = int(h * (0.09 if story else 0.07))
    y += draw_he(d, "השיער שלך נעשה דק?", y=y, w=w, size=54 if story else 50, fill=BONE) + (
        26 if story else 20
    )

    # Real product on a white plate (no cutout artifacts)
    prod = fit_product(
        Image.open(ASSETS / "product.png"),
        max_w=int(w * 0.82),
        max_h=int(h * (0.46 if story else 0.48)),
    )
    pad = 28
    plate_w, plate_h = prod.width + pad * 2, prod.height + pad * 2
    plate = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    pd.rounded_rectangle([0, 0, plate_w - 1, plate_h - 1], radius=28, fill=(248, 248, 250, 255))
    plate.paste(prod, (pad, pad))

    # Soft drop shadow under plate
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = (w - plate_w) // 2
    py = y + (4 if story else 0)
    ImageDraw.Draw(sh).rounded_rectangle(
        [px + 8, py + 14, px + plate_w + 8, py + plate_h + 14],
        radius=28,
        fill=(0, 0, 0, 120),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(plate, (px, py))

    y2 = py + plate_h + (40 if story else 32)
    y2 += draw_he(d, "קצף מקורי — עד הבית", y=y2, w=w, size=38 if story else 34, fill=GOLD) + (
        18 if story else 14
    )
    draw_he(d, "הקישור בתגובה", y=y2, w=w, size=26 if story else 24, fill=SOFT, bold=False)

    return canvas.convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_product_clear_v1_FEED.jpg"
    story_p = OUT / "MinoxShop_static_product_clear_v1_STORY.jpg"
    feed.save(feed_p, quality=95, optimize=True, subsampling=0)
    story.save(story_p, quality=95, optimize=True, subsampling=0)

    shutil.copy2(feed_p, SOCIAL / "static-product-clear-v1-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-product-clear-v1-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-product-clear-v1-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-product-clear-v1-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_product_clear_v1_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_product_clear_v1_STORY.jpg")
    shutil.copy2(feed_p, ART / "static-product-clear-v1-feed.jpg")
    shutil.copy2(story_p, ART / "static-product-clear-v1-story.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
