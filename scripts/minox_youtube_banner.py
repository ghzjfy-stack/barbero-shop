#!/usr/bin/env python3
"""MinoxShop YouTube channel banner — profile-matched, safe-zone first.

Canvas: 2560×1440 (YouTube).
Safe area (all devices): 1546×423 centered — ALL critical content lives here.
Emerald marble + gold language matches the malachite profile logo.
"""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from rembg import remove
from scipy import ndimage

# YouTube banner
W, H = 2560, 1440
SAFE_W, SAFE_H = 1546, 423
SAFE_L = (W - SAFE_W) // 2  # 507
SAFE_T = (H - SAFE_H) // 2  # 508
SAFE_R = SAFE_L + SAFE_W
SAFE_B = SAFE_T + SAFE_H

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "branding" / "youtube" / "assets"
OUT_DIR = ROOT / "branding" / "youtube"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

EMERALD = (18, 42, 36)
EMERALD2 = (28, 58, 48)
EMERALD3 = (12, 32, 28)
GOLD = (212, 175, 95)
GOLD_SOFT = (196, 158, 88)
IVORY = (245, 242, 232)
MUTED = (200, 210, 198)
FIELD = EMERALD

FONT_HE_B = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
FONT_HE = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"
FONT_EN_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def rtl(s: str) -> str:
    return "\u200f" + s


def marble_bg() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for y in range(H):
        t = y / max(1, H - 1)
        for c in range(3):
            arr[y, :, c] = EMERALD[c] * (1 - t) + EMERALD2[c] * t
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.exp(
        -((xx - W * 0.50) ** 2) / (2 * (W * 0.22) ** 2)
        - ((yy - H * 0.50) ** 2) / (2 * (H * 0.18) ** 2)
    )
    for c in range(3):
        arr[:, :, c] += spot * 16
    rng = np.random.default_rng(7)
    base_noise = rng.normal(0, 1.0, (H, W))
    vein = ndimage.gaussian_filter(base_noise, 14)
    vein2 = ndimage.gaussian_filter(rng.normal(0, 1.0, (H, W)), 36)
    veins = np.sin((xx * 0.008 + yy * 0.022) + vein * 1.6) * 5.5 + vein2 * 4.5
    gold_vein = np.clip(np.sin((xx * 0.014 - yy * 0.028) + vein2) * 3.2, 0, None)
    arr[:, :, 0] += veins * 0.55 + gold_vein * 2.0
    arr[:, :, 1] += veins * 1.05 + gold_vein * 1.3
    arr[:, :, 2] += veins * 0.65 + gold_vein * 0.35
    # Slight vignette outside safe band (keeps focus on center)
    vignette = 1 - 0.22 * (
        ((xx - W / 2) / (W * 0.55)) ** 2 + ((yy - H / 2) / (H * 0.45)) ** 2
    )
    arr *= np.clip(vignette, 0.75, 1.0)[:, :, None]
    arr = np.clip(arr + rng.normal(0, 1.0, (H, W, 1)), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def studio_bg_mask(orig: np.ndarray) -> np.ndarray:
    wh = orig.mean(axis=2)
    chroma = orig.max(axis=2) - orig.min(axis=2)
    pure = (orig[:, :, 0] > 250) & (orig[:, :, 1] > 250) & (orig[:, :, 2] > 250)
    lab, _ = ndimage.label(pure)
    border = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1])
    border.discard(0)
    bg = np.isin(lab, list(border))
    near_white = (wh > 225) & (chroma < 25)
    for _ in range(12):
        grow = ndimage.binary_dilation(bg, iterations=1) & near_white & ~bg
        if not grow.any():
            break
        bg |= grow
    return bg


