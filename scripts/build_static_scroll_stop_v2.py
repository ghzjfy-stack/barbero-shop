#!/usr/bin/env python3
"""MinoxShop static — scroll-stop v2 (fix broken photo + product).

Fixes vs v1:
- Pillow crop locked on hair clump (not empty fabric)
- HQ pillow grade (brighter, sharper, less muddy)
- Soft tall blend — no hard photo/navy knife-cut
- Product on soft studio card (never punch silver/caps → no white fringe)
- Air between price / save / CTA (no overlap, no ghost glyphs)
1080×1350 feed + 1080×1920 story.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-scroll-stop-v2"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")
BRANCH = "cursor/static-scroll-stop-v2-75a4"

GOLD = (214, 178, 98)
WHITE = (255, 252, 248)
INK = (18, 16, 14)
NAVY = (12, 22, 42)
MUTED = (210, 204, 196)
CARD = (255, 255, 255)  # match product plate — kills white-in-cream box look
CARD_EDGE = (238, 232, 224)
PRICE, PRICE_WAS, SAVE = 758, 998, 240

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size: int, *, bold: bool = True, he: bool = True) -> ImageFont.FreeTypeFont:
    if he:
        return ImageFont.truetype(FONT_B if bold else FONT_R, size)
    return ImageFont.truetype(LAT_B if bold else FONT_R, size)


def measure(text: str, fnt, *, he: bool = True):
    kw = {"language": "he"} if he else {}
    bb = fnt.getbbox(text, **kw)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover(im: Image.Image, tw: int, th: int, fx=0.5, fy=0.45, zoom=1.08) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height) * zoom
    nw, nh = max(tw + 2, int(im.width * scale)), max(th + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    return r.crop((x, y, x + tw, y + th))


def grade_pillow(im: Image.Image) -> Image.Image:
    """Cleaner pillow — readable hair, not muddy/crunchy."""
    im = ImageEnhance.Brightness(im).enhance(1.06)
    im = ImageEnhance.Contrast(im).enhance(1.16)
    im = ImageEnhance.Color(im).enhance(0.98)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110, threshold=3))
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(11).normal(0, 1.1, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def soft_blend_to_navy(im: Image.Image, band_top: int, fade_h: int = 160) -> Image.Image:
    """Tall soft fade into navy — kills the hard 'broken' knife edge."""
    w, h = im.size
    out = im.convert("RGBA")
    # single continuous alpha ramp (no opaque knife at band_top)
    fade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fp = fade.load()
    start = max(0, band_top - fade_h)
    for y in range(start, h):
        if y < band_top:
            u = (y - start) / max(1, band_top - start)
            a = int((u ** 1.55) * 255)
        else:
            a = 255
        for x in range(w):
            fp[x, y] = (*NAVY, a)
    out.alpha_composite(fade.filter(ImageFilter.GaussianBlur(10)))
    return out


def draw_he(im, text, *, y, size, fill, bold=True, shadow=True):
    w = im.width
    fnt = font(size, bold=bold, he=True)
    tw, th, bb = measure(text, fnt, he=True)
    x = (w - tw) // 2 - bb[0]
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        # soft readability plate behind Hebrew on busy hair
        pad_x, pad_y = 18, 10
        plate = Image.new("RGBA", (tw + pad_x * 2, th + pad_y * 2), (0, 0, 0, 0))
        ImageDraw.Draw(plate).rounded_rectangle(
            [0, 0, tw + pad_x * 2 - 1, th + pad_y * 2 - 1],
            14,
            fill=(0, 0, 0, 95),
        )
        im.alpha_composite(
            plate.filter(ImageFilter.GaussianBlur(6)),
            (x + bb[0] - pad_x, y - bb[1] - pad_y),
        )
        d.text((x, y - bb[1] + 3), text, font=fnt, fill=(0, 0, 0, 180), language="he")
        d.text((x, y - bb[1] + 1), text, font=fnt, fill=(0, 0, 0, 120), language="he")
    d.text((x, y - bb[1]), text, font=fnt, fill=(*fill, 255), language="he")
    im.alpha_composite(layer)
    return th


def draw_lat(im, text, *, y, size, fill, shadow=True):
    w = im.width
    fnt = font(size, bold=True, he=False)
    tw, th, bb = measure(text, fnt, he=False)
    x = (w - tw) // 2 - bb[0]
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        d.text((x, y - bb[1] + 2), text, font=fnt, fill=(0, 0, 0, 140))
    d.text((x, y - bb[1]), text, font=fnt, fill=(*fill, 255))
    im.alpha_composite(layer)
    return th


def gold_rule(im, y, width, alpha=255):
    w = im.width
    ImageDraw.Draw(im).rounded_rectangle(
        [(w - width) // 2, y, (w + width) // 2, y + 4], 2, fill=GOLD + (alpha,)
    )


def logo(im, size=92, y=28, alpha=240):
    path = ASSETS / "main-logo.png"
    if not path.exists():
        return
    lg = Image.open(path).convert("RGBA")
    s = size / max(lg.size)
    lg = lg.resize((max(1, int(lg.size[0] * s)), max(1, int(lg.size[1] * s))), Image.Resampling.LANCZOS)
    if alpha < 255:
        lg = lg.copy()
        lg.putalpha(lg.split()[-1].point(lambda v: int(v * alpha / 255)))
    im.alpha_composite(lg, ((im.width - lg.size[0]) // 2, y))


def studio_product_card(max_w: int, max_h: int) -> Image.Image:
    """Women kit on matched white studio card — no punch fringe, no inner white box."""
    raw = Image.open(ASSETS / "product-raw.png").convert("RGB")
    arr = np.asarray(raw)
    content = (arr.min(axis=2) < 248) | ((arr.max(axis=2) - arr.min(axis=2)) > 6)
    mimg = Image.fromarray((content.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(17))
    m = np.asarray(mimg)
    ys, xs = np.where(m > 0)
    margin = 36
    crop = raw.crop(
        (
            max(0, int(xs.min()) - margin),
            max(0, int(ys.min()) - margin),
            min(raw.width, int(xs.max()) + margin + 1),
            min(raw.height, int(ys.max()) + margin + 1),
        )
    )
    pad = 22
    inner_w, inner_h = max_w - 2 * pad, max_h - 2 * pad - 4
    s = min(inner_w / crop.width, inner_h / crop.height) * 0.98
    nw, nh = max(1, int(crop.width * s)), max(1, int(crop.height * s))
    # 2× upsample then down for cleaner edges on phone
    up = crop.resize((nw * 2, nh * 2), Image.Resampling.LANCZOS)
    up = ImageEnhance.Sharpness(up).enhance(1.65)
    up = ImageEnhance.Contrast(up).enhance(1.14)
    up = ImageEnhance.Color(up).enhance(1.10)
    pack = up.resize((nw, nh), Image.Resampling.LANCZOS)
    pack = ImageEnhance.Sharpness(pack).enhance(1.25)

    card_h = nh + 2 * pad
    card = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    plate = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle(
        [0, 0, max_w - 1, card_h - 1], radius=26, fill=CARD + (255,)
    )
    # thin warm rim so card reads on navy without looking like a pasted JPEG
    ImageDraw.Draw(plate).rounded_rectangle(
        [1, 1, max_w - 2, card_h - 2], radius=25, outline=CARD_EDGE + (90,), width=2
    )
    card.alpha_composite(plate)
    # pack fills nearly full card — white product bg = white plate (seamless)
    card.alpha_composite(pack.convert("RGBA"), ((max_w - nw) // 2, (card_h - nh) // 2))

    chip = "×2"
    f_chip = font(26, bold=True, he=False)
    tw, th, bb = measure(chip, f_chip, he=False)
    cw, ch = tw + 28, th + 16
    badge = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(badge).rounded_rectangle([0, 0, cw - 1, ch - 1], ch // 2, fill=GOLD + (255,))
    ImageDraw.Draw(badge).text(
        ((cw - tw) // 2 - bb[0], (ch - th) // 2 - bb[1]),
        chip,
        font=f_chip,
        fill=(*INK, 255),
    )
    card.alpha_composite(badge, (max_w - cw - 12, 10))
    return card


def place_card(im: Image.Image, card: Image.Image, y: int) -> int:
    w = im.width
    # soft drop shadow
    sh = Image.new("RGBA", (card.width + 48, 36), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 4, card.width + 34, 30], fill=(0, 0, 0, 95))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)), ((w - card.width) // 2 - 24, y + card.height - 10))
    im.alpha_composite(card, ((w - card.width) // 2, y))
    return card.height


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Photo ~55% — hair hook stays dominant, offer still has air
    photo_h = int(h * (0.58 if story else 0.55))
    pillow_src = ASSETS / "pillow_hq.jpg"
    if not pillow_src.exists():
        pillow_src = ASSETS / "pillow.jpg"
    # Focus on hair clump centroid (~0.30 y)
    pillow = grade_pillow(
        cover(Image.open(pillow_src), w, photo_h, fx=0.46, fy=0.30, zoom=1.20)
    )
    canvas = Image.new("RGB", (w, h), NAVY)
    canvas.paste(pillow, (0, 0))
    im = canvas.convert("RGBA")

    # Light bottom scrim only under headline (don't kill pillow early)
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp = scrim.load()
    top = int(photo_h * 0.62)
    for y in range(top, photo_h):
        u = (y - top) / max(1, photo_h - top)
        a = int((0.08 + 0.55 * (u ** 1.45)) * 255)
        for x in range(w):
            sp[x, y] = (8, 6, 8, a)
    im.alpha_composite(scrim.filter(ImageFilter.GaussianBlur(18)))

    logo(im, size=92 if story else 86, y=30 if story else 24, alpha=250)

    headline_y = int(photo_h * 0.70)
    draw_he(im, "עוד שיער על הכרית?", y=headline_y, size=56 if story else 52, fill=WHITE)
    gold_rule(im, headline_y + 78, 168)

    band_top = photo_h - 8
    im = soft_blend_to_navy(im, band_top, fade_h=170 if story else 150)

    # Product card — sized so price + CTA keep air
    card_w = int(w * (0.64 if story else 0.70))
    card_h_budget = int(h * (0.20 if story else 0.18))
    card = studio_product_card(card_w, card_h_budget)
    prod_y = band_top + (22 if story else 16)
    ph = place_card(im, card, prod_y)

    price_y = prod_y + ph + (18 if story else 14)
    draw_lat(im, f"₪{PRICE}", y=price_y, size=76 if story else 72, fill=WHITE)

    row_y = price_y + 86
    was = f"₪{PRICE_WAS}"
    save = f"חיסכון ₪{SAVE}"
    f_was = font(28, bold=True, he=False)
    f_save = font(28, bold=True, he=True)
    tw1, th1, bb1 = measure(was, f_was, he=False)
    tw2, _, bb2 = measure(save, f_save, he=True)
    gap = 28
    x0 = (w - (tw1 + gap + tw2)) // 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((x0 - bb1[0], row_y - bb1[1]), was, font=f_was, fill=(158, 158, 166, 235))
    mid = row_y + th1 // 2 + 2
    d.line([(x0 - 2, mid), (x0 + tw1 + 2, mid)], fill=(158, 158, 166, 235), width=3)
    d.text(
        (x0 + tw1 + gap - bb2[0], row_y - bb2[1] + 1),
        save,
        font=f_save,
        fill=GOLD + (255,),
        language="he",
    )
    im.alpha_composite(layer)

    draw_he(
        im,
        "קצף 5% לנשים · מארז כפול",
        y=row_y + 48,
        size=26,
        fill=MUTED,
        bold=True,
        shadow=False,
    )

    cta = "הזמיני עכשיו"
    f_cta = font(36, bold=True, he=True)
    tw, th, bb = measure(cta, f_cta, he=True)
    pw, ph2 = tw + 94, th + 34
    # Keep CTA clear of the offer line
    btn_y = h - (168 if story else 136)
    # Safety: if offer stack runs long, push CTA down only within safe margin
    offer_bottom = row_y + 48 + 34
    if btn_y < offer_bottom + 18:
        btn_y = min(h - (ph2 + 56), offer_bottom + 18)

    btn = Image.new("RGBA", (pw, ph2), (0, 0, 0, 0))
    ImageDraw.Draw(btn).rounded_rectangle([0, 0, pw - 1, ph2 - 1], ph2 // 2, fill=GOLD + (255,))
    ImageDraw.Draw(btn).text(
        ((pw - tw) // 2 - bb[0], (ph2 - th) // 2 - bb[1]),
        cta,
        font=f_cta,
        fill=(*INK, 255),
        language="he",
    )
    im.alpha_composite(btn, ((w - pw) // 2, btn_y))
    draw_lat(im, "minox-shop.co.il", y=btn_y + ph2 + 18, size=23, fill=MUTED, shadow=False)

    return im.convert("RGB")


def write_pack():
    caption = f"""עוד שיער על הכרית?

