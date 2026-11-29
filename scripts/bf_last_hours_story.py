#!/usr/bin/env python3
"""Cyber Monday Instagram Story for MinoxShop — sparkle polish.

Hero: Rogaine foam for men (best-seller) once.
Bigger type + gold spark atmosphere (not purple neon).
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reels" / "bf-last-hours-story"
ASSETS = OUT_DIR / "assets"
PRODUCT = ASSETS / "rogaine-foam-men.png"
W, H = 1080, 1920

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

GOLD = (255, 214, 90)
GOLD_HOT = (255, 236, 160)
INK = (18, 16, 12)
WHITE = (250, 248, 242)
MUTED = (210, 208, 200)
BG = (8, 8, 10)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def draw_centered(draw: ImageDraw.ImageDraw, y: int, text: str, fnt, fill) -> int:
    tw, th = measure(text, fnt)
    draw.text(((W - tw) // 2, y), text, font=fnt, fill=fill)
    return y + th


def draw_centered_glow(
    base: Image.Image, y: int, text: str, fnt, fill, glow_rgba=(255, 214, 90, 90)
) -> tuple[Image.Image, int]:
    """Soft gold bloom behind headline for sparkle energy."""
    tw, th = measure(text, fnt)
    x = (W - tw) // 2
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    g0, g1, g2 = glow_rgba[0], glow_rgba[1], glow_rgba[2]
    for expand, alpha in ((16, 50), (8, 80)):
        for dx, dy in ((0, 0), (-expand, 0), (expand, 0), (0, -expand // 2), (0, expand // 2)):
            gd.text((x + dx, y + dy), text, font=fnt, fill=(g0, g1, g2, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(7))
    out = Image.alpha_composite(base.convert("RGBA"), glow)
    ImageDraw.Draw(out).text((x, y), text, font=fnt, fill=fill)
    return out.convert("RGB"), y + th


def fit_contain(img: Image.Image, box_w: int, box_h: int, pad: int = 36) -> Image.Image:
    inner_w, inner_h = box_w - 2 * pad, box_h - 2 * pad
    fitted = ImageOps.contain(img, (inner_w, inner_h), Image.Resampling.LANCZOS)
    plate = Image.new("RGB", (box_w, box_h), (26, 26, 30))
    wash = Image.new("RGB", (box_w, box_h), (42, 40, 36))
    plate = Image.blend(plate, wash, 0.4)
    x = (box_w - fitted.width) // 2
    y = (box_h - fitted.height) // 2
    plate.paste(fitted, (x, y))
    return plate


def radial_stage() -> Image.Image:
    """Dark stage with warm gold center bloom — Cyber Monday night feel."""
    img = Image.new("RGB", (W, H), BG)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = overlay.load()
    cx, cy = W // 2, 780
    for y in range(H):
        for x in range(0, W, 2):  # every other x for speed
            dx = (x - cx) / 420
            dy = (y - cy) / 620
            d = dx * dx + dy * dy
            a = max(0, 1.0 - d)
            a = int(95 * (a**2))
            if a:
                px[x, y] = (255, 200, 90, a)
                if x + 1 < W:
                    px[x + 1, y] = (255, 200, 90, a)
    # Secondary upper bloom behind headline
    for y in range(160, 560):
        for x in range(0, W, 2):
            dx = (x - W // 2) / 380
            dy = (y - 320) / 220
            d = dx * dx + dy * dy
            a = max(0, 1.0 - d)
            a = int(70 * (a**2))
            if a:
                cur = px[x, y]
                px[x, y] = (255, 210, 100, min(160, cur[3] + a))
                if x + 1 < W:
                    px[x + 1, y] = px[x, y]
    overlay = overlay.filter(ImageFilter.GaussianBlur(26))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def draw_spark(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, color, alpha_layer=None):
    """4-point spark / diamond glitter."""
    # horizontal + vertical rays
    for t in range(size):
        fade = 255 - int(200 * (t / max(size, 1)))
        c = (*color[:3],) if len(color) == 3 else color
        draw.line((x - t, y, x + t, y), fill=c, width=1)
        draw.line((x, y - t, x, y + t), fill=c, width=1)
    # small core
    r = max(1, size // 5)
    draw.ellipse((x - r, y - r, x + r, y + r), fill=GOLD_HOT)


def add_sparkles(base: Image.Image) -> Image.Image:
    rng = random.Random(7)  # stable, denser field
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Soft bokeh orbs (gold dust in the air)
    for _ in range(36):
        x = rng.randint(40, W - 40)
        y = rng.randint(160, 1750)
        # keep product face clearer
        if 220 < x < 860 and 560 < y < 1180 and rng.random() < 0.55:
            continue
        r = rng.randint(3, 14)
        col = rng.choice(
            [
                (255, 214, 90, 55),
                (255, 236, 160, 70),
                (255, 255, 245, 40),
            ]
        )
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)

    zones = [
        (40, 160, W - 40, 540, 62),
        (24, 540, 220, 1220, 30),
        (W - 220, 540, W - 24, 1220, 30),
        (40, 1220, W - 40, 1820, 70),
    ]
    for x0, y0, x1, y1, n in zones:
        for _ in range(n):
            x = rng.randint(x0, x1)
            y = rng.randint(y0, y1)
            size = rng.choice([6, 8, 10, 12, 15, 18, 22, 26])
            col = rng.choice([(255, 214, 90), (255, 236, 160), (255, 250, 230)])
            draw_spark(d, x, y, size, col)

    # Hero sparks — bright “in the air” accents
    for x, y, s in (
        (150, 280, 26),
        (930, 300, 24),
        (120, 430, 20),
        (960, 450, 21),
        (540, 195, 16),
        (180, 1280, 24),
        (900, 1300, 22),
        (540, 1520, 18),
        (100, 700, 18),
        (980, 780, 19),
        (300, 1600, 16),
        (780, 1620, 15),
        (540, 1700, 14),
    ):
        draw_spark(d, x, y, s, GOLD_HOT)

    soft = layer.filter(ImageFilter.GaussianBlur(1.1))
    return Image.alpha_composite(base.convert("RGBA"), soft).convert("RGB")


def soft_product_glow(product: Image.Image, base: Image.Image) -> Image.Image:
    bloom = ImageOps.contain(product, (920, 720), Image.Resampling.LANCZOS)
    tmp = Image.new("RGB", (W, H), BG)
    tmp.paste(bloom, ((W - bloom.width) // 2, 540))
    tmp = tmp.filter(ImageFilter.GaussianBlur(38))
    return Image.blend(base, tmp, 0.28)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    product = Image.open(PRODUCT).convert("RGB")

    canvas = radial_stage()
    canvas = soft_product_glow(product, canvas)
    canvas = add_sparkles(canvas)
    draw = ImageDraw.Draw(canvas)

    # Brand
    brand = "MinoxShop"
    bf = font(FONT_B, 34)
    bw, bh = measure(brand, bf)
    pad_x, pad_y = 26, 12
    bx0 = (W - bw) // 2 - pad_x
    by0 = 140
    draw.rounded_rectangle(
        (bx0, by0, bx0 + bw + 2 * pad_x, by0 + bh + 2 * pad_y),
        radius=999,
        outline=(198, 161, 91),
        width=2,
        fill=(18, 16, 12),
    )
    draw.text((bx0 + pad_x, by0 + pad_y - 1), brand, font=bf, fill=WHITE)

    # Bigger Cyber Monday energy
    y = 220
    canvas, y = draw_centered_glow(
        canvas, y, "Cyber Monday", font(FONT_B, 92), WHITE, (255, 240, 200, 110)
    )
    y += 30
    canvas, y = draw_centered_glow(
        canvas, y, "היום ומחר בלבד", font(FONT_B, 100), GOLD, (255, 200, 70, 120)
    )
    draw = ImageDraw.Draw(canvas)
    y += 28
    y = draw_centered(
        draw,
        y,
        "משלוח עד הבית  |  מלאי מוגבל",
        font(FONT_R, 34),
        MUTED,
    )

    # Product card — slightly larger
    card_w, card_h = 820, 640
    card_x, card_y = (W - card_w) // 2, 540
    card = fit_contain(product, card_w, card_h, pad=44)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=42, fill=255)

    # Gold rim + outer glow
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.rounded_rectangle(
        (card_x - 8, card_y - 8, card_x + card_w + 7, card_y + card_h + 7),
        radius=48,
        fill=(255, 214, 90, 35),
    )
    rd.rounded_rectangle(
        (card_x - 3, card_y - 3, card_x + card_w + 2, card_y + card_h + 2),
        radius=46,
        outline=(255, 214, 90, 160),
        width=3,
    )
    rim = rim.filter(ImageFilter.GaussianBlur(1.2))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), rim).convert("RGB")
    canvas.paste(card, (card_x, card_y), mask)
    draw = ImageDraw.Draw(canvas)

    # Larger price pill with glow halo
    price = "החל מ-375₪"
    pf = font(FONT_B, 76)
    pw, ph = measure(price, pf)
    pad_x, pad_y = 52, 26
    price_y = card_y + card_h + 48
    px0 = (W - pw) // 2 - pad_x
    pill = (px0, price_y, px0 + pw + 2 * pad_x, price_y + ph + 2 * pad_y)

    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.rounded_rectangle(
        (pill[0] - 16, pill[1] - 12, pill[2] + 16, pill[3] + 12),
        radius=36,
        fill=(255, 214, 90, 55),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(10))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), halo).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(pill, radius=32, fill=GOLD)
    draw.text((px0 + pad_x, price_y + pad_y - 2), price, font=pf, fill=INK)

    # Spark accents on pill corners
    for sx, sy in (
        (px0 - 8, price_y + 8),
        (pill[2] + 8, price_y + 8),
        (px0 - 4, pill[3] - 6),
        (pill[2] + 4, pill[3] - 6),
    ):
        draw_spark(draw, sx, sy, 8, GOLD_HOT)

    cta_y = pill[3] + 26
    draw_centered(draw, cta_y, "לחנות", font(FONT_B, 40), WHITE)

    foot_y = cta_y + 50
    draw_centered(
        draw,
        foot_y,
        "המוצר הכי נמכר  |  הזמינו לפני שמסתיים",
        font(FONT_R, 30),
        MUTED,
    )

    out = OUT_DIR / "story-cyber-monday.png"
    preview = OUT_DIR / "story-cyber-monday-preview.jpg"
    out_alias = OUT_DIR / "story-last-hours.png"
    preview_alias = OUT_DIR / "story-last-hours-preview.jpg"
    canvas.save(out, "PNG", optimize=True)
    canvas.convert("RGB").save(preview, "JPEG", quality=94)
    canvas.save(out_alias, "PNG", optimize=True)
    canvas.convert("RGB").save(preview_alias, "JPEG", quality=94)
    print(f"wrote {out}")
    print(f"wrote {preview}")


if __name__ == "__main__":
    main()
