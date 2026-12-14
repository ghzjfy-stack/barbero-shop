#!/usr/bin/env python3
"""WOW Trial Reel polish — same real derma roller photos (no AI redraw).

Punch needle close-up → slow zoom out, clean no-can frame, premium camera roll
(needles sparkle), bigger green-bar text, droplet SFX, 0.5s end freeze. Total 6.0s.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
PLAY_DUR = 5.5
FREEZE = 0.5
OUT_DUR = PLAY_DUR + FREEZE  # 6.0s
N = int(round(FPS * OUT_DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-derma-curiosity-wow"
ASSETS = OUT / "assets"
WORK = OUT / "out"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

PLATE = ASSETS / "plate_nocan.jpg"  # hard-cropped: roller + wood + mirror only
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BAR_GREEN = (0x1A, 0x3A, 0x2A, 255)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


def ease_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo(width: int = 120) -> Image.Image:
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


def bed_with_droplets(path: Path, seconds: float) -> None:
    """Quiet beat + subtle water droplet SFX at open."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(31)
    bpm = 96.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.09 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.5
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (70 * np.exp(-14 * t2)) * t2) * 0.18
        he = min(int(0.02 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.018

    notes = [65.4, 73.4, 82.4, 98.0, 82.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.7 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.2, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.08

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.01 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.09 * tt))

    # Water droplets at start (a few soft plinks)
    drops = np.zeros(n, np.float32)
    for start, freq, amp in ((0.05, 2400, 0.22), (0.18, 2100, 0.16), (0.32, 2600, 0.12), (0.48, 1900, 0.09)):
        s0 = int(start * rate)
        ee = min(int(0.09 * rate), n - s0)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-28 * t2)
        drops[s0 : s0 + ee] += env * np.sin(2 * math.pi * freq * np.exp(-3 * t2) * t2) * amp

    sig = np.tanh((kick + hat + bass + pad + drops) * 1.0).astype(np.float32) * 0.42
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def sample_window(
    src: Image.Image,
    *,
    cx: float,
    cy: float,
    zoom_w: float,
    rot_deg: float = 0.0,
) -> Image.Image:
    sw, sh = src.size
    zw = float(zoom_w)
    zh = zw * (H / W)
    if zh > sh * 0.98:
        zh = sh * 0.98
        zw = zh * (W / H)
    if zw > sw * 0.98:
        zw = sw * 0.98
        zh = zw * (H / W)
    cx = float(np.clip(cx, zw / 2 + 1, sw - zw / 2 - 1))
    cy = float(np.clip(cy, zh / 2 + 1, sh - zh / 2 - 1))
    pad = int(max(zw, zh) * 0.4) + 20
    arr = np.asarray(src)
    canvas_arr = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    canvas = Image.fromarray(canvas_arr)
    x0p = cx - zw / 2 + pad
    y0p = cy - zh / 2 + pad
    if abs(rot_deg) > 0.04:
        fill = tuple(int(x) for x in arr[int(cy) % sh, int(cx) % sw].tolist())
        canvas = canvas.rotate(
            rot_deg, resample=Image.Resampling.BICUBIC, center=(cx + pad, cy + pad), fillcolor=fill
        )
    crop = canvas.crop((x0p, y0p, x0p + zw, y0p + zh))
    return crop.resize((W, H), Image.Resampling.LANCZOS)


def cam_at(t: float) -> tuple[float, float, float, float]:
    """cx, cy, zoom_w, rot on plate_nocan (~515×900).

    Purple drum ~ (50, 455); handle extends right.
    """
    if t < 0.55:
        # PUNCH: purple needle head fills ~80% of frame
        u = t / 0.55
        return 50, 455, lerp(58, 68, u), lerp(-1.0, 1.2, u)
    if t < 2.0:
        u = ease_in_out((t - 0.55) / 1.45)
        return lerp(50, 230, u), lerp(455, 455, u), lerp(68, 400, u), lerp(1.2, -0.4, u)
    if t < 4.0:
        # Slow premium roll — one turn so needles sparkle (real photo only)
        u = (t - 2.0) / 2.0
        roll = math.sin(u * math.pi) * 11.0
        return lerp(230, 205, u), lerp(455, 445, u), lerp(400, 330, u), roll
    if t < PLAY_DUR:
        u = ease_out((t - 4.0) / 1.5)
        return lerp(205, 120, u), lerp(445, 450, u), lerp(330, 200, u), lerp(0.0, -0.3, u)
    # freeze: needle close-up again (screenshot bait)
    return 50, 455, 62, 0.4


