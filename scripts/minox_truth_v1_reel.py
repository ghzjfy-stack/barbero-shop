#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס | פרק 1 (story teaser cut).

~15s · 1080×1920 · Hebrew RTL · continuous narrative feel.
Open typography over dark-graded BGs · soft tension ambient · no product bottles.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 15.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-truth-v1" / "out"
ART = Path("/opt/cursor/artifacts")

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

GOLD = (255, 214, 90)
WHITE = (250, 248, 242)
MUTED = (210, 212, 220)
AMBER = (255, 170, 70)
RED_WARN = (255, 95, 95)

# Story beats (~15s)
S1 = 3.2   # hook & fear
S2 = 6.7   # mechanism
S3 = 10.2  # urgency / FOMO
S4 = 13.0  # cliffhanger ep.2
# → DUR engagement

# LRM/RLM keep "80%" from bidi-flipping next to Hebrew
PCT80 = "\u200e80%\u200f"
CLIFF_L1 = f"בפרק 2: הטעות שגורמת ל{PCT80} להפסיק"


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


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
    span = max(0.001, t1 - t0)
    u = ease_in_out(max(0.0, min(1.0, (t - t0) / span)))
    z = z0 + (z1 - z0) * u
    fx = fx0 + (fx1 - fx0) * u
    fy = fy0 + (fy1 - fy0) * u
    return cover_window(im, zoom=z, focus_x=fx, focus_y=fy)


def grade(im: Image.Image, contrast: float = 1.14, bright: float = 0.9, color: float = 1.05) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright)


def dark_wash(bg: Image.Image, top_a: int = 60, bot_a: int = 200) -> Image.Image:
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    split = int(H * 0.36)
    for y in range(H):
        if y < split:
            a = int(top_a * (y / max(1, split)) ** 0.85)
        else:
            u = (y - split) / max(1, H - split)
            a = int(top_a + (bot_a - top_a) * (u ** 0.78))
        wd.line((0, y, W, y), fill=(0, 0, 0, a))
    return Image.alpha_composite(bg.convert("RGBA"), wash).convert("RGB")


def overlay_text(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int = 46,
    fill=WHITE,
    opacity: float = 1.0,
    line_gap: int = 14,
    shadow: int = 4,
    highlight_line: int | None = None,
    highlight_fill=AMBER,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(size, True)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    line_h = measure("מג", fnt)[1] + line_gap
    for i, ln in enumerate(lines):
        tw, _ = measure(ln, fnt)
        x = (W - tw) // 2
        yy = y + i * line_h
        col = highlight_fill if highlight_line == i else fill
        for dx, dy, a in (
            (0, shadow + 1, int(170 * opacity)),
            (0, shadow, int(210 * opacity)),
            (1, shadow + 2, int(95 * opacity)),
            (-1, shadow + 1, int(75 * opacity)),
        ):
            d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, a))
        d.text((x, yy), ln, font=fnt, fill=(*col, int(255 * opacity)))
    canvas.paste(layer, (0, 0), layer)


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


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.44) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((88, 88), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 120, H - 158), mark)
    return base.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 0.65) -> Image.Image:
    rng = np.random.default_rng(i * 11 + 5)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def beat_opacity(t: float, t0: float, t1: float, fade: float = 0.35) -> float:
    """Soft in/out so beats feel continuous, not hard-cut slides."""
    if t < t0 or t >= t1:
        return 0.0
    inn = ease_out(min(1.0, (t - t0) / fade))
    out = ease_out(min(1.0, (t1 - t) / (fade * 0.85)))
    return min(inn, out)


def plate(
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
    contrast: float,
    bright: float,
    color: float = 1.0,
    wash: tuple[int, int] = (60, 210),
) -> Image.Image:
    bg = grade(
        ken_burns(im, t, t0, t1, z0=z0, z1=z1, fx0=fx0, fx1=fx1, fy0=fy0, fy1=fy1),
        contrast=contrast,
        bright=bright,
        color=color,
    )
    return dark_wash(bg, wash[0], wash[1])


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a, b, u)


