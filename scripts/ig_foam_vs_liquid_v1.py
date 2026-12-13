#!/usr/bin/env python3
"""IG Reel — Rogaine Foam vs Liquid, 8s, 1080x1920.

Uses ONLY the two provided Rogaine product photos (labels preserved).
Skin/foam plates are real texture helpers — no fake bottles.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 8.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-foam-vs-liquid-v1"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

WHITE = (255, 255, 255)
BLACK = (12, 12, 14)
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fnt(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_HE, size)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def cover_crop(im: Image.Image, tw: int, th: int, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int((nw - tw) * fx)
    y0 = int((nh - th) * fy)
    x0 = max(0, min(nw - tw, x0))
    y0 = max(0, min(nh - th, y0))
    return resized.crop((x0, y0, x0 + tw, y0 + th))


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int, opacity: float = 1.0) -> None:
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    if opacity < 0.99:
        r, g, b, a = overlay.split()
        a = a.point(lambda v: int(v * clamp01(opacity)))
        overlay = Image.merge("RGBA", (r, g, b, a))
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    composed = Image.alpha_composite(base.convert("RGBA"), layer)
    base.paste(composed.convert(base.mode))


def cutout_white_bg(im: Image.Image, thresh: float = 248.0) -> Image.Image:
    """Flood-fill white studio BG from corners; keep product labels sharp."""
    im = im.convert("RGBA")
    rgb = im.convert("RGB")
    arr = np.asarray(rgb)
    luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]).astype(np.float32)
    ff = rgb.copy()
    h, w = arr.shape[0], arr.shape[1]
    seeds = [
        (0, 0),
        (w - 1, 0),
        (0, h - 1),
        (w - 1, h - 1),
        (w // 2, 0),
        (w // 2, h - 1),
        (0, h // 2),
        (w - 1, h // 2),
    ]
    for s in seeds:
        try:
            ImageDraw.floodfill(ff, s, (255, 0, 255), thresh=18)
        except Exception:
            pass
    ff_arr = np.asarray(ff)
    is_bg = (ff_arr[:, :, 0] == 255) & (ff_arr[:, :, 1] == 0) & (ff_arr[:, :, 2] == 255)
    # also treat remaining near-white as bg if connected-ish
    is_bg = is_bg | (luma >= thresh)
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    a_img = Image.fromarray(alpha, "L")
    # clean speckles, keep hard product edges
    a_img = a_img.filter(ImageFilter.MaxFilter(3))
    a_img = a_img.filter(ImageFilter.MinFilter(3))
    a_img = a_img.filter(ImageFilter.GaussianBlur(0.45))
    # restore full opacity on core product (anti soft holes in label)
    core = np.asarray(a_img).astype(np.float32)
    core = np.where((~is_bg) & (luma < thresh - 12), 255.0, core)
    a_img = Image.fromarray(np.clip(core, 0, 255).astype(np.uint8), "L")
    out = Image.merge("RGBA", (*rgb.split(), a_img))
    out = defringe(out)
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        x0, y0 = max(0, x0 - 2), max(0, y0 - 2)
        x1, y1 = min(out.width, x1 + 2), min(out.height, y1 + 2)
        out = out.crop((x0, y0, x1, y1))
    return out


def defringe(im: Image.Image) -> Image.Image:
    """Remove white halo on semi-transparent edges by pulling inward RGB."""
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    rgb, a = arr[:, :, :3], arr[:, :, 3]
    opaque = a > 240
    if opaque.sum() < 50:
        return im
    # average opaque color near each pixel via blur of opaque-only
    mask = opaque.astype(np.float32)
    rgb_m = rgb * mask[..., None]
    # box blur via PIL
    rgb_img = Image.fromarray(np.clip(rgb_m, 0, 255).astype(np.uint8))
    m_img = Image.fromarray((mask * 255).astype(np.uint8))
    rgb_b = np.asarray(rgb_img.filter(ImageFilter.GaussianBlur(2))).astype(np.float32)
    m_b = np.asarray(m_img.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255.0
    m_b = np.maximum(m_b, 1e-3)
    filled = rgb_b / m_b[..., None]
    edge = (a > 8) & (a < 250)
    rgb2 = rgb.copy()
    rgb2[edge] = filled[edge]
    # slight alpha tighten
    a2 = a.copy()
    a2[a < 40] = 0
    a2 = np.clip(a2 * 1.05, 0, 255)
    return Image.fromarray(np.dstack([rgb2, a2]).astype(np.uint8), "RGBA")


def split_liquid_parts(liquid_src: Image.Image) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Separate dropper (left) and bottle (right) from the liquid studio plate."""
    full = cutout_white_bg(liquid_src, thresh=248.0)
    w, h = liquid_src.size
    drop_box = liquid_src.crop((0, 0, int(w * 0.40), h))
    bottle_box = liquid_src.crop((int(w * 0.36), 0, w, h))
    dropper = cutout_white_bg(drop_box, thresh=248.0)
    bottle = cutout_white_bg(bottle_box, thresh=248.0)
    return dropper, bottle, full


