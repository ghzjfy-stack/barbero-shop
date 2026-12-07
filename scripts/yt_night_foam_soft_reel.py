#!/usr/bin/env python3
"""YouTube Shorts — soft night foam ritual (women).

NOT the shed ladder (pillow/brush-clump/hand) already uploaded as women-foam v18.
Same premium craft: live soft comb → foam beauty → apply → cream CTA.
Silent · ~13.5s · 1080×1920 · 30fps.
"""
from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-night-foam-soft"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
SOCIAL = ROOT / "public" / "social"
EXPORTS = ROOT / "exports"
ART = Path("/opt/cursor/artifacts")
BRUSH_DIR = ASSETS / "brush_frames"

W, H, FPS = 1080, 1920, 30
DURATION = 13.5
N = int(DURATION * FPS)

ARIMO = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
HEB_B = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
HEB_R = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LAT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

CREAM, CREAM2 = (245, 240, 232), (252, 248, 242)
GOLD, INK, NAVY = (196, 158, 86), (22, 26, 38), (14, 28, 52)
WHITE, MUTED = (255, 255, 255), (90, 94, 108)
PRICE, PRICE_WAS, PRICE_SAVE = 758, 998, 240
PRODUCT_URL = "https://www.minox-shop.co.il/shop#product-rogaine-double-woman"


def font(size, bold=True, he=True):
    if he:
        if Path(ARIMO).exists():
            try:
                return ImageFont.truetype(ARIMO, size)
            except OSError:
                pass
        return ImageFont.truetype(HEB_B if bold else HEB_R, size)
    return ImageFont.truetype(LAT_B if bold else LAT_R, size)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def is_latin_glyph(ch):
    o = ord(ch)
    if ch in "?!.·|:;,/\\-+*=#%&@'\"₪$€£()[]{}<>":
        return True
    if 48 <= o <= 57 or 65 <= o <= 90 or 97 <= o <= 122:
        return True
    return False


def text_bb(draw, text, fnt, language=None):
    kw = {"language": language} if language else {}
    bb = draw.textbbox((0, 0), text, font=fnt, **kw)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def measure_mixed(draw, text, size, bold=True):
    f_he, f_lat = font(size, bold, True), font(size, bold, False)
    total = i = 0
    while i < len(text):
        lat = is_latin_glyph(text[i])
        j = i + 1
        while j < len(text) and is_latin_glyph(text[j]) == lat:
            j += 1
        tw, _, _ = text_bb(draw, text[i:j], f_lat if lat else f_he, None if lat else "he")
        total += tw
        i = j
    _, th, _ = text_bb(draw, "א", f_he, "he")
    return total, th


def draw_mixed_at(layer, text, x_left, y, size, fill, alpha=255, bold=True):
    if alpha < 8:
        return 0
    d = ImageDraw.Draw(layer)
    f_he, f_lat = font(size, bold, True), font(size, bold, False)
    runs, i = [], 0
    while i < len(text):
        lat = is_latin_glyph(text[i])
        j = i + 1
        while j < len(text) and is_latin_glyph(text[j]) == lat:
            j += 1
        runs.append((text[i:j], lat))
        i = j
    widths = []
    for chunk, lat in reversed(runs):
        fnt = f_lat if lat else f_he
        tw, th, bb = text_bb(d, chunk, fnt, None if lat else "he")
        widths.append((chunk, lat, fnt, tw, th, bb))
    x = x_left
    color = (*fill[:3], int(alpha))
    for chunk, lat, fnt, tw, th, bb in widths:
        xy = (x - bb[0], y - bb[1])
        if lat:
            d.text(xy, chunk, font=fnt, fill=color)
        else:
            d.text(xy, chunk, font=fnt, fill=color, language="he")
        x += tw
    return sum(w[3] for w in widths)


