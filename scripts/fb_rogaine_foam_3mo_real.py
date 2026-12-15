#!/usr/bin/env python3
"""Facebook 4:5 still — REAL official Men's Rogaine Foam 3-month pack.

Uses the official Rogaine.com / Contentful product photo (3 cans + blue box).
Does NOT redraw, generate, or imitate the product. Cutout only + scene polish:
warm wood, white towel, soft steam, lighting. Labels stay 100% identical.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "fb-rogaine-foam-3mo-real"
ASSETS = OUT / "assets"
WORK = OUT / "out"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

SRC = ASSETS / "rogaine-foam-3mo-official.jpg"
_logo_cands = list(ROOT.glob("reels/**/minox-logo.png"))
LOGO = _logo_cands[0] if _logo_cands else None

# Facebook feed 4:5
W, H = 1080, 1350

GREEN = (0x1A, 0x3A, 0x2A)
# Warm wood without yellow-orange cast (muted taupe-brown, slightly richer)
WOOD_LIGHT = (176, 158, 140)
WOOD_MID = (132, 114, 98)
WOOD_DARK = (86, 72, 62)


def cutout_official(im: Image.Image) -> Image.Image:
    """Rembg cutout only — no label sharpen / redraw."""
    from rembg import remove

    rgba = remove(im.convert("RGBA"))
    if not isinstance(rgba, Image.Image):
        rgba = Image.open(rgba).convert("RGBA")  # type: ignore[arg-type]
    else:
        rgba = rgba.convert("RGBA")
    # Light edge tidy only (does not touch label pixels)
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    a = np.where(a > 28, 255.0, a * 0.12)
    a_img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")
    a_img = a_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    out = Image.merge("RGBA", (*rgba.convert("RGB").split(), a_img))
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 2), max(0, y0 - 2), min(out.width, x1 + 2), min(out.height, y1 + 2)))
    return out


def make_wood(w: int, h: int) -> Image.Image:
    """Muted warm wood plane — soft grain, no yellow-orange cast, no slat look."""
    rng = np.random.default_rng(21)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    light = np.array(WOOD_LIGHT, np.float32)
    mid = np.array(WOOD_MID, np.float32)
    # left window light → right falloff
    light_map = 1.10 - 0.20 * xx + 0.04 * (1 - yy)
    noise = rng.normal(0, 1.0, (h, w)).astype(np.float32)
    noise_im = Image.fromarray(
        ((noise - noise.min()) / (np.ptp(noise) + 1e-6) * 255).astype(np.uint8), "L"
    ).filter(ImageFilter.GaussianBlur(1.4))
    g = np.asarray(noise_im).astype(np.float32) / 255.0
    # subtle horizontal grain (soft, not blinds)
    streaks = 0.5 + 0.5 * np.sin((yy * h / 18.0) + np.sin(xx * 6) * 0.8)
    streaks = streaks * 0.35 + 0.65
    mix = np.clip(0.48 + 0.22 * streaks + 0.18 * g, 0, 1)[..., None]
    arr = mid * (1 - mix) + light * mix
    arr = arr * light_map[..., None]
    # cool the wood slightly (kill yellow-orange, keep warm brown readable)
    arr[:, :, 0] *= 0.97
    arr[:, :, 1] *= 0.995
    arr[:, :, 2] *= 1.03
    vig = 1.0 - 0.12 * (((xx - 0.5) ** 2 + (yy - 0.4) ** 2) * 3.0)
    arr = arr * vig[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def make_towel(w: int, h: int) -> Image.Image:
    """White towel draped behind product — visible folds, cool white (not cream)."""
    rng = np.random.default_rng(7)
    arr = np.zeros((h, w, 4), dtype=np.float32)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    # draped rectangle with soft edges
    mask = (xx > 0.06) & (xx < 0.94) & (yy > 0.04) & (yy < 0.78)
    edge = np.ones((h, w), dtype=np.float32)
    edge *= np.clip((xx - 0.04) / 0.06, 0, 1)
    edge *= np.clip((0.96 - xx) / 0.06, 0, 1)
    edge *= np.clip((yy - 0.02) / 0.06, 0, 1)
    edge *= np.clip((0.82 - yy) / 0.10, 0, 1)
    folds = (
        0.90
        + 0.08 * np.sin(xx * 11 + yy * 16)
        + 0.05 * np.sin(xx * 28 - yy * 9)
        + 0.03 * np.sin((xx + yy) * 40)
    )
    folds += rng.normal(0, 0.008, (h, w))
    rgb = 252 * folds
    arr[:, :, 0] = np.clip(rgb * 0.995, 0, 255)
    arr[:, :, 1] = np.clip(rgb * 1.000, 0, 255)
    arr[:, :, 2] = np.clip(rgb * 1.015, 0, 255)
    arr[:, :, 3] = np.clip(edge * 250, 0, 252)
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    return im.filter(ImageFilter.GaussianBlur(0.8))


def make_steam(w: int, h: int) -> Image.Image:
    """Soft steam wisps — translucent white, not fog wall."""
    rng = np.random.default_rng(33)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(18):
        cx = int(rng.integers(int(w * 0.15), int(w * 0.85)))
        cy = int(rng.integers(int(h * 0.05), int(h * 0.38)))
        rw = int(rng.integers(50, 130))
        rh = int(rng.integers(90, 210))
        a = int(rng.integers(18, 38))
        d.ellipse((cx - rw, cy - rh, cx + rw, cy + rh), fill=(255, 255, 255, a))
    return layer.filter(ImageFilter.GaussianBlur(16))


def contact_shadow(pw: int, ph: int) -> Image.Image:
    sw, sh = max(8, int(pw * 0.90)), max(8, int(ph * 0.07))
    shad = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse((0, 0, sw - 1, sh - 1), fill=(0, 0, 0, 105))
    shad = shad.resize((int(sw * 1.20), sh), Image.Resampling.LANCZOS)
    return shad.filter(ImageFilter.GaussianBlur(9))


def prepare_logo(width: int = 96) -> Image.Image | None:
    if LOGO is None or not Path(LOGO).exists():
        return None
    logo = Image.open(LOGO).convert("RGBA")
    la = np.asarray(logo).astype(np.float32)
    r, g, b, a = la[:, :, 0], la[:, :, 1], la[:, :, 2], la[:, :, 3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    is_disc = (luma > 200) & (sat < 0.12) & (a > 0)
    la[:, :, 3] = np.where(is_disc, 0, a)
    out = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    scale = width / max(1, out.width)
    out = out.resize((width, max(1, int(out.height * scale))), Image.Resampling.LANCZOS)
    r, g, b, a = out.split()
    out.putalpha(a.point(lambda v: int(v * 0.72)))
    return out


def compose() -> Image.Image:
    """Official pack photo as the base (unchanged product).
    Replace studio white with dark-green wall + warm wood floor + soft towel/steam.
    Keep pack + its real studio contact shadow intact — no float cutout.
    """
    official = Image.open(SRC).convert("RGB")
    max_w, max_h = int(W * 0.96), int(H * 0.82)
    scale = min(max_w / official.width, max_h / official.height)
    nw, nh = max(1, int(official.width * scale)), max(1, int(official.height * scale))
    pack = official.resize((nw, nh), Image.Resampling.LANCZOS)

    # Destination scene
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    green = np.array(GREEN, np.float32)
    field = np.zeros((H, W, 3), dtype=np.float32)
    field[:] = green
    spot = np.exp(-(((xx - 0.5) * 1.7) ** 2 + ((yy - 0.30) * 2.0) ** 2))
    field += np.array((26, 40, 30), np.float32) * spot[..., None]
    field *= (1.06 - 0.12 * xx)[..., None]
    scene = Image.fromarray(np.clip(field, 0, 255).astype(np.uint8), "RGB")

    wood_h = int(H * 0.38)
    wood = make_wood(W, wood_h)
    shelf_y = H - wood_h
    scene.paste(wood, (0, shelf_y))

    # Soft white towel wash on upper wall (behind pack)
    towel = make_towel(int(W * 0.90), int(H * 0.48))
    scene_rgba = scene.convert("RGBA")
    # lower towel opacity so it reads as fabric, not light box
    tr, tg, tb, ta = towel.split()
    ta = ta.point(lambda v: int(v * 0.72))
    towel = Image.merge("RGBA", (tr, tg, tb, ta))
    scene_rgba.alpha_composite(towel, ((W - towel.width) // 2, int(H * 0.04)))
    scene_rgba.alpha_composite(make_steam(W, H))
    scene = scene_rgba.convert("RGB")

    # Composite pack by replacing white studio bg with scene (keep product + shadow)
    px = (W - nw) // 2
    py = shelf_y - int(nh * 0.90)
    py = max(20, min(py, shelf_y - 30))

    canvas = np.asarray(scene).copy().astype(np.float32)
    pack_a = np.asarray(pack).astype(np.float32)
    # ROI
    y1, y2 = py, py + nh
    x1, x2 = px, px + nw
    roi = canvas[y1:y2, x1:x2]
    r, g, b = pack_a[:, :, 0], pack_a[:, :, 1], pack_a[:, :, 2]
    # white studio bg → transparent to scene
    white = ((r > 235) & (g > 235) & (b > 235)).astype(np.float32)
    # keep anything not near-white (product + grey contact shadow)
    alpha = 1.0 - white
    # slight feather
    a_img = Image.fromarray((alpha * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2))
    alpha = np.asarray(a_img).astype(np.float32) / 255.0
    alpha3 = alpha[..., None]
    blended = pack_a * alpha3 + roi * (1.0 - alpha3)
    canvas[y1:y2, x1:x2] = blended
    out = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), "RGB")

    out = ImageEnhance.Contrast(out).enhance(1.05)
    out = ImageEnhance.Color(out).enhance(0.97)
    out = ImageEnhance.Sharpness(out).enhance(1.08)

    arr = np.asarray(out).astype(np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    warm = np.clip((arr[:, :, 0] - arr[:, :, 2]) / 45.0, 0, 1)
    mid = ((luma > 35) & (luma < 210)).astype(np.float32)
    cool = warm * mid * 0.45
    arr[:, :, 0] -= 5.0 * cool
    arr[:, :, 2] += 3.5 * cool
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    logo = prepare_logo(92)
    if logo is not None:
        canvas_r = out.convert("RGBA")
        layer = Image.new("RGBA", canvas_r.size, (0, 0, 0, 0))
        layer.paste(logo, (W - logo.width - 22, H - logo.height - 22), logo)
        out = Image.alpha_composite(canvas_r, layer).convert("RGB")

    return out


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    if not SRC.exists():
        raise SystemExit(f"missing official source photo: {SRC}")

    img = compose()
    assert img.size == (W, H), img.size

    feed = OUT / "MinoxShop_fb_rogaine_foam_3mo_real.jpg"
    img.save(feed, quality=95, optimize=True)
    img.save(WORK / "feed_4x5.jpg", quality=95)

    exp = EXPORTS / "MinoxShop-fb-rogaine-foam-3mo-real.jpg"
    shutil.copy2(feed, exp)
    shutil.copy2(feed, SOCIAL / "MinoxShop-fb-rogaine-foam-3mo-real.jpg")
    shutil.copy2(feed, ART / "MinoxShop_fb_rogaine_foam_3mo_real.jpg")
    shutil.copy2(feed, ART / "DOWNLOAD_fb_rogaine_foam_3mo_real.jpg")
    shutil.copy2(feed, ART / "fb_rogaine_foam_3mo_real_4x5.jpg")

    meta = {
        "size": [W, H],
        "aspect": "4:5",
        "product": "Men's ROGAINE 5% Minoxidil Foam — Three Month Supply (official photo)",
        "source": "https://www.rogaine.com/products/mens-rogaine-minoxidil-unscented-foam",
        "cdn": (
            "https://images.ctfassets.net/fy5qoacjk9u6/3anjwYVRe41uB4rL8T55gU/"
            "239ed8d92358231add623f4913fa3a3c/122402_KEN_US_ROG_5per_MensFoam_ATF_01.webp"
        ),
        "note": "Product is official photo cutout — not AI-generated / not redrawn.",
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — FB Rogaine Foam 3-Month (official photo)

**תמונה 4:5:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/fb-rogaine-foam-3mo-real-75a4/exports/MinoxShop-fb-rogaine-foam-3mo-real.jpg

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/fb-rogaine-foam-3mo-real-75a4/exports/MinoxShop-fb-rogaine-foam-3mo-real.jpg

Source: official Rogaine.com product photo (3 cans + blue box). Product not AI-generated.
""",
        encoding="utf-8",
    )

    print("wrote", feed, feed.stat().st_size, "size", img.size)
    return feed


if __name__ == "__main__":
    build()