אל תתני לזה להמשיך.
קצף Rogaine 5% לנשים — מריחה אחת ביום.
מארז כפול ל־8 חודשים · ₪{PRICE} (במקום ₪{PRICE_WAS})
חיסכון ₪{SAVE} · בלי ריח לוואי.

הזמיני עכשיו ↓
https://www.minox-shop.co.il/shop#product-rogaine-double-woman

#מינוקסידיל #Rogaine #נשירתשיער #MinoxShop #קצף
""".strip() + "\n"

    vid = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v2-FEED.jpg"
    st = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v2-STORY.jpg"

    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — scroll-stop static v2

**פיד:**  
{vid}

**סטורי:**  
{st}
""",
        encoding="utf-8",
    )
    (OUT / "SCORE.md").write_text(
        """# Score — scroll-stop v2

## v1 problems (honest)
- Pillow crop missed hair focus → photo felt soft/broken
- Hard navy knife-cut under photo
- Product punched onto navy → white fringe / soft edges
- Price / save / CTA cramped (overlap risk)

## v2 fixes
- HQ pillow, crop locked on hair clump
- Tall soft navy blend
- Studio card product (no metal punch) + ×2 chip
- Clear vertical air: product → price → save → CTA

## Target rating
9.2–9.5 upload-ready for Meta feed/story (women foam double).
""",
        encoding="utf-8",
    )
    (EXPORTS / "MinoxShop-static-scroll-stop-v2-CAPTION.txt").write_text(caption, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    # Ensure sources present
    if not (ASSETS / "product-raw.png").exists():
        src = ROOT / "reels" / "yt-foam-premium-ritual-v23" / "assets" / "product-main-women.png"
        shutil.copy2(src, ASSETS / "product-raw.png")
    if not (ASSETS / "main-logo.png").exists():
        src = ROOT / "reels" / "static-scroll-stop-v1" / "assets" / "main-logo.png"
        if src.exists():
            shutil.copy2(src, ASSETS / "main-logo.png")
    if not (ASSETS / "pillow.jpg").exists():
        src = ROOT / "reels" / "static-scroll-stop-v1" / "assets" / "pillow.jpg"
        if src.exists():
            shutil.copy2(src, ASSETS / "pillow.jpg")
    if not (ASSETS / "pillow_hq.jpg").exists() and (ASSETS / "pillow.jpg").exists():
        p = Image.open(ASSETS / "pillow.jpg").convert("RGB")
        p = p.resize((p.width * 2, p.height * 2), Image.Resampling.LANCZOS)
        p = ImageEnhance.Brightness(p).enhance(1.08)
        p = ImageEnhance.Contrast(p).enhance(1.14)
        p = p.filter(ImageFilter.UnsharpMask(radius=1.6, percent=140, threshold=2))
        p.save(ASSETS / "pillow_hq.jpg", quality=96)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)
    feed_path = OUT / "MinoxShop_static_scroll_stop_v2_FEED.jpg"
    story_path = OUT / "MinoxShop_static_scroll_stop_v2_STORY.jpg"
    feed.save(feed_path, quality=96, optimize=True, subsampling=0)
    story.save(story_path, quality=96, optimize=True, subsampling=0)

    for src, name in [
        (feed_path, "MinoxShop-static-scroll-stop-v2-FEED.jpg"),
        (story_path, "MinoxShop-static-scroll-stop-v2-STORY.jpg"),
    ]:
        shutil.copy2(src, EXPORTS / name)
        shutil.copy2(src, SOCIAL / name)
        shutil.copy2(src, ART / name)

    shutil.copy2(feed_path, SOCIAL / "static-scroll-stop-v2-FEED.jpg")
    shutil.copy2(story_path, SOCIAL / "static-scroll-stop-v2-STORY.jpg")
    shutil.copy2(feed_path, ART / "static-scroll-stop-v2-FEED.jpg")
    shutil.copy2(story_path, ART / "static-scroll-stop-v2-STORY.jpg")

    write_pack()
    print("DONE", feed_path)
    print("STORY", story_path)


if __name__ == "__main__":
    main()
