#!/usr/bin/env python3
"""MinoxShop static v2 — less ad, more real.

Uses mphl desk photo (real crown + computer context = not stock-fake).
No white product card. Phone-caption type. Quiet product tuck.
1080×1350 feed + 1080×1920 story.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-stop-alone-v2"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (252, 250, 245)
MUTED = (210, 205, 195)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover(im: Image.Image, tw: int, th: int, fx: float = 0.5, fy: float = 0.35) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height)
    nw, nh = max(tw + 2, int(im.width * scale)), max(th + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    return r.crop((x, y, x + tw, y + th))


def light_grade(im: Image.Image) -> Image.Image:
    """Keep it looking like a phone photo — not cinema grade."""
    im = ImageEnhance.Contrast(im).enhance(1.06)
    im = ImageEnhance.Color(im).enhance(0.96)
    im = ImageEnhance.Brightness(im).enhance(0.98)
    return im


def phone_grain(im: Image.Image) -> Image.Image:
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(21).normal(0, 3.2, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def cut_white(kit: Image.Image) -> Image.Image:
    rgb = np.array(kit.convert("RGB"))
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)
    vis = np.zeros((h, w), dtype=bool)
    thr = 236
    for sx, sy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if vis[sy, sx]:
            continue
        stack = [(sx, sy)]
        vis[sy, sx] = True
        while stack:
            x, y = stack.pop()
            r, g, b = map(int, rgb[y, x])
            if r < thr or g < thr or b < thr:
                continue
            mask[y, x] = 255
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and not vis[ny, nx]:
                    vis[ny, nx] = True
                    stack.append((nx, ny))
    # expand bg a touch so fringe dies
    m = Image.fromarray(mask, "L").filter(ImageFilter.MaxFilter(3))
    mask = np.array(m)
    alpha = np.where(mask > 0, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, alpha]), "RGBA")


def draw_caption(
    im: Image.Image,
    lines: list[tuple[str, int, tuple, bool]],
    *,
    y0: int,
) -> None:
    """CapCut-ish: white fill + hard black stroke, centered."""
    d = ImageDraw.Draw(im)
    y = y0
    for text, size, fill, bold in lines:
        fnt = font(size, bold=bold)
        tw, th, bb = measure(text, fnt)
        x = (im.width - tw) // 2 - bb[0]
        py = y - bb[1]
        stroke = max(3, size // 14)
        d.text(
            (x, py),
            text,
            font=fnt,
            fill=fill,
            language="he",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0),
        )
        y += th + (10 if size >= 44 else 6)


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    photo = light_grade(cover(Image.open(ASSETS / "mphl.jpg"), w, h, fx=0.52, fy=0.22 if story else 0.18))
    base = photo.convert("RGBA")

    # Soft bottom scrim only — keep desk/monitor visible so it feels real
    scrub = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    start = int(h * (0.58 if story else 0.55))
    for i, y in enumerate(range(start, h)):
        t = (y - start) / max(1, h - start)
        a = int(210 * (t ** 1.25))
        ImageDraw.Draw(scrub).line([(0, y), (w, y)], fill=(0, 0, 0, a))
    base.alpha_composite(scrub)

    # No logo stamp — brand in the caption. Logo-on-photo = instant ad tell.

    # Spoken caption only — product pack shot reads as pasted ad, so skip it.
    # CTA lives in the caption / first comment (real UGC pattern).
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y0 = int(h * (0.68 if story else 0.70))
    draw_caption(
        layer,
        [
            ("זה לא נעצר לבד.", 54 if story else 50, BONE, True),
            ("ואתה כבר רואה את זה.", 36 if story else 34, MUTED, False),
            ("הקישור בתגובה", 26 if story else 24, BONE, True),
        ],
        y0=y0,
    )
    base.alpha_composite(layer)

    return phone_grain(base.convert("RGB"))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    # Real desk crown photo
    src = ROOT / "reels" / "yt-ugc-stock-real-v1" / "assets" / "raw" / "mphl.jpg"
    shutil.copy2(src, ASSETS / "mphl.jpg")
    shutil.copy2(ROOT / "reels" / "static-stop-alone" / "assets" / "main-logo.png", ASSETS / "main-logo.png")
    shutil.copy2(ROOT / "reels" / "static-stop-alone" / "assets" / "product-main.png", ASSETS / "product-main.png")

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_stop_alone_v2_FEED.jpg"
    story_p = OUT / "MinoxShop_static_stop_alone_v2_STORY.jpg"
    feed.save(feed_p, quality=93, optimize=True)
    story.save(story_p, quality=93, optimize=True)

    shutil.copy2(feed_p, SOCIAL / "static-stop-alone-v2-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-stop-alone-v2-story.jpg")
    # also refresh primary stop-alone names so download path stays simple
    shutil.copy2(feed_p, SOCIAL / "static-stop-alone-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-stop-alone-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-stop-alone-v2-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-stop-alone-v2-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_stop_alone_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_stop_alone_STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_stop_alone_v2_FEED.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