def grade_wow(rgb: Image.Image) -> Image.Image:
    """Warm wood, +15% purple head pop, clean daylight."""
    arr = np.asarray(rgb).astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    # purple/magenta mask (roller head)
    purple = (r > 90) & (b > 90) & (r > g + 20) & (b > g * 0.85) & ((r + b) > g * 2.0)
    purple |= (r > 120) & (b > 80) & (g < 140) & (r > g + 30)
    # +15% brightness on purple region
    boost = np.where(purple, 1.15, 1.0)[..., None]
    arr = arr * boost
    # warm wood slightly (non-purple)
    wood = ~purple
    arr[:, :, 0] = np.where(wood, arr[:, :, 0] * 1.03 + 3, arr[:, :, 0])
    arr[:, :, 1] = np.where(wood, arr[:, :, 1] * 1.01 + 1, arr[:, :, 1])
    arr[:, :, 2] = np.where(wood, arr[:, :, 2] * 0.98, arr[:, :, 2])
    arr = np.clip(arr, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    im = ImageEnhance.Color(im).enhance(1.05)
    im = ImageEnhance.Contrast(im).enhance(1.08)
    im = ImageEnhance.Sharpness(im).enhance(1.22)
    # soft grain
    a = np.asarray(im).astype(np.float32)
    rng = np.random.default_rng(7)
    a = a + rng.normal(0, 1.2, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def text_bar_green(
    canvas: Image.Image,
    text: str,
    *,
    y: int = 36,
    size: int = 62,
    pulse: float = 1.0,
) -> None:
    clean = text.replace("👇", "").strip()
    arrow = "👇" in text
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    size_use = size
    for _ in range(40):
        font = ImageFont.truetype(FONT_HE, size_use)
        bb = d.textbbox((0, 0), clean, font=font, language="he")
        extra = 80 if arrow else 0
        if bb[2] - bb[0] + extra <= W * 0.94 or size_use <= 48:
            break
        size_use -= 2
    font = ImageFont.truetype(FONT_HE, size_use)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_y = 24
    bh = th + pad_y * 2
    d.rectangle((0, y, W, y + bh), fill=BAR_GREEN)
    extra = 88 if arrow else 0
    tx = (W - tw - extra) // 2 - bb[0]
    ty = y + pad_y - bb[1]
    for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)):
        d.text((tx + ox, ty + oy), clean, font=font, fill=(0, 0, 0, 110), language="he")
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255), language="he")
    if arrow:
        # pulsing down arrow
        s = 0.9 + 0.35 * pulse
        ax = tx + tw + 34
        ay = y + bh // 2 + int(6 * math.sin(pulse * math.pi))
        aw = int(20 * s)
        ah = int(30 * s)
        d.rectangle((ax - 6, ay - ah // 2, ax + 6, ay + 6), fill=(255, 255, 255, 255))
        d.polygon(
            [(ax, ay + ah // 2 + 12), (ax - aw, ay - 2), (ax + aw, ay - 2)],
            fill=(255, 255, 255, 255),
        )
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> str:
    if t < 2.0:
        return "מה זה הדבר הזה?!"
    if t < 4.0:
        return "שכולם מדברים עליו..."
    return "התשובה בעמוד 👇"


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    plate = Image.open(PLATE).convert("RGB")
    logo = prepare_logo(120)

    # Freeze frame: needle close-up + last text (screenshot bait)
    cx, cy, zw, rot = 50, 455, 62, 0.4
    freeze = grade_wow(sample_window(plate, cx=cx, cy=cy, zoom_w=zw, rot_deg=rot))
    freeze = ImageEnhance.Sharpness(freeze).enhance(1.2)

    for i in range(N):
        t = i / FPS
        if t >= PLAY_DUR:
            base = freeze
            canvas = base.convert("RGBA")
            text_bar_green(canvas, "התשובה בעמוד 👇", y=28, size=78, pulse=0.5 + 0.5 * math.sin(i * 0.35))
        else:
            cx, cy, zw, rot = cam_at(t)
            # tiny handheld (premium, not shaky)
            cx += 0.6 * math.sin(t * 6.5)
            cy += 0.45 * math.cos(t * 5.2)
            frame = sample_window(plate, cx=cx, cy=cy, zoom_w=zw, rot_deg=rot)
            frame = grade_wow(frame)
            if t < 0.55:
                frame = ImageEnhance.Sharpness(frame).enhance(1.25)
            canvas = frame.convert("RGBA")
            # 100% real photo path — no cutout hand. 0:02–0:04 = camera roll sparkle.
            txt = overlay_for_time(t)
            pulse = 0.5 + 0.5 * math.sin(t * 8.0) if "👇" in txt else 1.0
            size = 80 if len(txt) < 22 else 72
            text_bar_green(canvas, txt, y=28, size=size, pulse=pulse)

        lx = W - logo.width - 22
        ly = H - logo.height - 24
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        out = canvas.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (1, 8, 30, 60, 90, 120, 150, N - 1):
            out.save(ART / f"ig_derma_curiosity_wow_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    bed_with_droplets(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_derma_curiosity_wow.mp4"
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

    cover = OUT / "MinoxShop_ig_derma_curiosity_wow_COVER.jpg"
    Image.open(FRAMES / "f_0008.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-derma-curiosity-wow.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-derma-curiosity-wow-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_derma_curiosity_wow.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_derma_curiosity_wow_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_derma_curiosity_wow.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """מה זה הדבר הזה?! 👀

שכולם מדברים עליו...
התשובה בעמוד 👇

#MinoxShop #דרמהרולר
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-derma-curiosity-wow-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG derma curiosity WOW

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-derma-curiosity-wow-75a4/exports/MinoxShop-ig-derma-curiosity-wow.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-derma-curiosity-wow-75a4/exports/MinoxShop-ig-derma-curiosity-wow.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
