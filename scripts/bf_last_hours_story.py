#!/usr/bin/env python3
"""Black Friday last-hours Instagram Story for MinoxShop — v2 polish.

Hero: Rogaine foam for men (best-seller) shown once.
Typography: Arimo (Hebrew + Latin + digits + ₪ in one face — Noto Hebrew
misses digits/₪/separators and draws tofu).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reels" / "bf-last-hours-story"
ASSETS = OUT_DIR / "assets"
PRODUCT = ASSETS / "rogaine-foam-men.png"
W, H = 1080, 1920

# Arimo has Hebrew + Latin + currency; Noto Sans Hebrew does not cover ₪/digits/|
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

GOLD = (255, 214, 90)
INK = (18, 16, 12)
WHITE = (250, 248, 242)
MUTED = (210, 208, 200)
BG = (12, 12, 14)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def draw_centered(draw: ImageDraw.ImageDraw, y: int, text: str, fnt, fill) -> int:
    tw, th = measure(text, fnt)
    draw.text(((W - tw) // 2, y), text, font=fnt, fill=fill)
    return y + th


def fit_contain(img: Image.Image, box_w: int, box_h: int, pad: int = 36) -> Image.Image:
    """Letterbox product into a soft plate — no aggressive crop of packaging."""
    inner_w, inner_h = box_w - 2 * pad, box_h - 2 * pad
    fitted = ImageOps.contain(img, (inner_w, inner_h), Image.Resampling.LANCZOS)
    plate = Image.new("RGB", (box_w, box_h), (28, 28, 32))
    # subtle top wash
    wash = Image.new("RGB", (box_w, box_h), (38, 38, 44))
    plate = Image.blend(plate, wash, 0.35)
    x = (box_w - fitted.width) // 2
    y = (box_h - fitted.height) // 2
    plate.paste(fitted, (x, y))
    return plate


def soft_glow(product: Image.Image) -> Image.Image:
    layer = Image.new("RGB", (W, H), BG)
    # Wide soft bloom behind the card only — not a second sharp product
    bloom = ImageOps.contain(product, (900, 700), Image.Resampling.LANCZOS)
    tmp = Image.new("RGB", (W, H), BG)
    tmp.paste(bloom, ((W - bloom.width) // 2, 560))
    tmp = tmp.filter(ImageFilter.GaussianBlur(42))
    return Image.blend(layer, tmp, 0.22)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    product = Image.open(PRODUCT).convert("RGB")

    canvas = soft_glow(product)
    draw = ImageDraw.Draw(canvas)

    # ---- Brand (below IG progress bar safe zone) ----
    brand = "MinoxShop"
    bf = font(FONT_B, 34)
    bw, bh = measure(brand, bf)
    pad_x, pad_y = 26, 12
    bx0 = (W - bw) // 2 - pad_x
    by0 = 150
    draw.rounded_rectangle(
        (bx0, by0, bx0 + bw + 2 * pad_x, by0 + bh + 2 * pad_y),
        radius=999,
        outline=(198, 161, 91),
        width=2,
    )
    draw.text((bx0 + pad_x, by0 + pad_y - 1), brand, font=bf, fill=WHITE)

    # ---- Headlines ----
    y = 250
    y = draw_centered(draw, y, "שעות אחרונות", font(FONT_B, 104), GOLD)
    y += 44
    y = draw_centered(draw, y, "Black Friday", font(FONT_B, 56), WHITE)
    y += 36
    y = draw_centered(
        draw,
        y,
        "משלוח עד הבית  |  מלאי מוגבל",
        font(FONT_R, 32),
        MUTED,
    )

    # ---- Single product card ----
    card_w, card_h = 780, 620
    card_x, card_y = (W - card_w) // 2, 560
    card = fit_contain(product, card_w, card_h, pad=48)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=40, fill=255)
    # soft border ring
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle(
        (card_x - 3, card_y - 3, card_x + card_w + 2, card_y + card_h + 2),
        radius=44,
        outline=(198, 161, 91, 110),
        width=3,
    )
    canvas.paste(card, (card_x, card_y), mask)
    canvas = Image.alpha_composite(canvas.convert("RGBA"), ring).convert("RGB")
    draw = ImageDraw.Draw(canvas)

    # ---- Price chip (one Arimo string — correct glyphs + natural phrase) ----
    # Honest: store entry price, not claiming this Rogaine pack is 375
    price = "החל מ-375₪"
    pf = font(FONT_B, 64)
    pw, ph = measure(price, pf)
    pad_x, pad_y = 44, 22
    price_y = card_y + card_h + 56
    px0 = (W - pw) // 2 - pad_x
    draw.rounded_rectangle(
        (px0, price_y, px0 + pw + 2 * pad_x, price_y + ph + 2 * pad_y),
        radius=30,
        fill=GOLD,
    )
    draw.text((px0 + pad_x, price_y + pad_y - 2), price, font=pf, fill=INK)

    # CTA hint under chip
    cta_y = price_y + ph + 2 * pad_y + 22
    draw_centered(draw, cta_y, "‹ לחנות", font(FONT_B, 36), WHITE)

    # Footer — Hebrew only (no mixed LTR scramble); brand is visible on pack
    foot_y = cta_y + 52
    draw_centered(
        draw,
        foot_y,
        "המוצר הכי נמכר  |  לפני שמורידים מהאתר",
        font(FONT_R, 28),
        MUTED,
    )

    out = OUT_DIR / "story-last-hours.png"
    preview = OUT_DIR / "story-last-hours-preview.jpg"
    canvas.save(out, "PNG", optimize=True)
    canvas.convert("RGB").save(preview, "JPEG", quality=94)
    print(f"wrote {out}")
    print(f"wrote {preview}")


if __name__ == "__main__":
    main()
