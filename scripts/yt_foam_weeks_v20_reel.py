"""YouTube Shorts v20 — solo polish (no re-record).

Energy-process owner VO, UGC offer on scalp bg, tighter scrubber, clearer alone text.
~29s · 1080×1920 · 30fps
"""
from __future__ import annotations

import math
import subprocess
import wave
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 29.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-foam-weeks-v20"
ASSETS = OUT / "assets"
VO_DIR = ASSETS / "vo"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
YELLOW = (255, 214, 40)
IVORY = (248, 246, 240)

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"

BONE = (248, 244, 236)
GOLD = (232, 198, 120)
RED = (255, 92, 92)
INK = (18, 14, 12)
BLACK = (6, 5, 5)
NAVY = (7, 12, 26)

# Beat map stretched so each VO finishes before the next text slam
# VO: hook 1.13 · alone 1.27 · foam 1.68 · weeks 1.30 · four 1.46 · cta 1.30 · price 1.10
BA_OPEN_END = 1.35
HOOK_END = 1.48
PUNCH_END = 3.45         # alone VO ~1.82s
FOAM_IN = 3.50
LAND_END = 4.20
MELT_END = 5.40
APPLY_HOLD = 5.55
WEEKS_END = 15.60        # ~10s scrubber — less dead air, still readable
HOLD_END = 17.15         # four VO
# 17.15→29.0 offer

MELT_DUR = MELT_END - LAND_END
# Alias kept for any leftover refs during edit
FOAM_END = FOAM_IN

# Real-ish calendar span shown on screen (~4 months)
TOTAL_WEEKS = 16.0


