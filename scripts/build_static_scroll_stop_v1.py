#!/usr/bin/env python3
"""MinoxShop static — scroll-stop v1 (record chase).

Steal PHR structure, keep Minox craft:
1) Impossible-to-skip real photo (pillow hair)
2) One sharp Hebrew line
3) One big price
4) One CTA
No gold-clinic template. No icon row. No AI surreal.
1080×1350 feed + 1080×1920 story.
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "static-scroll-stop-v1"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

GOLD = (214, 178, 98)
WHITE = (255, 252, 248)
INK = (18, 16, 14)
NAVY = (12, 22, 42)
MUTED = (210, 204, 196)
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


def grade(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Color(im).enhance(0.95)
    im = ImageEnhance.Brightness(im).enhance(0.92)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=120, threshold=2))
    arr = np.array(im, dtype=np.float32)
    n = np.random.default_rng(7).normal(0, 2.2, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def bottom_scrim(im: Image.Image, top: int, strength=1.0):
    w, h = im.size
    band = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = band.load()
    for y in range(top, h):
        u = (y - top) / max(1, h - top)
        a = int((0.15 + 0.85 * (u ** 1.35)) * 255 * strength)
        for x in range(w):
            px[x, y] = (6, 4, 6, a)
    out = im.convert("RGBA")
    out.alpha_composite(band.filter(ImageFilter.GaussianBlur(16)))
    return out


def draw_he(im, text, *, y, size, fill, bold=True, shadow=True):
    w = im.width
    fnt = font(size, bold=bold, he=True)
    tw, th, bb = measure(text, fnt, he=True)
    x = (w - tw) // 2 - bb[0]
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        d.text((x, y - bb[1] + 3), text, font=fnt, fill=(0, 0, 0, 160), language="he")
        d.text((x, y - bb[1] + 1), text, font=fnt, fill=(0, 0, 0, 100), language="he")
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


def product_badge(im, *, max_w: int, y: int):
    prod = Image.open(ASSETS / "product_cut.png").convert("RGBA")
    sc = max_w / prod.size[0]
    pw, ph = max_w, int(prod.size[1] * sc)
    pp = prod.resize((pw, ph), Image.Resampling.LANCZOS)
    # soft shadow
    sh = Image.new("RGBA", (pw + 40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([8, 8, pw + 28, 32], fill=(20, 12, 8, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), ((im.width - pw) // 2 - 20, y + ph - 8))
    im.alpha_composite(pp, ((im.width - pw) // 2, y))
    return ph


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    # Photo takes ~58% — leave real room for price + CTA (PHR clarity)
    photo_h = int(h * (0.62 if story else 0.58))
    pillow = grade(cover(Image.open(ASSETS / "pillow.jpg"), w, photo_h, fx=0.48, fy=0.42, zoom=1.12))
    canvas = Image.new("RGB", (w, h), NAVY)
    canvas.paste(pillow, (0, 0))
    im = canvas.convert("RGBA")
    im = bottom_scrim(im, int(photo_h * 0.52), 1.0)

    logo(im, size=90 if story else 84, y=32 if story else 26, alpha=250)

    # ONE sharp line on the photo
    headline_y = int(photo_h * 0.76)
    draw_he(im, "עוד שיער על הכרית?", y=headline_y, size=58 if story else 54, fill=WHITE)
    gold_rule(im, headline_y + 82, 172)

    # Offer band
    band_top = photo_h - 24
    wash = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(wash).rectangle([0, band_top, w, h], fill=NAVY + (252,))
    fade = Image.new("RGBA", (w, 70), (0, 0, 0, 0))
    fp = fade.load()
    for y in range(70):
        a = int(252 * (y / 69) ** 1.15)
        for x in range(w):
            fp[x, y] = (*NAVY, a)
    im.alpha_composite(fade, (0, band_top - 36))
    im.alpha_composite(wash)

    # Compact product — never cover the price
    prod_y = band_top + (10 if story else 6)
    ph = product_badge(im, max_w=int(w * (0.34 if story else 0.36)), y=prod_y)

    # ONE big price — always below product with air
    price_y = prod_y + ph + (8 if story else 4)
    draw_lat(im, f"₪{PRICE}", y=price_y, size=78 if story else 74, fill=WHITE)

    row_y = price_y + 88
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
    d.text((x0 + tw1 + gap - bb2[0], row_y - bb2[1] + 1), save, font=f_save, fill=GOLD + (255,), language="he")
    im.alpha_composite(layer)

    draw_he(im, "קצף 5% לנשים · מארז כפול", y=row_y + 46, size=27, fill=MUTED, bold=True, shadow=False)

    # ONE CTA — fixed near bottom, never overlapping price
    cta = "הזמיני עכשיו"
    f_cta = font(36, bold=True, he=True)
    tw, th, bb = measure(cta, f_cta, he=True)
    pw, ph2 = tw + 90, th + 32
    btn_y = h - (160 if story else 128)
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
    draw_lat(im, "minox-shop.co.il", y=btn_y + ph2 + 20, size=24, fill=MUTED, shadow=False)

    return im.convert("RGB")


def write_pack(feed: Path, story: Path):
    caption = f"""עוד שיער על הכרית?