def cutout_cans() -> Image.Image:
    src = ASSETS / "members-mark-foam-4cans.jpg"
    rgba_cache = ASSETS / "members-mark-foam-4cans_rgba.png"
    orig = np.array(Image.open(src).convert("RGB")).astype(np.float32)

    if rgba_cache.exists():
        rgba = Image.open(rgba_cache).convert("RGBA")
        al = np.array(rgba)[:, :, 3].astype(np.float32) / 255.0
    else:
        cut = remove(src.read_bytes(), post_process_mask=True, decontaminate=True)
        rgba = (
            Image.open(io.BytesIO(cut)).convert("RGBA")
            if isinstance(cut, (bytes, bytearray))
            else cut.convert("RGBA")
        )
        al = np.array(rgba)[:, :, 3].astype(np.float32) / 255.0

    wh = orig.mean(axis=2)
    soft = al.copy()
    soft[studio_bg_mask(orig)] = 0.0
    eroded = ndimage.binary_erosion(soft > 0.5, iterations=2)
    edge = (soft > 0.05) & ~eroded
    soft = np.where(edge & (wh > 200), soft * 0.04, soft)
    soft = ndimage.gaussian_filter(soft, 0.7)

    rgb = orig.copy()
    band = (soft > 0.05) & (soft < 0.85)
    strength = np.clip((wh - 190) / 65.0, 0, 1) * (1.0 - soft)
    for i, v in enumerate(FIELD):
        rgb[:, :, i] = np.where(
            band, rgb[:, :, i] * (1 - strength) + v * strength, rgb[:, :, i]
        )

    out = np.dstack(
        [np.clip(rgb, 0, 255).astype(np.uint8), np.clip(soft * 255, 0, 255).astype(np.uint8)]
    )
    img = Image.fromarray(out, "RGBA")
    img.save(ASSETS / "members-mark-foam-4cans_rgba.png")
    return img


def profile_badge(size: int = 72) -> Image.Image:
    logo = Image.open(ASSETS / "minox-profile-logo-800.png").convert("RGBA")
    a = np.array(logo)
    mask = ~((a[:, :, 0] > 245) & (a[:, :, 1] > 245) & (a[:, :, 2] > 245))
    ys, xs = np.where(mask)
    plaque = logo.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    pa = np.array(plaque)
    near_w = (pa[:, :, 0] > 245) & (pa[:, :, 1] > 245) & (pa[:, :, 2] > 245)
    pa[near_w, 3] = 0
    plaque = Image.fromarray(pa, "RGBA")
    h = size
    w = int(plaque.width * h / plaque.height)
    return plaque.resize((w, h), Image.Resampling.LANCZOS)


def blend_product(base: Image.Image, cans: Image.Image) -> Image.Image:
    """3 cans inside safe-zone right half."""
    pw, ph = cans.size
    cans = cans.crop((int(pw * 0.09), int(ph * 0.01), int(pw * 0.70), int(ph * 0.99)))
    # Fit within safe height with padding
    target_h = int(SAFE_H * 0.88)
    scale = target_h / cans.height
    cans = cans.resize((int(cans.width * scale), target_h), Image.Resampling.LANCZOS)
    mw, mh = cans.size

    # Right half of safe area — keep gap to text intentional but not huge
    px = SAFE_L + int(SAFE_W * 0.52)
    py = SAFE_T + (SAFE_H - mh) // 2
    if px + mw > SAFE_R - 24:
        px = SAFE_R - mw - 24

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(cans, (px, py))
    la = np.array(layer)
    alpha = la[:, :, 3].astype(np.float32) / 255.0
    ring = ndimage.gaussian_filter(alpha, 14)
    ring = np.clip(ring - alpha, 0, 1)
    glow = np.zeros((H, W, 4), dtype=np.uint8)
    glow[:, :, 0], glow[:, :, 1], glow[:, :, 2] = EMERALD3
    glow[:, :, 3] = np.clip(ring * 210, 0, 255).astype(np.uint8)

    m = la[:, :, 3].astype(np.float32)
    fade_w = int(mw * 0.10)
    for x in range(fade_w):
        m[py : py + mh, px + x] *= (x / max(1, fade_w)) ** 1.05
    la[:, :, 3] = np.clip(m, 0, 255).astype(np.uint8)

    out = Image.alpha_composite(base.convert("RGBA"), Image.fromarray(glow, "RGBA"))
    return Image.alpha_composite(out, Image.fromarray(la, "RGBA")), px