def font(size: int, *, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = SERIF if serif and Path(SERIF).exists() else SANS
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.truetype(SANS, size)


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


def live_cam(
    im,
    t,
    t0,
    t1,
    *,
    z0,
    z1,
    fx0,
    fx1,
    fy0,
    fy1,
    shake: float = 0.0,
) -> Image.Image:
    """Stolen from melt-v10 — zoom push + optional buzz shake."""
    span = max(0.001, t1 - t0)
    local = max(0.0, t - t0)
    u = ease_in_out(max(0.0, min(1.0, local / span)))
    breath = 0.01 * math.sin(local * 1.8)
    zoom = z0 + (z1 - z0) * u + breath
    fx = fx0 + (fx1 - fx0) * u + 0.012 * math.sin(local * 1.25)
    fy = fy0 + (fy1 - fy0) * u + 0.01 * math.cos(local * 1.1)
    if shake > 0.05:
        fx += 0.008 * shake * math.sin(local * 22)
        fy += 0.006 * shake * math.cos(local * 19)
    return cover_window(
        im,
        zoom=max(1.05, zoom),
        focus_x=max(0.05, min(0.95, fx)),
        focus_y=max(0.05, min(0.95, fy)),
    )


def flash_white(im: Image.Image, amount: float) -> Image.Image:
    """Hard cut flash from melt-v10."""
    if amount < 0.02:
        return im
    white = Image.new("RGB", (W, H), (255, 252, 248))
    return Image.blend(im.convert("RGB"), white, max(0.0, min(1.0, amount)))


def light_sweep(im: Image.Image, t: float, strength: float = 0.14) -> Image.Image:
    """Stolen from foam-melt-v10 — cinematic vanity sweep."""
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
    """Stolen from foam-melt-v10 — can chrome streak."""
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


def rgb_punch(im: Image.Image, amount: float) -> Image.Image:
    """CapCut-ish chromatic punch on impacts."""
    if amount < 0.04:
        return im
    arr = np.asarray(im.convert("RGB")).astype(np.int16)
    shift = max(1, int(6 * amount))
    out = arr.copy()
    out[:, shift:, 0] = arr[:, :-shift, 0]
    out[:, :-shift, 2] = arr[:, shift:, 2]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def zoom_punch(im: Image.Image, amount: float) -> Image.Image:
    """Snap zoom on beat (CapCut punch-in)."""
    if amount < 0.03:
        return im
    z = 1.0 + 0.12 * amount
    return cover_window(im, zoom=z, focus_x=0.5, focus_y=0.42)


def slam_progress(t: float, t0: float, win: float = 0.12) -> float:
    if t < t0:
        return 0.0
    if t >= t0 + win:
        return 1.0
    return ease_out((t - t0) / win)


def giant_type(
    canvas: Image.Image,
    lines: list[str],
    *,
    size: int,
    y: int,
    fill=BONE,
    slam: float = 1.0,
    stroke: int = 7,
) -> None:
    """Fat Shorts type with overshoot — from yt_no_mm_v4."""
    if slam <= 0.02:
        return
    scale = 0.78 + 0.22 * min(1.0, slam)
    fs = max(28, int(size * scale))
    fnt = font(fs, serif=False)
    he = any(any("\u0590" <= c <= "\u05FF" for c in ln) for ln in lines)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    kw: dict = dict(font=fnt)
    if he:
        kw.update(direction="rtl", language="he")
    bbs = [probe.textbbox((0, 0), ln, **kw) for ln in lines]
    line_h = max(bb[3] - bb[1] for bb in bbs) + max(4, int(fs * 0.08))
    y0 = y - (line_h * len(lines)) // 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        cy = y0 + i * line_h + line_h // 2
        tk = dict(
            font=fnt,
            fill=(*fill, 255),
            anchor="mm",
            stroke_width=max(1, int(stroke * scale)),
            stroke_fill=(*BLACK, 255),
        )
        if he:
            tk.update(direction="rtl", language="he")
        d.text((W // 2, cy), ln, **tk)
    if canvas.mode != "RGBA":
        rgba = canvas.convert("RGBA")
        rgba.alpha_composite(layer)
        canvas.paste(rgba.convert("RGB"))
    else:
        canvas.alpha_composite(layer)


def grade(im: Image.Image, contrast=1.18, bright=0.92, color=0.96) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=135, threshold=2))


def cinematic_wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for i in range(160):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(115 * strength * (1 - i / 160))))
    for i in range(300):
        d.line([(0, H - 300 + i), (W, H - 300 + i)], fill=(0, 0, 0, int(150 * strength * (i / 300))))
    return Image.alpha_composite(base, wash).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.28) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 5.0 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def punch_white(im: Image.Image, thresh: int = 232) -> Image.Image:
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
    mask = mask.filter(ImageFilter.GaussianBlur(1.3))
    m = np.asarray(mask).astype(np.float32) / 255.0
    arr[:, :, 3] = (arr[:, :, 3].astype(np.float32) * (1.0 - m)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def prep_plates(before_raw: Image.Image, after_raw: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Match after plate tone to before so scrubber reads as one scalp, not two people."""
    before = before_raw.convert("RGB").filter(ImageFilter.GaussianBlur(0.35))
    after = after_raw.convert("RGB").filter(ImageFilter.GaussianBlur(0.35))
    before = before.filter(ImageFilter.UnsharpMask(radius=1.4, percent=140, threshold=2))
    after = after.filter(ImageFilter.UnsharpMask(radius=1.4, percent=145, threshold=2))
    ba = np.asarray(before).astype(np.float32)
    aa = np.asarray(after).astype(np.float32)
    # Global mean/std match — kill warm/cool identity mismatch
    b_mean = ba.mean(axis=(0, 1), keepdims=True)
    a_mean = aa.mean(axis=(0, 1), keepdims=True)
    b_std = ba.std(axis=(0, 1), keepdims=True) + 1e-3
    a_std = aa.std(axis=(0, 1), keepdims=True) + 1e-3
    aa = np.clip((aa - a_mean) / a_std * b_std + b_mean, 0, 255)
    # Soften after contrast toward before (less "different person" pop)
    after = Image.fromarray(aa.astype(np.uint8), "RGB")
    before = ImageEnhance.Contrast(before).enhance(1.12)
    before = ImageEnhance.Brightness(before).enhance(0.96)
    before = ImageEnhance.Color(before).enhance(0.92)
    after = ImageEnhance.Contrast(after).enhance(1.14)
    after = ImageEnhance.Brightness(after).enhance(0.96)
    after = ImageEnhance.Color(after).enhance(0.94)
    return before, after


def foam_layer(foam_tex: Image.Image, underlay: Image.Image, *, melt: float, land: float = 1.0) -> Image.Image:
    """Creamy land → slow prettier absorb with soft gleam (no hard plate)."""
    melt = max(0.0, min(1.0, melt))
    land = max(0.0, min(1.0, land))
    # Hold creamy longer, then melt gently
    m = ease_in_out(max(0.0, (melt - 0.08) / 0.92)) if melt > 0.08 else 0.0
    ft = foam_tex.convert("RGBA")

    tw = int(W * (0.50 + 0.10 * m))
    aspect = (ft.height / max(1, ft.width)) * (1.0 - 0.72 * m)
    fh = max(8, int(tw * aspect))
    f = ft.resize((tw, fh), Image.Resampling.LANCZOS)

    if m > 0.06:
        blur = 0.25 + 4.4 * ((m - 0.06) / 0.94) ** 1.05
        f = f.filter(ImageFilter.GaussianBlur(blur))

    fa = np.asarray(f).astype(np.float32)
    # Keep body readable mid-melt; soft finish
    opacity = land * (
        0.86
        * (1.0 - ease_in(m) * 0.50)
        * (1.0 - ease_in(max(0.0, (m - 0.48) / 0.52)) * 0.94)
    )

    ox = (W - tw) // 2
    oy = int(H * 0.29) + int(58 * m) - int(14 * (1 - land))

    u = underlay.convert("RGB")
    crop = np.asarray(u.crop((ox, oy, ox + tw, oy + fh))).astype(np.float32)
    hair = crop.mean(axis=2)
    # Punch dark strands through foam; keep body on pale scalp gaps
    nest_u = 0.38 + 0.62 * (ease_in_out(max(0.0, (m - 0.02) / 0.9)) if m > 0.02 else ease_in(land) * 0.55)
    nest = np.clip((hair - 16) / 135.0, 0.10, 1.0) ** (0.16 + 1.15 * nest_u)
    nest = nest * (0.78 + 0.22 * land) + (1.0 - land) * 0.94
    nest = np.clip(nest, 0.10, 1.0)

    yy, xx = np.mgrid[0:fh, 0:tw]
    if m < 0.10:
        fall = np.ones((fh, tw), dtype=np.float32)
    else:
        fall = np.clip(
            1.12 - np.sqrt(((xx - tw * 0.5) / (tw * 0.54)) ** 2 + ((yy - fh * 0.52) / (max(1, fh) * 0.62)) ** 2),
            0,
            1,
        ) ** (0.75 + 1.05 * m)
    fa[:, :, 3] = np.clip(fa[:, :, 3] * fall * opacity * nest, 0, 255)

    # Soft pearly wet shift — warm, not blue-grey clinical
    if m > 0.12:
        wet = ease_in_out((m - 0.12) / 0.88)
        wet_c = np.array([236, 230, 222], np.float32)
        fa[:, :, :3] = fa[:, :, :3] * (1 - 0.32 * wet) + wet_c * (0.32 * wet)
        # Specular sparkle band on remaining foam crest
        crest = np.clip(1.0 - np.abs((yy / max(1, fh)) - 0.28) * 4.2, 0, 1) * np.clip(
            1.0 - np.abs((xx / max(1, tw)) - 0.48) * 3.0, 0, 1
        )
        spark = crest * (1.0 - m) * land * 42.0
        fa[:, :, 0] = np.clip(fa[:, :, 0] + spark * 1.05, 0, 255)
        fa[:, :, 1] = np.clip(fa[:, :, 1] + spark * 0.98, 0, 255)
        fa[:, :, 2] = np.clip(fa[:, :, 2] + spark * 0.88, 0, 255)

    f = Image.fromarray(fa.astype(np.uint8), "RGBA")
    if land < 0.99:
        pop = 0.52 + 0.48 * ease_out(land)
        f = f.resize((max(1, int(f.width * pop)), max(1, int(f.height * pop))), Image.Resampling.LANCZOS)
        ox = (W - f.width) // 2
        oy = int(H * 0.29) + int(58 * m) - int(14 * (1 - land))

    feather = 1.4 + 3.8 * m
    edge = f.split()[-1].filter(ImageFilter.GaussianBlur(feather))
    f.putalpha(edge)

    # Soft contact shadow + faint warm glow under melt
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    d.ellipse(
        [ox + 10, oy + f.height - 28, ox + f.width - 10, oy + f.height + 20],
        fill=(14, 8, 6, int(72 * (1 - 0.7 * m) * land)),
    )
    # Second tighter contact under dollop body
    d.ellipse(
        [ox + int(f.width * 0.18), oy + int(f.height * 0.55), ox + int(f.width * 0.82), oy + f.height + 6],
        fill=(20, 12, 8, int(38 * (1 - 0.85 * m) * land)),
    )
    if m > 0.15:
        glow_a = int(28 * ease_in_out((m - 0.15) / 0.85) * land)
        d.ellipse(
            [ox - 30, oy - 20, ox + f.width + 30, oy + f.height + 24],
            fill=(255, 236, 210, glow_a),
        )
    shade = shade.filter(ImageFilter.GaussianBlur(22))

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(shade)
    canvas.alpha_composite(f, (ox, oy))

    # Hair-over-foam: strands peek through foam edges (keep creamy center)
    fw, fhh = f.size
    if land > 0.35 and fhh > 12 and fw > 12:
        crop_u = np.asarray(u.crop((ox, oy, ox + fw, oy + fhh))).astype(np.float32)
        lum = crop_u.mean(axis=2)
        strand = np.clip((48.0 - lum) / 36.0, 0.0, 1.0) ** 1.8
        yy2, xx2 = np.mgrid[0:fhh, 0:fw]
        rr = np.sqrt(
            ((xx2 - fw * 0.5) / max(1.0, fw * 0.48)) ** 2
            + ((yy2 - fhh * 0.5) / max(1.0, fhh * 0.48)) ** 2
        )
        # Stronger nest at rim; soft keep cream body
        edge_w = np.clip((rr - 0.22) / 0.78, 0.0, 1.0) ** 0.85
        strand = strand * (0.18 + 0.82 * edge_w) * (0.6 + 0.4 * land) * (1.0 - 0.5 * m)
        st = Image.fromarray((np.clip(strand, 0, 1) * 255).astype(np.uint8), "L")
        if m > 0.08:
            st = st.filter(ImageFilter.GaussianBlur(0.45 + 0.7 * m))
        sa = np.asarray(st).astype(np.float32) / 255.0
        foam_a = np.asarray(f.split()[-1]).astype(np.float32) / 255.0
        hair_rgba = np.zeros((fhh, fw, 4), dtype=np.float32)
        hair_rgba[:, :, 0] = crop_u[:, :, 0] * 0.72
        hair_rgba[:, :, 1] = crop_u[:, :, 1] * 0.68
        hair_rgba[:, :, 2] = crop_u[:, :, 2] * 0.64
        hair_rgba[:, :, 3] = np.clip(sa * foam_a * 165.0, 0, 255)
        hair_ov = Image.fromarray(hair_rgba.astype(np.uint8), "RGBA")
        canvas.alpha_composite(hair_ov, (ox, oy))
    return canvas


def wet_sheen(base: Image.Image, melt: float) -> Image.Image:
    """Soft wet scalp gleam after absorb — pretty, not oily smear."""
    if melt < 0.08:
        return base
    strength = min(1.0, ease_in_out((melt - 0.08) / 0.7))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = int(W * 0.5), int(H * 0.36)
    # Warm darken pool (wet look)
    for i, a in enumerate((48, 26, 12)):
        rx, ry = 118 + i * 40, 70 + i * 26
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(18, 14, 12, int(a * strength * 0.85)))
    # Soft specular arc (hair sheen)
    d.ellipse([cx - 70, cy - 48, cx + 58, cy - 6], fill=(255, 248, 235, int(36 * strength)))
    d.ellipse([cx - 28, cy - 36, cx + 44, cy - 10], fill=(255, 255, 252, int(22 * strength)))
    # Tiny moving glints along melt
    for k, (dx, dy, aa) in enumerate(((-55, -8, 18), (40, 6, 14), (-10, 22, 12))):
        gx = cx + dx + int(10 * math.sin(melt * 6.0 + k))
        gy = cy + dy
        d.ellipse([gx - 7, gy - 4, gx + 7, gy + 4], fill=(255, 250, 240, int(aa * strength)))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    out = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")
    # Whisper of contrast so sheen reads on mobile
    if strength > 0.25:
        out = ImageEnhance.Contrast(out).enhance(1.0 + 0.04 * strength)
        out = ImageEnhance.Color(out).enhance(1.0 + 0.03 * strength)
    return out


def black_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = BLACK
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.42)) ** 2 + ((yy - H * 0.48) / (H * 0.28)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.6)
    arr = arr + np.array((28, 24, 22), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def foam_hero(dollop: Image.Image, t: float) -> Image.Image:
    """Explosive foam slam — overshoot pop, flash, micro-shake."""
    bg = black_field().convert("RGBA")
    dlp = punch_white(dollop)
    alpha = dlp.split()[-1]
    rgb = ImageEnhance.Contrast(dlp.convert("RGB")).enhance(1.2)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.4)
    rgb = ImageEnhance.Brightness(rgb).enhance(1.06)
    dlp = Image.merge("RGBA", (*rgb.split(), alpha))

    # Aggressive continuous push-in (readable motion on Shorts)
    # Frame 0: extreme close macro → pulls slightly → punches forward again
    if t < 0.22:
        u = ease_out(t / 0.22)
        scale = 1.55 - 0.22 * u  # start HUGE, slight pull
    elif t < 0.55:
        u = ease_in_out((t - 0.22) / 0.33)
        scale = 1.33 + 0.22 * u  # punch forward
    else:
        u = (t - 0.55) / max(0.001, FOAM_END - 0.55)
        scale = 1.55 + 0.18 * ease_in(u)  # keep rushing into cut

    tw = int(W * 1.05 * scale)
    aspect = dlp.height / max(1, dlp.width)
    th = max(1, int(tw * aspect))
    r = dlp.resize((tw, th), Image.Resampling.LANCZOS)

    # Harder impact shake + drift so motion is obvious
    shake = int(22 * math.exp(-t * 4.5) * math.sin(t * 70))
    drift_y = int(-40 * ease_out(min(1.0, t / FOAM_END)))  # rises into camera
    x = (W - tw) // 2 + shake
    y = int(H * 0.46) - th // 2 + drift_y + int(shake * 0.45)

    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shade).ellipse(
        [x + 30, y + th - 36, x + tw - 30, y + th + 48],
        fill=(0, 0, 0, 190),
    )
    shade = shade.filter(ImageFilter.GaussianBlur(26))
    bg.alpha_composite(shade)
    bg.alpha_composite(r, (x, y))

    flash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(flash)
    if t < 0.16:
        fa = int(160 * (1.0 - t / 0.16) ** 1.15)
        d.rectangle([0, 0, W, H], fill=(255, 250, 244, fa))
    glow_a = int(70 + 30 * math.sin(t * 4.2))
    cx, cy = W // 2 + shake // 2, y + th // 2
    d.ellipse([cx - 380, cy - 300, cx + 380, cy + 300], fill=(255, 236, 210, glow_a))
    flash = flash.filter(ImageFilter.GaussianBlur(42 if t >= 0.16 else 10))
    out = Image.alpha_composite(bg, flash).convert("RGB")
    out = ImageEnhance.Contrast(out).enhance(1.16)
    out = ImageEnhance.Brightness(out).enhance(1.04)
    return cinematic_wash(out, 0.28)


def calendar_weeks(t: float, t0: float, t1: float) -> float:
    """Calendar clock — linger early weeks (honest: slow change at first)."""
    u = max(0.0, min(1.0, (t - t0) / max(0.001, t1 - t0)))
    # power >1 spends more screen time in early weeks
    u = u ** 1.42
    return u * TOTAL_WEEKS


def fill_from_weeks(weeks: float) -> float:
    """Density vs real minoxidil-ish timeline (0–16 weeks ≈ 4 months).

    Honest early micro-fill (tiny, not a jump) so week 2–4 don't look frozen.
    Slow mid; clearer only toward month 3–4.
    """
    w = max(0.0, min(TOTAL_WEEKS, weeks))
    # (week, fill 0→1) — early values stay under ~8%
    # v12: still gradual, but readable on a phone — more visible mid progress
    # More honest minoxidil-ish: tiny early, real change after ~2–3 months
    keys = [
        (0.0, 0.00),
        (2.0, 0.03),
        (4.0, 0.07),
        (6.0, 0.12),
        (8.0, 0.20),
        (10.0, 0.32),
        (12.0, 0.48),
        (14.0, 0.72),
        (16.0, 1.00),
    ]
    for (w0, f0), (w1, f1) in zip(keys, keys[1:]):
        if w <= w1:
            if w1 == w0:
                return f0
            return f0 + (f1 - f0) * ease_in_out((w - w0) / (w1 - w0))
    return 1.0


def week_label(weeks: float) -> str:
    w = int(round(weeks))
    if w <= 0:
        return "התחלה"
    if w >= int(TOTAL_WEEKS):
        return f"שבוע {int(TOTAL_WEEKS)}"
    return f"שבוע {w}"


def status_line(weeks: float) -> str | None:
    """Clear spoken Hebrew under the week counter."""
    if weeks < 4.0:
        return "עדיין מוקדם"
    if weeks < 8.0:
        return "שינוי קטן"
    if weeks < 12.0:
        return "מתחיל להתמלא"
    if weeks < 15.0:
        return "כבר רואים הבדל"
    return None


def draw_type(
    canvas: Image.Image,
    lines: list[str],
    *,
    y: int,
    size: int,
    fill: tuple,
    opacity: float,
    serif: bool = False,
) -> None:
    if opacity < 0.04:
        return
    fnt = font(size, serif=serif)
    sizes = [measure(ln, fnt) for ln in lines]
    line_gap = 14
    line_h = max(th for _, th, _ in sizes) + line_gap
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, int(200 * opacity)))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    canvas.paste(layer, (0, 0), layer)


def text_op(t: float, t_in: float, t_hold: float, t_out: float) -> float:
    if t < t_in or t >= t_out:
        return 0.0
    fade_in, fade_out = 0.28, 0.28
    a = ease_out(min(1.0, (t - t_in) / fade_in))
    if t > t_hold:
        a = min(a, ease_out(min(1.0, (t_out - t) / fade_out)))
    return a



def film_grain(im: Image.Image, amount: float = 0.045) -> Image.Image:
    """Subtle organic grain — kills plastic AI look."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    rng = np.random.default_rng(int(a.mean() * 7) % 997)
    noise = rng.normal(0, 255 * amount, a.shape).astype(np.float32)
    # luma-weighted so dark scalp grain reads natural
    luma = a.mean(axis=2, keepdims=True) / 255.0
    a = np.clip(a + noise * (0.55 + 0.45 * luma), 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGB")

def morph_fill(before: Image.Image, after: Image.Image, progress: float, t: float) -> Image.Image:
    """Density growth morph — match lighting, delay fine detail swap (less CGI ghosting)."""
    local = max(0.0, t - APPLY_HOLD)
    zoom = 1.12 + 0.05 * ease_in_out(min(1.0, local / 5.5)) + 0.008 * math.sin(local * 1.2)
    fx = 0.50 + 0.014 * math.sin(local * 0.9)
    fy = 0.38 + 0.012 * math.cos(local * 1.0)
    b = cover_window(before, zoom=zoom, focus_x=fx, focus_y=fy)
    a = cover_window(after, zoom=zoom * 0.997, focus_x=fx + 0.006, focus_y=fy - 0.003)

    xs = np.linspace(-1, 1, W, dtype=np.float32)
    ys = np.linspace(-1, 1, H, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    radial = np.clip(1.08 - np.sqrt((xx * 0.9) ** 2 + ((yy + 0.12) * 1.0) ** 2), 0, 1)
    p = max(0.0, min(1.0, progress))
    local_p = np.clip(p * (0.90 + 0.14 * radial), 0, 1)
    local_p = local_p * local_p * (3 - 2 * local_p)

    ba = np.asarray(b).astype(np.float32)
    aa = np.asarray(a).astype(np.float32)
    b_mean = ba.mean(axis=(0, 1), keepdims=True)
    a_mean = aa.mean(axis=(0, 1), keepdims=True)
    b_std = ba.std(axis=(0, 1), keepdims=True) + 1e-3
    a_std = aa.std(axis=(0, 1), keepdims=True) + 1e-3
    aa = np.clip((aa - a_mean) / a_std * b_std + b_mean, 0, 255)

    blur = ImageFilter.GaussianBlur(2.4)
    b_low = np.asarray(b.filter(blur)).astype(np.float32)
    a_img = Image.fromarray(aa.astype(np.uint8), "RGB")
    a_low = np.asarray(a_img.filter(blur)).astype(np.float32)
    b_high = ba - b_low
    a_high = aa - a_low
    lp = local_p[..., None]
    hp = np.clip(local_p * 1.05 - 0.22, 0, 1)[..., None]
    hp = hp * hp * (3 - 2 * hp)
    out = (b_low * (1 - lp) + a_low * lp) + (b_high * (1 - hp) + a_high * hp)
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    return film_grain(grade(cinematic_wash(im, 0.72), 1.08, 0.95, 0.98), 0.038)


def scrub_steal(
    before: Image.Image,
    after: Image.Image,
    progress: float,
    weeks: float,
    t: float,
    mid: Image.Image | None = None,
) -> Image.Image:
    """Stolen from scrubber-views-v2 + mid plate for crazier density read."""
    # 3-plate morph: before → mid → after
    if mid is not None and progress < 0.55:
        base = morph_fill(before, mid, min(1.0, progress / 0.55), t)
    elif mid is not None:
        base = morph_fill(mid, after, min(1.0, (progress - 0.55) / 0.45), t)
    else:
        base = morph_fill(before, after, progress, t)
    base = base.convert("RGBA")
    local = max(0.0, t - APPLY_HOLD)
    zoom = 1.10 + 0.05 * ease_in_out(min(1.0, local / 5.0)) + 0.01 * math.sin(local * 2.4)
    b = cover_window(before, zoom=zoom, focus_x=0.5, focus_y=0.36).convert("RGBA")
    a = cover_window(after, zoom=zoom * 0.995, focus_x=0.51, focus_y=0.35).convert("RGBA")
    px = int(max(0.0, min(1.0, progress)) * W)
    feather = 36
    xs = np.arange(W, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    wipe = b.copy()
    wipe.paste(a, (0, 0), Image.fromarray(np.tile(mask_1d * 255, (H, 1)).astype(np.uint8), "L"))
    plane = Image.blend(base.convert("RGB"), wipe.convert("RGB"), 0.78).convert("RGBA")  # photo plates: wipe-led
    # CapCut punch when crossing week marks (wide window — must read on phone)
    # No CapCut punches — they make photographic plates look fake
    _ = weeks

    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    for i in range(160):
        wd.line([(0, i), (W, i)], fill=(0, 0, 0, int(120 * (1 - i / 160))))
    for i in range(280):
        wd.line([(0, H - 280 + i), (W, H - 280 + i)], fill=(0, 0, 0, int(165 * (i / 280))))
    plane.alpha_composite(wash)

    d = ImageDraw.Draw(plane)
    hx = max(4, min(W - 4, px))
    d.line([(hx, 130), (hx, H - 170)], fill=(255, 255, 255, 250), width=5)
    kr, cy = 40, int(H * 0.46)
    d.ellipse([hx - kr, cy - kr, hx + kr, cy + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=5)
    d.polygon([(hx - 14, cy), (hx - 4, cy - 10), (hx - 4, cy + 10)], fill=(*NAVY, 255))
    d.polygon([(hx + 14, cy), (hx + 4, cy - 10), (hx + 4, cy + 10)], fill=(*NAVY, 255))

    # Tags לפני/אחרי (scrubber steal)
    def chip(txt: str, x: int, bg, fg):
        fnt = font(30)
        tw, th, bb = measure(txt, fnt)
        pad_x, pad_y = 18, 10
        ImageDraw.Draw(plane).rounded_rectangle(
            [x, 140, x + tw + pad_x * 2, 140 + th + pad_y * 2],
            16,
            fill=bg,
        )
        ImageDraw.Draw(plane).text(
            (x + pad_x - bb[0], 140 + pad_y - bb[1]), txt, font=fnt, fill=fg, language="he"
        )

    chip("אחרי", 36, (*GOLD, 235), (16, 12, 4, 255))
    tw, _, _ = measure("לפני", font(30))
    chip("לפני", W - 36 - tw - 36, (6, 10, 20, 220), (*IVORY, 255))

    # Week HUD big
    label = week_label(weeks)
    f_num = font(72)
    nw, nh, nbb = measure(label, f_num)
    sy = H - 260
    d.text(((W - nw) // 2 - nbb[0], sy - nbb[1]), label, font=f_num, fill=(*GOLD, 255), language="he")
    status = status_line(weeks)
    if status:
        f_s = font(36)
        sw, sh, sbb = measure(status, f_s)
        d.text(((W - sw) // 2 - sbb[0], sy + nh + 8 - sbb[1]), status, font=f_s, fill=(*IVORY, 245), language="he")

    # Rail ticks at 0/4/8/12/16 weeks
    rail_y = H - 110
    d.line([(90, rail_y), (W - 90, rail_y)], fill=(255, 255, 255, 70), width=3)
    for mark in (0, 4, 8, 12, 16):
        tx = int(90 + (mark / TOTAL_WEEKS) * (W - 180))
        active = abs(weeks - mark) < 1.2 or (mark == 16 and weeks > 14.5)
        r = 9 if active else 4
        d.ellipse(
            [tx - r, rail_y - r, tx + r, rail_y + r],
            fill=(*GOLD, 255) if active else (255, 255, 255, 140),
        )
    return plane.convert("RGB")


def ba_split_open(before: Image.Image, after: Image.Image, t: float) -> Image.Image:
    """Hard before/after open — yellow divider + loud Hebrew banner."""
    left = grade(
        cinematic_wash(cover_window(before, zoom=1.78, focus_x=0.5, focus_y=0.34), 1.08),
        1.38, 0.76, 0.9,
    )
    right = grade(
        cinematic_wash(cover_window(after, zoom=1.18, focus_x=0.5, focus_y=0.34), 0.5),
        1.18, 0.98, 1.05,
    )
    # Wipe reveal after side
    reveal = ease_out(min(1.0, t / 0.28))
    cut = int(W * (0.42 + 0.08 * reveal))
    canvas = Image.new("RGB", (W, H))
    canvas.paste(left.crop((0, 0, cut, H)), (0, 0))
    canvas.paste(right.crop((cut, 0, W, H)), (cut, 0))
    d = ImageDraw.Draw(canvas)
    d.line([(cut, 0), (cut, H)], fill=YELLOW, width=8)
    # Yellow hook chip
    chip_w, chip_h = 720, 92
    cx, cy = W // 2, 150
    d.rounded_rectangle(
        [cx - chip_w // 2, cy - chip_h // 2, cx + chip_w // 2, cy + chip_h // 2],
        radius=18,
        fill=YELLOW,
    )
    fnt = font(46)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    txt = "רואה את הקרקפת?"
    bb = probe.textbbox((0, 0), txt, font=fnt, direction="rtl", language="he")
    tw = bb[2] - bb[0]
    d.text(
        ((W - tw) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1]),
        txt,
        font=fnt,
        fill=INK,
        direction="rtl",
        language="he",
    )
    # לפני / אחרי labels
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(layer)
    f2 = font(40)
    for label, x in (("לפני", int(W * 0.25)), ("אחרי", int(W * 0.75))):
        bb2 = dd.textbbox((0, 0), label, font=f2, direction="rtl", language="he")
        tw2 = bb2[2] - bb2[0]
        dd.text(
            (x - tw2 // 2 - bb2[0], int(H * 0.86) - bb2[1]),
            label,
            font=f2,
            fill=(*BONE, 255),
            stroke_width=4,
            stroke_fill=(*BLACK, 255),
            direction="rtl",
            language="he",
        )
    canvas = Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")
    return soft_grain(canvas, int(t * 30), 0.22)


def frame_at(
    i: int,
    foam_photo: Image.Image,
    foam_tex: Image.Image,
    before: Image.Image,
    applied: Image.Image,
    after: Image.Image,
    men_pack: Image.Image,
    women_pack: Image.Image,
    mid: Image.Image | None = None,
    foam_melt: Image.Image | None = None,
) -> Image.Image:
    t = i / FPS

    # ——— BA SPLIT OPEN ———
    if t < BA_OPEN_END:
        canvas = ba_split_open(before, after, t)
        # Extra micro zoom pulse
        pulse = 0.35 + 0.65 * abs(math.sin(t * 9))
        canvas = zoom_punch(canvas, 0.18 * pulse)
        if BA_OPEN_END - 0.08 < t:
            canvas = flash_white(canvas, 0.7 * (1 - (BA_OPEN_END - t) / 0.08))
            canvas = rgb_punch(canvas, 0.45)
        return canvas

    # ——— SCALP SHOCK (hook already spoken on BA) ———
    if t < HOOK_END:
        canvas = live_cam(
            before, t, BA_OPEN_END, HOOK_END + 0.12,
            z0=1.65, z1=2.05, fx0=0.5, fx1=0.5, fy0=0.38, fy1=0.32, shake=0.48,
        )
        canvas = grade(cinematic_wash(canvas, 1.1), 1.42, 0.74, 0.88)
        canvas = soft_grain(canvas, i, 0.32)
        if HOOK_END - 0.06 < t:
            canvas = flash_white(canvas, 0.7 * (1 - (HOOK_END - t) / 0.06))
            canvas = rgb_punch(canvas, 0.5)
        return canvas

    # ——— ALONE TEXT holds for full VO ———
    if t < PUNCH_END:
        canvas = live_cam(
            before, t, HOOK_END, PUNCH_END + 0.08,
            z0=2.05, z1=2.28, fx0=0.5, fx1=0.48, fy0=0.32, fy1=0.28, shake=0.28,
        )
        canvas = grade(cinematic_wash(canvas, 1.15), 1.48, 0.68, 0.72)
        canvas = soft_grain(canvas, i, 0.34)
        if t < HOOK_END + 0.05:
            canvas = flash_white(canvas, 0.45 * (1 - (t - HOOK_END) / 0.05))
        if PUNCH_END - 0.05 < t:
            canvas = flash_white(canvas, 0.6 * (1 - (PUNCH_END - t) / 0.05))
            canvas = rgb_punch(canvas, 0.55)
        giant_type(
            canvas, ["זה לא נעלם לבד"],
            size=60, y=int(H * 0.38), fill=BONE, slam=slam_progress(t, HOOK_END, 0.14),
        )
        return canvas

    # Foam slam onto crown
    crown = live_cam(
        before, t, FOAM_IN, MELT_END + 0.15,
        z0=1.28, z1=1.18, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.34, shake=0.08,
    )
    crown = grade(crown, 1.22, 0.92, 0.96)

    if t < LAND_END:
        land = ease_out((t - FOAM_IN) / max(0.001, LAND_END - FOAM_IN))
        melt = 0.0
    elif t < MELT_END:
        land = 1.0
        melt = ease_in_out((t - LAND_END) / max(0.001, MELT_DUR))
    else:
        land, melt = 1.0, 1.0

    # PHOTO foam only — no PNG sticker (trust killer)
    melt_src = foam_melt if foam_melt is not None else applied
    melt_cam = live_cam(
        melt_src, t, FOAM_IN, MELT_END + 0.15,
        z0=1.32, z1=1.12, fx0=0.5, fx1=0.5, fy0=0.40, fy1=0.36, shake=0.07,
    )
    melt_cam = grade(cinematic_wash(melt_cam, 0.42), 1.12, 1.0, 1.02)
    melt_cam = light_sweep(melt_cam, t, 0.12)
    melt_cam = wet_sheen(melt_cam, melt * 0.55)

    applied_cam = live_cam(
        applied, t, MELT_END - 0.35, APPLY_HOLD + 0.4,
        z0=1.12, z1=1.22, fx0=0.5, fx1=0.5, fy0=0.40, fy1=0.36, shake=0.05,
    )
    applied_cam = grade(cinematic_wash(applied_cam, 0.38), 1.10, 1.0, 1.0)

    if t < APPLY_HOLD:
        # Start from crown, crossfade into real foam macro quickly
        canvas = grade(cinematic_wash(crown, 0.5), 1.15, 0.95, 0.98)
        if t < FOAM_IN + 0.12:
            u = ease_out((t - FOAM_IN) / 0.12)
            canvas = Image.blend(canvas, melt_cam, u)
        else:
            canvas = melt_cam
            if t >= MELT_END - 0.45:
                u = ease_in_out((t - (MELT_END - 0.45)) / max(0.001, APPLY_HOLD - (MELT_END - 0.45)))
                canvas = Image.blend(canvas, applied_cam, u)
        canvas = soft_grain(canvas, i, 0.16)
        if t >= FOAM_IN + 0.08:
            giant_type(
                canvas, ["הקצף הלבן על הקרקפת"],
                size=50, y=170, fill=BONE,
                slam=slam_progress(t, FOAM_IN + 0.1, 0.14),
            )
        return canvas

    # Weeks scrubber + mid plate
    if t < WEEKS_END:
        weeks = calendar_weeks(t, APPLY_HOLD, WEEKS_END)
        prog = fill_from_weeks(weeks)
        filled = scrub_steal(before, after, prog, weeks, t, mid=mid)
        if t < APPLY_HOLD + 0.35:
            u = ease_in_out((t - APPLY_HOLD) / 0.35)
            filled = Image.blend(applied_cam, filled, u)
        canvas = soft_grain(filled, i, 0.15)
        canvas = light_sweep(canvas, t, 0.08)
        # Match weeks VO — hold banner while spoken
        if t < APPLY_HOLD + 2.15:
            giant_type(
                canvas, ["שבוע אחרי שבוע זה מתמלא"],
                size=52, y=160, fill=BONE,
                slam=slam_progress(t, APPLY_HOLD + 0.06, 0.14),
            )
        return canvas

    # Dense after glory hold
    if t < HOLD_END:
        local = t - WEEKS_END
        hold = live_cam(after, t, WEEKS_END, HOLD_END, z0=1.12, z1=1.28, fx0=0.48, fx1=0.52, fy0=0.34, fy1=0.28, shake=0.05)
        hold = grade(cinematic_wash(hold, 0.55), 1.22, 0.98, 1.08)
        hold = ImageEnhance.Contrast(hold).enhance(1.1)
        hold = light_sweep(hold, t, 0.22)
        if local < 0.35:
            hold = Image.blend(morph_fill(before, after, 1.0, t), hold, ease_in_out(local / 0.35))
        if local < 0.2:
            hold = zoom_punch(hold, 0.7 * (1 - local / 0.2))
            hold = rgb_punch(hold, 0.35 * (1 - local / 0.2))
        canvas = soft_grain(hold, i, 0.14)
        # Hold through full four-months VO (~1.46s)
        op = text_op(t, WEEKS_END + 0.08, HOLD_END - 0.25, HOLD_END - 0.05)
        draw_type(canvas, ["אחרי ארבעה חודשים"], y=200, size=54, fill=BONE, opacity=op, serif=False)
        if t > HOLD_END - 0.85:
            u = ease_in_out((t - (HOLD_END - 0.85)) / 0.85)
            canvas = Image.blend(canvas, product_outro(men_pack, women_pack, HOLD_END), u)
        return canvas

    canvas = product_outro(men_pack, women_pack, t)
    canvas = metal_glint(canvas, (t - HOLD_END) * 0.9, 0.45)
    canvas = light_sweep(canvas, t, 0.10)
    canvas = soft_grain(canvas, i, 0.08)
    return canvas


def navy_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.65)) ** 2 + ((yy - H * 0.45) / (H * 0.52)) ** 2)
    spot = (np.clip(1.1 - r, 0, 1)[..., None] ** 1.15)
    arr = arr + np.array((40, 66, 112), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _round_mask(w: int, h: int, radius: int) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return m


def product_card(im: Image.Image, card_w: int, card_h: int, pad: int = 44) -> Image.Image:
    """Full shop kit on a soft studio card — never punch through metal/caps."""
    rgb = im.convert("RGB")
    arr = np.asarray(rgb)
    content = (arr.min(axis=2) < 250) | ((arr.max(axis=2) - arr.min(axis=2)) > 4)
    # Dilate so white caps stay inside the crop
    mimg = Image.fromarray((content.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(15))
    m = np.asarray(mimg)
    ys, xs = np.where(m > 0)
    margin = 24
    crop = rgb.crop(
        (
            max(0, int(xs.min()) - margin),
            max(0, int(ys.min()) - margin),
            min(rgb.width, int(xs.max()) + margin + 1),
            min(rgb.height, int(ys.max()) + margin + 1),
        )
    )
    iw, ih = card_w - 2 * pad, card_h - 2 * pad
    # Leave clear studio margin so kits never kiss the card edge
    s = min(iw / crop.width, ih / crop.height) * 0.82
    nw, nh = max(1, int(crop.width * s)), max(1, int(crop.height * s))
    pack = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    pack = ImageEnhance.Sharpness(pack).enhance(1.5)
    pack = ImageEnhance.Contrast(pack).enhance(1.12)
    pack = ImageEnhance.Color(pack).enhance(1.08)

    base = Image.new("RGB", (card_w, card_h), (250, 251, 253))
    grad = np.linspace(1.03, 0.97, card_h, dtype=np.float32)[:, None, None]
    base = Image.fromarray(np.clip(np.asarray(base).astype(np.float32) * grad, 0, 255).astype(np.uint8), "RGB")
    base.paste(pack, ((card_w - nw) // 2, (card_h - nh) // 2))
    rgba = base.convert("RGBA")
    rgba.putalpha(_round_mask(card_w, card_h, 40))
    return rgba


def _card_shadow(w: int, h: int, a: int = 150) -> Image.Image:
    sh = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([18, 30, w + 55, h + 60], radius=40, fill=(0, 0, 0, a))
    return sh.filter(ImageFilter.GaussianBlur(26))


def _pack_badge(card: Image.Image, label: str, *, hot: float = 1.0) -> Image.Image:
    """Audience + duration chip. hot=1 full; lower dims non-focus pack."""
    out = card.copy()
    if hot < 0.99:
        # dim non-focus card slightly
        overlay = Image.new("RGBA", out.size, (8, 12, 22, int(110 * (1 - hot))))
        out = Image.alpha_composite(out, overlay)
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(28)
    bb = d.textbbox((0, 0), label, font=fnt, direction="rtl", language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 20, 9
    cx, cy = out.width // 2, out.height - 44
    d.rounded_rectangle(
        [cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y],
        16,
        fill=(0, 0, 0, int(220 * max(0.55, hot))),
    )
    d.text(
        (cx - tw // 2 - bb[0], cy - th // 2 - bb[1]),
        label,
        font=fnt,
        fill=(*GOLD, int(255 * max(0.55, hot))),
        direction="rtl",
        language="he",
    )
    return Image.alpha_composite(out, layer)


def product_outro(men_pack: Image.Image, women_pack: Image.Image, t: float) -> Image.Image:
    """Clear offer on photographic scalp bg — keeps UGC trust into close."""
    local = max(0.0, t - HOLD_END)
    # Blurred after-plate under dark wash (not flat navy slide)
    try:
        plate = Image.open(ASSETS / "scrub_after.jpg").convert("RGB")
        bw, bh = plate.size
        scale = max(W / bw, H / bh) * 1.08
        nw, nh = int(bw * scale), int(bh * scale)
        plate = plate.resize((nw, nh), Image.Resampling.LANCZOS)
        plate = plate.crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
        plate = plate.filter(ImageFilter.GaussianBlur(18))
        plate = ImageEnhance.Brightness(plate).enhance(0.58)
        plate = ImageEnhance.Contrast(plate).enhance(1.12)
        bg = plate.convert("RGBA")
        wash = Image.new("RGBA", (W, H), (6, 10, 22, 110))
        bg = Image.alpha_composite(bg, wash)
    except Exception:
        bg = navy_field().convert("RGBA")
    pop = ease_out(min(1.0, local / 0.28))
    breath = 1.0 + 0.008 * math.sin(local * 1.6)

    # Focus beats: what → women → men → price
    women_beat = HOLD_END + 2.50
    men_beat = HOLD_END + 5.00
    price_t = HOLD_END + 7.55

    if t < women_beat:
        women_hot, men_hot = 1.0, 1.0
    elif t < men_beat:
        women_hot, men_hot = 1.0, 0.45
    elif t < price_t:
        women_hot, men_hot = 0.45, 1.0
    else:
        women_hot, men_hot = 0.85, 0.85

    cw = int(880 * breath)
    ch = int(440 * breath)
    women = _pack_badge(
        product_card(women_pack, cw, ch, pad=42),
        "לנשים · פעם ביום · 4 חודשים",
        hot=women_hot,
    )
    men = _pack_badge(
        product_card(men_pack, cw, ch, pad=42),
        "לגברים · פעמיים ביום · 3 חודשים",
        hot=men_hot,
    )

    gap = 14
    y0 = 255 + int((1 - pop) * 26)

    # Staggered pop-in + slight scale for life
    w_pop = ease_out(min(1.0, max(0.0, (local - 0.05) / 0.32)))
    m_pop = ease_out(min(1.0, max(0.0, (local - 0.22) / 0.32)))
    def _scale_card(card, p):
        if p >= 0.999:
            return card
        s = 0.88 + 0.12 * p
        nw, nh = max(1, int(card.width * s)), max(1, int(card.height * s))
        c = card.resize((nw, nh), Image.Resampling.LANCZOS)
        a = c.split()[-1].point(lambda v: int(v * p))
        c.putalpha(a)
        return c
    women = _scale_card(women, w_pop)
    men = _scale_card(men, m_pop)
    wx = (W - women.width) // 2
    mx = (W - men.width) // 2
    wy = y0
    my = y0 + women.height + gap
    for x, y, card, p in ((wx, wy, women, w_pop), (mx, my, men, m_pop)):
        sh = _card_shadow(card.width, card.height, int(160 * p))
        if p < 1:
            sh.putalpha(sh.split()[-1].point(lambda a: int(a * p)))
        bg.alpha_composite(sh, (x - 28, y - 8))
        bg.alpha_composite(card, (x, y))

    sweep = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sweep)
    cx = int((0.28 + 0.44 * ((math.sin(local * 0.7) + 1) * 0.5)) * W)
    d.ellipse((cx - 170, -90, cx + 170, H + 90), fill=(255, 236, 210, 9))
    sweep = sweep.filter(ImageFilter.GaussianBlur(70))
    out = Image.alpha_composite(bg, sweep).convert("RGB")

    # WHAT
    what_end = HOLD_END + 2.65
    op1 = text_op(t, HOLD_END + 0.08, what_end - 0.2, what_end)
    draw_type(out, ["סט מינוקסידיל 5% בקצף"], y=86, size=42, fill=BONE, opacity=op1, serif=False)
    op2 = text_op(t, HOLD_END + 0.35, what_end - 0.2, what_end)
    draw_type(out, ["Rogaine מקורי"], y=142, size=34, fill=GOLD, opacity=op2)

    # women/men lines live on product badges only (no floating duplicate)

    # PRICE
    price_slam = slam_progress(t, price_t, 0.16)
    if price_slam > 0.05:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        scale = 0.78 + 0.22 * min(1.0, price_slam)
        fnt = font(max(52, int(94 * scale)))
        txt = "₪400"
        bb = ld.textbbox((0, 0), txt, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        cx, cy = W // 2, H - 300
        ld.rounded_rectangle(
            [cx - tw // 2 - 40, cy - th // 2 - 20, cx + tw // 2 + 40, cy + th // 2 + 20],
            28,
            fill=(0, 0, 0, 210),
        )
        ld.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), txt, font=fnt, fill=(*GOLD, 255))
        f2 = font(28)
        sub = "לסט אחד · גברים או נשים"
        bb2 = ld.textbbox((0, 0), sub, font=f2, direction="rtl", language="he")
        tw2 = bb2[2] - bb2[0]
        ld.text(
            ((W - tw2) // 2 - bb2[0], cy + th // 2 + 26 - bb2[1]),
            sub,
            font=f2,
            fill=(*BONE, 255),
            direction="rtl",
            language="he",
        )
        out = Image.alpha_composite(out.convert("RGBA"), layer).convert("RGB")

    ship_t = HOLD_END + 8.70
    ship_op = text_op(t, ship_t, DUR - 0.4, DUR - 0.1)
    if ship_op > 0.05:
        draw_type(out, ["משלוח עד הבית עם שליח"], y=H - 220, size=38, fill=BONE, opacity=ship_op)

    # Single CTA chip — full copy, no competing floating line
    cta_slam = slam_progress(t, ship_t + 0.55, 0.14)
    if cta_slam > 0.05:
        chip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(chip)
        scale = 0.86 + 0.14 * min(1.0, cta_slam)
        cw2, ch2 = int(920 * scale), int(100 * scale)
        cx, cy = W // 2, H - 118
        cd.rounded_rectangle(
            [cx - cw2 // 2, cy - ch2 // 2, cx + cw2 // 2, cy + ch2 // 2],
            radius=22,
            fill=(*YELLOW, 255),
        )
        fnt = font(max(26, int(34 * scale)))
        txt = "הקישור בתגובה · כתוב רוצה"
        bb = cd.textbbox((0, 0), txt, font=fnt, direction="rtl", language="he")
        tw = bb[2] - bb[0]
        cd.text(
            ((W - tw) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1]),
            txt,
            font=fnt,
            fill=INK,
            direction="rtl",
            language="he",
        )
        out = Image.alpha_composite(out.convert("RGBA"), chip).convert("RGB")
    return out



def make_cover(
    before: Image.Image,
    after: Image.Image,
    men_pack: Image.Image,
    women_pack: Image.Image,
) -> Image.Image:
    # Cover = problem → result → product (matches max hook)
    left = grade(
        cinematic_wash(cover_window(before, zoom=1.75, focus_x=0.5, focus_y=0.34), 1.05),
        1.35, 0.78, 0.9,
    )
    mid = grade(cinematic_wash(cover_window(after, zoom=1.12, focus_x=0.5, focus_y=0.36), 0.55), 1.16, 0.98, 1.04)
    # Cover right mirrors outro cards (full kits, clear margins)
    right_bg = navy_field().convert("RGBA")
    w_card = product_card(women_pack, 960, 700, pad=56)
    m_card = product_card(men_pack, 960, 700, pad=56)
    gap = 24
    total = w_card.height + m_card.height + gap
    y0 = (H - total) // 2
    for card, y in ((w_card, y0), (m_card, y0 + w_card.height + gap)):
        x = (W - card.width) // 2
        right_bg.alpha_composite(_card_shadow(card.width, card.height), (x - 30, y - 8))
        right_bg.alpha_composite(card, (x, y))
    right = right_bg.convert("RGB")
    xs = np.arange(W, dtype=np.float32)
    m1 = np.clip((xs - W * 0.30) / 70.0, 0, 1)
    m2 = np.clip((xs - W * 0.64) / 70.0, 0, 1)
    la = np.asarray(left).astype(np.float32)
    ma = np.asarray(mid).astype(np.float32)
    ra = np.asarray(right).astype(np.float32)
    mix = la * (1 - m1[None, :, None]) + ma * m1[None, :, None]
    out = mix * (1 - m2[None, :, None]) + ra * m2[None, :, None]
    cover = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    # Loud yellow banner (matches click-cover that performed)
    d = ImageDraw.Draw(cover)
    chip_w, chip_h = 760, 100
    cx, cy = W // 2, 150
    d.rounded_rectangle(
        [cx - chip_w // 2, cy - chip_h // 2, cx + chip_w // 2, cy + chip_h // 2],
        radius=20,
        fill=YELLOW,
    )
    fnt = font(48)
    txt = "רואה את הקרקפת?"
    bb = d.textbbox((0, 0), txt, font=fnt, direction="rtl", language="he")
    tw = bb[2] - bb[0]
    d.text(
        ((W - tw) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1]),
        txt,
        font=fnt,
        fill=INK,
        direction="rtl",
        language="he",
    )
    draw_type(cover, ["אחרי ארבעה חודשים"], y=240, size=38, fill=GOLD, opacity=1.0)
    return cover


def write_audio(path: Path) -> None:
    """Near-mute bed — whisper pad + 4 soft cut thumps only. No hiss/whoosh/ticks."""
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n, dtype=np.float64) / sr
    # Warm pad — a bit fuller under scrubber so proof isn't dead silent
    pad = 0.0042 * np.sin(2 * np.pi * 52 * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.18 * t))
    scrub = (t >= APPLY_HOLD) & (t < WEEKS_END)
    pad = pad + scrub.astype(np.float64) * 0.0038 * np.sin(2 * np.pi * 78 * t) * (
        0.6 + 0.4 * np.sin(2 * np.pi * 0.35 * t)
    )
    audio = pad.astype(np.float32)
    # Soft scene thumps + gentle week ticks under scrubber (proof momentum)
    for beat, amp, freq in (
        (0.02, 0.12, 68),
        (HOOK_END, 0.1, 95),
        (FOAM_IN, 0.08, 140),
        (WEEKS_END, 0.08, 520),
        (HOLD_END + 7.55, 0.11, 88),  # price
    ):
        idx = int(beat * sr)
        span = int(0.05 * sr)
        if idx + span < n:
            click = np.sin(2 * np.pi * freq * np.arange(span) / sr) * np.linspace(amp, 0, span)
            audio[idx : idx + span] += click.astype(np.float32)
    for wk in (2, 4, 6, 8, 10, 12, 14, 16):
        beat = APPLY_HOLD + (WEEKS_END - APPLY_HOLD) * (wk / TOTAL_WEEKS)
        idx = int(beat * sr)
        span = int(0.028 * sr)
        if idx + span < n:
            tick = np.sin(2 * np.pi * 880 * np.arange(span) / sr) * np.linspace(0.035, 0, span)
            audio[idx : idx + span] += tick.astype(np.float32)
    audio = np.clip(audio, -0.7, 0.7)
    pcm = (audio * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def mix_vo_bed(bed_wav: Path, out_wav: Path) -> None:
    """Hard-sync VO to on-screen text — one line at a time, bed ducked hard."""
    # Starts aligned to text slam times; gaps guarantee no overlap
    cues = [
        (0.08, "01_hook.mp3", 1.05),
        (HOOK_END + 0.04, "02_alone.mp3", 1.05),
        (FOAM_IN + 0.05, "03_foam.mp3", 1.02),
        (APPLY_HOLD + 0.08, "04_weeks.mp3", 1.02),
        (WEEKS_END + 0.06, "05_four.mp3", 1.05),
        (HOLD_END + 0.08, "06_what.mp3", 1.05),
        (HOLD_END + 2.50, "07_women.mp3", 1.05),
        (HOLD_END + 5.00, "08_men.mp3", 1.05),
        (HOLD_END + 7.55, "09_price.mp3", 1.12),
        (HOLD_END + 8.70, "10_ship.mp3", 1.05),
    ]
    inputs = ["-i", str(bed_wav)]
    # Bed almost silent under VO — clean listen
    filters = ["[0:a]volume=0.08,aformat=sample_rates=44100:channel_layouts=mono[bed]"]
    labels = ["[bed]"]
    for i, (start, name, vol) in enumerate(cues):
        path = VO_DIR / name
        if not path.exists():
            continue
        inputs += ["-i", str(path)]
        idx = i + 1
        ms = int(start * 1000)
        filters.append(
            f"[{idx}:a]volume={vol},adelay={ms}|{ms},aformat=sample_rates=44100:channel_layouts=mono[v{i}]"
        )
        labels.append(f"[v{i}]")
    n = len(labels)
    filters.append(
        "".join(labels)
        + f"amix=inputs={n}:duration=first:dropout_transition=0:normalize=0,"
        "alimiter=limit=0.95:attack=5:release=50[aout]"
    )
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[aout]",
        "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def encode(frames_dir: Path, audio: Path, mp4: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        capture_output=True,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    foam_photo = Image.open(ASSETS / "foam_dollop_photo.jpg").convert("RGB")
    foam_tex = Image.open(ASSETS / "foam_dollop.png").convert("RGBA")
    # Photographic scrubber plates (real macros) — kills AI morph look
    before_raw = Image.open(ASSETS / "scrub_before.jpg")
    after_raw = Image.open(ASSETS / "scrub_after.jpg")
    applied = Image.open(ASSETS / "foam_dollop_photo.jpg").convert("RGB")
    mid_raw = None  # wipe-led photo scrubber; no mid morph
    foam_melt_raw = Image.open(ASSETS / "foam_dollop_photo.jpg") if (ASSETS / "foam_dollop_photo.jpg").exists() else (Image.open(ASSETS / "gen_foam_melt.jpg") if (ASSETS / "gen_foam_melt.jpg").exists() else None)
    before, after = prep_plates(before_raw, after_raw)
    mid = None
    foam_melt = grade(foam_melt_raw.convert("RGB"), 1.05, 1.0, 1.0) if foam_melt_raw is not None else None
    applied = grade(applied, 1.05, 1.0, 1.0)
    men_pack = Image.open(ASSETS / "product-main.png").convert("RGB")
    women_pack = Image.open(ASSETS / "product-main-women.png").convert("RGB")

    print(f"yt foam-weeks v20 SOLO-POLISH · {N}f @{FPS} · dur={DUR}s", flush=True)
    for i in range(N):
        frame = frame_at(
            i, foam_photo, foam_tex, before, applied, after, men_pack, women_pack,
            mid=mid, foam_melt=foam_melt,
        )
        frame.save(FRAMES / f"f_{i:05d}.jpg", quality=97, optimize=False, subsampling=0)
        if i % 60 == 0:
            print(f"  frame {i}/{N}", flush=True)

    bed = OUT / "out" / "bed.wav"
    mixed = OUT / "out" / "bed_vo.wav"
    bed.parent.mkdir(parents=True, exist_ok=True)
    write_audio(bed)
    mix_vo_bed(bed, mixed)

    mp4 = OUT / "MinoxShop_yt_foam_weeks_v20.mp4"
    encode(FRAMES, mixed, mp4)
    # No heavy recompress — user said size uncapped

    cover = make_cover(before, after, men_pack, women_pack)
    cover_path = OUT / "MinoxShop_yt_foam_weeks_v20_COVER.jpg"
    cover.save(cover_path, quality=97, optimize=True)

    click = OUT / "MinoxShop_yt_foam_weeks_v20_COVER_CLICK.jpg"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-vf", "select=eq(n\\,0)", "-vframes", "1", "-update", "1", str(click)],
        check=True,
        capture_output=True,
    )

    social = ROOT / "public" / "social"
    exports = ROOT / "exports"
    social.mkdir(parents=True, exist_ok=True)
    exports.mkdir(parents=True, exist_ok=True)
    for src, dest in (
        (mp4, social / "yt-foam-weeks-v20.mp4"),
        (cover_path, social / "yt-foam-weeks-v20-cover.jpg"),
        (click, social / "yt-foam-weeks-v20-cover-click.jpg"),
        (mp4, exports / "MinoxShop-yt-foam-weeks-v20.mp4"),
        (cover_path, exports / "MinoxShop-yt-foam-weeks-v20-COVER.jpg"),
        (cover_path, ART / "DOWNLOAD_yt_foam_weeks_v20_COVER.jpg"),
        (click, ART / "DOWNLOAD_yt_foam_weeks_v20_COVER_CLICK.jpg"),
    ):
        subprocess.run(["cp", str(src), str(dest)], check=True)
    # Full HQ mp4 can exceed artifact FS limits — best-effort + lighter preview
    try:
        subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_yt_foam_weeks_v20.mp4")], check=True)
    except subprocess.CalledProcessError:
        preview = ART / "PREVIEW_yt_foam_weeks_v20.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp4),
                "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                str(preview),
            ],
            check=True,
            capture_output=True,
        )
        print(f"artifact mp4 too large — preview at {preview}", flush=True)

    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB)", flush=True)


if __name__ == "__main__":
    main()
