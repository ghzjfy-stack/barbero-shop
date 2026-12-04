#!/usr/bin/env python3
"""MinoxShop Facebook cover — post-sale evergreen, mobile-safe.

1640×624. Content stays in the upper/center band; bottom-center left clear
for the profile avatar that Facebook overlays on mobile.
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

NAVY = (8, 16, 34)
NAVY2 = (14, 28, 55)
GOLD = (232, 196, 110)
IVORY = (245, 242, 235)
MUTED = (180, 190, 210)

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


def gradient_bg() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for y in range(H):
        t = y / max(1, H - 1)
        for c in range(3):
            arr[y, :, c] = NAVY[c] * (1 - t) + NAVY2[c] * t
    yy, xx = np.mgrid[0:H, 0:W]
    # Center-top spotlight (safe zone), not far left
    spot = np.exp(
        -((xx - W * 0.50) ** 2) / (2 * (W * 0.32) ** 2)
        - ((yy - H * 0.32) ** 2) / (2 * (H * 0.40) ** 2)
    )
    for c in range(3):
        arr[:, :, c] += spot * (16 if c == 2 else 11)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 3.0, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    for i in range(120):
        a = int(150 * (i / 120) ** 1.35)
        vd.rectangle([i, i, W - 1 - i, H - 1 - i], outline=a)
    vig = vig.filter(ImageFilter.GaussianBlur(26))
    base = im.convert("RGBA")
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark.putalpha(vig)
    return Image.alpha_composite(base, dark).convert("RGB")


def place_products(canvas: Image.Image) -> None:
    """Two-can crop, upper-right of safe zone — inset from edges, above avatar."""
    cans = Image.open(ASSETS / "members-mark-foam-4cans_cut.png").convert("RGBA")
    # Keep right half of the 4-pack (≈2 cans) so it fits mobile crop
    cw, ch = cans.size
    cans = cans.crop((int(cw * 0.42), 0, cw, ch))
    target_h = int(H * 0.70)
    scale = target_h / cans.height
    nw, nh = int(cans.width * scale), int(cans.height * scale)
    cans = cans.resize((nw, nh), Image.Resampling.LANCZOS)

    # Place in upper-right safe band (avoid far edge + bottom avatar)
    x = int(W * 0.58)
    y = int(H * 0.06)
    # clamp so we don't spill past ~88% width
    if x + nw > int(W * 0.90):
        x = int(W * 0.90) - nw

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = cans.split()[-1].point(lambda a: int(a * 0.40))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    shadow.paste((0, 0, 0, 255), (x + 8, y + 12), sh)

    base = canvas.convert("RGBA")
    base = Image.alpha_composite(base, shadow)
    base.alpha_composite(cans, (x, y))
    canvas.paste(base.convert("RGB"))


def plate(draw: ImageDraw.ImageDraw, x: int, y: int, tw: int, th: int) -> None:
    pad_x, pad_y = 18, 9
    draw.rounded_rectangle(
        [x - pad_x, y - pad_y, x + tw + pad_x, y + th + pad_y],
        radius=12,
        fill=(6, 12, 26, 155),
    )


def build() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    canvas = gradient_bg().convert("RGBA")
    rgb = canvas.convert("RGB")
    place_products(rgb)
    canvas = rgb.convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # —— Text block in upper-center-left safe zone (not edge) ——
    # Safe horizontal roughly 18%–55%; vertical top ~8%–48%
    block_left = int(W * 0.18)

    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    logo_h = 64
    logo = logo.resize((int(logo.width * logo_h / logo.height), logo_h), Image.Resampling.LANCZOS)
    lx, ly = block_left, int(H * 0.07)
    canvas.alpha_composite(logo, (lx, ly))

    f_brand = font(FONT_EN_B, 56)
    brand = "MinoxShop"
    bx, by = lx, ly + logo_h + 10
    draw.text((bx + 2, by + 2), brand, font=f_brand, fill=(0, 0, 0, 110))
    draw.text((bx, by), brand, font=f_brand, fill=GOLD)

    # gold rule under brand
    tw_b, _ = measure(brand, f_brand)
    rule_y = by + 64
    draw.rectangle([bx, rule_y, bx + min(tw_b, int(W * 0.28)), rule_y + 2], fill=(*GOLD, 190))

    f_he1 = font(FONT_HE_B, 36)
    f_he2 = font(FONT_HE, 28)
    f_sep = font(FONT_EN_B, 26)

    line1 = rtl("מינוקסידיל מקורי מארה״ב")
    left2 = rtl("משלוח עד הבית")
    right2 = rtl("לגברים ולנשים")
    sep = "  |  "

    tw1, th1 = measure(line1, f_he1)
    tw_l2, th_l2 = measure(left2, f_he2)
    tw_r2, th_r2 = measure(right2, f_he2)
    tw_sep, th_sep = measure(sep, f_sep)
    tw2 = tw_r2 + tw_sep + tw_l2
    th2 = max(th_l2, th_r2, th_sep)

    y1 = rule_y + 18
    plate(draw, bx, y1, tw1, th1)
    draw.text((bx, y1), line1, font=f_he1, fill=IVORY)

    y2 = y1 + th1 + 18
    plate(draw, bx, y2, tw2, th2)
    # LTR paint for RTL read: לגברים | משלוח
    x = bx
    draw.text((x, y2), right2, font=f_he2, fill=MUTED)
    x += tw_r2
    sy = y2 + max(0, (th2 - th_sep) // 2)
    draw.text((x, sy), sep, font=f_sep, fill=GOLD)
    x += tw_sep
    draw.text((x, y2), left2, font=f_he2, fill=MUTED)

    out = canvas.convert("RGB")
    out = ImageEnhance.Contrast(out).enhance(1.05)
    out = ImageEnhance.Color(out).enhance(1.04)

    # QA overlays (saved separately): mobile crop + avatar hole
    qa = out.copy()
    q = ImageDraw.Draw(qa, "RGBA")
    # approx mobile visible band
    q.rectangle([int(W * 0.12), 0, int(W * 0.88), H], outline=(0, 255, 120, 180), width=3)
    # avatar overlap zone (center-bottom)
    ax, ay, ar = W // 2, int(H * 0.92), int(H * 0.38)
    q.ellipse([ax - ar, ay - ar, ax + ar, ay + ar], outline=(255, 80, 80, 200), width=3)

    path = OUT_DIR / "minoxshop-facebook-cover.jpg"
    path_social = SOCIAL / "minoxshop-facebook-cover.jpg"
    path_dl = ART / "DOWNLOAD_minoxshop_facebook_cover.jpg"
    path_qa = ART / "fb_cover_mobile_safe_guide.jpg"
    for p in (path, path_social, path_dl):
        out.save(p, quality=93, optimize=True)
        print("wrote", p, out.size)
    qa.save(path_qa, quality=90)
    print("wrote", path_qa)
    return path


if __name__ == "__main__":
    build()
