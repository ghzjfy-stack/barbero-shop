#!/usr/bin/env python3
"""MinoxShop static — scroll-stop v3 (foam-clear for buyers).

Buyer problem with v2: box+cans only → "what is this?"
v3: show the foam dollop + loud Hebrew product line "קצף".
1080×1350 feed + 1080×1920 story.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-scroll-stop-v3"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")
BRANCH = "cursor/static-scroll-stop-foam-clear-75a4"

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


def foam_cut() -> Image.Image:
    path = ASSETS / "foam_dollop.png"
    foam = Image.open(path).convert("RGBA")
    a = foam.split()[-1]
    bbox = a.getbbox()
    if bbox:
        foam = foam.crop(bbox)
    foam = ImageEnhance.Contrast(foam).enhance(1.08)
    foam = ImageEnhance.Sharpness(foam).enhance(1.2)
    return foam


def product_foam_card(max_w: int, max_h: int) -> Image.Image:
    """Pack + visible foam dollop — buyer must SEE foam, not guess from cans."""
    raw = Image.open(ASSETS / "product-raw.png")
    pack = crop_pack(raw.convert("RGB"))
    foam = foam_cut()

    pad = 18
    inner_w = max_w - 2 * pad
    inner_h = max_h - 2 * pad
    # pack takes ~68%, foam ~32% with overlap feel
    pack_w = int(inner_w * 0.68)
    foam_w = int(inner_w * 0.34)
    ps = min(pack_w / pack.width, (inner_h - 8) / pack.height)
    pw, ph = max(1, int(pack.width * ps)), max(1, int(pack.height * ps))
    pack_r = pack.resize((pw, ph), Image.Resampling.LANCZOS)
    pack_r = ImageEnhance.Sharpness(pack_r).enhance(1.45)
    pack_r = ImageEnhance.Contrast(pack_r).enhance(1.12)

    fs = min(foam_w / foam.width, (inner_h - 4) / foam.height) * 0.95
    fw, fh = max(1, int(foam.width * fs)), max(1, int(foam.height * fs))
    foam_r = foam.resize((fw, fh), Image.Resampling.LANCZOS)

    card_h = max(ph, fh) + 2 * pad
    card = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    plate = Image.new("RGBA", (max_w, card_h), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle(
        [0, 0, max_w - 1, card_h - 1], radius=26, fill=CARD + (255,)
    )
    ImageDraw.Draw(plate).rounded_rectangle(
        [1, 1, max_w - 2, card_h - 2], radius=25, outline=CARD_EDGE + (90,), width=2
    )
    card.alpha_composite(plate)

    pack_x = pad + 4
    pack_y = (card_h - ph) // 2
    card.alpha_composite(pack_r.convert("RGBA"), (pack_x, pack_y))

    foam_x = max_w - pad - fw - 2
    foam_y = (card_h - fh) // 2 + 4
    # soft contact shadow under foam
    sh = Image.new("RGBA", (fw + 20, 28), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([4, 4, fw + 12, 22], fill=(0, 0, 0, 55))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), (foam_x - 10, foam_y + fh - 16))
    card.alpha_composite(foam_r, (foam_x, foam_y))

    # Gold chip: קצף — the word a buyer must catch
    chip = "קצף"
    f_chip = font(24, bold=True, he=True)
    tw, th, bb = measure(chip, f_chip, he=True)
    cw, ch = tw + 30, th + 16
    badge = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(badge).rounded_rectangle([0, 0, cw - 1, ch - 1], ch // 2, fill=GOLD + (255,))
    ImageDraw.Draw(badge).text(
        ((cw - tw) // 2 - bb[0], (ch - th) // 2 - bb[1]),
        chip,
        font=f_chip,
        fill=(*INK, 255),
        language="he",
    )
    card.alpha_composite(badge, (14, 10))

    # ×2 small secondary chip
    chip2 = "×2"
    f2 = font(20, bold=True, he=False)
    tw2, th2, bb2 = measure(chip2, f2, he=False)
    cw2, ch2 = tw2 + 22, th2 + 12
    b2 = Image.new("RGBA", (cw2, ch2), (0, 0, 0, 0))
    ImageDraw.Draw(b2).rounded_rectangle([0, 0, cw2 - 1, ch2 - 1], ch2 // 2, fill=NAVY + (235,))
    ImageDraw.Draw(b2).text(
        ((cw2 - tw2) // 2 - bb2[0], (ch2 - th2) // 2 - bb2[1]),
        chip2,
        font=f2,
        fill=(*WHITE, 255),
    )
    card.alpha_composite(b2, (14 + cw + 8, 14))
    return card


def place_card(im: Image.Image, card: Image.Image, y: int) -> int:
    w = im.width
    sh = Image.new("RGBA", (card.width + 48, 36), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 4, card.width + 34, 30], fill=(0, 0, 0, 95))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)), ((w - card.width) // 2 - 24, y + card.height - 10))
    im.alpha_composite(card, ((w - card.width) // 2, y))
    return card.height


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Slightly shorter photo → room for loud foam title
    photo_h = int(h * (0.52 if story else 0.48))
    pillow_src = ASSETS / "pillow.jpg"
    pillow = grade_pillow(
        cover(Image.open(pillow_src), w, photo_h, fx=0.46, fy=0.30, zoom=1.20)
    )
    canvas = Image.new("RGB", (w, h), NAVY)
    canvas.paste(pillow, (0, 0))
    im = canvas.convert("RGBA")

    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp = scrim.load()
    top = int(photo_h * 0.58)
    for y in range(top, photo_h):
        u = (y - top) / max(1, photo_h - top)
        a = int((0.08 + 0.55 * (u ** 1.45)) * 255)
        for x in range(w):
            sp[x, y] = (8, 6, 8, a)
    im.alpha_composite(scrim.filter(ImageFilter.GaussianBlur(18)))

    logo(im, size=88 if story else 82, y=28 if story else 22, alpha=250)

    headline_y = int(photo_h * 0.68)
    draw_he(im, "עוד שיער על הכרית?", y=headline_y, size=54 if story else 50, fill=WHITE)
    gold_rule(im, headline_y + 74, 160)

    band_top = photo_h - 8
    im = soft_blend_to_navy(im, band_top, fade_h=150 if story else 130)

    card_w = int(w * (0.78 if story else 0.84))
    card_h_budget = int(h * (0.20 if story else 0.19))
    card = product_foam_card(card_w, card_h_budget)
    prod_y = band_top + (14 if story else 10)
    ph = place_card(im, card, prod_y)

    # LOUD product title — buyer must get "foam" in one glance
    title_y = prod_y + ph + (10 if story else 8)
    draw_he(im, "קצף Rogaine 5% לנשים", y=title_y, size=40 if story else 38, fill=WHITE, shadow=False)
    draw_he(
        im,
        "מריחה אחת ביום · מארז כפול",
        y=title_y + 52,
        size=26,
        fill=MUTED,
        bold=True,
        shadow=False,
    )

    price_y = title_y + 96
    draw_lat(im, f"₪{PRICE}", y=price_y, size=72 if story else 68, fill=WHITE)

    row_y = price_y + 80
    was = f"₪{PRICE_WAS}"
    save = f"חיסכון ₪{SAVE}"
    f_was = font(26, bold=True, he=False)
    f_save = font(26, bold=True, he=True)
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

    cta = "הזמיני עכשיו"
    f_cta = font(36, bold=True, he=True)
    tw, th, bb = measure(cta, f_cta, he=True)
    pw, ph2 = tw + 94, th + 34
    btn_y = h - (160 if story else 128)
    offer_bottom = row_y + 40
    if btn_y < offer_bottom + 16:
        btn_y = min(h - (ph2 + 52), offer_bottom + 16)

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
    draw_lat(im, "minox-shop.co.il", y=btn_y + ph2 + 16, size=22, fill=MUTED, shadow=False)

    return im.convert("RGB")


def write_pack():
    caption = f"""עוד שיער על הכרית?

