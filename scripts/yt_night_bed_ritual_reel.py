#!/usr/bin/env python3
"""YouTube Shorts — night-before-bed ritual (women foam).

Premium lifestyle ladder from women-foam v17 (hand → pillow → brush → scalp),
night-framed Hebrew copy, soft foam beat, cream product CTA.
Silent · ~14s · 1080×1920 · 30fps.
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-night-bed-ritual"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
SOCIAL = ROOT / "public" / "social"
EXPORTS = ROOT / "exports"
ART = Path("/opt/cursor/artifacts")

W, H, FPS = 1080, 1920, 30
DURATION = 14.0
N = int(DURATION * FPS)

HEB_B = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
HEB_R = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LAT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
ARIMO_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

CREAM, CREAM2 = (245, 240, 232), (252, 248, 242)
GOLD, INK, NAVY = (196, 158, 86), (22, 26, 38), (14, 28, 52)
WHITE, MUTED = (255, 255, 255), (90, 94, 108)
PRICE, PRICE_WAS, PRICE_SAVE = 758, 998, 240
PRODUCT_URL = "https://www.minox-shop.co.il/shop#product-rogaine-double-woman"


def font(size, bold=True, he=True):
    if he:
        path = HEB_B if bold else HEB_R
        if Path(ARIMO_B).exists() and bold:
            # Arimo has Hebrew + Latin; prefer when available
            try:
                return ImageFont.truetype(ARIMO_B, size)
            except OSError:
                pass
        return ImageFont.truetype(path, size)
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
    if txt.endswith("?") and any(ord(c) > 127 for c in txt[:-1]):
        he = txt[:-1].rstrip()
        probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        tw, _ = measure_mixed(probe, he, size, bold)
        qf = font(size, bold, False)
        qb = probe.textbbox((0, 0), "?", font=qf)
        qw = qb[2] - qb[0]
        total = tw + qw
        x0 = (W - total) // 2
        if shadow:
            for ox, oy, a in ((0, shadow, 160), (0, max(1, shadow // 2), 100)):
                layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
                draw_mixed_at(layer, he, x0 + qw + ox, y + oy, size, (0, 0, 0), int(a * alpha / 255), bold)
                ImageDraw.Draw(layer).text(
                    (x0 + ox - qb[0], y + oy - qb[1]), "?", font=qf, fill=(0, 0, 0, int(a * alpha / 255))
                )
                im.alpha_composite(layer)
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        draw_mixed_at(layer, he, x0 + qw, y, size, fill, alpha, bold)
        ImageDraw.Draw(layer).text((x0 - qb[0], y - qb[1]), "?", font=qf, fill=(*fill, alpha))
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
    d = ImageDraw.Draw(wash)
    d.ellipse((-200, 1000, 560, 1800), fill=(255, 220, 180, 22))
    return Image.alpha_composite(im, wash.filter(ImageFilter.GaussianBlur(70)))


def dusk_veil(im, amount):
    if amount < 0.02:
        return
    a = int(150 * max(0.0, min(1.0, amount)))
    im.alpha_composite(Image.new("RGBA", (W, H), (16, 12, 20, a)))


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


def kenburns(base, t, zoom0=1.0, zoom1=1.16, pan_y=0.1):
    z = zoom0 + (zoom1 - zoom0) * ease_in_out(max(0.0, min(1.0, t)))
    nw, nh = int(W * z), int(H * z)
    im = base.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (nw - W) // 2
    y = int((nh - H) // 2 + pan_y * (nh - H) * 0.3)
    y = max(0, min(y, nh - H))
    return im.crop((x, y, x + W, y + H)).convert("RGBA")


def bottom_scrim(im, top_y=1200, strength=1.0):
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = band.load()
    for y in range(top_y, H):
        u = (y - top_y) / max(1, H - top_y)
        a = int((0.1 + 0.82 * (u ** 1.45)) * 255 * strength)
        for x in range(W):
            px[x, y] = (6, 4, 4, a)
    im.alpha_composite(band.filter(ImageFilter.GaussianBlur(14)))


def flash_cut(im, amount):
    if amount < 0.02:
        return
    im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(210 * amount))))


def blend_rgba(a, b, t):
    t = max(0.0, min(1.0, t))
    aa = np.array(a.convert("RGBA"), dtype=np.float32)
    bb = np.array(b.convert("RGBA"), dtype=np.float32)
    out = aa * (1 - t) + bb * t
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def tension_beat(base, local, line, zoom0, zoom1, pan_y, cold=0.0):
    im = kenburns(base, local, zoom0, zoom1, pan_y)
    if cold > 0:
        arr = np.array(im).astype(np.float32)
        gray = arr.mean(axis=2, keepdims=True)
        arr = arr * (1 - 0.25 * cold) + gray * (0.25 * cold)
        arr[:, :, 2] = np.clip(arr[:, :, 2] + 8 * cold, 0, 255)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    bottom_scrim(im, 1180, 1.0)
    flash_cut(im, max(0.0, 1.0 - local / 0.06) * 0.7)
    shake = max(0.0, 1.0 - local / 0.16) * (1 if int(local * 60) % 2 == 0 else -1)
    a = int(255 * ease_out(min(1.0, local / 0.09)))
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    text_c(layer, line, 1320 + int(shake * 5), 52, WHITE, a, shadow=8)
    im.alpha_composite(layer)
    if a > 40:
        gold_rule(im, 1410, int(170 * ease_out(min(1.0, (local - 0.08) / 0.14))), a)
    return im


def soft_chip(im, txt, y, alpha, fill_bg, fill_txt, size=24):
    if alpha < 0.05:
        return
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw, th = measure_mixed(probe, txt, size, True)
    pw, ph = tw + 48, th + 22
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pw - 1, ph - 1], ph // 2, fill=fill_bg + (int(235 * alpha),))
    draw_mixed_at(pill, txt, 24, 11, size, fill_txt, int(255 * alpha), True)
    im.alpha_composite(pill, ((W - pw) // 2, y + int((1 - alpha) * 18)))


def pretty_price(im, y, alpha=255):
    if alpha < 8:
        return y
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    price, was = f"₪{PRICE}", f"₪{PRICE_WAS}"
    f_price = font(72, True, False)
    f_was = font(28, True, False)
    bb = d.textbbox((0, 0), price, font=f_price)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    wb = d.textbbox((0, 0), was, font=f_was)
    ww, wh = wb[2] - wb[0], wb[3] - wb[1]
    gap = 28
    total = tw + gap + ww
    x0 = (W - total) // 2
    d.text((x0 - bb[0], y + 4), price, font=f_price, fill=(0, 0, 0, int(90 * alpha / 255)))
    d.text((x0 - bb[0], y), price, font=f_price, fill=(*INK, alpha))
    wx = x0 + tw + gap - wb[0]
    wy = y + max(0, (th - wh) // 2 + 8)
    d.text((wx, wy), was, font=f_was, fill=(130, 134, 146, int(alpha * 0.88)))
    mid = wy + wh // 2 + 2
    d.line([(wx - 2, mid), (wx + ww + 2, mid)], fill=(130, 134, 146, int(alpha * 0.92)), width=3)
    im.alpha_composite(layer)

    he, amt = "חיסכון", f"₪{PRICE_SAVE}"
    f_he, f_amt = font(24, True, True), font(24, True, False)
    hb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), he, font=f_he, language="he")
    ab = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), amt, font=f_amt)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    aw, ah = ab[2] - ab[0], ab[3] - ab[1]
    pad_x, pad_y, gap2 = 22, 12, 12
    pill_w = aw + gap2 + hw + pad_x * 2
    pill_h = max(hh, ah) + pad_y * 2
    pill = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill_w - 1, pill_h - 1], pill_h // 2, fill=NAVY + (int(240 * alpha / 255),))
    ImageDraw.Draw(pill).text((pad_x - ab[0], (pill_h - ah) // 2 - ab[1]), amt, font=f_amt, fill=(255, 255, 255, alpha))
    ImageDraw.Draw(pill).text(
        (pad_x + aw + gap2 - hb[0], (pill_h - hh) // 2 - hb[1]), he, font=f_he, fill=(255, 255, 255, alpha), language="he"
    )
    sy = y + th + 28
    im.alpha_composite(pill, ((W - pill_w) // 2, sy))
    return sy + pill_h


def apply_logo(im, t, y=28, size=72):
    path = ASSETS / "main-logo.png"
    if not path.exists():
        return im
    logo = Image.open(path).convert("RGBA")
    s = size / max(logo.size)
    logo = logo.resize((max(1, int(logo.size[0] * s)), max(1, int(logo.size[1] * s))), Image.Resampling.LANCZOS)
    a = int(255 * ease_out(min(1.0, t / 0.35)))
    if a < 255:
        logo = logo.copy()
        logo.putalpha(logo.split()[-1].point(lambda v: int(v * a / 255)))
    im.alpha_composite(logo, ((W - logo.size[0]) // 2, y))
    return im


def load_assets():
    return {
        "hand": Image.open(ASSETS / "b0_hand.jpg").convert("RGB"),
        "pillow": Image.open(ASSETS / "b1_pillow.jpg").convert("RGB"),
        "brush": Image.open(ASSETS / "b2_brush.jpg").convert("RGB"),
        "part": Image.open(ASSETS / "b3_part.jpg").convert("RGB"),
        "foam": Image.open(ASSETS / "foam_ritual.jpg").convert("RGB"),
        "dbl": Image.open(ASSETS / "double_cut.png").convert("RGBA"),
    }


def frame_at(i, A):
    t = i / FPS

    # ---- NIGHT TENSION (lifestyle ladder) ----
    # Start on pillow — night visual, then brush / hand / scalp
    if t < 2.0:
        # hold past white-flash peak so frame 0 is a usable YT thumb
        local = max(0.12, t / 2.0)
        return tension_beat(A["pillow"], local, "לפני השינה — על הכרית", 1.04, 1.18, -0.08, cold=0.12)
    if t < 3.8:
        return tension_beat(A["brush"], (t - 2.0) / 1.8, "וגם במברשת", 1.06, 1.2, 0.05, cold=0.22)
    if t < 5.5:
        return tension_beat(A["hand"], (t - 3.8) / 1.7, "עוד שיער ביד?", 1.02, 1.14, 0.12, cold=0.08)
    if t < 7.3:
        return tension_beat(A["part"], (t - 5.5) / 1.8, "רואים כבר את הקרקפת", 1.05, 1.22, -0.1, cold=0.32)

    # ---- hope on dark → soft night ritual ----
    if t < 8.6:
        local = (t - 7.3) / 1.3
        dark = kenburns(A["part"], 0.92 + 0.08 * local, 1.05, 1.24, -0.1)
        arr = np.array(dark).astype(np.float32)
        gray = arr.mean(axis=2, keepdims=True)
        arr = arr * 0.62 + gray * 0.38
        arr[:, :, 2] = np.clip(arr[:, :, 2] + 14, 0, 255)
        dark = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        bottom_scrim(dark, 1080, 1.0)
        cream = cream_field(0.04)
        blend_t = ease_in_out(max(0.0, (local - 0.42) / 0.58))
        im = blend_rgba(dark, cream, blend_t)
        ba = int(255 * ease_out(min(1.0, max(0.0, (local - 0.06) / 0.22))))
        if ba > 20:
            pill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(pill).rounded_rectangle(
                [100, 1160, W - 100, 1480], 30, fill=(10, 12, 18, int(150 * ba / 255))
            )
            im.alpha_composite(pill)
        # two clean lines — avoid Latin "." between Hebrew (mixed-run tofu)
        text_c(im, "לילה אחד", 1220, 48, WHITE, ba, shadow=7)
        text_c(im, "פעם ביום", 1290, 48, WHITE, ba, shadow=7)
        text_c(im, "אפשר לעצור את זה", 1370, 32, (250, 240, 220), int(ba * 0.95), shadow=4)
        if ba > 40:
            gold_rule(im, 1445, int(200 * ease_out(min(1.0, (local - 0.12) / 0.25))), ba)
        return im

    # ---- foam ritual beat (real foam on scalp, not salon wash) ----
    if t < 10.5:
        local = (t - 8.6) / 1.9
        im = kenburns(A["foam"], local, 1.06, 1.16, 0.04)
        arr = np.array(im).astype(np.float32)
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.03 + 4, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.96, 0, 255)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        bottom_scrim(im, 1180, 1.0)
        # soft cut-in — no hard white flash over white foam
        soft = max(0.0, 1.0 - local / 0.18) * 0.22
        if soft > 0.02:
            im.alpha_composite(Image.new("RGBA", (W, H), (20, 14, 18, int(160 * soft))))
        a = int(255 * ease_out(min(1.0, local / 0.14)))
        text_c(im, "מריחה אחת לפני השינה", 1340, 44, WHITE, a, shadow=8)
        if a > 40:
            gold_rule(im, 1425, int(180 * ease_out(min(1.0, (local - 0.1) / 0.2))), a)
        return im

    # ---- PRODUCT + soft CTA (room for price + button) ----
    local = (t - 10.5) / 3.5
    im = cream_field(0.05 + 0.02 * math.sin(local * math.pi))
    dusk_veil(im, max(0.0, 1.0 - local / 0.28) * 0.4)

    ta = int(255 * ease_out(min(1.0, max(0.0, (local - 0.04) / 0.14))))
    text_c(im, "קצף 5% לנשים", 175, 44, INK, ta, shadow=3)
    gold_rule(im, 240, int(150 * ease_out(min(1.0, max(0.0, (local - 0.06) / 0.14)))), ta)
    text_c(im, "מארז כפול ל־8 חודשים", 268, 28, MUTED, int(ta * 0.95), shadow=2)
    soft_chip(im, "לפני השינה", 310, ease_out(min(1.0, max(0.0, (local - 0.12) / 0.14))), (255, 255, 255), (120, 70, 70), 22)
    soft_chip(im, "בלי ריח לוואי", 362, ease_out(min(1.0, max(0.0, (local - 0.2) / 0.14))), (255, 252, 246), (120, 70, 70), 20)

    pop = max(0.0, min(1.0, ease_out_back(min(1.0, max(0.0, (local - 0.08) / 0.22)))))
    dbl = A["dbl"]
    float_y = int(5 * math.sin(max(0.0, local - 0.2) * math.pi * 2.0))
    breathe = 1.0 + 0.014 * math.sin(max(0.0, local - 0.25) * math.pi * 1.6)
    ps = (0.58 + 0.08 * pop) * breathe
    pw = max(1, int(dbl.size[0] * ps))
    ph = max(1, int(dbl.size[1] * ps))
    pp = dbl.resize((pw, ph), Image.Resampling.LANCZOS)
    if pop < 1:
        pp = pp.copy()
        pp.putalpha(pp.split()[-1].point(lambda a: int(a * pop)))
    px = (W - pw) // 2
    py = 410 + int((1 - pop) * 40) + float_y
    soft_shadow(im, pp, px, py, int(140 * pop))
    if pop > 0.5:
        im.alpha_composite(reflection(pp, 0.26 * min(1, (pop - 0.5) / 0.5)), (px, py + ph - 6))
    im.alpha_composite(pp, (px, py))
    if pop > 0.75:
        diagonal_shine(im, px, py, pw, ph, (local * 1.1) % 1.0)

    pack_bottom = py + ph
    if local > 0.34:
        pa = int(255 * ease_out(min(1.0, (local - 0.34) / 0.12)))
        price_y = max(pack_bottom + 16, 980)
        bottom = pretty_price(im, price_y, pa)
        if local > 0.52:
            c2 = ease_out(min(1.0, (local - 0.52) / 0.14))
            pulse = 1.0 + 0.055 * math.sin(max(0, local - 0.55) * math.pi * 2.4)
            label = "למארז הכפול"
            f = font(36, True, True)
            bb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), label, font=f, language="he")
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            pw2, ph2 = int((tw + 80) * pulse), int((th + 32) * pulse)
            btn_y = bottom + 36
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
            text_c(im, "לפני השינה", btn_y + ph2 + 26, 28, (120, 50, 48), int(240 * c2), shadow=2)
            text_c(im, "minox-shop.co.il", btn_y + ph2 + 70, 24, MUTED, int(220 * c2), lat=True, shadow=2)

    im = apply_logo(im, t - 10.5, y=24, size=68)
    return im


def build_cover(A):
    im = kenburns(A["pillow"], 0.45, 1.1, 1.1, -0.06)
    bottom_scrim(im, 1100, 1.0)
    text_c(im, "לפני השינה — על הכרית", 1220, 46, WHITE, 255, shadow=8)
    gold_rule(im, 1310, 180, 255)
    text_c(im, "קצף 5% לנשים", 1350, 30, (250, 240, 220), 255, shadow=3)
    return im.convert("RGB")


def write_pack(mp4: Path, cover: Path):
    caption = f"""לפני השינה — על הכרית.
