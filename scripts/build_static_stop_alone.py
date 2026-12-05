#!/usr/bin/env python3
"""MinoxShop — static viral FEED: 'זה לא נעצר לבד.'

New direction (not wig). One real scalp. Spoken Hebrew. Quiet product.
1080×1350 feed + 1080×1920 story.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-stop-alone"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BONE = (250, 247, 240)
GOLD = (210, 172, 92)
MUTED = (175, 168, 155)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover(im: Image.Image, tw: int, th: int, fx: float = 0.5, fy: float = 0.42) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height) * 1.02
    nw, nh = max(tw + 2, int(im.width * scale)), max(th + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    return r.crop((x, y, x + tw, y + th))


def grade(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.14)
    im = ImageEnhance.Brightness(im).enhance(0.86)
    im = ImageEnhance.Color(im).enhance(0.82)
    return im.filter(ImageFilter.UnsharpMask(radius=1.0, percent=110, threshold=2))


def grain(im: Image.Image, amt: float = 5.0) -> Image.Image:
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(11).normal(0, amt, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def draw_he(im: Image.Image, text: str, *, y: int, size: int, fill, bold=True, stroke=0) -> int:
    fnt = font(size, bold=bold)
    tw, th, bb = measure(text, fnt)
    d = ImageDraw.Draw(im)
    x = (im.width - tw) // 2 - bb[0]
    py = y - bb[1]
    if stroke:
        d.text((x, py), text, font=fnt, fill=fill, language="he", stroke_width=stroke, stroke_fill=(0, 0, 0))
    else:
        d.text((x, py), text, font=fnt, fill=fill, language="he")
    return th


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Real crown thinning (Commons / UGC-style) — not morph plates
    src = ASSETS / "scalp.jpg"
    hero = grade(cover(Image.open(src), w, h, fx=0.5, fy=0.35 if story else 0.36))

    arr = np.array(hero, dtype=np.float32)
    yy = np.mgrid[0:h, 0:w][0]
    # Keep crown readable mid-frame; crush bottom for type + product
    fade = np.clip((yy - h * 0.42) / (h * 0.58), 0, 1) ** 1.15
    dark = np.array((6, 6, 8), np.float32)
    arr = arr * (1.0 - fade * 0.88)[..., None] + dark * (fade * 0.88)[..., None]
    # slight top vignette
    top = np.clip(1.0 - yy / (h * 0.25), 0, 1) ** 1.4
    arr = arr * (1.0 - top * 0.35)[..., None]
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Logo
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    lw = 112 if story else 120
    lh = int(logo.height * (lw / logo.width))
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    base.alpha_composite(logo, ((w - lw) // 2, 100 if story else 36))

    # Copy block — spoken, short
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # soft text plate
    plate_top = int(h * (0.52 if story else 0.50))
    wash = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(wash).rectangle([0, plate_top - 30, w, h], fill=(0, 0, 0, 0))
    # gradient wash via lines
    for i, y in enumerate(range(plate_top - 40, h)):
        a = int(min(210, 20 + i * 0.55))
        ImageDraw.Draw(wash).line([(0, y), (w, y)], fill=(0, 0, 0, a))
    base.alpha_composite(wash)

    y = int(h * (0.56 if story else 0.54))
    y += draw_he(layer, "זה לא נעצר לבד.", y=y, size=58 if story else 54, fill=BONE, stroke=1) + (18 if story else 14)
    y += draw_he(layer, "ואתה כבר רואה את זה.", y=y, size=36 if story else 34, fill=MUTED, bold=False) + (36 if story else 28)

    d = ImageDraw.Draw(layer)
    d.line([(w // 2 - 40, y), (w // 2 + 40, y)], fill=(*GOLD, 180), width=2)
    y += 22 if story else 18

    y += draw_he(layer, "קצף מקורי.", y=y, size=40 if story else 36, fill=GOLD) + 6
    y += draw_he(layer, "עד הבית.", y=y, size=40 if story else 36, fill=GOLD)
    base.alpha_composite(layer)

    # Product — compact, no giant card chrome
    kit = Image.open(ASSETS / "product-main.png").convert("RGB")
    # nest on soft panel matching studio white
    pw, ph = (700, 360) if story else (620, 320)
    panel = Image.new("RGB", (pw, ph), (244, 241, 236))
    sw, sh = kit.size
    sc = min((pw - 48) / sw, (ph - 36) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    panel.paste(kit.resize((nw, nh), Image.Resampling.LANCZOS), ((pw - nw) // 2, (ph - nh) // 2))
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], 22, fill=255)
    pr = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pr.paste(panel, (0, 0))
    pr.putalpha(mask)

    ox = (w - pw) // 2
    oy = h - ph - (170 if story else 88)
    shad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle([ox + 5, oy + 8, ox + pw + 5, oy + ph + 8], 22, fill=(0, 0, 0, 110))
    shad = shad.filter(ImageFilter.GaussianBlur(14))
    base.alpha_composite(shad)
    base.alpha_composite(pr, (ox, oy))

    foot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_he(foot, "הקישור בתגובה", y=h - (120 if story else 42), size=24, fill=MUTED, bold=False)
    base.alpha_composite(foot)

    return grain(ImageEnhance.Contrast(base.convert("RGB")).enhance(1.05), 4.5)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    # Ensure assets
    for name in ("scalp.jpg", "main-logo.png", "product-main.png"):
        if not (ASSETS / name).exists():
            raise SystemExit(f"missing {name}")

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_p = OUT / "MinoxShop_static_stop_alone_FEED.jpg"
    story_p = OUT / "MinoxShop_static_stop_alone_STORY.jpg"
    feed.save(feed_p, quality=94, optimize=True)
    story.save(story_p, quality=94, optimize=True)

    shutil.copy2(feed_p, SOCIAL / "static-stop-alone-feed.jpg")
    shutil.copy2(story_p, SOCIAL / "static-stop-alone-story.jpg")
    shutil.copy2(feed_p, EXPORTS / "MinoxShop-static-stop-alone-FEED.jpg")
    shutil.copy2(story_p, EXPORTS / "MinoxShop-static-stop-alone-STORY.jpg")
    shutil.copy2(feed_p, ART / "DOWNLOAD_static_stop_alone_FEED.jpg")
    shutil.copy2(story_p, ART / "DOWNLOAD_static_stop_alone_STORY.jpg")

    print("FEED", feed_p)
    print("STORY", story_p)


if __name__ == "__main__":
    main()
