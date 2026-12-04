#!/usr/bin/env python3
"""MinoxShop Facebook cover — post-sale evergreen.

Full-bleed textured navy. Cans cut out with rembg; studio-white gaps
grown from the border so cover grain shows between them. Soft place in
the center band so Facebook pan/crop can drag without chopping content.
"""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from rembg import remove
from scipy import ndimage

W, H = 1640, 624
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "branding" / "facebook" / "assets"
OUT_DIR = ROOT / "branding" / "facebook"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

NAVY = (10, 20, 40)
NAVY2 = (14, 28, 52)
GOLD = (232, 196, 110)
IVORY = (245, 242, 235)
MUTED = (190, 200, 216)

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


def navy_bg() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for y in range(H):
        t = y / max(1, H - 1)
        for c in range(3):
            arr[y, :, c] = NAVY[c] * (1 - t) + NAVY2[c] * t
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.exp(
        -((xx - W * 0.50) ** 2) / (2 * (W * 0.28) ** 2)
        - ((yy - H * 0.32) ** 2) / (2 * (H * 0.38) ** 2)
    )
    for c in range(3):
        arr[:, :, c] += spot * 9
    rng = np.random.default_rng(3)
    arr = np.clip(arr + rng.normal(0, 1.4, (H, W, 1)), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def studio_bg_mask(orig: np.ndarray) -> np.ndarray:
    """Border-connected white, grown through near-white (gaps), not into labels."""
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
    src_path = ASSETS / "members-mark-foam-4cans.jpg"
    orig = np.array(Image.open(src_path).convert("RGB")).astype(np.float32)
    cut = remove(src_path.read_bytes(), post_process_mask=True, decontaminate=True)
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
    soft = np.where(edge & (wh > 200), soft * 0.05, soft)
    soft = ndimage.gaussian_filter(soft, 0.55)

    rgb = orig.copy()
    band = (soft > 0.05) & (soft < 0.8)
    strength = np.clip((wh - 195) / 60.0, 0, 1) * (1.0 - soft)
    for i, v in enumerate(NAVY):
        rgb[:, :, i] = np.where(
            band, rgb[:, :, i] * (1 - strength) + v * strength, rgb[:, :, i]
        )

    out = np.dstack(
        [np.clip(rgb, 0, 255).astype(np.uint8), np.clip(soft * 255, 0, 255).astype(np.uint8)]
    )
    img = Image.fromarray(out, "RGBA")
    img.save(ASSETS / "members-mark-foam-4cans_rgba.png")
    bg = Image.new("RGBA", img.size, (*NAVY, 255))
    Image.alpha_composite(bg, img).convert("RGB").save(
        ASSETS / "members-mark-foam-4cans_navy.jpg", quality=95
    )
    return img


def blend_product(base: Image.Image, cans: Image.Image) -> Image.Image:
    pw, ph = cans.size
    cans = cans.crop((int(pw * 0.05), int(ph * 0.01), int(pw * 0.95), int(ph * 0.99)))
    target_h = int(H * 0.74)
    scale = target_h / cans.height
    cans = cans.resize((int(cans.width * scale), target_h), Image.Resampling.LANCZOS)
    mw, mh = cans.size

    px = int(W * 0.50)
    py = int(H * 0.03)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(cans, (px, py))

    la = np.array(layer)
    m = la[:, :, 3].astype(np.float32)
    fade_w = int(mw * 0.10)
    for x in range(fade_w):
        m[py : py + mh, px + x] *= (x / max(1, fade_w)) ** 1.05
    fade_h = int(mh * 0.12)
    for i in range(fade_h):
        y = py + mh - fade_h + i
        if 0 <= y < H:
            m[y, px : px + mw] *= 1 - (i / fade_h)
    la[:, :, 3] = np.clip(m, 0, 255).astype(np.uint8)
    return Image.alpha_composite(base.convert("RGBA"), Image.fromarray(la, "RGBA"))


def build() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    cans = cutout_cans()
    prev = Image.new("RGBA", cans.size, (*NAVY, 255))
    Image.alpha_composite(prev, cans).convert("RGB").resize((700, 700)).save(
        ART / "fb_navy_final_key.jpg", quality=92
    )

    canvas = blend_product(navy_bg(), cans)

    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    logo_h = 52
    logo = logo.resize((int(logo.width * logo_h / logo.height), logo_h), Image.Resampling.LANCZOS)

    f_brand = font(FONT_EN_B, 50)
    f_he1 = font(FONT_HE_B, 34)
    f_he2 = font(FONT_HE, 24)
    f_sep = font(FONT_EN_B, 22)

    brand = "MinoxShop"
    line1 = rtl("מינוקסידיל מקורי מארה״ב")
    a = rtl("לגברים ולנשים")
    b = rtl("משלוח עד הבית")
    sep = " | "

    lx = int(W * 0.18)
    ly = int(H * 0.14)
    canvas.alpha_composite(logo, (lx, ly))
    draw = ImageDraw.Draw(canvas, "RGBA")

    by = ly + logo.height + 10
    draw.text((lx + 2, by + 2), brand, font=f_brand, fill=(0, 0, 0, 110))
    draw.text((lx, by), brand, font=f_brand, fill=GOLD)
    tw_b, th_b = measure(brand, f_brand)
    draw.rectangle([lx, by + th_b + 7, lx + int(tw_b * 0.7), by + th_b + 9], fill=(*GOLD, 200))

    y1 = by + th_b + 18
    tw1, th1 = measure(line1, f_he1)
    draw.rounded_rectangle(
        [lx - 8, y1 - 8, lx + tw1 + 16, y1 + th1 + 8], radius=12, fill=(6, 12, 26, 160)
    )
    draw.text((lx, y1), line1, font=f_he1, fill=IVORY)

    tw_a, th_a = measure(a, f_he2)
    tw_b2, th_b2 = measure(b, f_he2)
    tw_sep, th_sep = measure(sep, f_sep)
    tw2 = tw_a + tw_sep + tw_b2
    th2 = max(th_a, th_b2, th_sep)
    y2 = y1 + th1 + 12
    draw.rounded_rectangle(
        [lx - 8, y2 - 7, lx + tw2 + 16, y2 + th2 + 7], radius=12, fill=(6, 12, 26, 150)
    )
    x = lx
    draw.text((x, y2), a, font=f_he2, fill=MUTED)
    x += tw_a
    draw.text((x, y2 + max(0, (th2 - th_sep) // 2)), sep, font=f_sep, fill=GOLD)
    x += tw_sep
    draw.text((x, y2), b, font=f_he2, fill=MUTED)

    out = ImageEnhance.Contrast(canvas.convert("RGB")).enhance(1.04)

    mobile = out.crop((int(W * 0.12), 0, int(W * 0.88), H)).resize(
        (1080, 624), Image.Resampling.LANCZOS
    )
    mob = mobile.convert("RGBA")
    circ = Image.new("RGBA", mob.size, (0, 0, 0, 0))
    ImageDraw.Draw(circ).ellipse([540 - 190, 440, 540 + 190, 820], fill=(250, 250, 250, 255))
    Image.alpha_composite(mob, circ).convert("RGB").save(ART / "fb_cover_mobile_preview.jpg", quality=92)

    out.crop((780, 0, 1500, 520)).save(ART / "fb_cover_product_crop.jpg", quality=92)
    out.resize((820, 312)).save(ART / "fb_cover_half.jpg", quality=90)

    for p in (
        OUT_DIR / "minoxshop-facebook-cover.jpg",
        SOCIAL / "minoxshop-facebook-cover.jpg",
        ART / "DOWNLOAD_minoxshop_facebook_cover.jpg",
    ):
        out.save(p, quality=93, optimize=True)
        print("wrote", p)
    return OUT_DIR / "minoxshop-facebook-cover.jpg"


if __name__ == "__main__":
    build()
