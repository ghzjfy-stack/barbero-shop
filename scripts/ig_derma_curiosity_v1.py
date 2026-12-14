#!/usr/bin/env python3
"""IG Trial Reel — derma roller curiosity from user's 2 real photos.

No stock, no AI redraw of the roller. Ken Burns + handheld shake on real bathroom stills.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT_DUR = 7.0
N = int(round(FPS * OUT_DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-derma-curiosity-v1"
ASSETS = OUT / "assets"
WORK = OUT / "out"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

CLOSE = ASSETS / "derma_close.jpg"
WIDE = ASSETS / "derma_wide.jpg"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BAR_GREEN = (0x1A, 0x3A, 0x2A, 255)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo(width: int = 128) -> Image.Image:
    logo = Image.open(LOGO).convert("RGBA")
    la = np.asarray(logo).astype(np.float32)
    r, g, b, a = la[:, :, 0], la[:, :, 1], la[:, :, 2], la[:, :, 3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    is_disc = (luma > 200) & (sat < 0.12) & (a > 0)
    la[:, :, 3] = np.where(is_disc, 0, a)
    out = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
    aa = out.split()[-1].filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    out.putalpha(aa)
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    scale = width / out.width
    out = out.resize((width, max(1, int(out.height * scale))), Image.Resampling.LANCZOS)
    r, g, b, a = out.split()
    a = a.point(lambda v: int(v * 0.82))
    out.putalpha(a)
    return out


def soft_beat(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(23)
    bpm = 98.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.09 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.4
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (72 * np.exp(-13 * t2)) * t2) * 0.20
        he = min(int(0.022 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.02

    notes = [65.4, 73.4, 82.4, 98.0, 82.4, 73.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.75 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.25, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.09

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.011 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.1 * tt))
    pad += 0.007 * np.sin(2 * math.pi * 246.9 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.07 * tt + 0.9))

    sig = np.tanh((kick + hat + bass + pad) * 1.0).astype(np.float32) * 0.40
    fade = int(0.07 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def fit_cover(im: Image.Image, tw: int, th: int) -> Image.Image:
    """Scale to cover target, center crop."""
    sw, sh = im.size
    scale = max(tw / sw, th / sh)
    nw, nh = max(tw, int(round(sw * scale))), max(th, int(round(sh * scale)))
    big = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return big.crop((x0, y0, x0 + tw, y0 + th))


def sample_window(
    src: Image.Image,
    *,
    cx: float,
    cy: float,
    zoom_w: float,
    rot_deg: float = 0.0,
    shake: tuple[float, float] = (0.0, 0.0),
) -> Image.Image:
    """Crop a 9:16 window from source centered at (cx,cy) with width zoom_w (src px)."""
    sw, sh = src.size
    # Keep crop fully inside photo — no black letterbox bars
    zw = float(zoom_w)
    zh = zw * (H / W)
    if zh > sh * 0.98:
        zh = sh * 0.98
        zw = zh * (W / H)
    if zw > sw * 0.98:
        zw = sw * 0.98
        zh = zw * (H / W)
    cx = float(np.clip(cx + shake[0], zw / 2 + 1, sw - zw / 2 - 1))
    cy = float(np.clip(cy + shake[1], zh / 2 + 1, sh - zh / 2 - 1))
    x0 = cx - zw / 2
    y0 = cy - zh / 2
    # Edge-extend with mirrored pixels instead of dark fill
    pad = int(max(zw, zh) * 0.35) + 16
    arr = np.asarray(src)
    canvas_arr = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    canvas = Image.fromarray(canvas_arr)
    x0p = x0 + pad
    y0p = y0 + pad
    if abs(rot_deg) > 0.05:
        cxp, cyp = cx + pad, cy + pad
        # fillcolor matches local wood-ish midtone
        fill = tuple(int(x) for x in arr[int(cy) % sh, int(cx) % sw].tolist())
        rot = canvas.rotate(rot_deg, resample=Image.Resampling.BICUBIC, center=(cxp, cyp), fillcolor=fill)
        crop = rot.crop((x0p, y0p, x0p + zw, y0p + zh))
    else:
        crop = canvas.crop((x0p, y0p, x0p + zw, y0p + zh))
    return crop.resize((W, H), Image.Resampling.LANCZOS)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def cam_at(t: float) -> tuple[str, float, float, float, float]:
    """Return (src_key, cx, cy, zoom_w, rot_deg) on close/wide coords."""
    # close.jpg 1170×2532 — roller head ~ (840, 1420)
    # wide.jpg 1170×1473 — roller head ~ (980, 1100)
    if t < 2.35:
        u = ease_in_out(t / 2.35)
        # Extreme needles: "what is this?!" — head only, drift = slow rotate feel
        cx = lerp(820, 780, u)
        cy = lerp(1455, 1485, u)
        zw = lerp(230, 300, u)
        rot = lerp(-2.0, 3.2, u)
        return "close", cx, cy, zw, rot
    if t < 4.55:
        u = ease_in_out((t - 2.35) / 2.2)
        cx = lerp(800, 760, u)
        cy = lerp(1460, 1410, u)
        zw = lerp(320, 460, u)
        rot = lerp(2.5, -0.6, u)
        return "close", cx, cy, zw, rot
    # Reveal bathroom shelf — right-biased so numbered bottles stay mostly out
    u = ease_in_out((t - 4.55) / 2.45)
    cx = lerp(1000, 940, u)
    cy = lerp(1120, 1080, u)
    zw = lerp(340, 480, u)  # keep height inside 1473
    rot = lerp(-0.5, 0.5, u)
    return "wide", cx, cy, zw, rot


def phone_shake(t: float) -> tuple[float, float]:
    """Small natural handheld shake (source pixels)."""
    return (
        2.4 * math.sin(t * 11.3) + 1.3 * math.sin(t * 17.7 + 0.4),
        2.0 * math.cos(t * 9.8 + 0.7) + 1.1 * math.sin(t * 14.2),
    )


def grade_phone(rgb: Image.Image) -> Image.Image:
    """Keep bathroom daylight; soft, not studio, not orange blast."""
    im = ImageEnhance.Color(rgb).enhance(0.92)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Brightness(im).enhance(1.01)
    im = ImageEnhance.Sharpness(im).enhance(1.08)
    arr = np.asarray(im).astype(np.float32)
    # tiny cool of yellow + soft mid lift
    arr[:, :, 0] = arr[:, :, 0] * 0.98 - 2
    arr[:, :, 2] = arr[:, :, 2] * 1.02 + 2
    # light film grain
    rng = np.random.default_rng(int(arr.mean() * 10) % 10000)
    noise = rng.normal(0, 1.6, arr.shape).astype(np.float32)
    arr = arr + noise
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def text_bar_green(canvas: Image.Image, text: str, *, y: int = 40, size: int = 50) -> None:
    clean = text.replace("👇", "").strip()
    arrow = "👇" in text
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    size_use = size
    font = ImageFont.truetype(FONT_HE, size_use)
    for _ in range(40):
        font = ImageFont.truetype(FONT_HE, size_use)
        bb = d.textbbox((0, 0), clean, font=font, language="he")
        extra = 70 if arrow else 0
        if bb[2] - bb[0] + extra <= W * 0.90 or size_use <= 34:
            break
        size_use -= 2
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_y = 16
    bh = th + pad_y * 2
    d.rectangle((0, y, W, y + bh), fill=BAR_GREEN)
    extra = 70 if arrow else 0
    tx = (W - tw - extra) // 2 - bb[0]
    ty = y + pad_y - bb[1]
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((tx + ox, ty + oy), clean, font=font, fill=(0, 0, 0, 80), language="he")
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255), language="he")
    if arrow:
        ax = tx + tw + 22
        ay = y + bh // 2
        d.rectangle((ax - 6, ay - 22, ax + 6, ay + 4), fill=(255, 255, 255, 255))
        d.polygon([(ax, ay + 28), (ax - 16, ay - 2), (ax + 16, ay - 2)], fill=(255, 255, 255, 255))
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> str | None:
    if t < 2.3:
        return "מה זה הדבר הזה?"
    if t < 4.5:
        return "שכולם מדברים עליו..."
    return "התשובה בעמוד 👇"


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    u = clamp01(u)
    return Image.blend(a, b, u)


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    close = Image.open(CLOSE).convert("RGB")
    wide = Image.open(WIDE).convert("RGB")
    srcs = {"close": close, "wide": wide}
    logo = prepare_logo(128)

    # Prebuild end freeze (sharp reveal frame)
    key, cx, cy, zw, rot = cam_at(6.6)
    freeze = grade_phone(sample_window(srcs[key], cx=cx, cy=cy, zoom_w=zw, rot_deg=rot, shake=(0, 0)))

    for i in range(N):
        t = i / FPS
        key, cx, cy, zw, rot = cam_at(t)
        shake = phone_shake(t)
        frame = sample_window(srcs[key], cx=cx, cy=cy, zoom_w=zw, rot_deg=rot, shake=shake)
        # Soft crossfade near source switch (~4.55s)
        if 4.35 <= t <= 4.75:
            u = (t - 4.35) / 0.40
            k2, cx2, cy2, zw2, rot2 = cam_at(4.75)
            b = sample_window(srcs[k2], cx=cx2, cy=cy2, zoom_w=zw2, rot_deg=rot2, shake=shake)
            frame = crossfade(frame, b, u)
        frame = grade_phone(frame)
        canvas = frame.convert("RGBA")
        txt = overlay_for_time(t)
        if txt:
            size = 48 if len(txt) > 18 else 54
            text_bar_green(canvas, txt, y=38, size=size)
        lx = W - logo.width - 24
        ly = H - logo.height - 26
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        out = canvas.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (2, 20, 45, 75, 105, 150, 180, N - 1):
            out.save(ART / f"ig_derma_curiosity_v1_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    soft_beat(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_derma_curiosity_v1.mp4"
    run(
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
            "-t",
            str(OUT_DUR),
            str(mp4),
        ]
    )

    cover = OUT / "MinoxShop_ig_derma_curiosity_v1_COVER.jpg"
    Image.open(FRAMES / "f_0020.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-derma-curiosity-v1.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-derma-curiosity-v1-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_derma_curiosity_v1.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_derma_curiosity_v1_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_derma_curiosity_v1.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """מה זה הדבר הזה? 👀

שכולם מדברים עליו...
התשובה בעמוד 👇

#MinoxShop #דרמהרולר #שיער
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-derma-curiosity-v1-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG derma curiosity Trial Reel

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-derma-curiosity-v1-75a4/exports/MinoxShop-ig-derma-curiosity-v1.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-derma-curiosity-v1-75a4/exports/MinoxShop-ig-derma-curiosity-v1.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
