#!/usr/bin/env python3
"""Kirkland Minoxidil box — real upload + Minox Shop price sticker on wood shelf.

Does NOT regenerate or redraw packaging text. English sticker only (no Hebrew).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "kirkland-price-sticker"
ASSETS = OUT / "assets"
WORK = OUT / "out"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

SRC = ASSETS / "kirkland-box-real-upload.jpg"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Facebook-friendly 4:5 output while keeping full box visible
W, H = 1080, 1350


def cutout_box(im: Image.Image) -> Image.Image:
    """White-bg knockout that preserves box pixels (no rembg label chew)."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32)
    rgb = arr[..., :3]
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    # Strict white background — avoid halo by shrinking opaque slightly
    is_bg = (mn > 248) & ((mx - mn) < 10)
    alpha = np.where(is_bg, 0.0, 255.0)
    a = Image.fromarray(alpha.astype(np.uint8), "L")
    # Erode white fringe, then tiny soften
    a = a.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.35))
    arr[..., 3] = np.asarray(a)
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    bb = out.getbbox()
    if bb:
        x0, y0, x1, y1 = bb
        pad = 2
        out = out.crop((max(0, x0 - pad), max(0, y0 - pad), min(out.width, x1 + pad), min(out.height, y1 + pad)))
    return out


def make_wood(w: int, h: int) -> Image.Image:
    """Warm light wood shelf with readable grain + left daylight."""
    rng = np.random.default_rng(21)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    light = np.array([222, 204, 178], np.float32)
    mid = np.array([186, 162, 134], np.float32)
    # left window light
    light_map = 1.10 - 0.18 * xx + 0.04 * (1 - yy)
    # sharper horizontal grain planks
    plank = np.floor(yy * h / 42.0)
    plank_shift = np.sin(plank * 1.7) * 0.15
    streaks = 0.5 + 0.5 * np.sin((yy * h / 9.0) + np.sin(xx * 7 + plank_shift) * 1.4)
    noise = rng.normal(0, 1.0, (h, w)).astype(np.float32)
    nimg = Image.fromarray(((noise - noise.min()) / (np.ptp(noise) + 1e-6) * 255).astype(np.uint8), "L")
    noise = np.asarray(nimg.filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32) / 255.0
    mix = np.clip(0.40 + 0.32 * streaks + 0.18 * noise, 0, 1)[..., None]
    arr = mid * (1 - mix) + light * mix
    # plank seams
    seam = 1.0 - 0.06 * (((yy * h) % 42) < 1.2).astype(np.float32)
    arr = arr * seam[..., None] * light_map[..., None]
    # mild depth falloff
    arr = arr * (0.96 + 0.06 * (1 - yy * 0.35))[..., None]
    wood = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    # Keep shelf sharp in lower half; soft blur only upper wall plane
    upper = wood.crop((0, 0, w, int(h * 0.22))).filter(ImageFilter.GaussianBlur(2.2))
    wood.paste(upper, (0, 0))
    return wood


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    w, h = size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    return m


def make_sticker(scale: float = 1.0) -> Image.Image:
    """English-only pharmacy sticker: MINOX SHOP / 425 NIS."""
    sw = int(210 * scale)
    sh = int(100 * scale)
    radius = max(7, int(12 * scale))

    rng = np.random.default_rng(11)
    base = np.ones((sh, sw, 3), np.float32) * np.array([251, 250, 246], np.float32)
    grain = rng.normal(0, 3.0, (sh, sw, 1)).astype(np.float32)
    yy = np.linspace(0, 1, sh)[:, None]
    xx = np.linspace(0, 1, sw)[None, :]
    fiber = 1.0 + 0.012 * np.sin(yy * 100 + xx * 4)
    base = base * fiber[..., None] + grain
    sticker = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    mask = rounded_mask((sw, sh), radius)
    sticker.putalpha(mask)

    d = ImageDraw.Draw(sticker)
    f_shop = ImageFont.truetype(FONT_BOLD, max(11, int(14 * scale)))
    f_price = ImageFont.truetype(FONT_BOLD, max(26, int(34 * scale)))

    shop = "MINOX SHOP"
    bb = d.textbbox((0, 0), shop, font=f_shop)
    d.text(((sw - (bb[2] - bb[0])) / 2, int(14 * scale)), shop, font=f_shop, fill=(20, 20, 20, 255))

    price = "425 NIS"
    bb = d.textbbox((0, 0), price, font=f_price)
    d.text(((sw - (bb[2] - bb[0])) / 2, int(42 * scale)), price, font=f_price, fill=(8, 8, 8, 255))
    # bottom intentionally empty

    edge = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (1, 1, sw - 2, sh - 2), radius=radius, outline=(205, 203, 198, 75), width=1
    )
    sticker = Image.alpha_composite(sticker, edge)

    # Soft wrap specular
    gloss = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse((-sw * 0.15, -sh * 0.55, sw * 0.8, sh * 0.4), fill=(255, 255, 255, 30))
    ga = np.asarray(gloss.split()[-1]).astype(np.float32) * (np.asarray(mask).astype(np.float32) / 255.0)
    gloss.putalpha(Image.fromarray(np.clip(ga, 0, 255).astype(np.uint8), "L"))
    sticker = Image.alpha_composite(sticker, gloss)
    return sticker