def frame_at(
    i: int,
    scalp: Image.Image,
    foam: Image.Image,
    clipper: Image.Image,
    temple: Image.Image,
    hands: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    t = i / FPS
    xfade = 0.45  # soft visual dissolve between story beats

    p1 = plate(
        scalp, t, 0.0, S1 + xfade,
        z0=1.36, z1=1.68, fx0=0.48, fx1=0.55, fy0=0.30, fy1=0.24,
        contrast=1.26, bright=0.84, wash=(50, 210),
    )
    p2 = plate(
        foam, t, S1 - xfade, S2 + xfade,
        z0=1.10, z1=1.32, fx0=0.46, fx1=0.54, fy0=0.44, fy1=0.36,
        contrast=1.18, bright=0.66, color=0.94, wash=(88, 226),
    )
    p3 = plate(
        clipper, t, S2 - xfade, S3 + xfade,
        z0=1.12, z1=1.40, fx0=0.50, fx1=0.45, fy0=0.36, fy1=0.28,
        contrast=1.24, bright=0.74, color=0.96, wash=(74, 218),
    )
    p4 = plate(
        temple, t, S3 - xfade, S4 + xfade,
        z0=1.08, z1=1.26, fx0=0.52, fx1=0.44, fy0=0.42, fy1=0.34,
        contrast=1.16, bright=0.64, color=0.95, wash=(82, 224),
    )
    p5 = plate(
        hands, t, S4 - xfade, DUR + 0.1,
        z0=1.08, z1=1.28, fx0=0.48, fx1=0.54, fy0=0.36, fy1=0.28,
        contrast=1.14, bright=0.60, color=0.90, wash=(92, 230),
    )

    if t < S1:
        u = ease_in_out((t - (S1 - xfade)) / xfade) if t > S1 - xfade else 0.0
        canvas = crossfade(p1, p2, u)
    elif t < S2:
        u = ease_in_out((t - (S2 - xfade)) / xfade) if t > S2 - xfade else 0.0
        canvas = crossfade(p2, p3, u)
    elif t < S3:
        u = ease_in_out((t - (S3 - xfade)) / xfade) if t > S3 - xfade else 0.0
        canvas = crossfade(p3, p4, u)
        # subtle amber edge during urgency
        if t < S3 - 0.1:
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            a = int(36 * beat_opacity(t, S2, S3, 0.5))
            gd.rectangle((0, 0, W, H), outline=(255, 105, 55, a), width=12)
            glow = glow.filter(ImageFilter.GaussianBlur(12))
            canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
    elif t < S4:
        u = ease_in_out((t - (S4 - xfade)) / xfade) if t > S4 - xfade else 0.0
        canvas = crossfade(p4, p5, u)
    else:
        canvas = p5

    canvas = soft_grain(canvas, i, amount=0.6)
    series_badge(canvas, opacity=1.0 if t > 0.1 else ease_out(t / 0.1))

    # Narrative text — staggered second line for story cadence
    if t < S1:
        op = beat_opacity(t, 0.0, S1, 0.4)
        op2 = beat_opacity(t, 0.55, S1, 0.35) * op
        overlay_text(
            canvas,
            int(H * 0.42),
            ["אם המפרצים או הדילול", "התחילו —"],
            size=44,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.60),
            ["מינוקסידיל לא מחזיר", "שיער שמת."],
            size=44,
            fill=AMBER,
            opacity=op2,
            line_gap=16,
            shadow=5,
            highlight_line=0,
            highlight_fill=RED_WARN,
        )
    elif t < S2:
        op = beat_opacity(t, S1, S2, 0.4)
        op2 = beat_opacity(t, S1 + 0.55, S2, 0.35) * max(op, 0.4)
        overlay_text(
            canvas,
            int(H * 0.40),
            ["הוא מעיר רק זקיקים", "שעוד חיים"],
            size=46,
            fill=GOLD,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.58),
            ["ומשפר זרימת דם לקרקפת."],
            size=42,
            fill=WHITE,
            opacity=op2,
            line_gap=14,
            shadow=5,
        )
    elif t < S3:
        op = beat_opacity(t, S2, S3, 0.4)
        op2 = beat_opacity(t, S2 + 0.55, S3, 0.35) * max(op, 0.4)
        overlay_text(
            canvas,
            int(H * 0.38),
            ["ברגע שהזקיק מת סופית —", "אין דרך חזרה."],
            size=42,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
            highlight_line=0,
            highlight_fill=RED_WARN,
        )
        overlay_text(
            canvas,
            int(H * 0.58),
            ["כל חודש של דחייה", "סוגר עוד דלת."],
            size=44,
            fill=AMBER,
            opacity=op2,
            line_gap=16,
            shadow=5,
            highlight_line=1,
            highlight_fill=AMBER,
        )
    elif t < S4:
        op = beat_opacity(t, S3, S4, 0.38)
        op2 = beat_opacity(t, S3 + 0.5, S4, 0.35) * max(op, 0.4)
        overlay_text(
            canvas,
            int(H * 0.40),
            [CLIFF_L1],
            size=38,
            fill=GOLD,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        # wrap if needed — second thought line
        overlay_text(
            canvas,
            int(H * 0.52),
            ["דווקא רגע לפני", "שהתוצאות מתחילות."],
            size=42,
            fill=WHITE,
            opacity=op2,
            line_gap=16,
            shadow=5,
        )
    else:
        op = beat_opacity(t, S4, DUR, 0.35)
        op2 = beat_opacity(t, S4 + 0.45, DUR, 0.3) * max(op, 0.4)
        overlay_text(
            canvas,
            int(H * 0.40),
            ["איפה זה תופס אותך?"],
            size=44,
            fill=GOLD,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.50),
            ["1 מפרצים | 2 זקן | 3 נשירה"],
            size=38,
            fill=WHITE,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.66),
            ["לייק ושמירה לפרק הבא."],
            size=40,
            fill=AMBER,
            opacity=op2,
            line_gap=12,
            shadow=5,
        )

    if t >= S2 - 0.2:
        canvas = logo_mark(canvas, logo, opacity=min(0.44, max(0.0, (t - (S2 - 0.2)) / 1.0) * 0.44))

    return canvas


