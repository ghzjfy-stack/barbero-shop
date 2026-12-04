#!/usr/bin/env python3
"""YouTube-first Mini-Doc reel for MinoxShop.

Goal: hook cold YouTube Shorts viewers with curiosity, not hard sell.
Format: 1080x1920, ~27s, high-contrast Hebrew kinetic captions.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 27.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "yt-minidoc-v1" / "assets"
OUT = ROOT / "reels" / "yt-minidoc-v1"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

FONT_BOLD = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def fnt(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def cover_window(im: Image.Image, zoom: float, fx: float, fy: float) -> Image.Image:
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = int(im.width * scale), int(im.height * scale)
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = max(0, nw - W), max(0, nh - H)
    x = int(max_x * clamp01(fx))
    y = int(max_y * clamp01(fy))
    return r.crop((x, y, x + W, y + H))


def panel_overlay() -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle((0, int(H * 0.20), W, int(H * 0.83)), fill=(0, 0, 0, 110))
    vign = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vign)
    vd.ellipse((-160, -220, W + 160, H + 220), fill=200)
    vign = vign.filter(ImageFilter.GaussianBlur(84))
    layer.putalpha(vign)
    return layer


def draw_rtl_text(
    canvas: Image.Image,
    lines: list[str],
    *,
    y: int,
    size: int = 72,
    fill=(255, 255, 255),
    stroke: int = 5,
    alpha: float = 1.0,
    pop: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    scale = max(0.7, pop)
    fs = max(26, int(size * scale))
    f = fnt(fs, True)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbs = [
        probe.textbbox((0, 0), ln, font=f, direction="rtl", language="he")
        for ln in lines
    ]
    line_h = max(bb[3] - bb[1] for bb in bbs) + max(8, int(fs * 0.18))
    block_h = line_h * len(lines)
    y0 = y - block_h // 2

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        cy = y0 + i * line_h + line_h // 2
        for dx, dy, a in ((0, 4, 180), (2, 6, 110), (-2, 5, 95)):
            d.text(
                (W // 2 + dx, cy + dy),
                ln,
                font=f,
                fill=(0, 0, 0, int(a * alpha)),
                anchor="mm",
                direction="rtl",
                language="he",
            )
        d.text(
            (W // 2, cy),
            ln,
            font=f,
            fill=(*fill, int(255 * alpha)),
            anchor="mm",
            direction="rtl",
            language="he",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0, int(220 * alpha)),
        )
    canvas.alpha_composite(layer)


def draw_ltr_text(
    canvas: Image.Image,
    lines: list[str],
    *,
    y: int,
    size: int = 64,
    fill=(255, 230, 130),
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = fnt(size, True)
    for i, ln in enumerate(lines):
        yy = y + i * int(size * 1.18)
        d.text((W // 2, yy), ln, font=f, fill=(0, 0, 0, int(170 * alpha)), anchor="mm")
        d.text((W // 2, yy - 3), ln, font=f, fill=(*fill, int(255 * alpha)), anchor="mm")
    canvas.alpha_composite(layer)


def ramp(t: float, t0: float, t1: float, fade: float = 0.22) -> float:
    if t < t0 or t > t1:
        return 0.0
    if t < t0 + fade:
        return ease((t - t0) / fade)
    if t > t1 - fade:
        return ease((t1 - t) / fade)
    return 1.0


def pulse_audio(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    t = np.arange(n, dtype=np.float32) / rate
    base = 0.07 * np.sin(2 * math.pi * 62 * t)
    noise = np.random.default_rng(19).normal(0, 0.012, n).astype(np.float32)
    pulse = (np.sin(2 * math.pi * t / 0.96) ** 8) * 0.09
    sig = base + noise + pulse * np.sin(2 * math.pi * 110 * t)
    sig = np.clip(sig, -1, 1)
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    im1 = Image.open(ASSETS / "ref1.jpg").convert("RGB")
    im2 = Image.open(ASSETS / "ref2.jpg").convert("RGB")
    im3 = Image.open(ASSETS / "ref3.jpg").convert("RGB")

    for i in range(N):
        t = i / FPS

        if t < 9.0:
            u = t / 9.0
            bg = cover_window(im1, 1.20 + 0.09 * u, 0.47 + 0.05 * math.sin(t * 0.8), 0.05 + 0.05 * u)
        elif t < 18.0:
            u = (t - 9.0) / 9.0
            bg = cover_window(im2, 1.17 + 0.08 * u, 0.45 + 0.04 * math.sin(t * 0.7), 0.10 + 0.03 * u)
        else:
            u = (t - 18.0) / 9.0
            bg = cover_window(im3, 1.16 + 0.08 * u, 0.49, 0.07 + 0.04 * u)

        bg = ImageEnhance.Contrast(bg).enhance(1.08)
        bg = ImageEnhance.Brightness(bg).enhance(0.74)
        frame = bg.convert("RGBA")
        frame = Image.alpha_composite(frame, Image.new("RGBA", (W, H), (0, 0, 0, 70)))

        # Hook 0-4
        o = ramp(t, 0.0, 4.1, 0.20)
        p = 0.82 + 0.18 * ease((t - 0.0) / 0.35) if t < 0.35 else 1.0
        draw_rtl_text(
            frame,
            ["עשית מינוקסידיל", "ולא ראית שינוי?"],
            y=790,
            size=88,
            alpha=o,
            pop=p,
        )

        # Tension 4-8
        o = ramp(t, 4.0, 8.4, 0.20)
        draw_rtl_text(
            frame,
            ["רוב האנשים מפסיקים", "בדיוק לפני השלב הקריטי."],
            y=835,
            size=76,
            alpha=o,
        )

        # 3 mistakes 8-15
        o = ramp(t, 8.1, 15.3, 0.22)
        if o > 0.01:
            draw_rtl_text(frame, ["3 טעויות שהורסות תוצאות:"], y=640, size=72, alpha=o)
            draw_rtl_text(frame, ["מינון לא עקבי"], y=790, size=66, alpha=o * ramp(t, 8.2, 10.7, 0.18))
            draw_rtl_text(frame, ["ציפייה מוקדמת מדי"], y=900, size=66, alpha=o * ramp(t, 10.3, 12.9, 0.18))
            draw_rtl_text(frame, ["מוצר לא מקורי"], y=1010, size=66, alpha=o * ramp(t, 12.5, 15.3, 0.18))

        # What works 15-21
        o = ramp(t, 15.0, 21.0, 0.22)
        draw_rtl_text(
            frame,
            ["מה כן עובד:"],
            y=680,
            size=72,
            alpha=o,
            fill=(255, 230, 130),
        )
        draw_rtl_text(frame, ["עקביות יומית + מינון נכון"], y=820, size=68, alpha=o)
        draw_rtl_text(frame, ["+ מינוקסידיל מקורי מארה״ב"], y=930, size=68, alpha=o)

        # CTA 21-27
        o = ramp(t, 20.7, 27.0, 0.20)
        draw_rtl_text(
            frame,
            ["רוצה לבדוק אם זה מתאים לך?"],
            y=730,
            size=78,
            alpha=o,
            fill=(255, 230, 130),
        )
        draw_rtl_text(
            frame,
            ["השיטה המלאה בקישור", "בתגובה הנעוצה"],
            y=930,
            size=72,
            alpha=o,
        )
        draw_ltr_text(frame, ["MinoxShop"], y=1110, size=62, alpha=o)

        out = frame.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=92, optimize=True)
        if i in (20, 140, 300, 520, 760):
            out.save(ART / f"yt_minidoc_v1_frame_{i:04d}.jpg", quality=90)

    audio = OUT / "out" / "bed.wav"
    pulse_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_yt_minidoc_v1.mp4"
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
            "128k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover = Image.open(FRAMES / "f_0140.jpg")
    cover_path = OUT / "MinoxShop_yt_minidoc_v1_COVER.jpg"
    cover.save(cover_path, quality=92)

    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_yt_minidoc_v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_yt_minidoc_v1_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_yt_minidoc_v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "DOWNLOAD_yt_minidoc_v1_COVER.jpg")], check=True)

    compact = OUT / "video_1.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(compact)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    print("cover", cover_path)
    return mp4


if __name__ == "__main__":
    build()