יש פתרון ברור: קצף Rogaine 5% לנשים.
מריחה אחת ביום — בלי ריח לוואי.
מארז כפול ל־8 חודשים · ₪{PRICE} (במקום ₪{PRICE_WAS})
חיסכון ₪{SAVE}.

הזמיני עכשיו ↓
https://www.minox-shop.co.il/shop#product-rogaine-double-woman

#מינוקסידיל #Rogaine #קצף #נשירתשיער #MinoxShop
""".strip() + "\n"

    vid = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v3-FEED.jpg"
    st = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{BRANCH}/exports/MinoxShop-static-scroll-stop-v3-STORY.jpg"

    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — scroll-stop static v3 (foam-clear)

**פיד:**  
{vid}

**סטורי:**  
{st}
""",
        encoding="utf-8",
    )
    (OUT / "SCORE.md").write_text(
        """# Score — scroll-stop v3 foam-clear

## Buyer test
v2 failed: box+cans only → buyer doesn't know it's foam.
v3: foam dollop visible + loud "קצף Rogaine 5% לנשים".

## Rating target
9.3+ — clear product, clear gender, clear price, one CTA.
""",
        encoding="utf-8",
    )
    (EXPORTS / "MinoxShop-static-scroll-stop-v3-CAPTION.txt").write_text(caption, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    if not (ASSETS / "product-raw.png").exists():
        shutil.copy2(
            ROOT / "reels" / "yt-foam-premium-ritual-v23" / "assets" / "product-main-women.png",
            ASSETS / "product-raw.png",
        )
    if not (ASSETS / "foam_dollop.png").exists():
        shutil.copy2(
            ROOT / "reels" / "yt-foam-weeks-v21" / "assets" / "foam_dollop.png",
            ASSETS / "foam_dollop.png",
        )
    if not (ASSETS / "main-logo.png").exists():
        shutil.copy2(
            ROOT / "reels" / "static-scroll-stop-v2" / "assets" / "main-logo.png",
            ASSETS / "main-logo.png",
        )
    if not (ASSETS / "pillow.jpg").exists():
        shutil.copy2(
            ROOT / "reels" / "static-scroll-stop-v2" / "assets" / "pillow.jpg",
            ASSETS / "pillow.jpg",
        )

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)
    feed_path = OUT / "MinoxShop_static_scroll_stop_v3_FEED.jpg"
    story_path = OUT / "MinoxShop_static_scroll_stop_v3_STORY.jpg"
    feed.save(feed_path, quality=96, optimize=True, subsampling=0)
    story.save(story_path, quality=96, optimize=True, subsampling=0)

    for src, name in [
        (feed_path, "MinoxShop-static-scroll-stop-v3-FEED.jpg"),
        (story_path, "MinoxShop-static-scroll-stop-v3-STORY.jpg"),
    ]:
        shutil.copy2(src, EXPORTS / name)
        shutil.copy2(src, SOCIAL / name)
        shutil.copy2(src, ART / name)

    shutil.copy2(feed_path, ART / "static-scroll-stop-v3-FEED.jpg")
    shutil.copy2(story_path, ART / "static-scroll-stop-v3-STORY.jpg")
    shutil.copy2(feed_path, ART / "DOWNLOAD_static_scroll_stop_v3_FEED.jpg")
    shutil.copy2(story_path, ART / "DOWNLOAD_static_scroll_stop_v3_STORY.jpg")

    write_pack()
    print("DONE", feed_path)
    print("STORY", story_path)


if __name__ == "__main__":
    main()