וגם במברשת.
עוד שיער ביד?
רואים כבר את הקרקפת.

לילה אחד · פעם ביום.
אפשר לעצור את זה.
מריחה אחת לפני השינה.

קצף Rogaine 5% לנשים — מארז כפול ל־8 חודשים · ₪{PRICE} (חיסכון ₪{PRICE_SAVE})
בלי ריח לוואי.

הזמיני עכשיו — לפני השינה
{PRODUCT_URL}

#מינוקסידיל #Rogaine #נשירתשיער #MinoxShop #קצף #לפניהשינה
""".strip() + "\n"

    (OUT / "CAPTION_he.txt").write_text(caption, encoding="utf-8")
    (OUT / "YOUTUBE-UPLOAD.md").write_text(
        f"""# YT Shorts — night bed ritual (women foam)

Silent · 14s · 1080×1920

## Files
- Video: `{mp4.relative_to(ROOT)}`
- Cover / first frame: `{cover.relative_to(ROOT)}`
- Public: `public/social/yt-night-bed-ritual.mp4`
- Caption: `reels/yt-night-bed-ritual/CAPTION_he.txt`

## Upload
1. YouTube Shorts → upload MP4 (silent OK; add trending audio in YT if you want)
2. Title: לפני השינה — על הכרית | קצף 5% לנשים
3. Paste caption from CAPTION_he.txt
4. First frame is already the pillow hook — no custom cover needed
5. Link in description: {PRODUCT_URL}

