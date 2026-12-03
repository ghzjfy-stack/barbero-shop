#!/usr/bin/env python3
"""MinoxShop — foam melt reel v6 (multi-model consensus cut).

Fixes from reviews:
- Melt was fake opacity pop → physical shrink/flatten (~0.8s)
- Product block too long/static → ~3s + continuous zoom + faster text
- CTA earlier; sharper Hebrew; tighter hook
~14.5s · 1080×1920
"""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 14.5
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-foam-melt-v6"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
WHITE = (252, 250, 245)
GOLD = (255, 210, 88)
NAVY = (10, 20, 38)
RED = (255, 92, 92)

# Tighter beats (consensus: product was half the ad)
HOOK_END = 1.55
PUNCH_END = 2.55
FOAM_IN = 2.70
MELT_END = 3.50          # ~0.8s physical melt
HOLD_END = 4.70
PRODUCT_END = 8.40       # ~3.7s product cinema (was ~4.7+)
# 8.40→14.5 CTA with motion

RLM = "\u200f"
MELT_DUR = MELT_END - FOAM_IN


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def live_cam(im, t, t0, t1, *, z0, z1, fx0, fx1, fy0, fy1, shake=0.0) -> Image.Image:
    span = max(0.001, t1 - t0)
    local = max(0.0, t - t0)
    u = ease_in_out(max(0.0, min(1.0, local / span)))
    breath = 0.01 * math.sin(local * 1.8)
    zoom = z0 + (z1 - z0) * u + breath
    fx = fx0 + (fx1 - fx0) * u + 0.012 * math.sin(local * 1.25)
    fy = fy0 + (fy1 - fy0) * u + 0.01 * math.cos(local * 1.1)
    if shake > 0.05:
        fx += 0.006 * shake * math.sin(local * 18)
        fy += 0.005 * shake * math.cos(local * 16)
    return cover_window(im, zoom=max(1.05, zoom), focus_x=max(0.05, min(0.95, fx)), focus_y=max(0.05, min(0.95, fy)))


def grade(im: Image.Image, contrast=1.2, bright=0.9, color=1.0) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.25, percent=140, threshold=2))