def text_c(im, txt, y, size, fill, alpha=255, bold=True, shadow=6, lat=False):
    if alpha < 8:
        return
    if lat:
        f = font(size, bold, False)
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bb = d.textbbox((0, 0), txt, font=f)
        x = (W - (bb[2] - bb[0])) // 2 - bb[0]
        for ox, oy, a in ((0, shadow, 160), (0, max(1, shadow // 2), 100)):
            d.text((x + ox, y + oy), txt, font=f, fill=(0, 0, 0, int(a * alpha / 255)))
        d.text((x, y), txt, font=f, fill=(*fill, alpha))
        im.alpha_composite(layer)
        return
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw, _ = measure_mixed(probe, txt, size, bold)
    x = (W - tw) // 2
    if shadow:
        for ox, oy, a in ((0, shadow, 160), (0, max(1, shadow // 2), 100)):
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            draw_mixed_at(layer, txt, x + ox, y + oy, size, (0, 0, 0), int(a * alpha / 255), bold)
            im.alpha_composite(layer)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw_mixed_at(layer, txt, x, y, size, fill, alpha, bold)
    im.alpha_composite(layer)


def cream_field(warm=0.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H * 0.42
    r = np.sqrt(((xx - cx) / (W * 0.75)) ** 2 + ((yy - cy) / (H * 0.9)) ** 2)
    mix = np.clip(1 - 0.2 * r, 0.75, 1.0)
    arr = np.array(CREAM, np.float32) + (np.array(CREAM2, np.float32) - np.array(CREAM, np.float32)) * mix[:, :, None]
    arr[:, :, 0] = np.clip(arr[:, :, 0] + 6 * warm, 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] + 3 * warm, 0, 255)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(wash).ellipse((-200, 1000, 560, 1800), fill=(255, 220, 180, 22))
    return Image.alpha_composite(im, wash.filter(ImageFilter.GaussianBlur(70)))


def dusk_veil(im, amount):
    if amount < 0.02:
        return
    im.alpha_composite(Image.new("RGBA", (W, H), (16, 12, 20, int(150 * max(0.0, min(1.0, amount))))))


def gold_rule(im, y, width, alpha=255):
    if width < 4 or alpha < 8:
        return
    ImageDraw.Draw(im).rounded_rectangle(
        [(W - width) // 2, y, (W + width) // 2, y + 4], 2, fill=GOLD + (alpha,)
    )


def soft_shadow(c, box, x, y, a=120):
    sh = Image.new("RGBA", (box.size[0] + 70, 64), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 16, box.size[0] + 55, 46], fill=(30, 22, 14, int(a * 0.55)))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (x - 35, y + box.size[1] - 10))


def reflection(p, op=0.28, frac=0.3):
    f = p.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    f = ImageEnhance.Brightness(f).enhance(0.42)
    w, h = f.size
    h2 = max(8, int(h * frac))
    f = f.crop((0, 0, w, h2))
    fade = Image.new("L", (w, h2), 0)
    d = ImageDraw.Draw(fade)
    for i in range(h2):
        d.line([(0, i), (w, i)], fill=int(255 * op * max(0.0, 1 - i / (h2 * 0.92))))
    f.putalpha(fade)
    return f.filter(ImageFilter.GaussianBlur(3.2))


def diagonal_shine(im, x, y, w, h, phase):
    u = max(0.0, min(1.0, phase))
    if u <= 0.02 or u >= 0.98:
        return
    band_w = max(40, int(w * 0.2))
    band = Image.new("RGBA", (band_w, h), (0, 0, 0, 0))
    px = band.load()
    for i in range(band_w):
        a = int(55 * math.sin(math.pi * i / max(1, band_w - 1)))
        for j in range(h):
            px[i, j] = (255, 250, 235, a)
    sheared = Image.new("RGBA", (w + band_w, h), (0, 0, 0, 0))
    for j in range(h):
        ox = int((j / max(1, h - 1)) * band_w * 0.5)
        sheared.alpha_composite(band.crop((0, j, band_w, j + 1)), (ox, j))
    cx = int(x - band_w + u * (w + band_w * 2))
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    layer.alpha_composite(sheared.crop((0, 0, w, h)).filter(ImageFilter.GaussianBlur(5)), (cx, y))
    im.alpha_composite(layer)


def cover_fit(im: Image.Image, zoom=1.08, fx=0.5, fy=0.45) -> Image.Image:
    base = im.convert("RGB")
    sw, sh = base.size
    scale = max(W / sw, H / sh) * zoom
    nw, nh = max(W + 2, int(sw * scale)), max(H + 2, int(sh * scale))
    r = base.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - W, (nw - W) * fx)))
    y = int(max(0, min(nh - H, (nh - H) * fy)))
    return r.crop((x, y, x + W, y + H)).convert("RGBA")


def kenburns(base, t, zoom0=1.06, zoom1=1.16, fx0=0.5, fx1=0.5, fy0=0.42, fy1=0.48):
    u = ease_in_out(max(0.0, min(1.0, t)))
    z = zoom0 + (zoom1 - zoom0) * u
    fx = fx0 + (fx1 - fx0) * u
    fy = fy0 + (fy1 - fy0) * u
    return cover_fit(base, z, fx, fy)


def bottom_scrim(im, top_y=1180, strength=1.0):
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = band.load()
    for y in range(top_y, H):
        u = (y - top_y) / max(1, H - top_y)
        a = int((0.08 + 0.82 * (u ** 1.4)) * 255 * strength)
        for x in range(W):
            px[x, y] = (6, 4, 4, a)
    im.alpha_composite(band.filter(ImageFilter.GaussianBlur(14)))


def grade_warm(im, amount=0.12):
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    arr[:, :, 0] = np.clip(arr[:, :, 0] * (1 + 0.04 * amount) + 8 * amount, 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * (1 - 0.06 * amount), 0, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def soft_chip(im, txt, y, alpha, fill_bg, fill_txt, size=22):
    if alpha < 0.05:
        return
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw, th = measure_mixed(probe, txt, size, True)
    pw, ph = tw + 48, th + 22
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pw - 1, ph - 1], ph // 2, fill=fill_bg + (int(235 * alpha),))
    draw_mixed_at(pill, txt, 24, 11, size, fill_txt, int(255 * alpha), True)
    im.alpha_composite(pill, ((W - pw) // 2, y + int((1 - alpha) * 14)))


def pretty_price(im, y, alpha=255):
    if alpha < 8:
        return y
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    price, was = f"₪{PRICE}", f"₪{PRICE_WAS}"
    f_price = font(68, True, False)
    f_was = font(26, True, False)
    bb = d.textbbox((0, 0), price, font=f_price)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    wb = d.textbbox((0, 0), was, font=f_was)
    ww, wh = wb[2] - wb[0], wb[3] - wb[1]
    gap = 26
    x0 = (W - (tw + gap + ww)) // 2
    d.text((x0 - bb[0], y + 3), price, font=f_price, fill=(0, 0, 0, int(80 * alpha / 255)))
    d.text((x0 - bb[0], y), price, font=f_price, fill=(*INK, alpha))
    wx = x0 + tw + gap - wb[0]
    wy = y + max(0, (th - wh) // 2 + 6)
    d.text((wx, wy), was, font=f_was, fill=(130, 134, 146, int(alpha * 0.88)))
    mid = wy + wh // 2 + 2
    d.line([(wx - 2, mid), (wx + ww + 2, mid)], fill=(130, 134, 146, int(alpha * 0.92)), width=3)
    im.alpha_composite(layer)

    he, amt = "חיסכון", f"₪{PRICE_SAVE}"
    f_he, f_amt = font(22, True, True), font(22, True, False)
    hb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), he, font=f_he, language="he")
    ab = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), amt, font=f_amt)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    aw, ah = ab[2] - ab[0], ab[3] - ab[1]
    pad_x, pad_y, gap2 = 20, 10, 10
    pill_w = aw + gap2 + hw + pad_x * 2
    pill_h = max(hh, ah) + pad_y * 2
    pill = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill_w - 1, pill_h - 1], pill_h // 2, fill=NAVY + (int(240 * alpha / 255),))
    ImageDraw.Draw(pill).text((pad_x - ab[0], (pill_h - ah) // 2 - ab[1]), amt, font=f_amt, fill=(255, 255, 255, alpha))
    ImageDraw.Draw(pill).text(
        (pad_x + aw + gap2 - hb[0], (pill_h - hh) // 2 - hb[1]), he, font=f_he, fill=(255, 255, 255, alpha), language="he"
    )
    sy = y + th + 24
    im.alpha_composite(pill, ((W - pill_w) // 2, sy))
    return sy + pill_h


def apply_logo(im, t, y=24, size=96, alpha_scale=1.0):
    path = ASSETS / "main-logo.png"
    if not path.exists():
        return im
    logo = Image.open(path).convert("RGBA")
    s = size / max(logo.size)
    logo = logo.resize((max(1, int(logo.size[0] * s)), max(1, int(logo.size[1] * s))), Image.Resampling.LANCZOS)
    a = int(255 * ease_out(min(1.0, max(0.0, t) / 0.28)) * alpha_scale)
    if a < 255:
        logo = logo.copy()
        logo.putalpha(logo.split()[-1].point(lambda v: int(v * a / 255)))
    im.alpha_composite(logo, ((W - logo.size[0]) // 2, y))
    return im


def load_assets():
    brush = sorted(BRUSH_DIR.glob("b_*.jpg"))
    return {
        "brush_frames": [Image.open(p).convert("RGB") for p in brush],
        "dollop": Image.open(ASSETS / "foam_dollop_photo.jpg").convert("RGB"),
        "hair": Image.open(ASSETS / "women_hands_hair.jpg").convert("RGB"),
        "product": Image.open(ASSETS / "product_cut.png").convert("RGBA"),
    }


def lifestyle_line(im, line, local, y=1340, size=46):
    bottom_scrim(im, 1160, 1.0)
    a = int(255 * ease_out(min(1.0, local / 0.14)))
    text_c(im, line, y, size, WHITE, a, shadow=8)
    if a > 40:
        gold_rule(im, y + 90, int(170 * ease_out(min(1.0, (local - 0.08) / 0.18))), a)
    return im


def frame_at(i, A):
    t = i / FPS

    # 1) LIVE blonde woman comb — crop toward face/hair (less hand)
    if t < 2.5:
        local = t / 2.5
        frames = A["brush_frames"]
        idx = min(len(frames) - 1, int(0.15 * len(frames) + local * 0.7 * (len(frames) - 1)))
        im = cover_fit(frames[idx], zoom=1.12 + 0.04 * local, fx=0.42, fy=0.58)
        im = grade_warm(im, 0.2)
        im = lifestyle_line(im, "רגע לפני השינה", max(0.15, local))
        return apply_logo(im, t - 0.35, y=36, size=78, alpha_scale=0.88)

    # 2) foam beauty — sales benefit
    if t < 4.7:
        local = (t - 2.5) / 2.2
        im = kenburns(A["dollop"], local, 1.08, 1.2, 0.5, 0.5, 0.48, 0.42)
        arr = np.array(im).astype(np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W * 0.7)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2)
        arr *= np.clip(1.05 - 0.35 * r, 0.55, 1.0)[:, :, None]
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        im = lifestyle_line(im, "הקצף שעוצר את הנשירה", local, y=1340, size=42)
        return apply_logo(im, t - 2.5, y=36, size=78, alpha_scale=0.9)

    # 3) clearly feminine long-hair ritual (NO crown/MPB plates)
    if t < 7.2:
        local = (t - 4.7) / 2.5
        im = kenburns(A["hair"], local, 1.04, 1.12, 0.5, 0.52, 0.38, 0.46)
        im = grade_warm(im, 0.12)
        im = lifestyle_line(im, "מריחה אחת ביום — ודי", local, size=44)
        return apply_logo(im, t - 4.7, y=36, size=78, alpha_scale=0.9)

    # 4) urgency bridge on soft dark — still women hair underneath
    if t < 9.0:
        local = (t - 7.2) / 1.8
        im = kenburns(A["hair"], 0.85 + 0.15 * local, 1.1, 1.16, 0.5, 0.5, 0.42, 0.4)
        arr = np.array(im).astype(np.float32)
        gray = arr.mean(axis=2, keepdims=True)
        arr = arr * 0.55 + gray * 0.45
        arr[:, :, 2] = np.clip(arr[:, :, 2] + 10, 0, 255)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        bottom_scrim(im, 1100, 1.0)
        dusk_veil(im, 0.22)
        ta = int(255 * ease_out(min(1.0, local / 0.14)))
        text_c(im, "לפני שהקרקפת", 1260, 46, WHITE, ta, shadow=7)
        text_c(im, "מתרחבת", 1340, 46, WHITE, ta, shadow=7)
        if ta > 40:
            gold_rule(im, 1435, int(190 * ease_out(min(1.0, (local - 0.1) / 0.2))), ta)
        return apply_logo(im, t - 7.2, y=36, size=78, alpha_scale=0.92)

    # 5) cream product CTA — bigger logo, stronger CTA
    local = (t - 9.0) / 4.5
    im = cream_field(0.05 + 0.02 * math.sin(local * math.pi))
    dusk_veil(im, max(0.0, 1.0 - local / 0.28) * 0.32)

    ta = int(255 * ease_out(min(1.0, max(0.0, (local - 0.04) / 0.14))))
    text_c(im, "קצף 5% לנשים", 155, 46, INK, ta, shadow=3)
    gold_rule(im, 222, int(160 * ease_out(min(1.0, max(0.0, (local - 0.06) / 0.14)))), ta)
    text_c(im, "מארז כפול ל־8 חודשים", 250, 28, MUTED, int(ta * 0.95), shadow=2)
    soft_chip(im, "מריחה אחת ביום", 294, ease_out(min(1.0, max(0.0, (local - 0.12) / 0.14))), (255, 255, 255), (120, 70, 70), 22)
    soft_chip(im, "בלי ריח לוואי", 346, ease_out(min(1.0, max(0.0, (local - 0.2) / 0.14))), (255, 252, 246), (120, 70, 70), 20)

    pop = max(0.0, min(1.0, ease_out_back(min(1.0, max(0.0, (local - 0.08) / 0.22)))))
    dbl = A["product"]
    float_y = int(5 * math.sin(max(0.0, local - 0.2) * math.pi * 2.0))
    breathe = 1.0 + 0.014 * math.sin(max(0.0, local - 0.25) * math.pi * 1.6)
    ps = (0.54 + 0.08 * pop) * breathe
    pw = max(1, int(dbl.size[0] * ps))
    ph = max(1, int(dbl.size[1] * ps))
    pp = dbl.resize((pw, ph), Image.Resampling.LANCZOS)
    if pop < 1:
        pp = pp.copy()
        pp.putalpha(pp.split()[-1].point(lambda a: int(a * pop)))
    px = (W - pw) // 2
    py = 400 + int((1 - pop) * 36) + float_y
    soft_shadow(im, pp, px, py, int(140 * pop))
    if pop > 0.5:
        im.alpha_composite(reflection(pp, 0.26 * min(1, (pop - 0.5) / 0.5)), (px, py + ph - 6))
    im.alpha_composite(pp, (px, py))
    if pop > 0.75:
        diagonal_shine(im, px, py, pw, ph, (local * 1.1) % 1.0)

    pack_bottom = py + ph
    if local > 0.32:
        pa = int(255 * ease_out(min(1.0, (local - 0.32) / 0.12)))
        bottom = pretty_price(im, max(pack_bottom + 12, 960), pa)
        if local > 0.48:
            c2 = ease_out(min(1.0, (local - 0.48) / 0.14))
            pulse = 1.0 + 0.055 * math.sin(max(0, local - 0.5) * math.pi * 2.3)
            label = "הזמיני עכשיו"
            f = font(38, True, True)
            bb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), label, font=f, language="he")
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            pw2, ph2 = int((tw + 88) * pulse), int((th + 34) * pulse)
            btn_y = bottom + 30
            btn = Image.new("RGBA", (pw2, ph2), (0, 0, 0, 0))
            ImageDraw.Draw(btn).rounded_rectangle(
                [0, 0, pw2 - 1, ph2 - 1], ph2 // 2, fill=NAVY + (int(250 * c2),)
            )
            ImageDraw.Draw(btn).text(
                ((pw2 - tw) // 2 - bb[0], (ph2 - th) // 2 - bb[1]),
                label,
                font=f,
                fill=(255, 255, 255, int(255 * c2)),
                language="he",
            )
            im.alpha_composite(btn, ((W - pw2) // 2, btn_y))
            text_c(im, "לפני שהנשירה מחמירה", btn_y + ph2 + 24, 28, (120, 50, 48), int(245 * c2), shadow=2)
            text_c(im, "minox-shop.co.il", btn_y + ph2 + 66, 24, MUTED, int(220 * c2), lat=True, shadow=2)

    im = apply_logo(im, t - 9.0, y=18, size=110, alpha_scale=1.0)
    return im


def build_cover(A):
    frames = A["brush_frames"]
    im = cover_fit(frames[min(22, len(frames) - 1)], zoom=1.14, fx=0.42, fy=0.58)
    im = grade_warm(im, 0.22)
    bottom_scrim(im, 1120, 1.0)
    text_c(im, "רגע לפני השינה", 1220, 48, WHITE, 255, shadow=8)
    gold_rule(im, 1315, 180, 255)
    text_c(im, "קצף 5% לנשים", 1355, 30, (250, 240, 220), 255, shadow=3)
    im = apply_logo(im, 2.0, y=36, size=90, alpha_scale=1.0)
    return im.convert("RGB")


def write_pack():
    caption = f"""רגע לפני השינה.
הקצף שעוצר את הנשירה.
מריחה אחת ביום — ודי.
לפני שהקרקפת מתרחבת.

קצף Rogaine 5% לנשים — מארז כפול ל־8 חודשים · ₪{PRICE} (חיסכון ₪{PRICE_SAVE})
בלי ריח לוואי.

הזמיני עכשיו — לפני שהנשירה מחמירה
{PRODUCT_URL}

#מינוקסידיל #Rogaine #נשירתשיער #MinoxShop #קצף #לפניהשינה
""".strip() + "\n"

    (OUT / "CAPTION_he.txt").write_text(caption, encoding="utf-8")
    branch = "cursor/yt-night-foam-soft-95-75a4"
    vid = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{branch}/exports/MinoxShop-yt-night-foam-soft.mp4"
    cov = f"https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@{branch}/exports/MinoxShop-yt-night-foam-soft-COVER.jpg"
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — soft night foam ritual 9.5

**וידאו:**  
{vid}

**קאבר:**  
{cov}

**דף:** `download-night-foam-soft/index.html`
""",
        encoding="utf-8",
    )
    (OUT / "YOUTUBE-UPLOAD.md").write_text(
        f"""# YT Shorts — soft night foam ritual (9.5 polish)

Women-only lifestyle · stronger Hebrew · bigger MinoxShop logo.

Silent · 13.5s · 1080×1920

## Download
- {vid}
- {cov}

## Title
רגע לפני השינה | קצף 5% לנשים

## Caption
See CAPTION_he.txt
""",
        encoding="utf-8",
    )
    (OUT / "SCORE.md").write_text(
        """# Score target — soft night foam 9.5

Fixes vs prior:
- Removed crown/MPB plates that read male
- Women-clear beats: blonde comb → foam → long-hair ritual → urgency → CTA
- Stronger sales Hebrew
- Bigger MinoxShop logo on lifestyle + CTA
""",
        encoding="utf-8",
    )
    (EXPORTS / "MinoxShop-yt-night-foam-soft-CAPTION.txt").write_text(caption, encoding="utf-8")


def encode(out: Path):
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(FRAMES / "f_%04d.jpg"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-an", "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def main():
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    A = load_assets()
    assert A["brush_frames"], "missing brush frames"
    qa = {0, 30, 75, 120, 180, 240, 300, 360, N - 1}
    print(f"render {N} frames")
    for i in range(N):
        fr = frame_at(i, A)
        fr.convert("RGB").save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in qa:
            fr.convert("RGB").save(QA / f"qa_{i:04d}.jpg", quality=92)
        if i % 30 == 0:
            print(f"  {i}/{N}")

    mp4 = OUT / "MinoxShop_yt_night_foam_soft.mp4"
    encode(mp4)
    cover = build_cover(A)
    cover_path = OUT / "MinoxShop_yt_night_foam_soft_COVER.jpg"
    cover.save(cover_path, quality=94, optimize=True)

    shutil.copy2(mp4, SOCIAL / "yt-night-foam-soft.mp4")
    shutil.copy2(cover_path, SOCIAL / "yt-night-foam-soft-COVER.jpg")
    shutil.copy2(mp4, EXPORTS / "MinoxShop-yt-night-foam-soft.mp4")
    shutil.copy2(cover_path, EXPORTS / "MinoxShop-yt-night-foam-soft-COVER.jpg")
    shutil.copy2(mp4, OUT / "recording_demo.mp4")
    shutil.copy2(mp4, ART / "yt-night-foam-soft.mp4")
    shutil.copy2(cover_path, ART / "yt-night-foam-soft-COVER.jpg")
    write_pack()
    print("DONE", mp4)


if __name__ == "__main__":
    main()