## Beats
pillow → brush → hand → scalp → hope → foam ritual → cream CTA
""".strip()
        + "\n",
        encoding="utf-8",
    )
    EXPORTS.mkdir(parents=True, exist_ok=True)
    (EXPORTS / "MinoxShop-yt-night-bed-ritual-CAPTION.txt").write_text(caption, encoding="utf-8")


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
    qa_idx = {
        0,
        int(1.0 * FPS),
        int(2.5 * FPS),
        int(4.5 * FPS),
        int(6.5 * FPS),
        int(8.0 * FPS),
        int(9.4 * FPS),
        int(11.5 * FPS),
        int(13.2 * FPS),
        N - 1,
    }
    print(f"render {N} frames @ {FPS}fps ({DURATION}s)")
    for i in range(N):
        fr = frame_at(i, A)
        fr.convert("RGB").save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in qa_idx:
            fr.convert("RGB").save(QA / f"qa_{i:04d}.jpg", quality=92)
        if i % 30 == 0:
            print(f"  {i}/{N}")

    mp4 = OUT / "MinoxShop_yt_night_bed_ritual.mp4"
    encode(mp4)
    cover = build_cover(A)
    cover_path = OUT / "MinoxShop_yt_night_bed_ritual_COVER.jpg"
    cover.save(cover_path, quality=94, optimize=True)

    # public + exports + demo
    shutil.copy2(mp4, SOCIAL / "yt-night-bed-ritual.mp4")
    shutil.copy2(cover_path, SOCIAL / "yt-night-bed-ritual-COVER.jpg")
    shutil.copy2(mp4, EXPORTS / "MinoxShop-yt-night-bed-ritual.mp4")
    shutil.copy2(cover_path, EXPORTS / "MinoxShop-yt-night-bed-ritual-COVER.jpg")
    shutil.copy2(mp4, OUT / "recording_demo.mp4")
    shutil.copy2(mp4, ART / "yt-night-bed-ritual.mp4")
    shutil.copy2(cover_path, ART / "yt-night-bed-ritual-COVER.jpg")

    write_pack(mp4, cover_path)
    print("DONE", mp4)
    print("COVER", cover_path)


if __name__ == "__main__":
    main()
