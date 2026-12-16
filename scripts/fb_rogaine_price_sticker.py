#!/usr/bin/env python3
"""Add a real pharmacy-style price sticker onto the uploaded Rogaine box photo.

Does NOT regenerate or redraw the box / packaging text — composites only.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "fb-rogaine-price-sticker"
ASSETS = OUT / "assets"
WORK = OUT / "out"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

SRC = ASSETS / "rogaine-box-real-upload.jpg"
LOGO = next(ROOT.glob("reels/**/minox-logo.png"), None)

FONT_LATIN_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_HEB_BOLD = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
FONT_HEB = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    w, h = size
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    return m


def _heb(s: str) -> str:
    from arabic_reshaper import reshape
    from bidi.algorithm import get_display

    return get_display(reshape(s))


def make_sticker(scale: float = 1.0) -> Image.Image:
    """White pharmacy price sticker with paper texture."""
    sw = int(200 * scale)
    sh = int(118 * scale)
    radius = max(7, int(12 * scale))

    # Base paper — warm off-white, stronger fiber grain (real sticker stock)
    rng = np.random.default_rng(17)
    base = np.ones((sh, sw, 3), np.float32) * np.array([251, 250, 246], np.float32)
    grain = rng.normal(0, 3.2, (sh, sw, 1)).astype(np.float32)
    yy = np.linspace(0, 1, sh)[:, None]
    xx = np.linspace(0, 1, sw)[None, :]
    fiber = 1.0 + 0.012 * np.sin(yy * 110 + xx * 4) + 0.006 * np.sin(xx * 160)
    # slight uneven print tone
    blot = 1.0 + 0.01 * np.sin((yy * 3 + xx * 2) * 6)
    base = base * fiber[..., None] * blot[..., None] + grain
    sticker = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    mask = rounded_mask((sw, sh), radius)
    sticker.putalpha(mask)

    d = ImageDraw.Draw(sticker)

    f_shop = ImageFont.truetype(FONT_LATIN_BOLD, max(10, int(13 * scale)))
    f_price = ImageFont.truetype(FONT_LATIN_BOLD, max(26, int(36 * scale)))
    f_heb = ImageFont.truetype(FONT_HEB, max(10, int(13 * scale)))
    f_num = ImageFont.truetype(FONT_LATIN, max(10, int(13 * scale)))

    # Top: MINOX SHOP
    shop = "MINOX SHOP"
    bbox = d.textbbox((0, 0), shop, font=f_shop)
    tw = bbox[2] - bbox[0]
    d.text(((sw - tw) / 2, int(10 * scale)), shop, font=f_shop, fill=(22, 22, 22, 255))

    # Middle: 758 ₪
    price = "758 ₪"
    bbox = d.textbbox((0, 0), price, font=f_price)
    tw = bbox[2] - bbox[0]
    py = int(34 * scale)
    d.text(((sw - tw) / 2, py), price, font=f_price, fill=(8, 8, 8, 255))

    # Bottom: במקום + 998 ₪ (grey + strike) — draw parts separately for clean glyphs
    heb = _heb("במקום")
    old_price = "998 ₪"
    bb_h = d.textbbox((0, 0), heb, font=f_heb)
    bb_n = d.textbbox((0, 0), old_price, font=f_num)
    gap = int(6 * scale)
    total_w = (bb_h[2] - bb_h[0]) + gap + (bb_n[2] - bb_n[0])
    ox = (sw - total_w) / 2
    oy = int(82 * scale)
    d.text((ox, oy), heb, font=f_heb, fill=(115, 115, 115, 255))
    nx = ox + (bb_h[2] - bb_h[0]) + gap
    d.text((nx, oy + 1), old_price, font=f_num, fill=(115, 115, 115, 255))
    # strike-through across full old-price line
    ly = oy + (bb_h[3] - bb_h[1]) * 0.52
    d.line((ox - 1, ly, ox + total_w + 1, ly), fill=(100, 100, 100, 240), width=max(1, int(2 * scale)))

    # Thin edge ring (printed sticker edge)
    edge = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    ed.rounded_rectangle((1, 1, sw - 2, sh - 2), radius=radius, outline=(205, 203, 198, 80), width=1)
    sticker = Image.alpha_composite(sticker, edge)

    # Soft specular (plastic wrap)
    gloss = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    gd.ellipse((-sw * 0.15, -sh * 0.5, sw * 0.85, sh * 0.4), fill=(255, 255, 255, 32))
    gloss.putalpha(ImageChops_multiply_alpha(gloss.split()[-1], mask))
    sticker = Image.alpha_composite(sticker, gloss)

    return sticker


def ImageChops_multiply_alpha(a: Image.Image, m: Image.Image) -> Image.Image:
    aa = np.asarray(a).astype(np.float32)
    mm = np.asarray(m).astype(np.float32) / 255.0
    return Image.fromarray(np.clip(aa * mm, 0, 255).astype(np.uint8), "L")


def sticker_with_shadow(sticker: Image.Image, angle: float = 3.0) -> Image.Image:
    """Rotate sticker ~3° right and add soft stuck-on contact shadow."""
    pad = 18
    sw, sh = sticker.size
    canvas = Image.new("RGBA", (sw + pad * 2, sh + pad * 2), (0, 0, 0, 0))

    # Tight soft shadow — stuck to surface, not floating
    sm = rounded_mask((sw, sh), max(7, sticker.size[0] // 16))
    shad_arr = np.zeros((sh, sw, 4), np.uint8)
    shad_arr[..., 3] = (np.asarray(sm).astype(np.float32) * 0.28).astype(np.uint8)
    shad = Image.fromarray(shad_arr, "RGBA").filter(ImageFilter.GaussianBlur(2.8))
    canvas.alpha_composite(shad, (pad + 2, pad + 3))
    # secondary softer bleed
    shad2 = shad.filter(ImageFilter.GaussianBlur(3.5))
    shad2.putalpha(shad2.split()[-1].point(lambda p: int(p * 0.45)))
    canvas.alpha_composite(shad2, (pad + 1, pad + 2))

    canvas.alpha_composite(sticker, (pad, pad))

    # Rotate clockwise ~3° (PIL rotate is CCW → negative = right tilt)
    rotated = canvas.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)
    a = rotated.split()[-1].filter(ImageFilter.GaussianBlur(0.35))
    rotated.putalpha(a)
    return rotated


def compose() -> Image.Image:
    base = Image.open(SRC).convert("RGBA")
    w, h = base.size

    sticker = make_sticker(scale=w / 1080.0)
    sticker = sticker_with_shadow(sticker, angle=3.0)

    # Top-right on blue header / can-caps — fully on box, clear of Rogaine logo
    sx = int(w * 0.58)
    sy = int(h * 0.105)
    # Clamp: keep sticker on box face (box right edge ~0.86 of frame)
    sx = min(sx, int(w * 0.86) - sticker.width - 4)
    sx = max(int(w * 0.52), sx)
    sy = max(int(h * 0.09), min(sy, int(h * 0.18)))

    out = base.copy()
    out.alpha_composite(sticker, (sx, sy))

    # Tiny logo watermark optional — skip to keep store-photo clean
    rgb = out.convert("RGB")
    # Very light grain so sticker sits in the photo (not a flat overlay)
    g = np.random.default_rng(3).normal(0, 0.9, (h, w, 1)).astype(np.float32)
    rgb = Image.fromarray(np.clip(np.asarray(rgb).astype(np.float32) + g, 0, 255).astype(np.uint8), "RGB")
    return rgb


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    if not SRC.exists():
        raise SystemExit(f"Missing source photo: {SRC}")

    img = compose()
    names = [
        WORK / "feed.jpg",
        OUT / "MinoxShop_fb_rogaine_price_sticker.jpg",
        EXPORTS / "MinoxShop_fb_rogaine_price_sticker.jpg",
        SOCIAL / "fb_rogaine_price_sticker.jpg",
        ART / "MinoxShop_fb_rogaine_price_sticker.jpg",
        ART / "DOWNLOAD_fb_rogaine_price_sticker.jpg",
        ART / "fb_rogaine_price_sticker_qa.jpg",
    ]
    for p in names:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, "JPEG", quality=95, optimize=True, progressive=True)
        print("wrote", p)

    # Zoom QA of sticker region
    z = img.crop((int(img.width * 0.55), int(img.height * 0.08), int(img.width * 0.92), int(img.height * 0.42)))
    z = z.resize((z.width * 2, z.height * 2), Image.Resampling.LANCZOS)
    z.save(ART / "qa_sticker_zoom.jpg", quality=95)

    meta = {
        "source": "user_uploaded_real_box_photo",
        "method": "composite_price_sticker_only",
        "box_text": "untouched",
        "sticker": {
            "shop": "MINOX SHOP",
            "price": "758 ₪",
            "was": "במקום 998 ₪",
            "rotation_deg": 3,
        },
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    (OUT / "DOWNLOAD.md").write_text(
        "# Download\n\n`MinoxShop_fb_rogaine_price_sticker.jpg` — real box photo + Minox Shop price sticker (758 ₪).\n"
    )
    (ASSETS / "SOURCE.md").write_text(
        "# Source\n\nUser-uploaded real Men’s Rogaine 3-month box photo. Packaging pixels untouched.\n"
        "Price sticker composited only (MINOX SHOP / 758 ₪ / במקום 998 ₪).\n"
    )
    print("done", img.size)


if __name__ == "__main__":
    main()
