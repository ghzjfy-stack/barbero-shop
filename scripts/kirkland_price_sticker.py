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
PRODUCT_LOCK = ASSETS / "kirkland-product-lock.jpg"
WOOD_SRC = ASSETS / "wood-shelf-real.jpg"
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


def _blur_field(noise: np.ndarray, radius: float) -> np.ndarray:
    """Normalize + blur a float field into [0, 1]."""
    n = noise.astype(np.float32)
    n = (n - n.min()) / (np.ptp(n) + 1e-6)
    img = Image.fromarray((n * 255).astype(np.uint8), "L")
    if radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(img).astype(np.float32) / 255.0


def _fbm(rng: np.random.Generator, h: int, w: int, octaves: int = 5, base_blur: float = 2.0) -> np.ndarray:
    """Fractal noise in [0,1] — non-periodic, good for organic surfaces."""
    acc = np.zeros((h, w), np.float32)
    amp = 1.0
    total = 0.0
    blur = base_blur
    for _ in range(octaves):
        acc += amp * _blur_field(rng.normal(0, 1, (h, w)), blur)
        total += amp
        amp *= 0.55
        blur = max(0.4, blur * 0.55)
    return acc / total


def make_wood(w: int, h: int) -> Image.Image:
    """Real photographed wood shelf — graded warm, left daylight, soft phone DOF."""
    if not WOOD_SRC.exists():
        raise SystemExit(f"Missing wood texture {WOOD_SRC}")

    src = Image.open(WOOD_SRC).convert("RGB")
    # Cover 4:5 without tiling — slight overscan so grain/knots read at shelf scale
    scale = max(w / src.width, h / src.height) * 1.02
    nw, nh = int(src.width * scale), int(src.height * scale)
    src = src.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = max(0, (nw - w) // 2 - int(w * 0.04))  # bias left toward knot detail
    y0 = max(0, (nh - h) // 2 - int(h * 0.02))
    wood = src.crop((x0, y0, x0 + w, y0 + h))
    if wood.size != (w, h):
        wood = wood.resize((w, h), Image.Resampling.LANCZOS)

    arr = np.asarray(wood).astype(np.float32)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]

    # Lift + warm (pharmacy shelf in daylight)
    arr = arr * np.array([1.10, 1.04, 0.93], np.float32) + np.array([12, 10, 4], np.float32)
    # Mild contrast so knots/grain stay visible after DOF
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * 1.18
    # Soft left window light
    light_map = (1.09 - 0.15 * xx + 0.04 * (1.0 - yy))[..., None]
    arr = arr * light_map
    shade = _fbm(np.random.default_rng(7), h, w, octaves=3, base_blur=48.0)
    arr = arr * (0.95 + 0.10 * shade[..., None])
    wood = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # Phone DOF: softer wall behind box; shelf contact zone keeps readable grain/knot
    soft = wood.filter(ImageFilter.GaussianBlur(3.2))
    mild = wood.filter(ImageFilter.GaussianBlur(1.0))
    base = np.asarray(wood).astype(np.float32)
    mild_a = np.asarray(mild).astype(np.float32)
    soft_a = np.asarray(soft).astype(np.float32)
    depth = np.clip(0.62 - 0.50 * yy + 0.14 * np.abs(xx - 0.5), 0.05, 0.88)
    depth = _blur_field(depth, 32.0)[..., None]
    floor = np.clip((yy - 0.66) / 0.30, 0, 1)[..., None]
    mixed = soft_a * depth + mild_a * (1 - depth) * (1 - 0.72 * floor) + base * (1 - depth) * (0.72 * floor)
    return Image.fromarray(np.clip(mixed, 0, 255).astype(np.uint8), "RGB")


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


def product_layout(box: Image.Image) -> tuple[Image.Image, int, int, int, int, float]:
    """Fit full box with margin — never crop logo. Shared layout for lock mask."""
    margin = int(W * 0.07)
    max_w = W - margin * 2
    max_h = int(H * 0.72)
    scale = min(max_w / box.width, max_h / box.height)
    bw = max(1, int(box.width * scale))
    bh = max(1, int(box.height * scale))
    box = box.resize((bw, bh), Image.Resampling.LANCZOS)
    bx = (W - bw) // 2
    by = int(H * 0.14)  # leave wood shelf visible below
    return box, bx, by, bw, bh, scale


def compose(lock_product: Path | None = None) -> Image.Image:
    src = Image.open(SRC).convert("RGB")
    box = cutout_box(src)
    box, bx, by, bw, bh, scale = product_layout(box)

    wood = make_wood(W, H)
    scene = wood.convert("RGBA")

    # Soft natural contact shadow under box on shelf (warmer, more diffuse)
    sh = Image.new("RGBA", (bw + 100, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse((24, 28, bw + 66, 88), fill=(48, 34, 22, 95))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    scene.alpha_composite(sh, (bx - 28, by + bh - 36))
    sh2 = sh.filter(ImageFilter.GaussianBlur(16))
    sh2.putalpha(sh2.split()[-1].point(lambda p: int(p * 0.38)))
    scene.alpha_composite(sh2, (bx - 10, by + bh - 22))
    # tighter contact line under the front edge
    sh3 = Image.new("RGBA", (bw + 40, 48), (0, 0, 0, 0))
    ImageDraw.Draw(sh3).ellipse((8, 10, bw + 28, 40), fill=(35, 25, 16, 70))
    sh3 = sh3.filter(ImageFilter.GaussianBlur(8))
    scene.alpha_composite(sh3, (bx - 8, by + bh - 14))

    # Slight warm daylight from left on box (preserve pixels, gentle grade only)
    box_rgb = np.asarray(box.convert("RGBA")).astype(np.float32)
    xx = np.linspace(1.04, 0.96, box_rgb.shape[1], dtype=np.float32)[None, :, None]
    box_rgb[..., :3] = np.clip(box_rgb[..., :3] * xx, 0, 255)
    box = Image.fromarray(box_rgb.astype(np.uint8), "RGBA")
    scene.alpha_composite(box, (bx, by))

    # Sticker — top-right of box face, clear of KIRKLAND / yellow compare / 6-month seal
    sticker = sticker_with_shadow(make_sticker(scale=bw / 900.0), angle=2.7)
    sx = bx + int(bw * 0.70)
    sy = by + int(bh * 0.05)
    sx = min(sx, bx + bw - sticker.width - int(bw * 0.03))
    sy = max(by + int(bh * 0.03), min(sy, by + int(bh * 0.14)))
    scene.alpha_composite(sticker, (sx, sy))

    out = scene.convert("RGB")
    out = ImageEnhance.Color(out).enhance(1.03)
    out = ImageEnhance.Contrast(out).enhance(1.02)
    g = np.random.default_rng(5).normal(0, 1.3, (H, W, 1)).astype(np.float32)
    out = Image.fromarray(np.clip(np.asarray(out).astype(np.float32) + g, 0, 255).astype(np.uint8), "RGB")

    # Background-only polish: hard-lock approved box + sticker core pixels
    if lock_product and lock_product.exists():
        locked = Image.open(lock_product).convert("RGB").resize((W, H), Image.Resampling.NEAREST)
        ba = box.split()[-1]
        sa = sticker.split()[-1]
        full = Image.new("L", (W, H), 0)
        full.paste(ba, (bx, by))
        stick_layer = Image.new("L", (W, H), 0)
        stick_layer.paste(sa, (sx, sy))
        m_arr = np.maximum(np.asarray(full), np.asarray(stick_layer)).astype(np.float32) / 255.0
        # Hard core only — edges keep fresh composite so new wood meets cleanly
        a = (m_arr > 0.88).astype(np.float32)[..., None]
        merged = np.asarray(out).astype(np.float32) * (1 - a) + np.asarray(locked).astype(np.float32) * a
        out = Image.fromarray(np.clip(merged, 0, 255).astype(np.uint8), "RGB")
    return out


def main() -> None:
    for p in (ASSETS, WORK, EXPORTS, SOCIAL, ART):
        p.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        raise SystemExit(f"Missing {SRC}")

    # Lock product from the previously approved still (box + sticker unchanged)
    lock = PRODUCT_LOCK if PRODUCT_LOCK.exists() else None
    img = compose(lock_product=lock)
    names = [
        WORK / "feed_4x5.jpg",
        OUT / "MinoxShop_kirkland_price_sticker.jpg",
        EXPORTS / "MinoxShop_kirkland_price_sticker.jpg",
        SOCIAL / "kirkland_price_sticker.jpg",
        ART / "MinoxShop_kirkland_price_sticker.jpg",
        ART / "DOWNLOAD_kirkland_price_sticker.jpg",
        ART / "kirkland_price_sticker_qa.jpg",
        ART / "kirkland_sticker.jpg",
    ]
    for p in names:
        # Baseline JPEG loads reliably on mobile long-press save
        img.save(p, "JPEG", quality=95, optimize=True, progressive=False)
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
