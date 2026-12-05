#!/usr/bin/env python3
"""YouTube Shorts v5 — «בין האצבעות».

Premium unisex beauty Shorts: private check → same place → white foam → open question.
NO clipper. NO Member's Mark. NO caption boxes. Soft editorial type.
~14.2s · 1080×1920 · 30fps
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 14.2
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "yt-premium-unisex-v5" / "assets"
OUT = ROOT / "reels" / "yt-premium-unisex-v5"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

# Editorial serif for premium feel (fallback to Arimo)
SERIF = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"
SERIF_REG = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Regular.ttf"
SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

INK = (44, 36, 34)       # #2C2422 on rose wall
BONE = (243, 237, 228)   # #F3EDE4
FOAM_BG = (22, 17, 15)   # #16110F
ROSE = (201, 163, 168)


def font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = SERIF if Path(SERIF).exists() else SANS
    if not bold and Path(SERIF_REG).exists():
        path = SERIF_REG
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.truetype(SANS, size)


def ease(t: float) -> float:
    # cubic-bezier-ish out
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def grade_hands(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(0.94)
    im = ImageEnhance.Color(im).enhance(0.90)
    arr = np.array(im).astype(np.float32)
    arr[..., 0] = np.clip(arr[..., 0] * 1.04, 0, 255)
    arr[..., 2] = np.clip(arr[..., 2] * 1.02, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def grade_scalp(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Brightness(im).enhance(1.08)
    im = ImageEnhance.Contrast(im).enhance(0.96)
    im = ImageEnhance.Color(im).enhance(0.88)
    arr = np.array(im).astype(np.float32)
    # warm tint so skin meets her hands
    arr[..., 0] = np.clip(arr[..., 0] * 1.05, 0, 255)
    arr[..., 1] = np.clip(arr[..., 1] * 1.02, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def add_grain(im: Image.Image, amount: float = 0.035, seed: int = 5) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.array(im).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * (255 * amount)
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def soft_vignette(im: Image.Image, strength: float = 0.35) -> Image.Image:
    vig = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(vig)
    d.ellipse((-180, -240, W + 180, H + 240), fill=int(255 * (1 - strength * 0.15)))
    vig = vig.filter(ImageFilter.GaussianBlur(100))
    black = Image.new("RGB", (W, H), FOAM_BG)
    return Image.composite(im, black, vig)


def cover_pan(im: Image.Image, *, zoom: float, fx: float, fy: float) -> Image.Image:
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * fx)))
    y = int(max(0, min(max_y, max_y * fy)))
    return r.crop((x, y, x + W, y + H))


def knock_white(im: Image.Image, thresh: float = 228.0) -> Image.Image:
    arr = np.array(im).astype(np.float32)
    whiteness = np.min(arr[..., :3], axis=2)
    fringe = np.clip((whiteness - thresh) / 24.0, 0, 1)
    arr[..., 3] *= 1.0 - fringe * 0.98
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    a = out.split()[-1].filter(ImageFilter.GaussianBlur(0.7))
    out.putalpha(a)
    return out


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    s = min(tw / im.width, th / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.Resampling.LANCZOS)


def text_opacity(t: float, t_in: float, t_hold_end: float, t_out_end: float) -> float:
    """Soft editorial fade: 0.35s in, hold, 0.3s out."""
    fade_in, fade_out = 0.35, 0.30
    if t < t_in or t > t_out_end:
        return 0.0
    if t < t_in + fade_in:
        return ease((t - t_in) / fade_in)
    if t > t_hold_end:
        return ease((t_out_end - t) / max(0.001, t_out_end - t_hold_end))
    return 1.0


def draw_editorial(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 72,
    fill=BONE,
    align: str = "center",  # center | left
    alpha: float = 1.0,
    shadow: bool = False,
    rise: float = 0.0,
) -> None:
    if alpha <= 0.02:
        return
    f = font(size, bold=False)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    yy = int(y - 8 * rise)
    a = int(255 * alpha)
    if align == "left":
        x = 120
        anchor = "lm"
        # left column ~ x 72-460 feel
        x = 100
    else:
        x = W // 2
        anchor = "mm"
    if shadow:
        d.text(
            (x, yy + 6),
            text,
            font=f,
            fill=(22, 17, 15, int(90 * alpha)),
            anchor=anchor,
            direction="rtl",
            language="he",
        )
    d.text(
        (x, yy),
        text,
        font=f,
        fill=(*fill, a),
        anchor=anchor,
        direction="rtl",
        language="he",
    )
    canvas.alpha_composite(layer)


def crown_falloff(im: Image.Image) -> Image.Image:
    """Darken lower band so bone type reads."""
    arr = np.array(im).astype(np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    # from y=1320 (~0.69) to bottom
    mask = np.clip((yy - 0.69) / 0.31, 0, 1)
    factor = 1.0 - 0.55 * mask
    arr[..., :3] *= factor
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def foam_plate(dollop: Image.Image, t_local: float) -> Image.Image:
    """Warm black + rose wash + floating foam."""
    canvas = Image.new("RGBA", (W, H), (*FOAM_BG, 255))
    # rose wash top
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    wd.ellipse((140, -40, 940, 700), fill=(*ROSE, 28))
    wash = wash.filter(ImageFilter.GaussianBlur(70))
    canvas = Image.alpha_composite(canvas, wash)

    foam = fit_contain(dollop, 980, 900)
    # slow drift y 560→548 over shot
    y = int(560 - 12 * min(1.0, t_local / 7.2))
    x = (W - foam.width) // 2
    canvas.alpha_composite(foam, (x, y))

    # light sweeps
    if 0.0 <= t_local < 2.2:
        u = t_local / 2.2
        shine = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shine)
        cx = int(-400 + 1800 * u)
        sd.polygon([(cx, 200), (cx + 120, 200), (cx + 280, 1600), (cx + 40, 1600)], fill=(255, 255, 255, 18))
        shine = shine.filter(ImageFilter.GaussianBlur(20))
        canvas = Image.alpha_composite(canvas, shine)
    if 3.2 <= t_local < 3.8:
        u = (t_local - 3.2) / 0.6
        shine = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shine)
        cx = int(-200 + 1400 * u)
        sd.polygon([(cx, 250), (cx + 90, 250), (cx + 200, 1500), (cx + 30, 1500)], fill=(255, 255, 255, 12))
        shine = shine.filter(ImageFilter.GaussianBlur(18))
        canvas = Image.alpha_composite(canvas, shine)
    return canvas


def soft_bed(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    # one-pole lowpass → soft room
    out = np.zeros_like(noise)
    prev = 0.0
    for i, x in enumerate(noise):
        prev = 0.97 * prev + 0.03 * x
        out[i] = prev
    # very quiet tone bed
    t = np.arange(n) / rate
    pad = 0.012 * np.sin(2 * math.pi * 110 * t) * (0.5 + 0.5 * np.sin(2 * math.pi * t / 8))
    sig = out * 0.04 + pad
    sig = sig / (np.abs(sig).max() + 1e-6) * 0.18
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    hands = Image.open(ASSETS / "hands_hair.jpg").convert("RGB")
    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    dollop = knock_white(Image.open(ASSETS / "foam_dollop.png").convert("RGBA"))

    for i in range(N):
        t = i / FPS

        if t < 3.4:
            # hands — tiny pan down
            u = t / 3.4
            fy = 0.42 + 0.04 * u
            bg = cover_pan(hands, zoom=1.02, fx=0.50, fy=fy)
            bg = grade_hands(bg)
            bg = soft_vignette(add_grain(bg, 0.012, seed=i // 3), 0.22)
            frame = bg.convert("RGBA")
            # line: רק לבדוק — left on rose wall
            a = text_opacity(t, 0.6, 3.0, 3.3)
            rise = 1.0 - a if t < 1.0 else 0.0
            draw_editorial(
                frame,
                "רק לבדוק",
                y=520,
                size=72,
                fill=INK,
                align="left",
                alpha=a,
                rise=rise,
            )

        elif t < 7.0:
            u = (t - 3.4) / 3.6
            fy = 0.34 + 0.03 * u
            bg = cover_pan(scalp, zoom=1.55, fx=0.50, fy=fy)
            bg = grade_scalp(bg)
            bg = crown_falloff(bg)
            bg = soft_vignette(add_grain(bg, 0.012, seed=7 + i // 3), 0.25)
            frame = bg.convert("RGBA")
            a = text_opacity(t, 3.8, 6.6, 6.9)
            rise = 1.0 - a if t < 4.2 else 0.0
            draw_editorial(
                frame,
                "אותו מקום",
                y=1560,
                size=72,
                fill=BONE,
                align="center",
                alpha=a,
                shadow=True,
                rise=rise,
            )

        else:
            tl = t - 7.0
            frame = foam_plate(dollop, tl)
            # grain lightly on composite
            frame = add_grain(frame.convert("RGB"), 0.008, seed=20).convert("RGBA")

            a1 = text_opacity(t, 7.4, 9.6, 9.9)
            rise1 = 1.0 - a1 if t < 7.8 else 0.0
            draw_editorial(
                frame,
                "קצף לבן",
                y=420,
                size=72,
                fill=BONE,
                align="center",
                alpha=a1,
                rise=rise1,
            )

            a2 = text_opacity(t, 10.2, 14.2, 14.2)
            rise2 = 1.0 - a2 if t < 10.6 else 0.0
            draw_editorial(
                frame,
                "מה שמים אחרי",
                y=420,
                size=72,
                fill=BONE,
                align="center",
                alpha=a2,
                rise=rise2,
            )

        rgb = frame.convert("RGB")
        rgb.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i in (36, 100, 160, 250, 340, 400):
            rgb.save(ART / f"yt_premium_v5_frame_{i:04d}.jpg", quality=93)

    audio = OUT / "out" / "bed.wav"
    soft_bed(audio, DUR)

    mp4 = OUT / "MinoxShop_yt_premium_unisex_v5.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES / "f_%04d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover = Image.open(FRAMES / f"f_{int(1.2 * FPS):04d}.jpg")
    cover_path = OUT / "MinoxShop_yt_premium_unisex_v5_COVER.jpg"
    cover.save(cover_path, quality=94)
    for src, dst in (
        (mp4, ART / "MinoxShop_yt_premium_unisex_v5.mp4"),
        (cover_path, ART / "MinoxShop_yt_premium_unisex_v5_COVER.jpg"),
        (mp4, ART / "DOWNLOAD_yt_premium_unisex_v5.mp4"),
        (cover_path, ART / "DOWNLOAD_yt_premium_unisex_v5_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(dst)], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("wrote", mp4, "bytes", mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
