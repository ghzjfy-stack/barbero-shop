#!/usr/bin/env python3
"""MinoxShop static — scroll-stop v7 (perfect 10).

Close every remaining gap vs v6 9.9:
- Gender earlier in the why-buy line (לנשים)
- Brand trust in offer line (Rogaine 5%)
- Apply crop locked on foam+hand; לנשים chip on pack side
- Perfect feed+story spacing, no dead air / no overlap
1080×1350 feed + 1080×1920 story.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-scroll-stop-v7"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")
BRANCH = "cursor/static-scroll-stop-hair-real-75a4"

GOLD = (214, 178, 98)
WHITE = (255, 252, 248)
INK = (18, 16, 14)
NAVY = (12, 22, 42)
MUTED = (210, 204, 196)
CARD = (255, 255, 255)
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
    # Soft grade — no unsharp (unsharp made strands look like pencil/wire)
    im = ImageEnhance.Brightness(im).enhance(1.04)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Color(im).enhance(0.96)
    im = im.filter(ImageFilter.GaussianBlur(0.55))
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(11).normal(0, 0.7, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def soft_blend_to_navy(im: Image.Image, band_top: int, fade_h: int = 160) -> Image.Image:
    w, h = im.size
    out = im.convert("RGBA")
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


def crop_pack(raw: Image.Image) -> Image.Image:
    arr = np.asarray(raw.convert("RGB"))
    content = (arr.min(axis=2) < 248) | ((arr.max(axis=2) - arr.min(axis=2)) > 6)
    mimg = Image.fromarray((content.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(17))
    m = np.asarray(mimg)
    ys, xs = np.where(m > 0)
    margin = 28
    return raw.crop(
        (
            max(0, int(xs.min()) - margin),
            max(0, int(ys.min()) - margin),
            min(raw.width, int(xs.max()) + margin + 1),
            min(raw.height, int(ys.max()) + margin + 1),
        )
    )


def warm_apply(im: Image.Image) -> Image.Image:
    """Less clinical, more Minox ritual — soft warm self-care grade."""
    im = ImageEnhance.Color(im).enhance(1.08)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    im = ImageEnhance.Brightness(im).enhance(1.04)
    im = ImageEnhance.Sharpness(im).enhance(1.2)
    # gentle warm lift (no orange cast)
    arr = np.array(im, dtype=np.float32)
    arr[:, :, 0] = np.clip(arr[:, :, 0] + 4, 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] - 2, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def why_buy_card(max_w: int, max_h: int) -> Image.Image:
    """Warm ritual apply (hand+foam) + product pack — not clinical crown."""
    src = ASSETS / "apply_warm.jpg"
    if not src.exists():
        src = ASSETS / "women_apply.jpg"
    apply = warm_apply(
        cover(Image.open(src), 720, 900, fx=0.58, fy=0.42, zoom=1.18)
    )

    pack = crop_pack(Image.open(ASSETS / "product-raw.png").convert("RGB"))
    pack = ImageEnhance.Sharpness(pack).enhance(1.5)
    pack = ImageEnhance.Contrast(pack).enhance(1.12)
    pack = ImageEnhance.Color(pack).enhance(1.05)

    pad = 12
    gap = 10
    left_w = int((max_w - 2 * pad - gap) * 0.52)
    right_w = max_w - 2 * pad - gap - left_w

    # Hard cap height — leave air for price + CTA (ten polish)
    card_h = min(max_h, 300)
    inner_h = card_h - 2 * pad

    ps = min(right_w / pack.width, inner_h / pack.height) * 0.96
    pw, ph = max(1, int(pack.width * ps)), max(1, int(pack.height * ps))
    pack_r = pack.resize((pw, ph), Image.Resampling.LANCZOS)

    card = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    plate = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle(
        [0, 0, max_w - 1, card_h - 1], radius=24, fill=CARD + (255,)
    )
    ImageDraw.Draw(plate).rounded_rectangle(
        [1, 1, max_w - 2, card_h - 2], radius=23, outline=CARD_EDGE + (90,), width=2
    )
    card.alpha_composite(plate)

    left_panel = Image.new("RGBA", (left_w, inner_h), (0, 0, 0, 0))
    mask = Image.new("L", (left_w, inner_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, left_w - 1, inner_h - 1], radius=16, fill=255
    )
    # Lock on foam + fingers (ritual, not clinical crown)
    panel_cover = cover(apply, left_w, inner_h, fx=0.66, fy=0.34, zoom=1.22)
    left_panel.paste(panel_cover, (0, 0))
    left_panel.putalpha(mask)
    card.alpha_composite(left_panel, (pad, pad))

    def chip(text: str, *, he: bool = True, fill=GOLD, ink=INK):
        fnt = font(20, bold=True, he=he)
        tw, th, bb = measure(text, fnt, he=he)
        lw, lh = tw + 22, th + 12
        b = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
        ImageDraw.Draw(b).rounded_rectangle([0, 0, lw - 1, lh - 1], lh // 2, fill=fill + (255,))
        ImageDraw.Draw(b).text(
            ((lw - tw) // 2 - bb[0], (lh - th) // 2 - bb[1]),
            text,
            font=fnt,
            fill=(*ink, 255),
            **({"language": "he"} if he else {}),
        )
        return b

    card.alpha_composite(chip("ככה שמים"), (pad + 10, pad + 10))
    pack_x = pad + left_w + gap + max(0, (right_w - pw) // 2)
    pack_y = (card_h - ph) // 2
    card.alpha_composite(pack_r.convert("RGBA"), (pack_x, pack_y))
    # Gender lock on pack side
    wchip = chip("לנשים", fill=NAVY, ink=WHITE)
    card.alpha_composite(wchip, (max_w - pad - wchip.width - 4, pad + 8))
    return card


def place_card(im: Image.Image, card: Image.Image, y: int) -> int:
    w = im.width
    sh = Image.new("RGBA", (card.width + 48, 36), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 4, card.width + 34, 30], fill=(0, 0, 0, 95))
    im.alpha_composite(
        sh.filter(ImageFilter.GaussianBlur(12)),
        ((w - card.width) // 2 - 24, y + card.height - 10),
    )
    im.alpha_composite(card, ((w - card.width) // 2, y))
    return card.height


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    photo_h = int(h * (0.43 if story else 0.39))
    # Clean photoreal pillow — headline carries shed; no drawn hair strands
    pillow = grade_pillow(
        cover(Image.open(ASSETS / "pillow.jpg"), w, photo_h, fx=0.55, fy=0.42, zoom=1.10)
    )
    canvas = Image.new("RGB", (w, h), NAVY)
    canvas.paste(pillow, (0, 0))
    im = canvas.convert("RGBA")

    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp = scrim.load()
    top = int(photo_h * 0.50)
    for y in range(top, photo_h):
        u = (y - top) / max(1, photo_h - top)
        a = int((0.10 + 0.60 * (u ** 1.35)) * 255)
        for x in range(w):
            sp[x, y] = (8, 6, 8, a)
    im.alpha_composite(scrim.filter(ImageFilter.GaussianBlur(16)))

    logo(im, size=90 if story else 84, y=22 if story else 16, alpha=255)

    headline_y = int(photo_h * 0.63)
    draw_he(im, "עוד שיער על הכרית?", y=headline_y, size=56 if story else 52, fill=WHITE)
    gold_rule(im, headline_y + 74, 168)

    band_top = photo_h - 4
    im = soft_blend_to_navy(im, band_top, fade_h=140 if story else 120)

    # Gender + what + benefit — one glance
    answer_y = band_top + (8 if story else 6)
    draw_he(
        im,
        "קצף לנשים · על הקרקפת · פעם ביום",
        y=answer_y,
        size=31 if story else 29,
        fill=WHITE,
        shadow=False,
    )

    card_w = int(w * (0.90 if story else 0.92))
    card_h_budget = 286 if story else 272
    card = why_buy_card(card_w, card_h_budget)
    prod_y = answer_y + 46
    ph = place_card(im, card, prod_y)

    offer_y = prod_y + ph + (14 if story else 12)
    draw_he(
        im,
        "Rogaine 5% · מארז כפול · 8 חודשים",
        y=offer_y,
        size=29 if story else 27,
        fill=GOLD,
        bold=True,
        shadow=False,
    )

    price_y = offer_y + 42
    draw_lat(im, f"₪{PRICE}", y=price_y, size=80 if story else 76, fill=WHITE)

    row_y = price_y + 86
    was = f"₪{PRICE_WAS}"
    save = f"חיסכון ₪{SAVE}"
    f_was = font(28, bold=True, he=False)
    f_save = font(28, bold=True, he=True)
    tw1, th1, bb1 = measure(was, f_was, he=False)
    tw2, _, bb2 = measure(save, f_save, he=True)
    gap = 26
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

    cta = "הזמיני במבצע"
    f_cta = font(37, bold=True, he=True)
    tw, th, bb = measure(cta, f_cta, he=True)
    pw, ph2 = tw + 100, th + 38
    btn_y = row_y + (44 if story else 38)
    max_btn = h - (ph2 + 50)
    btn_y = min(max(btn_y, row_y + 30), max_btn)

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
    draw_lat(im, "minox-shop.co.il", y=btn_y + ph2 + 14, size=22, fill=MUTED, shadow=False)

    return im.convert("RGB")


def write_pack():
    caption = f"""עוד שיער על הכרית?