def cinematic_wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for i in range(170):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(120 * strength * (1 - i / 170))))
    for i in range(280):
        d.line([(0, H - 280 + i), (W, H - 280 + i)], fill=(0, 0, 0, int(155 * strength * (i / 280))))
    return Image.alpha_composite(base, wash).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.38) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 5.5 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def navy_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.38) / (H * 0.42)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.35)
    arr = arr + np.array((34, 60, 110), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def light_sweep(im: Image.Image, t: float, strength: float = 0.14) -> Image.Image:
    if strength <= 0.02:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = int((0.18 + 0.64 * ((math.sin(t * 0.85) + 1) * 0.5)) * W)
    for i, a in enumerate((12, 7, 3)):
        pad = 120 + i * 85
        d.ellipse((cx - pad, -160, cx + pad, H + 160), fill=(255, 236, 210, int(a * strength * 4)))
    layer = layer.filter(ImageFilter.GaussianBlur(72))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def metal_glint(im: Image.Image, t: float, amount: float = 0.55) -> Image.Image:
    if amount < 0.05:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0 = int(-200 + ((t * 0.55) % 1.0) * (W + 400))
    for i, a in enumerate((90, 55, 28)):
        bw = 38 + i * 28
        pts = [
            (x0 + i * 10, int(H * 0.22)),
            (x0 + bw + i * 10, int(H * 0.22)),
            (x0 + bw - 80 + i * 10, int(H * 0.72)),
            (x0 - 80 + i * 10, int(H * 0.72)),
        ]
        d.polygon(pts, fill=(255, 250, 235, int(a * amount)))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def punch_white(im: Image.Image, thresh: int = 235) -> Image.Image:
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).copy()
    h, w = arr.shape[:2]
    rgb = arr[:, :, :3].astype(np.int16)
    is_white = (rgb.min(axis=2) >= thresh) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 18)
    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for y, x in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1), (0, w // 2), (h - 1, w // 2)):
        if is_white[y, x]:
            q.append((y, x))
            visited[y, x] = True
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_white[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    mask = Image.fromarray((visited.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(5))
    mask = mask.filter(ImageFilter.GaussianBlur(1.4))
    m = np.asarray(mask).astype(np.float32) / 255.0
    arr[:, :, 3] = (arr[:, :, 3].astype(np.float32) * (1.0 - m)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def fit_pack(im: Image.Image, *, zoom: float = 1.0, margin_x: float = 0.05, margin_y: float = 0.20) -> Image.Image:
    bg = navy_field()
    pack = im.convert("RGBA")
    usable_w = int(W * (1 - 2 * margin_x) / zoom)
    usable_h = int(H * (1 - 2 * margin_y) / zoom)
    scale = min(usable_w / pack.width, usable_h / pack.height)
    nw, nh = max(1, int(pack.width * scale)), max(1, int(pack.height * scale))
    r = pack.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (W - nw) // 2
    y = int(H * 0.30) + (usable_h - nh) // 2
    sh = Image.new("RGBA", (nw + 120, 90), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([12, 18, nw + 90, 72], fill=(0, 0, 0, 175))
    out = bg.convert("RGBA")
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)), (x - 55, y + nh - 28))
    out.alpha_composite(r, (x, y))
    return out.convert("RGB")


def foam_layer(foam_tex: Image.Image, *, melt: float, land: float = 1.0) -> Image.Image:
    """Physical melt: shrink + flatten + thin — not a ghost opacity toggle.

    melt 0 = full dollop sitting; 1 = absorbed (almost nothing left).
    """
    melt = max(0.0, min(1.0, melt))
    land = max(0.0, min(1.0, land))
    ft = foam_tex.convert("RGBA")

    # Land pop then collapse: width spreads slightly, height flattens hard
    m = ease_in(melt)
    base_w = int(W * (0.70 + 0.22 * m))          # spreads as it sinks
    aspect = (ft.height / max(1, ft.width)) * (1.0 - 0.72 * m)  # flatten
    fh = max(8, int(base_w * aspect))
    f = ft.resize((base_w, fh), Image.Resampling.LANCZOS)

    a = np.asarray(f.split()[-1]).astype(np.float32)
    yy, xx = np.mgrid[0:fh, 0:base_w]
    r = np.sqrt(((xx - base_w * 0.5) / (base_w * 0.48)) ** 2 + ((yy - fh * 0.5) / (max(1, fh) * 0.48)) ** 2)
    fall = np.clip(1.1 - r, 0, 1) ** 1.35

    # Stay opaque while shrinking; only late melt drops alpha (last 35%)
    late = max(0.0, (m - 0.65) / 0.35)
    opacity = land * (0.96 - 0.92 * late * late)
    a = (a * fall * opacity).astype(np.uint8)
    f.putalpha(Image.fromarray(a, "L"))

    # Soften edges as it sinks into hair
    blur = 1.0 + 7.0 * m
    f = f.filter(ImageFilter.GaussianBlur(blur))

    if land < 0.99:
        pop = 0.65 + 0.35 * ease_out(land)
        nw, nh = max(1, int(f.width * pop)), max(1, int(f.height * pop))
        f = f.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox = (W - f.width) // 2
    # sinks downward into scalp as it melts
    oy = int(H * 0.30) + int(48 * m) - int(10 * (1 - land))
    canvas.alpha_composite(f, (ox, oy))
    return canvas


def wet_sheen(base: Image.Image, melt: float) -> Image.Image:
    if melt < 0.2:
        return base
    strength = min(1.0, (melt - 0.2) / 0.55) * 0.65
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = int(W * 0.5), int(H * 0.40)
    for i, a in enumerate((80, 45, 20)):
        rx, ry = 150 + i * 50, 95 + i * 35
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(18, 28, 38, int(a * strength)))
    d.ellipse([cx - 36, cy - 48, cx + 48, cy - 8], fill=(255, 255, 255, int(32 * strength)))
    layer = layer.filter(ImageFilter.GaussianBlur(26))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def beat_op(t: float, t0: float, t1: float, fade: float = 0.35) -> float:
    if t < t0 or t >= t1:
        return 0.0
    return min(ease_out(min(1.0, (t - t0) / fade)), ease_out(min(1.0, (t1 - t) / (fade * 0.85))))


def draw_lines(canvas, y, lines, *, size, fill, opacity, backdrop=False, scale=1.0):
    if opacity < 0.05:
        return
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_gap = 12
    line_h = max(th for _, th, _ in sizes) + line_gap
    block_w = max((w for w, _, _ in sizes), default=0)
    block_h = line_h * len(lines)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if backdrop:
        pad_x, pad_y = 30, 16
        d.rounded_rectangle(
            ((W - block_w) // 2 - pad_x, y - pad_y, (W + block_w) // 2 + pad_x, y + block_h - line_gap + pad_y),
            18,
            fill=(0, 0, 0, int(175 * opacity)),
        )
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, int(170 * opacity)))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    if abs(scale - 1.0) > 0.02:
        sw, sh = int(W * scale), int(H * scale)
        scaled = layer.resize((sw, sh), Image.Resampling.BILINEAR)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.paste(scaled, ((W - sw) // 2, (H - sh) // 2), scaled)
        layer = base
    canvas.paste(layer, (0, 0), layer)


def apply_logo(canvas, logo, opacity=0.9):
    if opacity < 0.05:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((72, 72), Image.Resampling.LANCZOS)  # smaller — less fight with UI
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * opacity)))
    base.alpha_composite(mark, ((W - mark.size[0]) // 2, 34))
    return base.convert("RGB")


def crossfade(a, b, u):
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a.convert("RGB"), b.convert("RGB"), u)


def flash_white(im: Image.Image, amount: float) -> Image.Image:
    if amount < 0.02:
        return im
    white = Image.new("RGB", (W, H), (255, 252, 248))
    return Image.blend(im.convert("RGB"), white, max(0.0, min(1.0, amount)))


def frame_at(i, scalp, foam_tex, cans, logo):
    t = i / FPS
    xfade = 0.22

    p_hook = live_cam(scalp, t, 0, HOOK_END + 0.2, z0=1.6, z1=1.95, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.32, shake=0.28)
    p_hook = grade(cinematic_wash(p_hook, 1.05), 1.35, 0.78, 0.9)

    p_punch = live_cam(scalp, t, HOOK_END - 0.06, PUNCH_END + 0.12, z0=1.88, z1=2.02, fx0=0.5, fx1=0.48, fy0=0.34, fy1=0.30, shake=0.1)
    p_punch = grade(cinematic_wash(p_punch, 1.1), 1.4, 0.72, 0.75)

    scalp_cam = live_cam(scalp, t, PUNCH_END - 0.05, HOLD_END + 0.15, z0=1.2, z1=1.3, fx0=0.5, fx1=0.48, fy0=0.36, fy1=0.33)
    scalp_cam = grade(scalp_cam, 1.2, 0.88, 0.96)

    if t < FOAM_IN:
        land, melt = 0.0, 0.0
    elif t < MELT_END:
        land = ease_out(min(1.0, (t - FOAM_IN) / 0.12))
        melt = ease_in_out(min(1.0, max(0.0, (t - FOAM_IN - 0.08) / max(0.001, MELT_DUR - 0.08))))
    else:
        land, melt = 1.0, 1.0

    ritual = wet_sheen(scalp_cam, melt if t >= FOAM_IN else 0.0)
    if t >= FOAM_IN - 0.02 and melt < 0.97:
        foam = foam_layer(foam_tex, melt=melt, land=land)
        ritual = Image.alpha_composite(ritual.convert("RGBA"), foam).convert("RGB")
    ritual = cinematic_wash(ritual, 0.85)
    ritual = light_sweep(ritual, t, 0.05)

    # Product + CTA share continuous push-in so frame never dies
    prod_local = max(0.0, t - HOLD_END)
    pack_zoom = 0.88 + 0.14 * ease_out(min(1.0, prod_local / 5.5)) + 0.01 * math.sin(prod_local * 1.3)
    p_prod = fit_pack(cans, zoom=pack_zoom)
    p_prod = grade(cinematic_wash(p_prod, 0.48), 1.14, 0.98, 1.06)
    p_prod = light_sweep(p_prod, t, 0.18)
    p_prod = metal_glint(p_prod, prod_local, 0.55 * min(1.0, prod_local / 0.4))

    # CTA uses same living pack (further push)
    cta_zoom = pack_zoom + 0.04 * ease_out(min(1.0, max(0.0, t - PRODUCT_END) / 2.5))
    p_cta = fit_pack(cans, zoom=cta_zoom)
    p_cta = grade(cinematic_wash(p_cta, 0.7), 1.12, 0.96, 1.04)
    p_cta = light_sweep(p_cta, t, 0.12)
    p_cta = metal_glint(p_cta, t - PRODUCT_END, 0.35)

    if t < HOOK_END:
        u = ease_in_out((t - (HOOK_END - xfade)) / xfade) if t > HOOK_END - xfade else 0.0
        canvas = crossfade(p_hook, p_punch, u)
        if HOOK_END - 0.06 < t < HOOK_END + 0.04:
            canvas = flash_white(canvas, 0.45 * (1 - abs(t - HOOK_END) / 0.06))
    elif t < PUNCH_END:
        canvas = p_punch
        if PUNCH_END - 0.05 < t < PUNCH_END + 0.03:
            canvas = flash_white(canvas, 0.3 * (1 - abs(t - PUNCH_END) / 0.05))
    elif t < HOLD_END:
        if t < PUNCH_END + xfade:
            canvas = crossfade(p_punch, ritual, ease_in_out((t - PUNCH_END) / xfade))
        else:
            canvas = ritual
    elif t < PRODUCT_END:
        if t < HOLD_END + xfade:
            canvas = crossfade(ritual, p_prod, ease_in_out((t - HOLD_END) / xfade))
        elif t > PRODUCT_END - xfade:
            canvas = crossfade(p_prod, p_cta, ease_in_out((t - (PRODUCT_END - xfade)) / xfade))
        else:
            canvas = p_prod
    else:
        canvas = p_cta

    canvas = soft_grain(canvas, i, 0.36)

    # —— Hebrew: short, natural, one idea per beat ——
    if t < HOOK_END:
        o = beat_op(t, 0.08, HOOK_END - 0.05, 0.16)
        sc = 0.92 + 0.08 * ease_out(min(1.0, max(0.0, (t - 0.08) / 0.18)))
        draw_lines(canvas, int(H * 0.28), [RLM + "רואה את הקרקפת?"], size=54, fill=WHITE, opacity=o, backdrop=True, scale=sc)
    elif t < PUNCH_END:
        o = beat_op(t, HOOK_END, PUNCH_END, 0.14)
        sc = 0.9 + 0.12 * ease_out(min(1.0, (t - HOOK_END) / 0.16))
        draw_lines(canvas, int(H * 0.40), ["זה לא נעלם לבד"], size=52, fill=RED, opacity=o, backdrop=True, scale=sc)
    elif t < MELT_END + 0.1:
        if t < FOAM_IN + 0.28:
            o = beat_op(t, FOAM_IN, FOAM_IN + 0.35, 0.1)
            draw_lines(canvas, int(H * 0.18), ["שמים קצף"], size=48, fill=WHITE, opacity=o, backdrop=True)
        else:
            o = beat_op(t, FOAM_IN + 0.22, MELT_END + 0.1, 0.14)
            draw_lines(canvas, int(H * 0.18), ["נספג מיד"], size=50, fill=GOLD, opacity=o, backdrop=True)
    elif t < HOLD_END:
        o = beat_op(t, MELT_END, HOLD_END - 0.08, 0.2)
        draw_lines(canvas, int(H * 0.70), ["בלי טפטופים · בוקר וערב"], size=36, fill=WHITE, opacity=o, backdrop=True)
    elif t < PRODUCT_END:
        # Faster product text (was dragging 3s between lines)
        o1 = beat_op(t, HOLD_END + 0.08, PRODUCT_END - 0.15, 0.22)
        o2 = beat_op(t, HOLD_END + 0.45, PRODUCT_END - 0.15, 0.22)
        o3 = beat_op(t, HOLD_END + 1.0, PRODUCT_END - 0.12, 0.22)
        draw_lines(canvas, int(H * 0.13), ["מינוקסידיל 5% · קצף"], size=44, fill=WHITE, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.21), ["Member's Mark"], size=42, fill=GOLD, opacity=o2, backdrop=True)
        draw_lines(canvas, int(H * 0.78), ["4 חודשים באריזה"], size=36, fill=WHITE, opacity=o3, backdrop=True)
    else:
        o1 = beat_op(t, PRODUCT_END, DUR, 0.22)
        o2 = beat_op(t, PRODUCT_END + 0.25, DUR, 0.22)
        draw_lines(canvas, int(H * 0.12), ["₪400"], size=96, fill=GOLD, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.24), ["משלוח עד הבית"], size=40, fill=WHITE, opacity=o2, backdrop=True)
        if o2 > 0.1:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            txt = "להזמנה עכשיו"
            fnt = font(38)
            tw, th, bb = measure(txt, fnt)
            pw, ph = tw + 74, th + 32
            x0, y0 = (W - pw) // 2, int(H * 0.80)
            d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], ph // 2, fill=(*GOLD, int(248 * o2)))
            d.text((x0 + 37 - bb[0], y0 + 16 - bb[1]), txt, font=fnt, fill=(16, 12, 4, int(255 * o2)))
            canvas.paste(layer, (0, 0), layer)

    if t >= PUNCH_END:
        canvas = apply_logo(canvas, logo, opacity=min(0.85, max(0.0, (t - PUNCH_END) / 0.35) * 0.85))
    return canvas


