#!/usr/bin/env python3
"""MinoxShop — foam melt reel v10 (v9 timing trim only).

Same look/copy as v9. Fix: product lines clear 0.2s before ₪400; end ~1.2s shorter.
~9.0s · 1080×1920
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

W, H, FPS, DUR = 1080, 1920, 30, 9.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-foam-melt-v10"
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

# Same scalp beats as v8; pack closer tightened (less end drag)
HOOK_END = 1.00
PUNCH_END = 1.80
FOAM_IN = 1.85
FOAM_HOLD = 2.20         # full dollop before melt
MELT_END = 3.05          # ~0.85s smooth absorb
HOLD_END = 4.70          # wet after + claim
# 4.70→9.0 pack+price (no product/price overlap; tighter end)

RLM = "\u200f"
MELT_DUR = MELT_END - FOAM_HOLD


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


def foam_layer(foam_tex: Image.Image, underlay: Image.Image, *, melt: float, land: float = 1.0) -> Image.Image:
    """Smooth absorb: flatten + nest + rising transparency (no hard pop-out)."""
    melt = max(0.0, min(1.0, melt))
    land = max(0.0, min(1.0, land))
    # Gentler physical curve — shrink/soften before alpha dies
    m = ease_in_out(melt)
    ft = foam_tex.convert("RGBA")

    tw = int(W * (0.46 + 0.14 * m))
    aspect = (ft.height / max(1, ft.width)) * (1.0 - 0.78 * m)
    fh = max(8, int(tw * aspect))
    f = ft.resize((tw, fh), Image.Resampling.LANCZOS)

    # Bubble soften starts early, ramps smoothly (not a mid-melt jump)
    if m > 0.08:
        blur = 0.35 + 5.2 * ((m - 0.08) / 0.92) ** 1.15
        f = f.filter(ImageFilter.GaussianBlur(blur))

    fa = np.asarray(f).astype(np.float32)
    # Opacity eases through the whole melt — readable absorb, soft finish
    opacity = land * (0.98 * (1.0 - ease_in(m) * 0.55) * (1.0 - ease_in(max(0.0, (m - 0.55) / 0.45)) * 0.92))

    ox = (W - tw) // 2
    # Slow sink into parting
    oy = int(H * 0.31) + int(62 * m) - int(10 * (1 - land))

    u = underlay.convert("RGB")
    crop = np.asarray(u.crop((ox, oy, ox + tw, oy + fh))).astype(np.float32)
    hair = crop.mean(axis=2)
    if m < 0.18:
        nest = np.ones_like(hair, dtype=np.float32)
    else:
        nest_u = ease_in_out((m - 0.18) / 0.82)
        nest = np.clip((hair - 28) / 105.0, 0.42, 1.0) ** (0.35 + 1.05 * nest_u)

    yy, xx = np.mgrid[0:fh, 0:tw]
    if m < 0.12:
        fall = np.ones((fh, tw), dtype=np.float32)
    else:
        fall = np.clip(
            1.1 - np.sqrt(((xx - tw * 0.5) / (tw * 0.52)) ** 2 + ((yy - fh * 0.55) / (max(1, fh) * 0.6)) ** 2),
            0,
            1,
        ) ** (0.85 + 1.15 * m)
    fa[:, :, 3] = np.clip(fa[:, :, 3] * fall * opacity * nest, 0, 255)

    # Cool wet film as it sinks
    if m > 0.2:
        wet = ease_in_out((m - 0.2) / 0.8)
        wet_c = np.array([205, 212, 220], np.float32)
        fa[:, :, :3] = fa[:, :, :3] * (1 - 0.38 * wet) + wet_c * (0.38 * wet)

    f = Image.fromarray(fa.astype(np.uint8), "RGBA")
    if land < 0.99:
        pop = 0.48 + 0.52 * ease_out(land)
        f = f.resize((max(1, int(f.width * pop)), max(1, int(f.height * pop))), Image.Resampling.LANCZOS)
        ox = (W - f.width) // 2
        oy = int(H * 0.31) + int(62 * m) - int(10 * (1 - land))

    # Feather grows with melt — soft hair blend, no hard cutout
    feather = 1.1 + 3.8 * m
    edge = f.split()[-1].filter(ImageFilter.GaussianBlur(feather))
    f.putalpha(edge)

    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    d.ellipse(
        [ox + 20, oy + f.height - 14, ox + f.width - 20, oy + f.height + 8],
        fill=(28, 16, 10, int(36 * (1 - 0.85 * m) * land)),
    )
    shade = shade.filter(ImageFilter.GaussianBlur(20))

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(shade)
    canvas.alpha_composite(f, (ox, oy))
    return canvas


def wet_sheen(base: Image.Image, melt: float) -> Image.Image:
    if melt < 0.12:
        return base
    strength = min(1.0, ease_in_out((melt - 0.12) / 0.6)) * 0.78
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = int(W * 0.5), int(H * 0.38)
    for i, a in enumerate((68, 38, 16)):
        rx, ry = 125 + i * 42, 74 + i * 28
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(16, 24, 34, int(a * strength)))
    d.ellipse([cx - 38, cy - 34, cx + 50, cy + 6], fill=(255, 255, 255, int(26 * strength)))
    layer = layer.filter(ImageFilter.GaussianBlur(24))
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
        pad_x, pad_y = 34, 18
        # Stronger clean plate for contrast on scalp/navy
        d.rounded_rectangle(
            ((W - block_w) // 2 - pad_x, y - pad_y, (W + block_w) // 2 + pad_x, y + block_h - line_gap + pad_y),
            20,
            fill=(0, 0, 0, int(198 * opacity)),
        )
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, int(190 * opacity)))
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
    mark.thumbnail((72, 72), Image.Resampling.LANCZOS)
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * opacity)))
    base.alpha_composite(mark, ((W - mark.size[0]) // 2, 34))
    return base.convert("RGB")


def flash_white(im: Image.Image, amount: float) -> Image.Image:
    if amount < 0.02:
        return im
    white = Image.new("RGB", (W, H), (255, 252, 248))
    return Image.blend(im.convert("RGB"), white, max(0.0, min(1.0, amount)))


def frame_at(i, scalp, foam_tex, cans, logo):
    t = i / FPS

    p_hook = live_cam(scalp, t, 0, HOOK_END + 0.15, z0=1.6, z1=1.95, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.32, shake=0.28)
    p_hook = grade(cinematic_wash(p_hook, 1.05), 1.35, 0.78, 0.9)

    # Tighter crop on punch (hard cut, not dissolve)
    p_punch = live_cam(scalp, t, HOOK_END, PUNCH_END + 0.1, z0=1.95, z1=2.08, fx0=0.5, fx1=0.48, fy0=0.32, fy1=0.28, shake=0.12)
    p_punch = grade(cinematic_wash(p_punch, 1.1), 1.4, 0.72, 0.75)

    scalp_cam = live_cam(scalp, t, PUNCH_END, HOLD_END + 0.1, z0=1.22, z1=1.32, fx0=0.5, fx1=0.48, fy0=0.36, fy1=0.33)
    scalp_cam = grade(scalp_cam, 1.2, 0.88, 0.96)

    if t < FOAM_IN:
        land, melt = 0.0, 0.0
    elif t < FOAM_HOLD:
        # Land + hold full creamy dollop so foam reads as product, not smear
        land = ease_out(min(1.0, (t - FOAM_IN) / 0.14))
        melt = 0.0
    elif t < MELT_END:
        land = 1.0
        melt = ease_in_out(min(1.0, (t - FOAM_HOLD) / max(0.001, MELT_DUR)))
    else:
        land, melt = 1.0, 1.0

    # Wash scalp first — never crush foam highlights after composite
    ritual = cinematic_wash(scalp_cam, 0.85)
    ritual = wet_sheen(ritual, melt if t >= FOAM_HOLD else 0.0)
    # Keep compositing through near-full melt so alpha can finish softly
    if t >= FOAM_IN - 0.02 and melt < 0.995:
        foam = foam_layer(foam_tex, ritual, melt=melt, land=land)
        ritual = Image.alpha_composite(ritual.convert("RGBA"), foam).convert("RGB")
    ritual = light_sweep(ritual, t, 0.04)

    # Living pack: continuous push-in + micro drift (not a still catalog card)
    prod_local = max(0.0, t - HOLD_END)
    pack_zoom = (
        0.88
        + 0.20 * ease_out(min(1.0, prod_local / 4.2))
        + 0.012 * math.sin(prod_local * 1.55)
        + 0.006 * math.sin(prod_local * 2.4)
    )
    p_pack = fit_pack(cans, zoom=pack_zoom)
    p_pack = grade(cinematic_wash(p_pack, 0.55), 1.14, 0.98, 1.06)
    p_pack = light_sweep(p_pack, t, 0.18)
    p_pack = metal_glint(p_pack, prod_local * 0.9, 0.5 * min(1.0, prod_local / 0.3))

    # Hard cuts + flash (no soft dissolves between scalp beats)
    if t < HOOK_END:
        canvas = p_hook
        if HOOK_END - 0.05 < t:
            canvas = flash_white(canvas, 0.55 * (1 - (HOOK_END - t) / 0.05))
    elif t < PUNCH_END:
        canvas = p_punch
        if t < HOOK_END + 0.04:
            canvas = flash_white(canvas, 0.35 * (1 - (t - HOOK_END) / 0.04))
        if PUNCH_END - 0.04 < t:
            canvas = flash_white(canvas, 0.4 * (1 - (PUNCH_END - t) / 0.04))
    elif t < HOLD_END:
        canvas = ritual
        if t < PUNCH_END + 0.04:
            canvas = flash_white(canvas, 0.25 * (1 - (t - PUNCH_END) / 0.04))
    else:
        canvas = p_pack
        if t < HOLD_END + 0.05:
            canvas = flash_white(canvas, 0.2 * (1 - (t - HOLD_END) / 0.05))

    canvas = soft_grain(canvas, i, 0.36)

    # —— Hebrew: mute land, claim AFTER melt, pack as sale ——
    if t < HOOK_END:
        o = beat_op(t, 0.06, HOOK_END - 0.04, 0.14)
        sc = 0.92 + 0.08 * ease_out(min(1.0, max(0.0, (t - 0.06) / 0.16)))
        draw_lines(canvas, int(H * 0.28), [RLM + "רואה את הקרקפת?"], size=54, fill=WHITE, opacity=o, backdrop=True, scale=sc)
    elif t < PUNCH_END:
        o = beat_op(t, HOOK_END, PUNCH_END, 0.12)
        sc = 0.9 + 0.12 * ease_out(min(1.0, (t - HOOK_END) / 0.14))
        draw_lines(canvas, int(H * 0.40), ["זה לא נעלם לבד"], size=52, fill=RED, opacity=o, backdrop=True, scale=sc)
    elif t < MELT_END:
        # Mute during land+melt — picture does the work
        pass
    elif t < HOLD_END:
        # Claim only after foam is gone
        o1 = beat_op(t, MELT_END, HOLD_END - 0.75, 0.16)
        draw_lines(canvas, int(H * 0.18), ["נספג תוך שניות"], size=50, fill=GOLD, opacity=o1, backdrop=True)
        o2 = beat_op(t, MELT_END + 0.75, HOLD_END - 0.06, 0.18)
        draw_lines(canvas, int(H * 0.70), ["בלי לטפטף. פעמיים ביום."], size=38, fill=WHITE, opacity=o2, backdrop=True)
    else:
        # Offer card — product lines fully gone 0.2s before ₪400 appears
        intro_end = HOLD_END + 1.55  # ~6.25s — product copy ends here
        price_in = intro_end + 0.20  # gap: no stacked supers
        o1 = beat_op(t, HOLD_END + 0.04, intro_end, 0.18)
        o2 = beat_op(t, HOLD_END + 0.4, intro_end, 0.18)
        o3 = beat_op(t, price_in, DUR, 0.2)
        o4 = beat_op(t, price_in + 0.28, DUR, 0.2)
        if o1 > 0.05:
            draw_lines(canvas, int(H * 0.12), ["קצף 5%. לא נוזל."], size=42, fill=WHITE, opacity=o1, backdrop=True)
        if o2 > 0.05:
            draw_lines(canvas, int(H * 0.20), ["4 חודשים בסט"], size=40, fill=GOLD, opacity=o2, backdrop=True)
        if o3 > 0.05:
            draw_lines(canvas, int(H * 0.12), ["₪400"], size=96, fill=GOLD, opacity=o3, backdrop=True)
        if o4 > 0.05:
            draw_lines(canvas, int(H * 0.24), ["משלוח עד הבית"], size=40, fill=WHITE, opacity=o4, backdrop=True)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            txt = "להזמנת הסט"
            fnt = font(40)
            tw, th, bb = measure(txt, fnt)
            pw, ph = tw + 78, th + 34
            x0, y0 = (W - pw) // 2, int(H * 0.80)
            d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], ph // 2, fill=(*GOLD, int(248 * o4)))
            d.text((x0 + 39 - bb[0], y0 + 17 - bb[1]), txt, font=fnt, fill=(16, 12, 4, int(255 * o4)))
            canvas.paste(layer, (0, 0), layer)

    if t >= PUNCH_END:
        canvas = apply_logo(canvas, logo, opacity=min(0.85, max(0.0, (t - PUNCH_END) / 0.3) * 0.85))
    return canvas


def make_cover(scalp: Image.Image, foam_tex: Image.Image) -> Image.Image:
    base = cover_window(scalp, zoom=1.55, focus_x=0.5, focus_y=0.34)
    base = grade(cinematic_wash(base, 1.0), 1.3, 0.82, 0.95)
    foam = foam_layer(foam_tex, base, melt=0.12, land=1.0)
    im = Image.alpha_composite(base.convert("RGBA"), foam).convert("RGB")
    draw_lines(im, int(H * 0.18), ["נספג תוך שניות"], size=50, fill=GOLD, opacity=1.0, backdrop=True)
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
        "foam_tex": Image.open(ASSETS / "foam_dollop.png").convert("RGBA"),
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
    print(f"foam melt v10 · {N}f @{FPS} · melt≈{MELT_DUR:.2f}s · pack@{HOLD_END}s · dur={DUR}s", flush=True)
    # FOAM_IN≈55, HOLD≈66, mid≈78, MELT_END≈91, claim≈110, pack≈160/210/260
    qa_idx = (0, 20, 35, 50, 56, 66, 78, 91, 110, 140, 160, 187, 210, 250, 265)
    for i in range(N):
        fr = frame_at(i, a["scalp"], a["foam_tex"], a["cans"], a["logo"])
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)
        if i in qa_idx:
            fr.save(QA / f"qa_{i:04d}.jpg", quality=93)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"melt_v10_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_foam_melt_v10_9s.mp4"
    cover = OUT / "MinoxShop_foam_melt_v10_COVER.jpg"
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
    shutil.copy2(compact, SOCIAL / "minox-foam-melt-v10.mp4")
    shutil.copy2(cover, SOCIAL / "minox-foam-melt-v10-cover.jpg")
    shutil.copy2(compact, ART / "DOWNLOAD_MinoxShop_foam_melt_v10_9s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_foam_melt_v10_COVER.jpg")
    for src, name in (
        (QA / "qa_0020.jpg", "melt_v10_hook.jpg"),
        (QA / "qa_0050.jpg", "melt_v10_punch.jpg"),
        (QA / "qa_0066.jpg", "melt_v10_foam.jpg"),
        (QA / "qa_0078.jpg", "melt_v10_melting.jpg"),
        (QA / "qa_0110.jpg", "melt_v10_gone.jpg"),
        (QA / "qa_0187.jpg", "melt_v10_gap.jpg"),   # ~6.23 — product lines ending
        (QA / "qa_0210.jpg", "melt_v10_offer.jpg"),  # ~7.0 — price in
    ):
        if src.exists():
            shutil.copy2(src, ART / name)
    print("Wrote", compact, compact.stat().st_size)


if __name__ == "__main__":
    main()
