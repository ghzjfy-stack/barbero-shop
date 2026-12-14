#!/usr/bin/env python3
"""IG Reel — Foam vs Liquid PART 2 BATH edition, 8s 1080x1920.

Bathroom atmosphere (wet wood / steam / droplets) instead of white studio.
Same copy as part2. Exact Minox Shop logo. Product photos only — no hands/AI foam.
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
OUT = ROOT / "reels" / "ig-foam-liquid-part2-bath"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FLOAT_AMP = 24
FLOAT_HZ = 0.18


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def cover_crop(im: Image.Image, tw: int, th: int, fx: float = 0.5, fy: float = 0.5, zoom: float = 1.0) -> Image.Image:
    im = im.convert("RGB")
    z = max(1.0, zoom)
    scale = max(tw / im.width, th / im.height) * z
    nw, nh = max(tw, int(im.width * scale)), max(th, int(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int((nw - tw) * fx)
    y0 = int((nh - th) * fy)
    x0 = max(0, min(nw - tw, x0))
    y0 = max(0, min(nh - th, y0))
    return resized.crop((x0, y0, x0 + tw, y0 + th))


def cutout_white(im: Image.Image, thresh: float = 248.0) -> Image.Image:
    rgb = im.convert("RGB")
    arr = np.asarray(rgb).astype(np.float32)
    luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])
    ff = rgb.copy()
    h, w = arr.shape[0], arr.shape[1]
    for s in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)):
        try:
            ImageDraw.floodfill(ff, s, (255, 0, 255), thresh=18)
        except Exception:
            pass
    ff_arr = np.asarray(ff)
    is_bg = ((ff_arr[:, :, 0] == 255) & (ff_arr[:, :, 1] == 0) & (ff_arr[:, :, 2] == 255)) | (luma >= thresh)
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    a_img = Image.fromarray(alpha, "L")
    # shrink fringe so white studio halo doesn't glow on dark bath BG
    a_img = a_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    a_img = a_img.filter(ImageFilter.GaussianBlur(0.6))
    core = np.asarray(a_img).astype(np.float32)
    core = np.where((~is_bg) & (luma < thresh - 10), np.maximum(core, 240.0), core)
    # despill near-white edge pixels toward neighbor average (less halo)
    edge = (core > 20) & (core < 250) & (luma > 200)
    for c in range(3):
        arr[:, :, c] = np.where(edge, arr[:, :, c] * 0.72 + 40.0, arr[:, :, c])
    a_img = Image.fromarray(np.clip(core, 0, 255).astype(np.uint8), "L")
    rgb_out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    out = Image.merge("RGBA", (*rgb_out.split(), a_img))
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 2), max(0, y0 - 2), min(out.width, x1 + 2), min(out.height, y1 + 2)))
    return out


def fit_contain_sharp(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    out = im.resize((nw, nh), Image.Resampling.LANCZOS)
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.05, percent=90, threshold=2))
    a = out.split()[-1]
    return Image.merge("RGBA", (*rgb.split(), a))


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> Image.Image:
    base_rgba = base.convert("RGBA")
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(base_rgba, layer)


def paste_bottle_with_shadow(base: Image.Image, bottle: Image.Image, cx: int, cy: int) -> Image.Image:
    bw, bh = bottle.size
    sw = max(60, int(bw * 0.95))
    sh = max(22, int(max(bw, 120) * 0.16))
    shadow = Image.new("RGBA", (sw + 48, sh + 36), (0, 0, 0, 0))
    d = ImageDraw.Draw(shadow)
    d.ellipse((24, 10, 24 + sw, 10 + sh), fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    bottle_bottom = cy + bh // 2
    sx = cx - shadow.width // 2
    sy = bottle_bottom - shadow.height // 2 + 4
    layer = Image.new("RGBA", base.convert("RGBA").size, (0, 0, 0, 0))
    layer.paste(shadow, (sx, sy), shadow)
    base = Image.alpha_composite(base.convert("RGBA"), layer)
    return paste_center(base, bottle, cx, cy)


def float_dy(t: float, phase: float = 0.0) -> int:
    return int(math.sin(2 * math.pi * FLOAT_HZ * t + phase) * FLOAT_AMP)


def steam_veil(seed: int, strength: float = 0.35) -> Image.Image:
    """Soft steam / humidity haze."""
    rng = np.random.default_rng(seed)
    arr = np.zeros((H, W, 4), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    for _ in range(7):
        cx = rng.uniform(0.1, 0.9) * W
        cy = rng.uniform(0.05, 0.55) * H
        rx = rng.uniform(0.18, 0.45) * W
        ry = rng.uniform(0.12, 0.35) * H
        blob = np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        arr[:, :, 0] += blob * 255
        arr[:, :, 1] += blob * 255
        arr[:, :, 2] += blob * 252
        arr[:, :, 3] += blob * (55 * strength)
    # soft top mist
    mist = np.clip(1.0 - yy / (H * 0.45), 0, 1) ** 1.4
    arr[:, :, 3] += mist * 28 * strength
    arr[:, :, :3] = np.clip(arr[:, :, :3], 0, 255)
    arr[:, :, 3] = np.clip(arr[:, :, 3], 0, 120)
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    return im.filter(ImageFilter.GaussianBlur(28))


def strip_ig_chrome(shelf: Image.Image) -> Image.Image:
    """Crop phone/IG chrome from the bathroom shelf screenshot — photo content only."""
    w, h = shelf.size
    # Typical IG owner-view screenshot: status+header ~8%, Boost/caption ~28% bottom
    x0 = int(w * 0.02)
    x1 = int(w * 0.98)
    y0 = int(h * 0.095)
    y1 = int(h * 0.68)
    return shelf.crop((x0, y0, x1, y1))


def scrub_ghost_products(plate: Image.Image) -> Image.Image:
    """Erase readable ghost bottles / numbers so only steam+wood atmosphere remains."""
    rgb = plate.convert("RGB")
    ww, hh = rgb.size
    # Sample edge atmosphere (steam mirror / tiles) — not the product mid-band
    edge = rgb.crop((0, 0, ww, max(8, int(hh * 0.22)))).resize((ww, hh), Image.Resampling.BILINEAR)
    edge = edge.filter(ImageFilter.GaussianBlur(28))
    soft = rgb.filter(ImageFilter.GaussianBlur(55))
    soft2 = rgb.filter(ImageFilter.GaussianBlur(22))
    # Mid band holds the old shelf products — wipe hard toward edge steam colors
    mask = Image.new("L", rgb.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse(
        (int(ww * -0.08), int(hh * 0.02), int(ww * 1.08), int(hh * 0.88)),
        fill=255,
    )
    mask = mask.filter(ImageFilter.GaussianBlur(60))
    wiped = Image.composite(soft, soft2, mask)
    wiped = Image.blend(wiped, edge, 0.55)
    # Steam wash — kill residual blue/silver product chroma
    cool = Image.new("RGB", rgb.size, (172, 178, 186))
    wiped = Image.blend(wiped, cool, 0.22)
    wiped = ImageEnhance.Color(wiped).enhance(0.55)
    wiped = ImageEnhance.Contrast(wiped).enhance(0.90)
    wiped = ImageEnhance.Brightness(wiped).enhance(0.96)
    wiped = wiped.filter(ImageFilter.GaussianBlur(6))
    return wiped


def droplet_band(wet: Image.Image, tw: int, th: int, seed: int) -> Image.Image:
    """Lower wet-stone strip with droplets only — no hand / foam / promo text."""
    # Extreme bottom of wet_ref = stone + droplets (hand sits mid-frame)
    crop = cover_crop(wet, tw, th, fx=0.5, fy=0.97, zoom=1.8)
    crop = crop.filter(ImageFilter.GaussianBlur(2.0))
    crop = ImageEnhance.Brightness(crop).enhance(0.62)
    crop = ImageEnhance.Color(crop).enhance(0.75)
    # procedural droplet sparkles so hand silhouette can't survive
    rng = np.random.default_rng(seed)
    overlay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for _ in range(55):
        x = int(rng.uniform(0.05, 0.95) * tw)
        y = int(rng.uniform(0.15, 0.95) * th)
        r = int(rng.uniform(3, 11))
        a = int(rng.uniform(40, 110))
        od.ellipse((x - r, y - r, x + r, y + r), fill=(220, 230, 240, a))
        od.ellipse((x - r // 3, y - r // 2, x, y), fill=(255, 255, 255, min(180, a + 40)))
    base = crop.convert("RGBA")
    base = Image.alpha_composite(base, overlay.filter(ImageFilter.GaussianBlur(0.8)))
    grad = Image.new("L", (tw, th), 0)
    gd = ImageDraw.Draw(grad)
    for y in range(th):
        a = int(150 * clamp01(y / (th * 0.22)))
        a = min(a, int(155 * clamp01(1.0 - (y - th * 0.78) / (th * 0.22))))
        gd.line([(0, y), (tw, y)], fill=max(0, min(170, a)))
    r, g, b, _ = base.split()
    return Image.merge("RGBA", (r, g, b, grad))


def bath_bg(shelf: Image.Image, wet: Image.Image, *, zoom: float, fx: float, fy: float, seed: int) -> Image.Image:
    """Wet bathroom atmosphere — no IG UI, no ghost shelf products, droplet wood band."""
    clean = scrub_ghost_products(strip_ig_chrome(shelf))
    base = cover_crop(clean, W, H, fx=fx, fy=fy, zoom=zoom)
    base = ImageEnhance.Color(base).enhance(0.90)
    base = ImageEnhance.Contrast(base).enhance(1.05)
    base = ImageEnhance.Brightness(base).enhance(0.93)

    band_h = int(H * 0.36)
    wet_rgba = droplet_band(wet, W, band_h, seed=seed + 3)
    canvas = base.convert("RGBA")
    canvas.alpha_composite(wet_rgba, (0, H - band_h))

    # steam
    canvas = Image.alpha_composite(canvas, steam_veil(seed, strength=0.45))

    # soft vignette for text readability
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(0, int(H * 0.22)):
        vd.line([(0, y), (W, y)], fill=(8, 10, 14, int(120 * (1 - y / (H * 0.22)))))
    for y in range(int(H * 0.78), H):
        u = (y - H * 0.78) / (H * 0.22)
        vd.line([(0, y), (W, y)], fill=(8, 10, 14, int(95 * u)))
    canvas = Image.alpha_composite(canvas, vig)
    return canvas


def text_pill_dark(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 64,
    alpha: float = 1.0,
    pad_x: int = 36,
    pad_y: int = 22,
    with_arrow: bool = False,
) -> None:
    """Dark glass pill + white bold Hebrew — readable on steam/wood."""
    if alpha <= 0.01:
        return
    clean = text.replace("👇", "").replace("⬇️", "").strip()
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    arrow_w = 52 if with_arrow or "👇" in text else 0
    bw, bh = tw + pad_x * 2 + arrow_w, th + pad_y * 2
    x0 = (W - bw) // 2
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=22, fill=(10, 12, 16, int(175 * alpha)))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=22, outline=(255, 255, 255, int(55 * alpha)), width=2)
    d.text((x0 + pad_x - bb[0], y + pad_y - bb[1]), clean, font=font, fill=(255, 255, 255, a), language="he")
    if arrow_w:
        ax = x0 + pad_x // 2 + 6
        ay = y + bh // 2
        d.rectangle((ax - 5, ay - 22, ax + 5, ay + 2), fill=(255, 255, 255, a))
        d.polygon([(ax, ay + 20), (ax - 15, ay - 2), (ax + 15, ay - 2)], fill=(255, 255, 255, a))
    canvas.alpha_composite(layer)


def text_pill_lines_dark(canvas: Image.Image, lines: list[str], *, y: int, size: int = 66, alpha: float = 1.0) -> None:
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
    gap = 14
    tw = max(widths)
    th = sum(heights) + gap * (len(lines) - 1)
    pad_x, pad_y = 44, 30
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, fill=(10, 12, 16, int(180 * alpha)))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, outline=(255, 255, 255, int(55 * alpha)), width=2)
    cy = y + pad_y
    for ln, ww, hh in zip(lines, widths, heights):
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        tx = x0 + (bw - ww) // 2 - bb[0]
        d.text((tx, cy - bb[1]), ln, font=font, fill=(255, 255, 255, a), language="he")
        cy += hh + gap
    canvas.alpha_composite(layer)


def trendy_audio(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(13)
    bpm = 124.0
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
            kick[s : s + ee] += e[:ee] * np.sin(2 * math.pi * (88 * np.exp(-16 * tt)) * tt) * 0.48
        else:
            snare[s : s + ee] += e[:ee] * rng.normal(0, 1, ee).astype(np.float32) * 0.14
        for h in (0.0, beat * 0.5):
            hs = int((bt + h) * rate)
            if hs >= n:
                continue
            he = min(int(0.035 * rate), n - hs)
            hat[hs : hs + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
                np.float32
            ) * 0.055

    notes = [65.4, 65.4, 82.4, 98.0, 65.4, 73.4, 82.4, 98.0]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        freq = notes[i % len(notes)]
        s = int(bt * rate)
        ee = min(int(beat * 0.85 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.25, ee, dtype=np.float32) * np.sin(2 * math.pi * freq * tt) * 0.2

    m_notes = [246.9, 293.7, 329.6, 349.2, 329.6, 293.7, 261.6, 246.9]
    lead = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat * 0.5)):
        freq = m_notes[i % len(m_notes)]
        s = int(bt * rate)
        ee = min(int(0.16 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-11 * tt).astype(np.float32)
        lead[s : s + ee] += env * (np.sin(2 * math.pi * freq * tt) + 0.22 * np.sin(2 * math.pi * freq * 2 * tt)) * 0.075

    sig = np.tanh((kick + snare + hat + bass + lead) * 1.2).astype(np.float32) * 0.68
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    foam = cutout_white(Image.open(ASSETS / "rogaine-foam.jpg"))
    liquid = cutout_white(Image.open(ASSETS / "rogaine-liquid.jpg"))
    logo = Image.open(ASSETS / "minox-logo.png").convert("RGBA")
    shelf = Image.open(ASSETS / "bath_shelf_ref.jpg")
    # wet_ref = droplet stone (no baked Hebrew); wet_ritual has promo text baked in
    wet_path = ASSETS / "wet_ref.jpg"
    if not wet_path.exists():
        wet_path = ASSETS / "wet_ritual.jpg"
    wet = Image.open(wet_path)

    for i in range(N):
        t = i / FPS
        dy_l = float_dy(t, phase=0.0)
        dy_r = float_dy(t, phase=1.05)

        if t < 2.0:
            u = t / 2.0
            zoom = 1.05 + 0.10 * ease(u)
            frame = bath_bg(shelf, wet, zoom=zoom, fx=0.42, fy=0.48, seed=20 + i // 4)
            grow = 0.94 + 0.06 * ease(u)
            bottle = fit_contain_sharp(foam, int(W * 0.72 * grow), int(H * 0.70 * grow))
            frame = paste_bottle_with_shadow(frame, bottle, W // 2, int(H * 0.52) + dy_l)
            text_pill_dark(
                frame,
                "הטעות של החודש הראשון?",
                y=int(H * 0.08),
                size=58,
                alpha=ease(clamp01((t - 0.1) / 0.3)),
            )

        elif t < 5.0:
            u = (t - 2.0) / 3.0
            zoom = 1.08 + 0.05 * ease(u)
            frame = bath_bg(shelf, wet, zoom=zoom, fx=0.5, fy=0.5 + 0.02 * math.sin(t), seed=40 + i // 5)
            half = W // 2
            pad_top, pad_bot, pad_x = 120, 70, 16
            box_w = half - pad_x * 2
            box_h = H - pad_top - pad_bot - FLOAT_AMP * 2 - 20
            left_b = fit_contain_sharp(foam, box_w, box_h)
            right_b = fit_contain_sharp(liquid, box_w, box_h)
            cy = pad_top + (H - pad_top - pad_bot) // 2
            frame = paste_bottle_with_shadow(frame, left_b, half // 2, cy + dy_l)
            frame = paste_bottle_with_shadow(frame, right_b, half + half // 2, cy + dy_r)
            # soft vertical steam divider
            d = ImageDraw.Draw(frame)
            d.rectangle((half - 2, int(H * 0.12), half + 1, int(H * 0.88)), fill=(255, 255, 255, 55))

        elif t < 7.0:
            frame = bath_bg(shelf, wet, zoom=1.12, fx=0.48, fy=0.52, seed=70)
            # dim for message
            dim = Image.new("RGBA", (W, H), (6, 8, 12, 110))
            frame = Image.alpha_composite(frame, dim)
            left_im = fit_contain_sharp(foam, 340, 660)
            right_im = fit_contain_sharp(liquid, 340, 660)
            a = ease(clamp01((t - 5.05) / 0.3))
            for im, cx in ((left_im, int(W * 0.24)), (right_im, int(W * 0.76))):
                r, g, b, al = im.split()
                al = al.point(lambda v: int(v * 0.35 * a))
                frame = paste_center(frame, Image.merge("RGBA", (r, g, b, al)), cx, int(H * 0.42))
            text_pill_lines_dark(
                frame,
                ["מפסיקים כי", "לא רואים תוצאות."],
                y=int(H * 0.40),
                size=66,
                alpha=a,
            )

        else:
            frame = bath_bg(shelf, wet, zoom=1.08, fx=0.5, fy=0.45, seed=90)
            dim = Image.new("RGBA", (W, H), (6, 8, 12, 100))
            frame = Image.alpha_composite(frame, dim)
            a = ease(clamp01((t - 7.0) / 0.25))
            mark = logo.convert("RGBA")
            scale = min(700 / mark.width, 700 / mark.height)
            nw, nh = max(1, int(mark.width * scale)), max(1, int(mark.height * scale))
            mark = mark.resize((nw, nh), Image.Resampling.LANCZOS)
            if a < 0.99:
                r, g, b, al = mark.split()
                al = al.point(lambda v: int(v * a))
                mark = Image.merge("RGBA", (r, g, b, al))
            frame = paste_center(frame, mark, W // 2, int(H * 0.40))
            text_pill_dark(
                frame,
                "חלק 2 מתוך 3",
                y=int(H * 0.72),
                size=60,
                alpha=a,
                with_arrow=True,
            )

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.04)
        out = ImageEnhance.Color(out).enhance(1.02)
        out = ImageEnhance.Sharpness(out).enhance(1.06)
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i in (15, 45, 90, 165, 195, 225):
            out.save(ART / f"ig_foam_liquid_part2_bath_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_ig_foam_liquid_part2_bath.mp4"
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

    cover_path = OUT / "MinoxShop_ig_foam_liquid_part2_bath_COVER.jpg"
    Image.open(FRAMES / "f_0020.jpg").save(cover_path, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_liquid_part2_bath.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_ig_foam_liquid_part2_bath_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_liquid_part2_bath.mp4")], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    caption = """הטעות של החודש הראשון? 👇

מפסיקים כי לא רואים תוצאות.

חלק 2 מתוך 3

#Rogaine #Minoxidil #MinoxShop #קצף #נוזל
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG foam/liquid part 2 BATH

**וידאו (הורדה ישירה):**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-liquid-part2-bath-75a4/exports/MinoxShop-ig-foam-liquid-part2-bath.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-liquid-part2-bath-75a4/exports/MinoxShop-ig-foam-liquid-part2-bath.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