def make_cover(scalp: Image.Image, foam_tex: Image.Image) -> Image.Image:
    base = cover_window(scalp, zoom=1.55, focus_x=0.5, focus_y=0.34)
    base = grade(cinematic_wash(base, 1.0), 1.3, 0.82, 0.95)
    foam = foam_layer(foam_tex, melt=0.4, land=1.0)
    im = Image.alpha_composite(base.convert("RGBA"), foam).convert("RGB")
    draw_lines(im, int(H * 0.18), ["נספג מיד"], size=50, fill=GOLD, opacity=1.0, backdrop=True)
    draw_lines(im, int(H * 0.72), [RLM + "רואה את הקרקפת?"], size=42, fill=WHITE, opacity=1.0, backdrop=True)
    return soft_grain(im, 3, 0.3)


def encode(frames_dir: Path, out_mp4: Path) -> None:
    wav = frames_dir.parent / "silence.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * DUR) * 2)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%04d.jpg"),
            "-i", str(wav),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stage() -> dict:
    ASSETS.mkdir(parents=True, exist_ok=True)
    cans = punch_white(Image.open(ASSETS / "members-mark-foam-4cans.jpg").convert("RGB"))
    cans.save(ASSETS / "members-mark-foam-4cans_cut.png")
    return {
        "scalp": Image.open(ASSETS / "scalp.jpg").convert("RGB"),
        "foam_tex": Image.open(ASSETS / "foam_texture_cut.png").convert("RGBA"),
        "cans": cans,
        "logo": Image.open(ASSETS / "main-logo.png").convert("RGBA"),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    a = stage()
    print(f"foam melt v6 · {N}f @{FPS} · melt≈{MELT_DUR:.2f}s · product→{PRODUCT_END}s", flush=True)
    # melt QA around FOAM_IN=2.70 (f81) … MELT_END=3.50 (f105)
    qa_idx = (0, 30, 55, 75, 85, 95, 105, 130, 180, 240, 300, 380)
    for i in range(N):
        fr = frame_at(i, a["scalp"], a["foam_tex"], a["cans"], a["logo"])
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)
        if i in qa_idx:
            fr.save(QA / f"qa_{i:04d}.jpg", quality=93)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"melt_v6_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_foam_melt_v6_15s.mp4"
    cover = OUT / "MinoxShop_foam_melt_v6_COVER.jpg"
    encode(FRAMES, mp4)
    compact = OUT / "video_1.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(compact),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    make_cover(a["scalp"], a["foam_tex"]).save(cover, quality=95, optimize=True)
    shutil.copy2(compact, mp4)
    shutil.copy2(compact, SOCIAL / "minox-foam-melt-v6.mp4")
    shutil.copy2(cover, SOCIAL / "minox-foam-melt-v6-cover.jpg")
    shutil.copy2(compact, ART / "DOWNLOAD_MinoxShop_foam_melt_v6_15s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_foam_melt_v6_COVER.jpg")
    print("Wrote", compact, compact.stat().st_size)


if __name__ == "__main__":
    main()
