#!/usr/bin/env python3
"""MinoxShop Facebook cover — post-sale evergreen (no November/BF).

1640×624 (FB retina cover). Brand-first, product on the right, navy atmosphere.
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
    # soft left spotlight
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.exp(-((xx - W * 0.28) ** 2) / (2 * (W * 0.35) ** 2) - ((yy - H * 0.45) ** 2) / (2 * (H * 0.55) ** 2))
    for c in range(3):
        arr[:, :, c] += spot * (18 if c == 2 else 12)
    # subtle hex-ish grain via noise
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 3.2, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    # vignette
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    for i in range(140):
        a = int(160 * (i / 140) ** 1.4)
        vd.rectangle([i, i, W - 1 - i, H - 1 - i], outline=a)
    vig = vig.filter(ImageFilter.GaussianBlur(28))
    base = im.convert("RGBA")
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark.putalpha(vig)
    return Image.alpha_composite(base, dark).convert("RGB")


def place_products(canvas: Image.Image) -> None:
    cans = Image.open(ASSETS / "members-mark-foam-4cans_cut.png").convert("RGBA")
    # Fit into right safe area
    target_h = int(H * 0.92)
    scale = target_h / cans.height
    nw, nh = int(cans.width * scale), int(cans.height * scale)
    cans = cans.resize((nw, nh), Image.Resampling.LANCZOS)
    # soft shadow
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = cans.split()[-1].point(lambda a: int(a * 0.45))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    sx = W - nw - 36 + 10
    sy = (H - nh) // 2 + 18
    shadow.paste((0, 0, 0, 255), (sx, sy), sh)
    base = canvas.convert("RGBA")
    base = Image.alpha_composite(base, shadow)
    x = W - nw - 48
    y = (H - nh) // 2 + 8
    base.alpha_composite(cans, (x, y))
    canvas.paste(base.convert("RGB"))


def draw_centered_line(draw, y, text, fnt, fill, *, x_center: float = 0.30) -> None:
    tw, th = measure(text, fnt)
    x = int(W * x_center - tw / 2)
    # soft dark plate for readability
    pad_x, pad_y = 18, 10
    draw.rounded_rectangle(
        [x - pad_x, y - pad_y, x + tw + pad_x, y + th + pad_y],
        radius=14,
        fill=(6, 12, 26, 150),
    )
    draw.text((x, y), text, font=fnt, fill=fill)


def build() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    canvas = gradient_bg().convert("RGBA")
    # gold hairline accent under brand zone
    accent = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ad = ImageDraw.Draw(accent)
    ad.rectangle([int(W * 0.08), int(H * 0.58), int(W * 0.42), int(H * 0.58) + 2], fill=(*GOLD, 180))
    canvas = Image.alpha_composite(canvas, accent)

    # products first so text sits cleanly if overlap
    rgb = canvas.convert("RGB")
    place_products(rgb)
    canvas = rgb.convert("RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Logo
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    logo_h = 78
    logo = logo.resize((int(logo.width * logo_h / logo.height), logo_h), Image.Resampling.LANCZOS)
    lx = int(W * 0.08)
    ly = int(H * 0.14)
    canvas.alpha_composite(logo, (lx, ly))

    # Brand wordmark (EN) — hero signal
    f_brand = font(FONT_EN_B, 64)
    brand = "MinoxShop"
    bx = lx
    by = ly + logo_h + 18
    # no plate — gold direct on navy
    draw.text((bx + 2, by + 2), brand, font=f_brand, fill=(0, 0, 0, 120))
    draw.text((bx, by), brand, font=f_brand, fill=GOLD)

    # Hebrew lines — evergreen, no sale
    f_he1 = font(FONT_HE_B, 40)
    f_he2 = font(FONT_HE, 30)
    line1 = rtl("מינוקסידיל מקורי מארה״ב")
    # Noto Sans Hebrew tofu's U+00B7 middot — split + draw separator in Arimo
    left2 = rtl("משלוח עד הבית")
    right2 = rtl("לגברים ולנשים")
    y1 = by + 78
    tw1, th1 = measure(line1, f_he1)
    tw_l2, th_l2 = measure(left2, f_he2)
    tw_r2, th_r2 = measure(right2, f_he2)
    f_sep = font(FONT_EN_B, 28)
    sep = "  |  "
    tw_sep, th_sep = measure(sep, f_sep)
    tw2 = tw_l2 + tw_sep + tw_r2
    th2 = max(th_l2, th_r2, th_sep)

    pad_x, pad_y = 16, 8
    draw.rounded_rectangle(
        [bx - 8, y1 - pad_y, bx + tw1 + pad_x, y1 + th1 + pad_y],
        radius=12,
        fill=(6, 12, 26, 140),
    )
    draw.text((bx, y1), line1, font=f_he1, fill=IVORY)

    y2 = y1 + th1 + 22
    draw.rounded_rectangle(
        [bx - 8, y2 - pad_y, bx + tw2 + pad_x, y2 + th2 + pad_y],
        radius=12,
        fill=(6, 12, 26, 140),
    )
    # RTL read order (right→left): משלוח עד הבית | לגברים ולנשים
    # So LTR paint order: לגברים ולנשים | משלוח עד הבית
    x = bx
    draw.text((x, y2), right2, font=f_he2, fill=MUTED)
    x += tw_r2
    sy = y2 + max(0, (th2 - th_sep) // 2)
    draw.text((x, sy), sep, font=f_sep, fill=GOLD)
    x += tw_sep
    draw.text((x, y2), left2, font=f_he2, fill=MUTED)

    out = canvas.convert("RGB")
    out = ImageEnhance.Contrast(out).enhance(1.06)
    out = ImageEnhance.Color(out).enhance(1.05)

    path = OUT_DIR / "minoxshop-facebook-cover.jpg"
    path_social = SOCIAL / "minoxshop-facebook-cover.jpg"
    path_dl = ART / "DOWNLOAD_minoxshop_facebook_cover.jpg"
    for p in (path, path_social, path_dl):
        out.save(p, quality=93, optimize=True)
        print("wrote", p, out.size)
    return path


if __name__ == "__main__":
    build()
