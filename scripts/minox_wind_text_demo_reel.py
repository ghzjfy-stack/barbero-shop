#!/usr/bin/env python3
"""MinoxShop — TikTok wind/wave Hebrew text demo.

~7s · 1080×1920 · CapCut-style waving white type over hairline close-up.
Demonstrates the "מתנופף ברוח" kinetic text look.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 7.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-wind-text-demo"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# Beats (seconds) — text handoffs align with bg cut at 4.2s
# 0.15–2.40  line 1 waving
# 2.28–4.20  line 2 waving
# 4.20–7.00  brand punch + gold


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def wind_warp_rgba(
    layer: Image.Image,
    t: float,
    *,
    amp: float = 5.5,
    wavelength: float = 130.0,
    speed: float = 2.1,
    vertical_amp: float = 3.2,
) -> Image.Image:
    """CapCut-like wind: soft bilinear sine warp (fabric, not glitch)."""
    from scipy.ndimage import map_coordinates

    arr = np.array(layer).astype(np.float32)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    phase = t * speed
    src_x = xx - amp * np.sin(2 * math.pi * yy / wavelength + phase)
    src_y = yy - vertical_amp * np.sin(
        2 * math.pi * xx / (wavelength * 1.85) + phase * 0.9
    )
    src_x = np.clip(src_x, 0, w - 1.001)
    src_y = np.clip(src_y, 0, h - 1.001)
    out = np.zeros_like(arr)
    for c in range(4):
        out[:, :, c] = map_coordinates(
            arr[:, :, c], [src_y, src_x], order=1, mode="constant", cval=0.0
        )
    out[out[:, :, 3] < 6] = 0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def render_text_block(
    lines: list[str],
    *,
    size: int,
    fill: tuple[int, int, int] = (255, 255, 255),
    line_gap: int = 18,
) -> Image.Image:
    """Render centered multi-line text onto transparent full-frame layer."""
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = (sizes[0][1] if sizes else size) + line_gap
    block_h = line_h * len(lines) - line_gap
    block_w = max((w for w, _ in sizes), default=0)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y0 = (H - block_h) // 2 - 40
    for i, ln in enumerate(lines):
        tw, th = sizes[i]
        x = (W - tw) // 2
        yy = y0 + i * line_h
        # deep shadow for hairline readability
        for dx, dy, a in ((0, 5, 180), (0, 3, 210), (2, 6, 90), (-2, 4, 80)):
            d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, a))
        d.text((x, yy), ln, font=fnt, fill=(*fill, 255))
    return layer


def opacity_ramp(t: float, t0: float, t1: float, fade: float = 0.35) -> float:
    if t < t0 or t > t1:
        return 0.0
    if t < t0 + fade:
        return ease_out((t - t0) / fade)
    if t > t1 - fade:
        return ease_out((t1 - t) / fade)
    return 1.0


def soft_room_tone(path: Path, seconds: float) -> None:
    """Very quiet pink-ish noise — CapCut 'empty' feel without silence pops."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    # one-pole lowpass
    out = np.zeros_like(noise)
    prev = 0.0
    for i, x in enumerate(noise):
        prev = 0.93 * prev + 0.07 * x
        out[i] = prev
    out = (out / (np.abs(out).max() + 1e-6) * 1200).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(out.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    hair = Image.open(ASSETS / "hands_hair.jpg").convert("RGB")

    # Pre-render text plates (unwarped)
    plate1 = render_text_block(
        ["שמן דלעת לא מחליף", "מינוקסידיל"],
        size=64,
    )
    plate2 = render_text_block(
        ["מינוקסידיל מקורי", "מארה״ב"],
        size=68,
    )
    plate3 = render_text_block(
        ["MinoxShop", "הקישור בביו"],
        size=60,
        fill=(255, 220, 120),
    )

    for i in range(N):
        t = i / FPS
        # Camera: slow push on hairline
        if t < 4.2:
            bg = cover_window(
                scalp,
                zoom=1.15 + 0.08 * (t / 4.2),
                focus_x=0.48 + 0.02 * math.sin(t * 0.7),
                focus_y=0.38 + 0.03 * (t / 4.2),
            )
        else:
            u = (t - 4.2) / 2.8
            bg = cover_window(
                hair,
                zoom=1.12 + 0.06 * u,
                focus_x=0.50,
                focus_y=0.42,
            )
        bg = ImageEnhance.Contrast(bg).enhance(1.06)
        # slight dark veil for type
        veil = Image.new("RGBA", (W, H), (0, 0, 0, 70))
        frame = Image.alpha_composite(bg.convert("RGBA"), veil)

        # Beat 1 — wind text (handoff ~2.4s, short crossfade)
        o1 = opacity_ramp(t, 0.15, 2.40, fade=0.22)
        if o1 > 0.02:
            warped = wind_warp_rgba(plate1, t, amp=6.0, wavelength=120, speed=2.2, vertical_amp=3.5)
            # apply opacity
            a = np.array(warped)
            a[:, :, 3] = (a[:, :, 3].astype(np.float32) * o1).astype(np.uint8)
            frame = Image.alpha_composite(frame, Image.fromarray(a, "RGBA"))

        # Beat 2 — ends with hairline→woman cut at 4.2s (no overlap with gold)
        o2 = opacity_ramp(t, 2.28, 4.20, fade=0.22)
        if o2 > 0.02:
            warped = wind_warp_rgba(
                plate2, t + 0.4, amp=5.5, wavelength=128, speed=2.0, vertical_amp=3.2
            )
            a = np.array(warped)
            a[:, :, 3] = (a[:, :, 3].astype(np.float32) * o2).astype(np.uint8)
            frame = Image.alpha_composite(frame, Image.fromarray(a, "RGBA"))

        # Beat 3 — gold brand locked to bg cut
        o3 = opacity_ramp(t, 4.20, 7.0, fade=0.25)
        if o3 > 0.02:
            warped = wind_warp_rgba(
                plate3, t + 0.8, amp=4.2, wavelength=140, speed=1.7, vertical_amp=2.6
            )
            a = np.array(warped)
            a[:, :, 3] = (a[:, :, 3].astype(np.float32) * o3).astype(np.uint8)
            frame = Image.alpha_composite(frame, Image.fromarray(a, "RGBA"))

        rgb = frame.convert("RGB")
        rgb.save(FRAMES / f"f_{i:04d}.jpg", quality=92, optimize=True)
        if i in (20, 80, 150, 190):
            rgb.save(ART / f"wind_text_frame_{i:04d}.jpg", quality=90)

    audio = OUT / "out" / "room.wav"
    soft_room_tone(audio, DUR)

    mp4 = OUT / "MinoxShop_wind_text_demo.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES / "f_%04d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Cover = mid wind frame
    cover = Image.open(FRAMES / "f_0080.jpg")
    cover.save(OUT / "MinoxShop_wind_text_demo_COVER.jpg", quality=92)
    cover.save(ART / "DOWNLOAD_wind_text_demo_COVER.jpg", quality=92)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_wind_text_demo.mp4")], check=True)

    # compact
    compact = OUT / "video_1.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(compact)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    print("cover", OUT / "MinoxShop_wind_text_demo_COVER.jpg")
    return mp4


if __name__ == "__main__":
    build()