def sticker_with_shadow(sticker: Image.Image, angle: float = 2.5) -> Image.Image:
    pad = 16
    sw, sh = sticker.size
    canvas = Image.new("RGBA", (sw + pad * 2, sh + pad * 2), (0, 0, 0, 0))
    sm = rounded_mask((sw, sh), max(7, sw // 16))
    shad = np.zeros((sh, sw, 4), np.uint8)
    shad[..., 3] = (np.asarray(sm).astype(np.float32) * 0.30).astype(np.uint8)
    shad_im = Image.fromarray(shad, "RGBA").filter(ImageFilter.GaussianBlur(2.6))
    canvas.alpha_composite(shad_im, (pad + 2, pad + 3))
    shad2 = shad_im.filter(ImageFilter.GaussianBlur(3.2))
    shad2.putalpha(shad2.split()[-1].point(lambda p: int(p * 0.4)))
    canvas.alpha_composite(shad2, (pad + 1, pad + 2))
    canvas.alpha_composite(sticker, (pad, pad))
    rot = canvas.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)
    rot.putalpha(rot.split()[-1].filter(ImageFilter.GaussianBlur(0.3)))
    return rot


def compose() -> Image.Image:
    src = Image.open(SRC).convert("RGB")
    box = cutout_box(src)

    wood = make_wood(W, H)

    # Fit full box with margin — never crop logo
    margin = int(W * 0.07)
    max_w = W - margin * 2
    max_h = int(H * 0.72)
    scale = min(max_w / box.width, max_h / box.height)
    bw = max(1, int(box.width * scale))
    bh = max(1, int(box.height * scale))
    box = box.resize((bw, bh), Image.Resampling.LANCZOS)

    bx = (W - bw) // 2
    by = int(H * 0.14)  # leave wood shelf visible below

    scene = wood.convert("RGBA")

    # Soft contact shadow under box on shelf
    sh = Image.new("RGBA", (bw + 80, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse((20, 20, bw + 50, 78), fill=(40, 30, 20, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    scene.alpha_composite(sh, (bx - 20, by + bh - 28))
    sh2 = sh.filter(ImageFilter.GaussianBlur(12))
    sh2.putalpha(sh2.split()[-1].point(lambda p: int(p * 0.45)))
    scene.alpha_composite(sh2, (bx - 5, by + bh - 18))

    # Slight warm daylight from left on box (preserve pixels, gentle grade only)
    box_rgb = np.asarray(box.convert("RGBA")).astype(np.float32)
    xx = np.linspace(1.04, 0.96, box_rgb.shape[1], dtype=np.float32)[None, :, None]
    box_rgb[..., :3] = np.clip(box_rgb[..., :3] * xx, 0, 255)
    box = Image.fromarray(box_rgb.astype(np.uint8), "RGBA")
    scene.alpha_composite(box, (bx, by))

    # Sticker — top-right of box face, clear of KIRKLAND / yellow compare / 6-month seal
    sticker = sticker_with_shadow(make_sticker(scale=bw / 900.0), angle=2.7)
    # Relative to box: ~72% x, ~6% y of box bounds
    sx = bx + int(bw * 0.70)
    sy = by + int(bh * 0.05)
    # Keep fully on box; leave room above 6-month seal (~ mid-right)
    sx = min(sx, bx + bw - sticker.width - int(bw * 0.03))
    sy = max(by + int(bh * 0.03), min(sy, by + int(bh * 0.14)))
    scene.alpha_composite(sticker, (sx, sy))

    out = scene.convert("RGB")
    out = ImageEnhance.Color(out).enhance(1.03)
    out = ImageEnhance.Contrast(out).enhance(1.02)
    g = np.random.default_rng(5).normal(0, 1.3, (H, W, 1)).astype(np.float32)
    out = Image.fromarray(np.clip(np.asarray(out).astype(np.float32) + g, 0, 255).astype(np.uint8), "RGB")
    return out


def main() -> None:
    for p in (ASSETS, WORK, EXPORTS, SOCIAL, ART):
        p.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        raise SystemExit(f"Missing {SRC}")

    img = compose()
    names = [
        WORK / "feed_4x5.jpg",
        OUT / "MinoxShop_kirkland_price_sticker.jpg",
        EXPORTS / "MinoxShop_kirkland_price_sticker.jpg",
        SOCIAL / "kirkland_price_sticker.jpg",
        ART / "MinoxShop_kirkland_price_sticker.jpg",
        ART / "DOWNLOAD_kirkland_price_sticker.jpg",
        ART / "kirkland_price_sticker_qa.jpg",
    ]
    for p in names:
        img.save(p, "JPEG", quality=95, optimize=True, progressive=True)
        print("wrote", p)

    # QA zooms
    img.crop((int(W * 0.55), int(H * 0.08), int(W * 0.95), int(H * 0.35))).resize((800, 540)).save(
        ART / "qa_kirkland_sticker_zoom.jpg", quality=95
    )
    img.crop((int(W * 0.15), int(H * 0.08), int(W * 0.85), int(H * 0.28))).save(
        ART / "qa_kirkland_logo.jpg", quality=95
    )

    (OUT / "meta.json").write_text(
        json.dumps(
            {
                "source": "user_uploaded_kirkland_box",
                "method": "composite_sticker_on_wood_shelf",
                "box_text": "untouched",
                "sticker": {"shop": "MINOX SHOP", "price": "425 NIS", "lang": "en_only"},
            },
            indent=2,
        )
        + "\n"
    )
    (OUT / "DOWNLOAD.md").write_text(
        "# Download\n\n`MinoxShop_kirkland_price_sticker.jpg` — real Kirkland box + Minox Shop sticker (425 NIS).\n"
    )
    (ASSETS / "SOURCE.md").write_text(
        "# Source\n\nUser-uploaded real Kirkland Signature Minoxidil 5% 6-month box photo.\n"
        "Packaging pixels untouched. English price sticker composited only.\n"
    )
    print("done", img.size)


if __name__ == "__main__":
    main()