def skin_plate(tw: int, th: int, seed: int = 0, warm: float = 1.0) -> Image.Image:
    """Soft realistic skin tone plate (no cream smear) for liquid drip side."""
    rng = np.random.default_rng(seed)
    arr = np.zeros((th, tw, 3), np.float32)
    base = np.array([232, 198, 176], np.float32) * (0.92 + 0.08 * warm)
    arr[:] = base
    yy, xx = np.mgrid[0:th, 0:tw]
    # gentle lighting
    arr += ((xx / tw - 0.35) * 10 + (0.5 - yy / th) * 14)[..., None]
    # pore-ish noise
    n = rng.normal(0, 3.2, (th, tw, 1)).astype(np.float32)
    arr += n
    # faint veins / warmth patches
    for _ in range(5):
        cx, cy = rng.uniform(0.2, 0.8) * tw, rng.uniform(0.2, 0.8) * th
        rad = rng.uniform(0.15, 0.35) * min(tw, th)
        blob = np.exp(-(((xx - cx) / rad) ** 2 + ((yy - cy) / rad) ** 2))
        arr[:, :, 0] += blob * rng.uniform(-4, 6)
        arr[:, :, 1] += blob * rng.uniform(-6, 2)
        arr[:, :, 2] += blob * rng.uniform(-8, 0)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def white_bg(seed: int = 0, warm: float = 0.0) -> Image.Image:
    arr = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    g = 0.97 + 0.03 * (1.0 - yy / H)
    arr[:, :, 0] = 250 * g + warm * 4
    arr[:, :, 1] = 251 * g + warm * 2
    arr[:, :, 2] = 252 * g
    # soft center lift
    cx, cy = W * 0.5, H * 0.42
    r = np.sqrt(((xx - cx) / (W * 0.7)) ** 2 + ((yy - cy) / (H * 0.55)) ** 2)
    lift = np.clip(1.0 - r, 0, 1) ** 2
    arr += lift[..., None] * 4
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 1.1, (H, W, 1)).astype(np.float32)
    arr += noise
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def soft_shadow(size: tuple[int, int], blur: int = 28, alpha: int = 90) -> Image.Image:
    sw, sh = size
    shad = Image.new("RGBA", (sw + blur * 4, sh // 4 + blur * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(shad)
    d.ellipse((blur, blur // 2, sw + blur * 3, sh // 4 + blur), fill=(0, 0, 0, alpha))
    return shad.filter(ImageFilter.GaussianBlur(blur))


def rotate_keep(im: Image.Image, angle: float) -> Image.Image:
    return im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)


def text_pill(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 72,
    alpha: float = 1.0,
    pad_x: int = 36,
    pad_y: int = 22,
    suffix_arrow: bool = False,
) -> None:
    if alpha <= 0.01:
        return
    font = ImageFont.truetype(FONT_HE, size)
    # strip emoji — render Hebrew + drawn arrow so glyph never missing
    clean = text.replace("👇", "").replace("⬇️", "").strip()
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    arrow_w = 52 if (suffix_arrow or "👇" in text) else 0
    bw, bh = tw + pad_x * 2 + arrow_w, th + pad_y * 2
    x0 = (W - bw) // 2
    y0 = y
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=22, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=22, outline=(0, 0, 0, int(40 * alpha)), width=2)
    tx = x0 + pad_x - bb[0]
    ty = y0 + pad_y - bb[1]
    d.text((tx, ty), clean, font=font, fill=(12, 12, 14, a), language="he")
    if arrow_w:
        # simple down arrow on the left of RTL text block (visual end)
        ax = x0 + pad_x // 2 + 4
        ay = y0 + bh // 2
        d.polygon([(ax, ay + 16), (ax - 14, ay - 6), (ax + 14, ay - 6)], fill=(12, 12, 14, a))
        d.rectangle((ax - 5, ay - 22, ax + 5, ay - 2), fill=(12, 12, 14, a))
    canvas.alpha_composite(layer)


def text_pill_multiline(
    canvas: Image.Image,
    lines: list[str],
    *,
    y: int,
    size: int = 64,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    widths, heights = [], []
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    gap = 10
    tw = max(widths)
    th = sum(heights) + gap * (len(lines) - 1)
    pad_x, pad_y = 40, 28
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    y0 = y
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=24, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=24, outline=(0, 0, 0, int(40 * alpha)), width=2)
    cy = y0 + pad_y
    for ln, ww, hh in zip(lines, widths, heights):
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        tx = x0 + (bw - ww) // 2 - bb[0]
        d.text((tx, cy - bb[1]), ln, font=font, fill=(12, 12, 14, a), language="he")
        cy += hh + gap
    canvas.alpha_composite(layer)


def foam_blob(progress: float, size: int = 280) -> Image.Image:
    """Soft white foam mound growing with progress 0..1."""
    p = clamp01(progress)
    dollop_path = ASSETS / "foam_dollop.png"
    if dollop_path.exists() and p > 0.05:
        d = Image.open(dollop_path).convert("RGBA")
        d = fit_contain(d, int(size * (0.35 + 0.75 * p)), int(size * (0.35 + 0.75 * p)))
        # slight brightness so it reads as fresh foam
        rgb = ImageEnhance.Brightness(d.convert("RGB")).enhance(1.08)
        a = d.split()[-1].point(lambda v: int(v * (0.55 + 0.45 * p)))
        return Image.merge("RGBA", (*rgb.split(), a))
    # procedural fallback
    s = max(40, int(size * (0.3 + 0.7 * p)))
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, int(s * 0.25), s - 4, s - 4), fill=(255, 255, 255, int(220 * p)))
    d.ellipse((int(s * 0.15), int(s * 0.08), int(s * 0.75), int(s * 0.55)), fill=(250, 250, 252, int(200 * p)))
    return im.filter(ImageFilter.GaussianBlur(1.2))


