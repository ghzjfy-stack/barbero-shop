#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס | פרק 1 (FOMO / education cut).

~16.5s · 1080×1920 · Hebrew RTL · continuous Ken Burns · no product ad.
Curiosity + FOMO + poll engagement. Subtle MinoxShop mark only.
"""

from __future__ import annotations

import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 16.5
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-truth-v1" / "out"
ART = Path("/opt/cursor/artifacts")

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

NAVY = (8, 14, 28)
GOLD = (255, 214, 90)
GOLD_SOFT = (214, 180, 100)
WHITE = (250, 248, 242)
MUTED = (190, 196, 210)
AMBER = (255, 170, 70)
RED_WARN = (255, 95, 95)

# Slides (max ~3s each until poll hold)
S1 = 2.5   # hook warning
S2 = 5.5   # mechanism
S3 = 9.0   # FOMO
S4 = 13.5  # poll
# → DUR hold CTA


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def ken_burns(
    im: Image.Image,
    t: float,
    t0: float,
    t1: float,
    *,
    z0: float,
    z1: float,
    fx0: float,
    fx1: float,
    fy0: float,
    fy1: float,
) -> Image.Image:
    """Continuous zoom/pan within a slide window."""
    span = max(0.001, t1 - t0)
    u = ease_out(max(0.0, min(1.0, (t - t0) / span)))
    z = z0 + (z1 - z0) * u
    fx = fx0 + (fx1 - fx0) * u
    fy = fy0 + (fy1 - fy0) * u
    return cover_window(im, zoom=z, focus_x=fx, focus_y=fy)


def grade(im: Image.Image, contrast: float = 1.14, bright: float = 0.9, color: float = 1.05) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright)


def navy_stage(t: float = 0.0) -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(H):
        a = int(75 * (y / H) ** 1.15)
        d.line((0, y, W, y), fill=(0, 0, 0, a))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # Slow drift of glow center (fake Ken Burns on navy)
    cx = int(W * (0.48 + 0.04 * math.sin(t * 0.7)))
    cy = int(H * (0.40 + 0.03 * math.cos(t * 0.55)))
    for r, a in ((540, 65), (360, 85), (210, 105)):
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(28, 52, 92, a))
    glow = glow.filter(ImageFilter.GaussianBlur(52))
    out = Image.alpha_composite(img.convert("RGBA"), ov)
    out = Image.alpha_composite(out, glow)
    return out.convert("RGB")


def dark_wash(bg: Image.Image, top_a: int = 60, bot_a: int = 200) -> Image.Image:
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    split = int(H * 0.40)
    for y in range(H):
        if y < split:
            a = int(top_a * (y / max(1, split)))
        else:
            u = (y - split) / max(1, H - split)
            a = int(top_a + (bot_a - top_a) * (u ** 0.85))
        wd.line((0, y, W, y), fill=(0, 0, 0, a))
    return Image.alpha_composite(bg.convert("RGBA"), wash).convert("RGB")


def draw_sparkles(base: Image.Image, t: float, density: int = 22, seed: int = 7) -> Image.Image:
    rng = random.Random(seed + int(t * 8))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(density):
        x = rng.randint(50, W - 50)
        y = rng.randint(120, H - 160)
        phase = (t * 1.6 + i * 0.41) % 1.0
        pulse = 0.4 + 0.6 * abs(math.sin(phase * math.pi))
        size = int(2 + (i % 4) * pulse)
        alpha = int(55 + 140 * pulse)
        col = (*GOLD, alpha) if i % 3 else (*WHITE, int(alpha * 0.7))
        d.ellipse((x - size, y - size, x + size, y + size), fill=col)
    layer = layer.filter(ImageFilter.GaussianBlur(0.5))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def chip(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int = 44,
    fill=WHITE,
    opacity: float = 1.0,
    accent: tuple[int, int, int] | None = None,
    outline_w: int = 2,
    hero: bool = False,
    highlight_line: int | None = None,
    highlight_fill=AMBER,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(size, True)
    widths = [measure(ln, fnt)[0] for ln in lines]
    max_w = max(widths) if widths else 0
    line_h = measure("מג", fnt)[1] + (16 if hero else 12)
    pad_y = 22 if hero else 16
    box_w = min(W - 56, max_w + (70 if hero else 52))
    box_h = line_h * len(lines) + pad_y * 2
    x = (W - box_w) // 2
    plate = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    pd.rounded_rectangle(
        (0, 0, box_w - 1, box_h - 1),
        radius=24 if hero else 18,
        fill=(8, 12, 22, int((205 if hero else 185) * opacity)),
    )
    outline = accent or GOLD_SOFT
    pd.rounded_rectangle(
        (0, 0, box_w - 1, box_h - 1),
        radius=24 if hero else 18,
        outline=(*outline, int(230 * opacity)),
        width=outline_w,
    )
    for i, ln in enumerate(lines):
        tw, _ = measure(ln, fnt)
        col = highlight_fill if highlight_line == i else fill
        pd.text(
            ((box_w - tw) // 2, pad_y + i * line_h),
            ln,
            font=fnt,
            fill=(*col, int(255 * opacity)),
        )
    canvas.paste(plate, (x, y), plate)


def series_badge(canvas: Image.Image, opacity: float = 1.0) -> None:
    if opacity < 0.05:
        return
    fnt = font(26, True)
    text = "האמת על מינוקס | פרק 1"
    tw, th = measure(text, fnt)
    pad_x, pad_y = 20, 11
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=16, fill=(255, 214, 90, int(225 * opacity)))
    d.text((pad_x, pad_y - 2), text, font=fnt, fill=(18, 16, 12, int(255 * opacity)))
    canvas.paste(badge, ((W - bw) // 2, 92), badge)


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.55) -> Image.Image:
    """Subtle corner branding only — not an ad card."""
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((108, 108), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 140, H - 180), mark)
    return base.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 1.4) -> Image.Image:
    rng = np.random.default_rng(i * 11 + 5)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def frame_at(i: int, scalp: Image.Image, logo: Image.Image) -> Image.Image:
    t = i / FPS

    if t < S1:
        bg = grade(
            ken_burns(scalp, t, 0.0, S1, z0=1.42, z1=1.72, fx0=0.50, fx1=0.54, fy0=0.28, fy1=0.32),
            contrast=1.28,
            bright=0.84,
        )
        canvas = dark_wash(bg, 45, 210)
    elif t < S2:
        canvas = navy_stage(t)
        canvas = draw_sparkles(canvas, t, density=24, seed=9)
        # soft scalp ghost under navy for continuity + KB feel
        ghost = grade(
            ken_burns(scalp, t, S1, S2, z0=1.55, z1=1.70, fx0=0.52, fx1=0.48, fy0=0.30, fy1=0.34),
            bright=0.55,
        )
        canvas = Image.blend(canvas, ghost, 0.18)
        canvas = draw_sparkles(canvas, t, density=14, seed=12)
    elif t < S3:
        bg = grade(
            ken_burns(scalp, t, S2, S3, z0=1.65, z1=1.95, fx0=0.48, fx1=0.55, fy0=0.26, fy1=0.22),
            contrast=1.32,
            bright=0.78,
        )
        canvas = dark_wash(bg, 70, 220)
        # amber edge warning glow
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.rectangle((0, 0, W, H), outline=(255, 120, 60, 55), width=18)
        glow = glow.filter(ImageFilter.GaussianBlur(10))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
    else:
        canvas = navy_stage(t)
        canvas = draw_sparkles(canvas, t, density=34, seed=21)
        # slow KB on navy via spark drift already; add subtle scalp vignette drift
        ghost = grade(
            ken_burns(scalp, t, S3, DUR, z0=1.7, z1=1.85, fx0=0.5, fx1=0.52, fy0=0.3, fy1=0.28),
            bright=0.4,
        )
        canvas = Image.blend(canvas, ghost, 0.12)

    canvas = soft_grain(canvas, i, amount=1.3)
    series_badge(canvas, opacity=1.0 if t > 0.1 else ease_out(t / 0.1))

    if t < S1:
        op = ease_out(min(1.0, t / 0.22))
        chip(
            canvas,
            int(H * 0.48),
            ["אזהרה לפני שאתם קונים", "מינוקסידיל:"],
            size=42,
            opacity=op,
            fill=AMBER,
            accent=AMBER,
            outline_w=3,
            hero=True,
        )
        chip(
            canvas,
            int(H * 0.66),
            ["הוא לא מחזיר שיער", "שכבר מת."],
            size=44,
            opacity=op,
            fill=WHITE,
            outline_w=2,
        )
    elif t < S2:
        op = ease_out(min(1.0, (t - S1) / 0.2))
        chip(
            canvas,
            int(H * 0.40),
            ["אז מה הוא כן עושה?"],
            size=48,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
            outline_w=3,
            hero=True,
        )
        chip(
            canvas,
            int(H * 0.56),
            ["מעיר זקיקים רדומים", "ומשפר זרימת דם לקרקפת."],
            size=40,
            opacity=op,
            fill=WHITE,
            outline_w=2,
        )
    elif t < S3:
        op = ease_out(min(1.0, (t - S2) / 0.2))
        chip(
            canvas,
            int(H * 0.42),
            ["ברגע שהזקיק מת סופית", "שום חומר בעולם לא יציל אותו."],
            size=40,
            opacity=op,
            fill=WHITE,
            accent=RED_WARN,
            outline_w=3,
            hero=True,
            highlight_line=0,
            highlight_fill=RED_WARN,
        )
        chip(
            canvas,
            int(H * 0.66),
            ["ככל שמחכים,", "חלון ההזדמנויות נסגר."],
            size=40,
            opacity=op,
            fill=AMBER,
            accent=AMBER,
            outline_w=2,
            highlight_line=1,
            highlight_fill=AMBER,
        )
    else:
        op = ease_out(min(1.0, (t - S3) / 0.22))
        chip(
            canvas,
            int(H * 0.34),
            ["איפה אצלך?"],
            size=52,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
            outline_w=3,
            hero=True,
        )
        chip(
            canvas,
            int(H * 0.46),
            ["1 = קרחת / דילול", "2 = זקן דליל", "3 = נשירה לנשים"],
            size=40,
            opacity=op,
            fill=WHITE,
            outline_w=2,
        )
        chip(
            canvas,
            int(H * 0.68),
            ["כתבו מספר בתגובות", "הלינק בפרופיל"],
            size=36,
            opacity=op * 0.95,
            fill=MUTED,
            outline_w=2,
        )

    # Subtle branding from mid-FOMO onward (not an ad card)
    if t >= S2:
        canvas = logo_mark(canvas, logo, opacity=min(0.5, (t - S2) / 1.2 * 0.5))

    return canvas


def make_audio(path: Path) -> None:
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(23)
    bed = rng.standard_normal(n)
    bed = np.convolve(bed, np.ones(240) / 240, mode="same") * 0.028

    def thump(at: float, amp: float, f0: float = 55.0, length_s: float = 0.22) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        hit = np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-10 * tt) + 24) / sr) * np.exp(-6.5 * tt)
        bed[i0 : i0 + length] += amp * hit

    def whoosh(at: float, amp: float = 0.035, length_s: float = 0.35) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        noise = rng.standard_normal(length)
        noise = np.convolve(noise, np.ones(40) / 40, mode="same")
        env = np.sin(np.linspace(0, np.pi, length)) ** 1.2
        # rising brightness via highpass-ish difference
        bright = noise - np.convolve(noise, np.ones(120) / 120, mode="same")
        bed[i0 : i0 + length] += amp * bright * env

    def bass_impact(at: float, amp: float = 0.2) -> None:
        thump(at, amp, f0=38.0, length_s=0.38)
        whoosh(at, amp=0.028, length_s=0.28)

    # Varied transitions — not the same ping
    thump(0.05, 0.14, 48)
    whoosh(S1 - 0.08, 0.04, 0.32)
    thump(S1, 0.11, 72)
    whoosh(S2 - 0.1, 0.045, 0.36)
    bass_impact(S2)  # warning / FOMO slide
    whoosh(S3 - 0.08, 0.038, 0.3)
    thump(S3, 0.12, 60)
    whoosh(S4 - 0.05 if S4 < DUR else DUR - 0.2, 0.03, 0.28)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = np.tanh(bed / peak * 0.72) * 0.86
    fade_in = int(0.1 * sr)
    fade_out = int(0.4 * sr)
    bed[:fade_in] *= np.linspace(0, 1, fade_in)
    bed[-fade_out:] *= np.linspace(1, 0, fade_out)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 28000)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    bg = grade(
        cover_window(scalp, zoom=1.58, focus_x=0.52, focus_y=0.29),
        contrast=1.3,
        bright=0.84,
    )
    canvas = dark_wash(bg, 50, 215)
    canvas = draw_sparkles(canvas, 1.2, density=10, seed=77)
    series_badge(canvas)
    chip(
        canvas,
        int(H * 0.48),
        ["אזהרה לפני שאתם קונים", "מינוקסידיל:"],
        size=42,
        fill=AMBER,
        accent=AMBER,
        outline_w=3,
        hero=True,
    )
    chip(
        canvas,
        int(H * 0.66),
        ["הוא לא מחזיר שיער", "שכבר מת."],
        size=44,
        fill=WHITE,
        outline_w=2,
    )
    return canvas


def render() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = OUT / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir()

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, logo)
        im.save(frames / f"f_{i:05d}.png")
        if i % 60 == 0:
            print(f"  {i}/{N}")

    audio = OUT / "audio.wav"
    make_audio(audio)

    mp4 = OUT / "MinoxShop_truth_v1_18s.mp4"
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(FPS),
        "-i",
        str(frames / f"f_%05d.png"),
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
        "-shortest",
        "-movflags",
        "+faststart",
        str(mp4),
    ]
    subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cover = make_cover_still(scalp)
    cover_path = OUT / "MinoxShop_truth_v1_COVER.jpg"
    cover.save(cover_path, quality=95, optimize=True)

    ART.mkdir(parents=True, exist_ok=True)
    ship = ROOT / "reels" / "minox-truth-v1"
    for src, name in (
        (mp4, "MinoxShop_truth_v1_18s.mp4"),
        (cover_path, "MinoxShop_truth_v1_COVER.jpg"),
    ):
        shutil.copy2(src, ship / name)
        shutil.copy2(src, ART / f"DOWNLOAD_{name}")

    cover.save(ART / "truth_v1_fomo_cover.jpg", quality=95)
    for label, sec in (
        ("hook", 1.2),
        ("mech", 3.8),
        ("fomo", 7.0),
        ("poll", 11.0),
        ("cta", 14.5),
    ):
        frame_at(int(sec * FPS), scalp, logo).save(ART / f"truth_v1_fomo_{label}.jpg", quality=92)

    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
