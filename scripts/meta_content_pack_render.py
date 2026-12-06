#!/usr/bin/env python3
"""Render MinoxShop Meta content-pack creatives (no product crop / no white-key)."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/social/meta-content-pack"
SRC_CANDIDATES = [
    Path("/tmp/minox-creatives"),
    ROOT / "reels/yt-foam-weeks-v20/assets",
    ROOT / "reels/yt-foam-weeks-v12/assets",
]
FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

NAVY = (10, 16, 28)
BONE = (244, 240, 232)
GOLD = (214, 178, 98)
YELLOW = (255, 214, 40)
INK = (12, 10, 8)


def find_src(name: str) -> Path:
    for base in SRC_CANDIDATES:
        p = base / name
        if p.exists():
            return p
    raise FileNotFoundError(name)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def measure(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont):
    bb = draw.textbbox((0, 0), text, font=fnt, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def center_text(draw, text, y, fnt, fill, width):
    tw, _th, bb = measure(draw, text, fnt)
    x = (width - tw) // 2 - bb[0]
    draw.text((x, y - bb[1] + 2), text, font=fnt, fill=(0, 0, 0), language="he")
    draw.text((x, y - bb[1]), text, font=fnt, fill=fill, language="he")


def navy_bg(width: int, height: int) -> Image.Image:
    arr = np.zeros((height, width, 3), np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:height, 0:width]
    r = ((xx - width * 0.5) / (width * 0.55)) ** 2 + (
        (yy - height * 0.42) / (height * 0.42)
    ) ** 2
    spot = np.clip(1 - r, 0, 1)[..., None] ** 1.4
    arr = arr + np.array([28, 48, 92], np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def make_product_plate(path: Path, plate_w: int, plate_h: int, pad_ratio: float = 0.14):
    """Full product plate — ImageOps.contain never crops; generous padding."""
    src = Image.open(path).convert("RGB")
    plate = Image.new("RGB", (plate_w, plate_h), (255, 255, 255))
    pad_x = int(plate_w * pad_ratio)
    pad_y = int(plate_h * pad_ratio)
    fitted = ImageOps.contain(
        src, (plate_w - 2 * pad_x, plate_h - 2 * pad_y), Image.Resampling.LANCZOS
    )
    px = (plate_w - fitted.width) // 2
    py = (plate_h - fitted.height) // 2
    plate.paste(fitted, (px, py))
    return plate


def place_product(canvas: Image.Image, path: Path, box):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    plate = make_product_plate(path, bw, bh, pad_ratio=0.14).convert("RGBA")
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, bw - 1, bh - 1], 28, fill=255)
    rounded = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    rounded.paste(plate, (0, 0))
    rounded.putalpha(mask)
    base = canvas.convert("RGBA")
    shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.rounded_rectangle([x0 + 8, y0 + 16, x1 + 4, y1 + 12], 28, fill=(0, 0, 0, 80))
    shade = shade.filter(ImageFilter.GaussianBlur(16))
    base = Image.alpha_composite(base, shade)
    base.alpha_composite(rounded, (x0, y0))
    return base.convert("RGB")


def save(im: Image.Image, name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / name, quality=95, optimize=True)
    print("ok", name)


def slide(top, product, bot, price=None, badge=None, name="x.jpg"):
    width = height = 1080
    im = navy_bg(width, height)
    d = ImageDraw.Draw(im)
    y = 40
    for i, ln in enumerate(top):
        center_text(d, ln, y, font(44 if i == 0 else 30), GOLD if i == 0 else BONE, width)
        y += 50
    if badge:
        tw, _th, bb = measure(d, badge, font(22))
        bx = (width - tw) // 2 - 14
        d.rounded_rectangle([bx, y, bx + tw + 28, y + 36], 11, fill=YELLOW)
        d.text((bx + 14 - bb[0], y + 7 - bb[1]), badge, font=font(22), fill=INK, language="he")
        y += 46
    top_y = y + 8
    bottom_reserve = 165 if price else (125 if bot else 90)
    bot_y = height - bottom_reserve
    im = place_product(im, product, (48, top_y, 1032, bot_y))
    d = ImageDraw.Draw(im)
    y = bot_y + 18
    for ln in bot:
        center_text(d, ln, y, font(28), BONE, width)
        y += 38
    if price:
        center_text(d, price, min(y + 4, 1008), font(60), GOLD, width)
    save(im, name)


def story(lines, product, price, name):
    width, height = 1080, 1920
    im = navy_bg(width, height)
    d = ImageDraw.Draw(im)
    center_text(d, "MinoxShop", 90, font(32), GOLD, width)
    y = 170
    for ln in lines:
        center_text(d, ln, y, font(50), BONE, width)
        y += 68
    im = place_product(im, product, (60, 380, 1020, 1480))
    d = ImageDraw.Draw(im)
    center_text(d, price, 1560, font(72), GOLD, width)
    center_text(d, "כתבו רוצה בוואטסאפ", 1680, font(34), BONE, width)
    save(im, name)


def main():
    men = find_src("product-main.png")
    women = find_src("product-main-women.png")
    kirk = find_src("kirkland2.png")
    try:
        men_alt = find_src("rogaine-foam-man-6cans.jpg")
    except FileNotFoundError:
        men_alt = men

    slide(
        ["למי זה מתאים?"],
        men,
        ["לגברים · פעמיים ביום · 3 חודשים"],
        "₪400",
        name="carousel_A1_men.jpg",
    )
    slide(
        ["למי זה מתאים?"],
        women,
        ["לנשים · פעם ביום · 4 חודשים"],
        "₪400",
        name="carousel_A2_women.jpg",
    )
    slide(
        ["אותו מחיר. שגרה אחרת."],
        men,
        ["Rogaine מקורי מארה״ב", "משלוח עד הבית עם שליח"],
        badge="בחרו סט",
        name="carousel_A3_cta.jpg",
    )
    slide(
        ["מארז בסיסי"],
        men,
        ["3 חודשים · לגברים"],
        "₪400",
        name="carousel_B1_single.jpg",
    )
    slide(
        ["מארז כפול"],
        men_alt,
        ["6 חודשים · חיסכון"],
        "₪758",
        "משתלם יותר",
        name="carousel_B2_double.jpg",
    )
    slide(
        ["מארז שנתי"],
        men,
        ["12 חודשים · הכי משתלם"],
        "₪1,450",
        name="carousel_B3_year.jpg",
    )
    slide(
        ["מתחילים ב־₪400"],
        men,
        ["הקישור בביו · כתבו רוצה"],
        badge="MinoxShop",
        name="carousel_B4_cta.jpg",
    )
    slide(
        ["רואה את הקרקפת?"],
        men,
        ["זה לא נעלם לבד", "סט מינוקסידיל 5% בקצף"],
        "₪400",
        "לגברים",
        name="static_ad_men.jpg",
    )
    slide(
        ["שיער שנראה דק יותר?"],
        women,
        ["שגרה פשוטה · פעם ביום", "Rogaine לנשים"],
        "₪400",
        "לנשים",
        name="static_ad_women.jpg",
    )
    slide(
        ["מקורי מארה״ב"],
        kirk,
        ["מותגים מוכרים · מחיר ברור", "משלוח עם שליח לישראל"],
        badge="MinoxShop",
        name="static_ad_trust.jpg",
    )
    story(["לגברים", "פעמיים ביום"], men, "₪400", "story_men.jpg")
    story(["לנשים", "פעם ביום"], women, "₪400", "story_women.jpg")

    # Sellers carousel (site: rogaine-double-man = נמכר ביותר)
    # Prefer live HQ assets under /tmp/minox-creatives-hq when present.
    hq = Path("/tmp/minox-creatives-hq")
    men_hq = hq / "product-main.png" if (hq / "product-main.png").exists() else men
    women_hq = (
        hq / "product-main-women.png" if (hq / "product-main-women.png").exists() else women
    )
    men6 = hq / "rogaine-foam-man-6cans.jpg"
    if not men6.exists():
        men6 = men_alt
    slide(
        ["רואה את הקרקפת?"],
        men_hq,
        ["זה לא נעלם לבד", "סט Rogaine מקורי לגברים"],
        "₪400",
        "מארז בסיסי · 3 חודשים",
        name="carousel_S1_men.jpg",
    )
    slide(
        ["הכי נמכר אצלנו"],
        men6,
        ["מארז כפול לגברים · 6 חודשים", "חיסכון של 240₪"],
        "₪758",
        "נמכר ביותר",
        name="carousel_S2_bestseller.jpg",
    )
    slide(
        ["וגם לנשים"],
        women_hq,
        ["פעם ביום · 4 חודשים", "אותו מחיר כמו לגברים"],
        "₪400",
        "מארז בסיסי לנשים",
        name="carousel_S3_women.jpg",
    )
    slide(
        ["מקורי מארה״ב"],
        men_hq,
        ["משלוח עד הבית עם שליח", "כתבו רוצה בוואטסאפ"],
        badge="MinoxShop",
        name="carousel_S4_cta.jpg",
    )
    print("DONE", OUT)


if __name__ == "__main__":
    main()