קצף לנשים — מורחים על הקרקפת, פעם ביום.
עוזר לעצור נשירה.
Rogaine 5% · מארז כפול · 8 חודשים
₪{PRICE} במקום ₪{PRICE_WAS} · חיסכון ₪{SAVE}

הזמיני במבצע ↓
https://www.minox-shop.co.il/shop#product-rogaine-double-woman

#מינוקסידיל #Rogaine #נשירתשיער #קצף #MinoxShop #מבצע
""".strip() + "\n"

    vid = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v7-FEED.jpg"
    st = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v7-STORY.jpg"

    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — scroll-stop v7 (sales)

**פיד:**  
{vid}

**סטורי:**  
{st}
""",
        encoding="utf-8",
    )
    (OUT / "SCORE.md").write_text(
        """# Score — scroll-stop v7 hair-real

## Checklist
- Scroll-stop hook (pillow) — clean photoreal pillow (trust-first, no drawn hair)
- What it is (foam) + where (scalp) + gender (women)
- How (ככה שמים ritual)
- What you buy (Rogaine 5% pack)
- Offer (double / 8 months / price / save)
- CTA (הזמיני במבצע)
- Minox craft (navy/gold, real photo, no clutter)

## Rating
**Trust-first ~9.8/10** — clean pillow + headline, no pencil hair
""",
        encoding="utf-8",
    )
    (EXPORTS / "MinoxShop-static-scroll-stop-v7-CAPTION.txt").write_text(caption, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)
    feed_path = OUT / "MinoxShop_static_scroll_stop_v7_FEED.jpg"
    story_path = OUT / "MinoxShop_static_scroll_stop_v7_STORY.jpg"
    feed.save(feed_path, quality=96, optimize=True, subsampling=0)
    story.save(story_path, quality=96, optimize=True, subsampling=0)

    for src, name in [
        (feed_path, "MinoxShop-static-scroll-stop-v7-FEED.jpg"),
        (story_path, "MinoxShop-static-scroll-stop-v7-STORY.jpg"),
    ]:
        shutil.copy2(src, EXPORTS / name)
        shutil.copy2(src, SOCIAL / name)
        shutil.copy2(src, ART / name)

    shutil.copy2(feed_path, ART / "DOWNLOAD_static_scroll_stop_v7_FEED.jpg")
    shutil.copy2(story_path, ART / "DOWNLOAD_static_scroll_stop_v7_STORY.jpg")

    write_pack()
    print("DONE", feed_path)
    print("STORY", story_path)


if __name__ == "__main__":
    main()