אל תתני לזה להמשיך.
קצף Rogaine 5% לנשים — מריחה אחת ביום.
מארז כפול ל־8 חודשים · ₪{PRICE} (במקום ₪{PRICE_WAS})
חיסכון ₪{SAVE} · בלי ריח לוואי.

הזמיני עכשיו ↓
https://www.minox-shop.co.il/shop#product-rogaine-double-woman

#מינוקסידיל #Rogaine #נשירתשיער #MinoxShop #קצף
""".strip() + "\n"

    branch = "cursor/static-scroll-stop-v1-75a4"
    vid = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{branch}/exports/MinoxShop-static-scroll-stop-v1-FEED.jpg"
    st = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{branch}/exports/MinoxShop-static-scroll-stop-v1-STORY.jpg"

    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — scroll-stop static v1

**פיד:**  
{vid}

**סטורי:**  
{st}
""",
        encoding="utf-8",
    )
    (OUT / "SCORE.md").write_text(
        """# Score plan — scroll-stop v1

PHR levers kept:
- Can't-skip visual (real pillow)
- One sharp line
- One big price
- One CTA

Minox craft kept:
- Real photo, not clinic AI
- Navy/gold quiet, no icon row
- Brand logo present
""",
        encoding="utf-8",
    )
    (EXPORTS / "MinoxShop-static-scroll-stop-v1-CAPTION.txt").write_text(caption, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)
    feed_path = OUT / "MinoxShop_static_scroll_stop_v1_FEED.jpg"
    story_path = OUT / "MinoxShop_static_scroll_stop_v1_STORY.jpg"
    feed.save(feed_path, quality=95, optimize=True)
    story.save(story_path, quality=95, optimize=True)

    for src, name in [
        (feed_path, "MinoxShop-static-scroll-stop-v1-FEED.jpg"),
        (story_path, "MinoxShop-static-scroll-stop-v1-STORY.jpg"),
    ]:
        shutil.copy2(src, EXPORTS / name)
        shutil.copy2(src, SOCIAL / name.replace("MinoxShop-", "").replace("-", "_") if False else SOCIAL / name)
        shutil.copy2(src, ART / name)

    # cleaner public names
    shutil.copy2(feed_path, SOCIAL / "static-scroll-stop-v1-FEED.jpg")
    shutil.copy2(story_path, SOCIAL / "static-scroll-stop-v1-STORY.jpg")
    shutil.copy2(feed_path, ART / "static-scroll-stop-v1-FEED.jpg")
    shutil.copy2(story_path, ART / "static-scroll-stop-v1-STORY.jpg")

    write_pack(feed_path, story_path)
    print("DONE", feed_path)
    print("STORY", story_path)


if __name__ == "__main__":
    main()
