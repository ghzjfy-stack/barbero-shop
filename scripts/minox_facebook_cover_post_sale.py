#!/usr/bin/env python3
"""MinoxShop Facebook cover — blended product photo (no cutout halo).

Full-bleed navy. Product JPG soft-masked into the right. Text left.
Sized so FB pan/crop still keeps a readable cluster.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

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
        -((xx - W * 0.42) ** 2) / (2 * (W * 0.30) ** 2)
        - ((yy - H * 0.35) ** 2) / (2 * (H * 0.40) ** 2)
    )
    for c in range(3):
        arr[:, :, c] += spot * 10
    rng = np.random.default_rng(3)
    arr = np.clip(arr + rng.normal(0, 2.2, (H, W, 1)), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def blend_product(base: Image.Image) -> Image.Image:
    """Place navy-keyed product; gentle left/bottom fade only."""
    prod = Image.open(ASSETS / "members-mark-foam-4cans_navy.jpg").convert("RGB")
    pw, ph = prod.size
    prod = prod.crop((int(pw * 0.05), int(ph * 0.02), int(pw * 0.76), int(ph * 0.98)))
    target_h = int(H * 0.70)
    scale = target_h / prod.height
    prod = prod.resize((int(prod.width * scale), target_h), Image.Resampling.LANCZOS)

    mw, mh = prod.size
    m = np.full((mh, mw), 255.0, dtype=np.float32)
    fade_w = int(mw * 0.14)
    for x in range(fade_w):
        m[:, x] *= (x / max(1, fade_w)) ** 1.15
    fade_h = int(mh * 0.20)
    for i in range(fade_h):
        y = mh - fade_h + i
        m[y, :] *= 1 - (i / fade_h) ** 1.05
    mask = Image.fromarray(np.clip(m, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(5))

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = W - mw - int(W * 0.05)
    py = int(H * 0.08)
    layer.paste(prod, (px, py))
    la = np.array(layer)
    la[py : py + mh, px : px + mw, 3] = np.array(mask)
    layer = Image.fromarray(la, "RGBA")
    return Image.alpha_composite(base.convert("RGBA"), layer)


def build() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    canvas = blend_product(navy_bg())
    draw = ImageDraw.Draw(canvas, "RGBA")

    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    logo_h = 56
    logo = logo.resize((int(logo.width * logo_h / logo.height), logo_h), Image.Resampling.LANCZOS)

    f_brand = font(FONT_EN_B, 54)
    f_he1 = font(FONT_HE_B, 36)
    f_he2 = font(FONT_HE, 26)
    f_sep = font(FONT_EN_B, 24)

    brand = "MinoxShop"
    line1 = rtl("מינוקסידיל מקורי מארה״ב")
    a = rtl("לגברים ולנשים")
    b = rtl("משלוח עד הבית")
    sep = " | "

    lx = int(W * 0.14)
    ly = int(H * 0.12)
    canvas.alpha_composite(logo, (lx, ly))
    draw = ImageDraw.Draw(canvas, "RGBA")

    by = ly + logo.height + 10
    draw.text((lx + 2, by + 2), brand, font=f_brand, fill=(0, 0, 0, 110))
    draw.text((lx, by), brand, font=f_brand, fill=GOLD)
    tw_b, th_b = measure(brand, f_brand)
    draw.rectangle([lx, by + th_b + 7, lx + int(tw_b * 0.7), by + th_b + 9], fill=(*GOLD, 200))

    y1 = by + th_b + 20
    tw1, th1 = measure(line1, f_he1)
    draw.rounded_rectangle([lx - 8, y1 - 8, lx + tw1 + 16, y1 + th1 + 8], radius=12, fill=(6, 12, 26, 160))
    draw.text((lx, y1), line1, font=f_he1, fill=IVORY)

    tw_a, th_a = measure(a, f_he2)
    tw_b2, th_b2 = measure(b, f_he2)
    tw_sep, th_sep = measure(sep, f_sep)
    tw2 = tw_a + tw_sep + tw_b2
    th2 = max(th_a, th_b2, th_sep)
    y2 = y1 + th1 + 14
    draw.rounded_rectangle([lx - 8, y2 - 7, lx + tw2 + 16, y2 + th2 + 7], radius=12, fill=(6, 12, 26, 150))
    x = lx
    draw.text((x, y2), a, font=f_he2, fill=MUTED)
    x += tw_a
    draw.text((x, y2 + max(0, (th2 - th_sep) // 2)), sep, font=f_sep, fill=GOLD)
    x += tw_sep
    draw.text((x, y2), b, font=f_he2, fill=MUTED)

    out = ImageEnhance.Contrast(canvas.convert("RGB")).enhance(1.05)

    mobile = out.crop((int(W * 0.10), 0, int(W * 0.90), H)).resize((1080, 624), Image.Resampling.LANCZOS)
    mob = mobile.convert("RGBA")
    circ = Image.new("RGBA", mob.size, (0, 0, 0, 0))
    ImageDraw.Draw(circ).ellipse([540 - 190, 440, 540 + 190, 820], fill=(250, 250, 250, 255))
    Image.alpha_composite(mob, circ).convert("RGB").save(ART / "fb_cover_mobile_preview.jpg", quality=92)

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
