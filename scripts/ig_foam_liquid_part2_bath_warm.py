#!/usr/bin/env python3
"""IG Reel — Foam vs Liquid PART 2 WARM BATH, 8s 1080x1920.

Warm boutique bathroom: green marble tiles, wet wooden shelf, white towel, soft steam.
Original Rogaine product photos only (cutouts). Exact Minox Shop logo.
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
OUT = ROOT / "reels" / "ig-foam-liquid-part2-bath-warm"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FLOAT_AMP = 2  # tiny breath only — products sit on shelf, not float away
FLOAT_HZ = 0.12


def detect_shelf_top(plate_rgb: Image.Image) -> int:
    """Find wooden shelf top Y on a W×H plate (warm brown horizontal edge)."""
    arr = np.asarray(plate_rgb.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    gy = np.abs(arr[1:, :, :].mean(2) - arr[:-1, :, :].mean(2)).mean(1)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    brown = ((r > 85) & (r < 210) & (g > 50) & (g < 170) & (b < 130) & (r > g) & (r > b)).mean(axis=1)
    # Prefer strong edge in the lower-mid band where the shelf lip lives
    y0, y1 = int(h * 0.52), int(h * 0.78)
    score = gy[y0:y1] * (0.35 + brown[y0:y1])
    y = y0 + int(np.argmax(score))
    return int(y)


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
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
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
    a_img = a_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    a_img = a_img.filter(ImageFilter.GaussianBlur(0.55))
    core = np.asarray(a_img).astype(np.float32)
    core = np.where((~is_bg) & (luma < thresh - 10), np.maximum(core, 245.0), core)
    edge = (core > 20) & (core < 250) & (luma > 200)
    for c in range(3):
        arr[:, :, c] = np.where(edge, arr[:, :, c] * 0.70 + 36.0, arr[:, :, c])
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
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.0, percent=85, threshold=2))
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


def paste_on_shelf(base: Image.Image, bottle: Image.Image, cx: int, shelf_y: int, breath: int = 0) -> Image.Image:
    """Sit bottle on wooden shelf — contact shadow + bottom anchored to shelf top."""
    bw, bh = bottle.size
    # slight overlap into shelf top so it reads as resting, not floating
    cy = shelf_y - bh // 2 + 8 + breath
    sw = max(70, int(bw * 0.88))
    sh = max(18, int(max(bw, 110) * 0.12))
    shadow = Image.new("RGBA", (sw + 44, sh + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(shadow)
    d.ellipse((22, 10, 22 + sw, 10 + sh), fill=(18, 10, 6, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(11))
    layer = Image.new("RGBA", base.convert("RGBA").size, (0, 0, 0, 0))
    sx = cx - shadow.width // 2
    sy = shelf_y - shadow.height // 2 + 4
    layer.paste(shadow, (sx, sy), shadow)
    base = Image.alpha_composite(base.convert("RGBA"), layer)
    return paste_center(base, bottle, cx, cy)


def steam_veil(seed: int, strength: float = 0.28, drift: float = 0.0) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.zeros((H, W, 4), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    for _ in range(6):
        cx = rng.uniform(0.08, 0.75) * W + drift * 18
        cy = rng.uniform(0.12, 0.58) * H - drift * 10
        rx = rng.uniform(0.16, 0.40) * W
        ry = rng.uniform(0.10, 0.28) * H
        blob = np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        arr[:, :, 0] += blob * 255
        arr[:, :, 1] += blob * 252
        arr[:, :, 2] += blob * 248
        arr[:, :, 3] += blob * (48 * strength)
    mist = np.clip(1.0 - yy / (H * 0.40), 0, 1) ** 1.5
    arr[:, :, 3] += mist * 18 * strength
    arr[:, :, :3] = np.clip(arr[:, :, :3], 0, 255)
    arr[:, :, 3] = np.clip(arr[:, :, 3], 0, 95)
    return Image.fromarray(arr.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(26))


def bath_bg(plate_wh: Image.Image, *, seed: int, t: float, pulse: float = 0.0) -> Image.Image:
    """plate_wh is already exactly W×H — keep shelf locked for product contact."""
    base = plate_wh
    if pulse > 0.001:
        # micro Ken Burns around center without shifting shelf much
        z = 1.0 + 0.012 * pulse
        base = cover_crop(plate_wh, W, H, fx=0.5, fy=0.52, zoom=z)
    base = ImageEnhance.Color(base).enhance(1.05)
    base = ImageEnhance.Contrast(base).enhance(1.03)
    base = ImageEnhance.Brightness(base).enhance(1.02)
    canvas = base.convert("RGBA")
    canvas = Image.alpha_composite(canvas, steam_veil(seed, strength=0.28, drift=math.sin(t * 0.7)))
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(0, int(H * 0.16)):
        vd.line([(0, y), (W, y)], fill=(12, 10, 8, int(85 * (1 - y / (H * 0.16)))))
    for y in range(int(H * 0.88), H):
        u = (y - H * 0.88) / (H * 0.12)
        vd.line([(0, y), (W, y)], fill=(12, 10, 8, int(55 * u)))
    return Image.alpha_composite(canvas, vig)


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
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=22, fill=(10, 12, 16, int(178 * alpha)))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=22, outline=(255, 255, 255, int(50 * alpha)), width=2)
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
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, fill=(10, 12, 16, int(182 * alpha)))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, outline=(255, 255, 255, int(50 * alpha)), width=2)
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
    rng = np.random.default_rng(21)
    bpm = 96.0  # calmer
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        env_len = int(0.14 * rate)
        e = np.linspace(1, 0, env_len, dtype=np.float32) ** 2.2
        ee = min(env_len, n - s)
        if i % 2 == 0:
            tt = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e[:ee] * np.sin(2 * math.pi * (72 * np.exp(-14 * tt)) * tt) * 0.38
        for h in (0.0, beat * 0.5):
            hs = int((bt + h) * rate)
            if hs >= n:
                continue
            he = min(int(0.03 * rate), n - hs)
            hat[hs : hs + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.6) * rng.normal(0, 1, he).astype(
                np.float32
            ) * 0.035

    notes = [65.4, 73.4, 82.4, 98.0, 82.4, 73.4, 65.4, 58.3]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        freq = notes[i % len(notes)]
        s = int(bt * rate)
        ee = min(int(beat * 0.9 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.2, ee, dtype=np.float32) * np.sin(2 * math.pi * freq * tt) * 0.16

    m_notes = [196.0, 220.0, 246.9, 261.6, 246.9, 220.0, 196.0, 174.6]
    lead = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        freq = m_notes[i % len(m_notes)]
        s = int(bt * rate)
        ee = min(int(0.28 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-5.5 * tt).astype(np.float32)
        lead[s : s + ee] += env * (np.sin(2 * math.pi * freq * tt) + 0.18 * np.sin(2 * math.pi * freq * 2 * tt)) * 0.055

    pad = np.zeros(n, np.float32)
    tt = np.arange(n, dtype=np.float32) / rate
    pad += 0.018 * np.sin(2 * math.pi * 130.8 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.12 * tt))
    pad += 0.012 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.09 * tt + 1.2))

    sig = np.tanh((kick + hat + bass + lead + pad) * 1.1).astype(np.float32) * 0.62
    fade = int(0.08 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def breath(t: float, phase: float = 0.0) -> int:
    return int(math.sin(2 * math.pi * FLOAT_HZ * t + phase) * FLOAT_AMP)


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    foam = cutout_white(Image.open(ASSETS / "rogaine-foam.jpg"))
    liquid = cutout_white(Image.open(ASSETS / "rogaine-liquid.jpg"))
    logo = Image.open(ASSETS / "minox-logo.png").convert("RGBA")
    # drop white/gray circular studio disc around the exact plaque
    la = np.asarray(logo).astype(np.float32)
    r, g, b, a = la[:, :, 0], la[:, :, 1], la[:, :, 2], la[:, :, 3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    is_disc = (luma > 200) & (sat < 0.12) & (a > 0)
    la[:, :, 3] = np.where(is_disc, 0, a)
    logo = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
    aa = logo.split()[-1].filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    logo.putalpha(aa)
    bbox = logo.getbbox()
    if bbox:
        logo = logo.crop(bbox)
    plate_src = Image.open(ASSETS / "bath_empty_plate.jpg")
    plate = cover_crop(plate_src, W, H, fx=0.50, fy=0.50, zoom=1.0)
    shelf_y = detect_shelf_top(plate)
    # nudge a few px so bottle bottoms kiss the wood lip
    shelf_y = min(H - 40, shelf_y + 6)
    print("shelf_y", shelf_y)

    for i in range(N):
        t = i / FPS
        b_l = breath(t, 0.0)
        b_r = breath(t, 1.1)

        if t < 2.0:
            u = t / 2.0
            frame = bath_bg(plate, seed=11 + i // 5, t=t, pulse=0.0)
            grow = 0.94 + 0.06 * ease(u)
            # height capped so full can stays above shelf + readable
            max_h = max(200, shelf_y - int(H * 0.10))
            bottle = fit_contain_sharp(foam, int(W * 0.52 * grow), int(max_h * grow))
            frame = paste_on_shelf(frame, bottle, int(W * 0.40), shelf_y, breath=b_l)
            text_pill_dark(
                frame,
                "הטעות של החודש הראשון?",
                y=int(H * 0.07),
                size=56,
                alpha=ease(clamp01((t - 0.08) / 0.28)),
            )

        elif t < 5.0:
            u = (t - 2.0) / 3.0
            frame = bath_bg(plate, seed=30 + i // 5, t=t, pulse=0.0)
            max_h = max(200, shelf_y - int(H * 0.10))
            left_b = fit_contain_sharp(foam, int(W * 0.36), max_h)
            right_b = fit_contain_sharp(liquid, int(W * 0.36), max_h)
            frame = paste_on_shelf(frame, left_b, int(W * 0.30), shelf_y, breath=b_l)
            frame = paste_on_shelf(frame, right_b, int(W * 0.56), shelf_y, breath=b_r)

        elif t < 7.0:
            frame = bath_bg(plate, seed=55, t=t, pulse=0.0)
            dim = Image.new("RGBA", (W, H), (8, 6, 5, 100))
            frame = Image.alpha_composite(frame, dim)
            left_im = fit_contain_sharp(foam, 300, 560)
            right_im = fit_contain_sharp(liquid, 300, 560)
            a = ease(clamp01((t - 5.05) / 0.28))
            for im, cx in ((left_im, int(W * 0.26)), (right_im, int(W * 0.58))):
                r, g, b, al = im.split()
                al = al.point(lambda v, aa=a: int(v * 0.32 * aa))
                frame = paste_on_shelf(frame, Image.merge("RGBA", (r, g, b, al)), cx, shelf_y, breath=0)
            text_pill_lines_dark(
                frame,
                ["מפסיקים כי", "לא רואים תוצאות."],
                y=int(H * 0.36),
                size=64,
                alpha=a,
            )

        else:
            frame = bath_bg(plate, seed=70, t=t, pulse=0.0)
            dim = Image.new("RGBA", (W, H), (8, 6, 5, 95))
            frame = Image.alpha_composite(frame, dim)
            a = ease(clamp01((t - 7.0) / 0.22))
            mark = logo.convert("RGBA")
            scale = min(720 / mark.width, 720 / mark.height)
            nw, nh = max(1, int(mark.width * scale)), max(1, int(mark.height * scale))
            mark = mark.resize((nw, nh), Image.Resampling.LANCZOS)
            if a < 0.99:
                r, g, b, al = mark.split()
                al = al.point(lambda v, aa=a: int(v * aa))
                mark = Image.merge("RGBA", (r, g, b, al))
            frame = paste_center(frame, mark, W // 2, int(H * 0.40))
            text_pill_dark(
                frame,
                "חלק 2 מתוך 3",
                y=int(H * 0.72),
                size=58,
                alpha=a,
                with_arrow=True,
            )

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.03)
        out = ImageEnhance.Color(out).enhance(1.04)
        out = ImageEnhance.Sharpness(out).enhance(1.05)
        # light phone grain
        rng = np.random.default_rng(i + 9)
        noise = rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)
        arr = np.clip(np.asarray(out).astype(np.float32) + noise, 0, 255).astype(np.uint8)
        out = Image.fromarray(arr, "RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i in (15, 45, 90, 165, 195, 225):
            out.save(ART / f"ig_foam_liquid_part2_bath_warm_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_ig_foam_liquid_part2_bath_warm.mp4"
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

    cover_path = OUT / "MinoxShop_ig_foam_liquid_part2_bath_warm_COVER.jpg"
    Image.open(FRAMES / "f_0020.jpg").save(cover_path, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath-warm.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath-warm-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_liquid_part2_bath_warm.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_ig_foam_liquid_part2_bath_warm_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_liquid_part2_bath_warm.mp4")], check=True)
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
    (EXPORTS / "MinoxShop-ig-foam-liquid-part2-bath-warm-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG foam/liquid part 2 WARM BATH

**וידאו (הורדה ישירה):**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-liquid-part2-bath-warm-75a4/exports/MinoxShop-ig-foam-liquid-part2-bath-warm.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-liquid-part2-bath-warm-75a4/exports/MinoxShop-ig-foam-liquid-part2-bath-warm.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