def liquid_drop(progress: float, size: int = 70) -> Image.Image:
    """Clear-ish droplet falling — progress 0..1 from tip to skin."""
    p = clamp01(progress)
    s = size
    im = Image.new("RGBA", (s, int(s * 1.4)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # teardrop
    d.ellipse((8, int(s * 0.35), s - 8, int(s * 1.25)), fill=(210, 225, 235, int(180 + 40 * p)))
    d.polygon(
        [(s // 2, 4), (int(s * 0.28), int(s * 0.45)), (int(s * 0.72), int(s * 0.45))],
        fill=(200, 220, 232, int(170 + 50 * p)),
    )
    # highlight
    d.ellipse((int(s * 0.35), int(s * 0.5), int(s * 0.55), int(s * 0.72)), fill=(255, 255, 255, 140))
    return im.filter(ImageFilter.GaussianBlur(0.8))


def liquid_wet_spot(progress: float, size: int = 160) -> Image.Image:
    p = clamp01(progress)
    s = size
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((10, 20, s - 10, s - 10), fill=(170, 190, 205, int(90 * p)))
    d.ellipse((int(s * 0.25), int(s * 0.3), int(s * 0.7), int(s * 0.7)), fill=(200, 215, 225, int(70 * p)))
    return im.filter(ImageFilter.GaussianBlur(6))


def handheld_offset(t: float, amp: float = 4.0) -> tuple[int, int]:
    return int(math.sin(t * 7.3) * amp), int(math.cos(t * 5.1) * amp * 0.7)


def trendy_audio(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(42)
    bpm = 126.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    snare = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        env_len = int(0.11 * rate)
        e = np.linspace(1, 0, env_len, dtype=np.float32) ** 2
        ee = min(env_len, n - s)
        if i % 2 == 0:
            tt = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e[:ee] * np.sin(2 * math.pi * (90 * np.exp(-16 * tt)) * tt) * 0.5
        else:
            noise = rng.normal(0, 1, ee).astype(np.float32)
            snare[s : s + ee] += e[:ee] * noise * 0.16
        for h in (0.0, beat * 0.5):
            hs = int((bt + h) * rate)
            if hs >= n:
                continue
            he = min(int(0.035 * rate), n - hs)
            hat[hs : hs + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
                np.float32
            ) * 0.065

    notes = [65.4, 65.4, 82.4, 98.0, 65.4, 73.4, 82.4, 98.0]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        freq = notes[i % len(notes)]
        s = int(bt * rate)
        ee = min(int(beat * 0.85 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.linspace(1, 0.25, ee, dtype=np.float32)
        bass[s : s + ee] += env * np.sin(2 * math.pi * freq * tt) * 0.2

    m_notes = [261.6, 329.6, 392.0, 349.2, 329.6, 293.7, 261.6, 246.9]
    lead = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat * 0.5)):
        freq = m_notes[i % len(m_notes)]
        s = int(bt * rate)
        ee = min(int(0.16 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-11 * tt).astype(np.float32)
        lead[s : s + ee] += env * (np.sin(2 * math.pi * freq * tt) + 0.25 * np.sin(2 * math.pi * freq * 2 * tt)) * 0.085

    sig = kick + snare + hat + bass + lead
    sig = np.tanh(sig * 1.25).astype(np.float32) * 0.7
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def circular_logo(size: int = 140) -> Image.Image:
    tree = ASSETS / "tree-logo-mark.jpg"
    main = ASSETS / "main-logo.png"
    if tree.exists():
        mark = fit_contain(Image.open(tree).convert("RGBA"), size - 16, size - 16)
    else:
        mark = fit_contain(Image.open(main).convert("RGBA"), size - 16, size - 16)
    side = size
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    paste_center(canvas, mark, side // 2, side // 2)
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).ellipse((2, 2, side - 3, side - 3), fill=255)
    canvas.putalpha(mask)
    ring = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((1, 1, side - 2, side - 2), outline=(212, 175, 55, 230), width=4)
    return Image.alpha_composite(canvas, ring)


def make_hand_hold_plate(foam: Image.Image, t: float) -> Image.Image:
    """0–1s: bright white iPhone product close-up + handheld motion (labels sharp)."""
    bg = white_bg(seed=int(t * 30) % 7).convert("RGBA")
    hx, hy = handheld_offset(t, amp=5.0)
    # slight push-in
    sc = 1.0 + 0.04 * ease(clamp01(t / 1.0))
    ang = math.sin(t * 6.0) * 2.0
    can = rotate_keep(fit_contain(foam, int(780 * sc), int(1400 * sc)), ang)
    sh = soft_shadow((can.width, can.height), blur=36, alpha=75)
    paste_center(bg, sh, W // 2 + hx, int(H * 0.68) + hy)
    paste_center(bg, can, W // 2 + hx, int(H * 0.50) + hy)
    return bg


def make_split_frame(
    foam: Image.Image,
    bottle: Image.Image,
    dropper: Image.Image,
    foam_hand: Image.Image,
    skin_hand: Image.Image,
    t: float,
) -> Image.Image:
    """1–4s: left foam shake+dispense, right dropper drip — fast cuts."""
    u = (t - 1.0) / 3.0
    beat = int(u * 6)
    # alternate emphasis: product upper vs application lower
    show_product = beat % 2 == 0 or t < 1.55

    half_w = W // 2
    zoom_l = 1.08 + 0.05 * math.sin(t * 7)
    zoom_r = 1.06 + 0.04 * math.cos(t * 6.5)

    # LEFT — real foam-on-hand plate (dominant), product small at top when shown
    fh = cover_crop(foam_hand, int(half_w * zoom_l) + 20, int(H * zoom_l) + 20, fx=0.55, fy=0.42 + 0.04 * (beat % 2))
    left = ImageEnhance.Brightness(fh.resize((half_w, H), Image.Resampling.LANCZOS)).enhance(1.05).convert("RGBA")
    # soft white veil at top for product readability
    veil = Image.new("RGBA", (half_w, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    for y in range(0, int(H * 0.38)):
        a = int(200 * (1.0 - y / (H * 0.38)))
        vd.line([(0, y), (half_w, y)], fill=(255, 255, 255, a))
    left = Image.alpha_composite(left, veil)

    shake = math.sin(t * 26) * (4.0 if t < 2.7 else 1.0)
    ang = math.sin(t * 20) * 5.0 if t < 2.7 else 1.0
    if show_product:
        can = rotate_keep(fit_contain(foam, 250, 460), ang + shake * 0.25)
        paste_center(left, can, half_w // 2 + int(shake), int(H * 0.22))

    foam_p = ease(clamp01((t - 1.25) / 0.9))
    if foam_p > 0.08 and not show_product:
        # reinforce foam bloom only on cutaways so we don't cover the real foam photo
        blob = foam_blob(foam_p, size=200)
        paste_center(left, blob, half_w // 2 + 30, int(H * 0.58), opacity=0.55)

    # RIGHT — cleaned real skin plate + bottle + dropper drip
    skin_src = ASSETS / "skin_clean.jpg"
    if not skin_src.exists():
        skin_src = ASSETS / "skin_hand.jpg"
    skin_im = Image.open(skin_src)
    sh = cover_crop(skin_im, int(half_w * zoom_r) + 20, int(H * zoom_r) + 20, fx=0.5, fy=0.55 + 0.04 * ((beat + 1) % 2))
    right = ImageEnhance.Brightness(sh.resize((half_w, H), Image.Resampling.LANCZOS)).enhance(1.05).convert("RGBA")
    veil_r = Image.new("RGBA", (half_w, H), (0, 0, 0, 0))
    vdr = ImageDraw.Draw(veil_r)
    for y in range(0, int(H * 0.34)):
        a = int(195 * (1.0 - y / (H * 0.34)))
        vdr.line([(0, y), (half_w, y)], fill=(255, 255, 255, a))
    right = Image.alpha_composite(right, veil_r)

    if show_product:
        bot = fit_contain(bottle, 200, 400)
        paste_center(right, bot, int(half_w * 0.68), int(H * 0.24))

    drip_p = ease(clamp01((t - 1.4) / 1.3))
    drop = fit_contain(dropper, 100, 360)
    tip_x = int(half_w * 0.38)
    tip_y = int(H * 0.34 - drip_p * 30)
    paste_center(right, drop, tip_x, tip_y)

    if drip_p > 0.08:
        fall = clamp01((drip_p - 0.12) / 0.5)
        dy = int(H * 0.46 + fall * (H * 0.16))
        if fall < 0.92:
            paste_center(right, liquid_drop(fall, size=52), tip_x, dy)
        land = ease(clamp01((drip_p - 0.5) / 0.4))
        if land > 0.05:
            paste_center(right, liquid_wet_spot(land, size=140), tip_x + 8, int(H * 0.66))

    frame = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    frame.paste(left.convert("RGB"), (0, 0))
    frame.paste(right.convert("RGB"), (half_w, 0))
    frame = frame.convert("RGBA")
    d = ImageDraw.Draw(frame)
    d.rectangle((half_w - 2, 0, half_w + 1, H), fill=(255, 255, 255, 255))
    d.rectangle((half_w - 1, 50, half_w, H - 50), fill=(25, 25, 28, 200))

    font = ImageFont.truetype(FONT_HE, 38)
    lab = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lab)
    for txt, cx in (("קצף", half_w // 2), ("נוזל", half_w + half_w // 2)):
        bb = ld.textbbox((0, 0), txt, font=font, language="he")
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px, py = 20, 12
        x0 = cx - (tw + px * 2) // 2
        y0 = 64
        ld.rounded_rectangle((x0, y0, x0 + tw + px * 2, y0 + th + py * 2), radius=16, fill=(255, 255, 255, 240))
        ld.text((x0 + px - bb[0], y0 + py - bb[1]), txt, font=font, fill=(12, 12, 14, 255), language="he")
    frame.alpha_composite(lab)
    return frame


def make_compare_frame(foam: Image.Image, bottle: Image.Image, full_liquid: Image.Image, t: float) -> Image.Image:
    """4–7s: both products, clean white, comparison text."""
    bg = white_bg(seed=3 + int(t * 10) % 5, warm=0.4).convert("RGBA")
    hx, hy = handheld_offset(t, amp=2.5)
    u = clamp01((t - 4.0) / 0.4)
    pop = 0.92 + 0.08 * ease(u)

    can = fit_contain(foam, int(460 * pop), int(820 * pop))
    liq = fit_contain(full_liquid, int(500 * pop), int(500 * pop))

    paste_center(bg, soft_shadow((can.width, can.height), blur=30, alpha=60), int(W * 0.28) + hx, int(H * 0.55) + hy)
    paste_center(bg, soft_shadow((liq.width, liq.height), blur=30, alpha=55), int(W * 0.72) + hx, int(H * 0.55) + hy)
    paste_center(bg, can, int(W * 0.28) + hx, int(H * 0.42) + hy)
    paste_center(bg, liq, int(W * 0.72) + hx, int(H * 0.44) + hy)

    alpha = ease(clamp01((t - 4.1) / 0.35))
    text_pill_multiline(
        bg,
        ["אותו חומר פעיל.", "הרגשה אחרת."],
        y=int(H * 0.74),
        size=58,
        alpha=alpha,
    )
    return bg


def make_cta_frame(foam: Image.Image, bottle: Image.Image, logo: Image.Image, t: float) -> Image.Image:
    """7–8s: CTA + small logo corner."""
    bg = white_bg(seed=11, warm=0.2).convert("RGBA")
    can = fit_contain(foam, 420, 760)
    bot = fit_contain(bottle, 300, 600)
    paste_center(bg, soft_shadow((can.width, can.height), blur=28, alpha=50), int(W * 0.26), int(H * 0.58))
    paste_center(bg, soft_shadow((bot.width, bot.height), blur=28, alpha=45), int(W * 0.76), int(H * 0.58))
    paste_center(bg, can, int(W * 0.26), int(H * 0.46), opacity=0.92)
    paste_center(bg, bot, int(W * 0.76), int(H * 0.46), opacity=0.92)

    alpha = ease(clamp01((t - 7.0) / 0.25))
    text_pill(bg, "השגרה המלאה בביו", y=int(H * 0.18), size=64, alpha=alpha, pad_x=40, pad_y=26, suffix_arrow=True)
    paste_center(bg, logo, W - 110, H - 160, opacity=alpha)
    return bg


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    foam = cutout_white_bg(Image.open(ASSETS / "rogaine-foam.jpg"), thresh=236.0)
    liquid_src = Image.open(ASSETS / "rogaine-liquid.jpg")
    dropper, bottle, full_liquid = split_liquid_parts(liquid_src)

    foam_hand = Image.open(ASSETS / "foam_hand.jpg")
    skin_hand = Image.open(ASSETS / "skin_hand.jpg")
    logo = circular_logo(150)

    # save cutouts for QA
    foam.save(OUT / "out" / "foam_cut.png")
    bottle.save(OUT / "out" / "bottle_cut.png")
    dropper.save(OUT / "out" / "dropper_cut.png")

    for i in range(N):
        t = i / FPS
        if t < 1.0:
            frame = make_hand_hold_plate(foam, t)
            a = ease(clamp01((t - 0.08) / 0.25))
            text_pill(frame, "קצף או נוזל?", y=int(H * 0.14), size=78, alpha=a, pad_x=42, pad_y=24)
        elif t < 4.0:
            frame = make_split_frame(foam, bottle, dropper, foam_hand, skin_hand, t)
        elif t < 7.0:
            frame = make_compare_frame(foam, bottle, full_liquid, t)
        else:
            frame = make_cta_frame(foam, bottle, logo, t)

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.03)
        out = ImageEnhance.Color(out).enhance(1.01)
        # light grain for phone feel
        arr = np.asarray(out).astype(np.float32)
        rng = np.random.default_rng(i * 17 + 3)
        arr += rng.normal(0, 1.4, arr.shape).astype(np.float32)
        out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (8, 45, 75, 150, 210, 225):
            out.save(ART / f"ig_foam_vs_liquid_v1_frame_{i:04d}.jpg", quality=90)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_ig_foam_vs_liquid_v1.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAMES / "f_%04d.jpg"),
            "-i",
            str(audio),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover = Image.open(FRAMES / "f_0012.jpg")
    cover_path = OUT / "MinoxShop_ig_foam_vs_liquid_v1_COVER.jpg"
    cover.save(cover_path, quality=92)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v1.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v1-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_vs_liquid_v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_ig_foam_vs_liquid_v1_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_vs_liquid_v1.mp4")], check=True)

    compact = OUT / "video_1.mp4"
    subprocess.run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(compact)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    caption = """קצף או נוזל? 👇

אותו חומר פעיל.
הרגשה אחרת.

השגרה המלאה — לינק בביו.

#Rogaine #Minoxidil #MinoxShop #קצף #נוזל
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-foam-vs-liquid-v1-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG foam vs liquid v1

**וידאו:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-v1-75a4/exports/MinoxShop-ig-foam-vs-liquid-v1.mp4

**קאבר:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-v1-75a4/exports/MinoxShop-ig-foam-vs-liquid-v1-COVER.jpg
""",
        encoding="utf-8",
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    print("cover", cover_path)
    return mp4


if __name__ == "__main__":
    build()