def build() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    cans = cutout_cans()
    canvas, prod_x = blend_product(marble_bg(), cans)

    badge = profile_badge(70)
    f_brand = font(FONT_EN_B, 64)
    f_he1 = font(FONT_HE_B, 40)
    f_he2 = font(FONT_HE, 28)
    f_url = font(FONT_EN_B, 26)
    f_sep = font(FONT_EN_B, 26)

    brand = "MinoxShop"
    line1 = rtl("מינוקסידיל מקורי מארה״ב")
    a = rtl("לגברים ולנשים")
    b = rtl("משלוח עד הבית")
    sep = " | "
    url = "minox-shop.co.il"

    # Text block — left of safe zone, vertically centered; closer to products
    lx = SAFE_L + 56
    # Measure block height to vertically center
    th_brand = measure(brand, f_brand)[1]
    th1 = measure(line1, f_he1)[1]
    th2 = max(measure(a, f_he2)[1], measure(b, f_he2)[1], measure(sep, f_sep)[1])
    th_url = measure(url, f_url)[1]
    block_h = badge.height + 12 + th_brand + 14 + th1 + 12 + th2 + 14 + th_url
    ly = SAFE_T + max(8, (SAFE_H - block_h) // 2)

    # Keep text from colliding with cans
    tw1 = measure(line1, f_he1)[0]
    tw2 = measure(a, f_he2)[0] + measure(sep, f_sep)[0] + measure(b, f_he2)[0]
    text_w = max(measure(brand, f_brand)[0], tw1, tw2, measure(url, f_url)[0]) + 20
    if lx + text_w > prod_x - 28:
        lx = max(SAFE_L + 24, prod_x - text_w - 28)

    canvas.alpha_composite(badge, (lx, ly))
    draw = ImageDraw.Draw(canvas, "RGBA")

    by = ly + badge.height + 10
    draw.text((lx + 2, by + 2), brand, font=f_brand, fill=(0, 0, 0, 130))
    draw.text((lx, by), brand, font=f_brand, fill=GOLD)
    tw_b, th_b = measure(brand, f_brand)
    draw.rectangle(
        [lx, by + th_b + 7, lx + int(tw_b * 0.65), by + th_b + 10],
        fill=(*GOLD_SOFT, 220),
    )

    y1 = by + th_b + 18
    tw1, th1 = measure(line1, f_he1)
    draw.rounded_rectangle(
        [lx - 8, y1 - 8, lx + tw1 + 16, y1 + th1 + 8],
        radius=12,
        fill=(8, 22, 18, 180),
    )
    draw.text((lx, y1), line1, font=f_he1, fill=IVORY)

    tw_a, th_a = measure(a, f_he2)
    tw_b2, th_b2 = measure(b, f_he2)
    tw_sep, th_sep = measure(sep, f_sep)
    tw2 = tw_a + tw_sep + tw_b2
    th2 = max(th_a, th_b2, th_sep)
    y2 = y1 + th1 + 12
    draw.rounded_rectangle(
        [lx - 8, y2 - 6, lx + tw2 + 16, y2 + th2 + 6],
        radius=12,
        fill=(8, 22, 18, 170),
    )
    x = lx
    draw.text((x, y2), a, font=f_he2, fill=MUTED)
    x += tw_a
    draw.text((x, y2 + max(0, (th2 - th_sep) // 2)), sep, font=f_sep, fill=GOLD)
    x += tw_sep
    draw.text((x, y2), b, font=f_he2, fill=MUTED)

    y3 = y2 + th2 + 14
    draw.text((lx + 1, y3 + 1), url, font=f_url, fill=(0, 0, 0, 100))
    draw.text((lx, y3), url, font=f_url, fill=GOLD_SOFT)

    out = ImageEnhance.Contrast(canvas.convert("RGB")).enhance(1.05)
    out = ImageEnhance.Color(out).enhance(1.04)

    # QA: safe-zone overlay + mobile crop simulation
    qa = out.copy()
    d = ImageDraw.Draw(qa)
    d.rectangle([SAFE_L, SAFE_T, SAFE_R, SAFE_B], outline=(255, 220, 120), width=4)
    d.text(
        (SAFE_L + 12, SAFE_T + 8),
        "SAFE ZONE 1546×423",
        font=font(FONT_EN_B, 28),
        fill=(255, 220, 120),
    )
    qa.resize((1280, 720)).save(ART / "yt_banner_safe_overlay.jpg", quality=90)

    # What mobile typically shows ≈ safe band
    mobile = out.crop((SAFE_L, SAFE_T, SAFE_R, SAFE_B)).resize((1546, 423), Image.Resampling.LANCZOS)
    mobile.save(ART / "yt_banner_mobile_safe.jpg", quality=92)

    # Desktop-ish wider crop for reference
    desk_l = int(W * 0.12)
    desk_r = int(W * 0.88)
    desk_t = int(H * 0.28)
    desk_b = int(H * 0.72)
    out.crop((desk_l, desk_t, desk_r, desk_b)).resize((1280, 400), Image.Resampling.LANCZOS).save(
        ART / "yt_banner_desktop_preview.jpg", quality=92
    )

    for p in (
        OUT_DIR / "minoxshop-youtube-banner.jpg",
        SOCIAL / "minoxshop-youtube-banner.jpg",
        ART / "DOWNLOAD_minoxshop_youtube_banner.jpg",
    ):
        # Keep under ~6MB YouTube limit — quality 90 is plenty at this size
        out.save(p, quality=90, optimize=True)
        print("wrote", p, "bytes", p.stat().st_size)

    return OUT_DIR / "minoxshop-youtube-banner.jpg"


if __name__ == "__main__":
    build()