def make_audio(path: Path) -> None:
    """Smooth dark ambient/tension bed — soft transitions, no metronome ticks."""
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(103)
    t = np.arange(n) / sr

    # Multi-voice pad that drifts slowly (story underscore)
    pad = (
        0.009 * np.sin(2 * np.pi * (44 + 0.45 * np.sin(2 * np.pi * 0.04 * t)) * t)
        + 0.0065 * np.sin(2 * np.pi * (66 + 0.35 * np.sin(2 * np.pi * 0.06 * t + 0.8)) * t + 0.4)
        + 0.0045 * np.sin(2 * np.pi * 88 * t + 1.1)
        + 0.003 * np.sin(2 * np.pi * 132 * t + 0.6)
        + 0.0022 * np.sin(2 * np.pi * 176 * t + 1.7)
        + 0.0014 * np.sin(2 * np.pi * 264 * t + 0.3)
    )
    # very quiet air
    air = np.convolve(rng.standard_normal(n), np.ones(2200) / 2200, mode="same") * 0.0025
    # cinematic swell arcs across story — not a pulse
    swell = (
        0.62
        + 0.22 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.045 * t - 0.5))
        + 0.16 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.09 * t + 1.2))
    )
    bed = (pad + air) * swell

    def soft_swell(at: float, amp: float = 0.028, length_s: float = 0.55) -> None:
        """Gentle transition lift — no click/tick."""
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = np.sin(np.pi * tt / length_s) ** 1.4
        tone = np.sin(2 * np.pi * 180 * tt) * 0.55 + np.sin(2 * np.pi * 270 * tt) * 0.25
        bed[i0 : i0 + length] += amp * tone * env

    def warn_lift(at: float) -> None:
        i0 = int(at * sr)
        length = min(int(0.7 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = np.sin(np.pi * np.clip(tt / 0.7, 0, 1)) ** 1.2
        tone = np.sin(2 * np.pi * 195 * tt) * np.exp(-2.2 * tt)
        glass = np.sin(2 * np.pi * 980 * tt) * np.exp(-18 * tt) * 0.25
        bed[i0 : i0 + length] += 0.045 * (tone + glass) * (0.35 + 0.65 * env)

    soft_swell(0.15, 0.022, 0.7)
    soft_swell(S1, 0.024, 0.6)
    soft_swell(S2, 0.022, 0.55)
    warn_lift(S2 + 0.15)
    soft_swell(S3, 0.023, 0.6)
    soft_swell(S4, 0.022, 0.55)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = bed / peak * 0.42
    fade_in = int(0.2 * sr)
    fade_out = int(0.55 * sr)
    bed[:fade_in] *= np.linspace(0, 1, fade_in)
    bed[-fade_out:] *= np.linspace(1, 0, fade_out)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 25500)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    bg = grade(
        cover_window(scalp, zoom=1.55, focus_x=0.52, focus_y=0.28),
        contrast=1.26,
        bright=0.84,
    )
    canvas = dark_wash(bg, 50, 210)
    series_badge(canvas)
    overlay_text(
        canvas,
        int(H * 0.42),
        ["אם המפרצים או הדילול", "התחילו —"],
        size=44,
        fill=WHITE,
        line_gap=16,
        shadow=5,
    )
    overlay_text(
        canvas,
        int(H * 0.60),
        ["מינוקסידיל לא מחזיר", "שיער שמת."],
        size=44,
        fill=AMBER,
        line_gap=16,
        shadow=5,
        highlight_line=0,
        highlight_fill=RED_WARN,
    )
    return canvas


def render() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = OUT / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir()

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    foam = Image.open(ASSETS / "foam_hands.jpg").convert("RGB")
    clipper = Image.open(ASSETS / "clipper_crown.jpg").convert("RGB")
    temple = Image.open(ASSETS / "barber_temple.jpg").convert("RGB")
    hands = Image.open(ASSETS / "hands_hair.jpg").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, foam, clipper, temple, hands, logo)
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
    shutil.copy2(mp4, ship / "video_1.mp4")
    shutil.copy2(mp4, ART / "DOWNLOAD_video_1.mp4")

    cover.save(ART / "truth_v1_story_cover.jpg", quality=95)
    for label, sec in (
        ("hook", 1.4),
        ("mech", 4.8),
        ("fomo", 8.2),
        ("cliff", 11.4),
        ("engage", 14.0),
    ):
        frame_at(int(sec * FPS), scalp, foam, clipper, temple, hands, logo).save(
            ART / f"truth_v1_story_{label}.jpg", quality=92
        )

    shutil.rmtree(frames, ignore_errors=True)
    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
