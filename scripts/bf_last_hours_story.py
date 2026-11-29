#!/usr/bin/env python3
"""Black Friday last-hours Instagram Story for MinoxShop.

Hero product: Rogaine foam for men (best-seller / site hero) — shown once only.
Entry-price line uses 375 NIS (lowest in-store) for the link-sticker hook.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reels" / "bf-last-hours-story"
ASSETS = OUT_DIR / "assets"
PRODUCT = ASSETS / "rogaine-foam-men.png"  # single SKU — do not also paste 3pack
W, H = 1080, 1920

FONT_HE_B = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
FONT_HE_R = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"
FONT_LATIN_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_LATIN_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def shape(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bbox = fnt.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def draw_centered(draw: ImageDraw.ImageDraw, y: int, text: str, fnt, fill) -> int:
    tw, th = shape(text, fnt)
    draw.text(((W - tw) // 2, y), text, font=fnt, fill=fill)
    return y + th


def cover_paste(base: Image.Image, img: Image.Image, box: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    iw, ih = img.size
    scale = max(bw / iw, bh / ih)
    nw, nh = int(iw * scale), int(ih * scale)
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - bw) // 2
    top = (nh - bh) // 2
    cropped = resized.crop((left, top, left + bw, top + bh))
    base.paste(cropped, (x0, y0))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    product = Image.open(PRODUCT).convert("RGB")

    canvas = Image.new("RGB", (W, H), (14, 14, 16))

    glow = Image.new("RGB", (W, H), (14, 14, 16))
    cover_paste(glow, product, (0, 220, W, 1180))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    canvas = Image.blend(canvas, glow, 0.35)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0, 0, W, 520), fill=(10, 10, 12, 160))
    od.rectangle((0, 1180, W, H), fill=(8, 8, 10, 210))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

    # Single sharp product card — once
    card_w, card_h = 720, 560
    card_x, card_y = (W - card_w) // 2, 620
    card = Image.new("RGB", (card_w, card_h), (24, 24, 28))
    cover_paste(card, product, (40, 30, card_w - 40, card_h - 30))
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=36, fill=255)
    canvas.paste(card, (card_x, card_y), mask)

    draw = ImageDraw.Draw(canvas)

    brand = "MinoxShop"
    bf = font(FONT_LATIN_B, 36)
    bw, bh = shape(brand, bf)
    pad_x, pad_y = 28, 14
    bx0 = (W - bw) // 2 - pad_x
    by0 = 120
    draw.rounded_rectangle(
        (bx0, by0, bx0 + bw + 2 * pad_x, by0 + bh + 2 * pad_y),
        radius=999,
        outline=(198, 161, 91),
        width=2,
    )
    draw.text((bx0 + pad_x, by0 + pad_y - 2), brand, font=bf, fill=(245, 240, 230))

    y = 210
    y = draw_centered(draw, y, "שעות אחרונות", font(FONT_HE_B, 108), (255, 214, 90))
    y += 36
    y = draw_centered(draw, y, "Black Friday", font(FONT_LATIN_B, 58), (255, 255, 255))
    y += 32
    y = draw_centered(
        draw,
        y,
        "משלוח עד הבית · מלאי מוגבל",
        font(FONT_HE_R, 34),
        (190, 190, 195),
    )

    # Price chip — Hebrew font for words, Latin font for digits/₪
    price_y = card_y + card_h + 48
    he_part = "החל מ-"
    num_part = "375₪"
    f_he = font(FONT_HE_B, 68)
    f_num = font(FONT_LATIN_B, 68)
    w_he, h_he = shape(he_part, f_he)
    w_num, h_num = shape(num_part, f_num)
    gap = 12
    total_w = w_he + gap + w_num
    pad_x, pad_y = 40, 20
    max_h = max(h_he, h_num)
    px0 = (W - total_w) // 2 - pad_x
    draw.rounded_rectangle(
        (px0, price_y, px0 + total_w + 2 * pad_x, price_y + max_h + 2 * pad_y),
        radius=28,
        fill=(255, 214, 90),
    )
    cy = price_y + pad_y
    x = px0 + pad_x
    draw.text((x, cy + (max_h - h_he) // 2), he_part, font=f_he, fill=(18, 16, 12))
    x += w_he + gap
    draw.text((x, cy + (max_h - h_num) // 2), num_part, font=f_num, fill=(18, 16, 12))

    sub_y = price_y + max_h + 2 * pad_y + 28
    sub = "קצף לגברים · לפני שמורידים מהאתר"
    latin = "Rogaine"
    fL = font(FONT_LATIN_R, 28)
    fH = font(FONT_HE_R, 28)
    wL, _ = shape(latin, fL)
    wH, _ = shape(sub, fH)
    gap2 = 12
    total = wL + gap2 + wH
    x0 = (W - total) // 2
    draw.text((x0, sub_y + 2), latin, font=fL, fill=(170, 170, 175))
    draw.text((x0 + wL + gap2, sub_y), sub, font=fH, fill=(170, 170, 175))

    out = OUT_DIR / "story-last-hours.png"
    canvas.save(out, "PNG", optimize=True)
    preview = OUT_DIR / "story-last-hours-preview.jpg"
    canvas.convert("RGB").save(preview, "JPEG", quality=92)
    print(f"wrote {out}")
    print(f"wrote {preview}")


if __name__ == "__main__":
    main()
