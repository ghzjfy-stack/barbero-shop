#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס | פרק 1 (tight polish cut).

~13s · 1080×1920 · Hebrew RTL · open typography · Ken Burns.
Education + FOMO + short poll + ep.2 teaser. No product ad.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 13.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-truth-v1" / "out"
ART = Path("/opt/cursor/artifacts")

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

NAVY = (10, 14, 22)
GOLD = (255, 214, 90)
WHITE = (250, 248, 242)
MUTED = (200, 204, 214)
AMBER = (255, 170, 70)
RED_WARN = (255, 95, 95)

# Brisk beats → ~13s total
S1 = 2.4   # hook
S2 = 4.8   # mechanism
S3 = 7.5   # FOMO
S4 = 11.0  # poll (~3.5s)
# → DUR teaser (~2s)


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


def dark_wash(bg: Image.Image, top_a: int = 60, bot_a: int = 200) -> Image.Image:
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    split = int(H * 0.38)
    for y in range(H):
        if y < split:
            a = int(top_a * (y / max(1, split)) ** 0.9)
        else:
            u = (y - split) / max(1, H - split)
            a = int(top_a + (bot_a - top_a) * (u ** 0.8))
        wd.line((0, y, W, y), fill=(0, 0, 0, a))
    return Image.alpha_composite(bg.convert("RGBA"), wash).convert("RGB")


def dark_gradient(t: float = 0.0) -> Image.Image:
    """Clean dark gradient with soft center drift — no starfield."""
    img = Image.new("RGB", (W, H), NAVY)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(H):
        # warmer charcoal toward mid, deeper at edges
        mid = abs(y / H - 0.42)
        a = int(40 + 95 * (mid ** 1.1) + 55 * (y / H) ** 1.4)
        d.line((0, y, W, y), fill=(0, 0, 0, min(210, a)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx = int(W * (0.50 + 0.025 * math.sin(t * 0.55)))
    cy = int(H * (0.38 + 0.02 * math.cos(t * 0.45)))
    for r, a, col in (
        (520, 48, (36, 48, 64)),
        (340, 62, (42, 56, 72)),
        (180, 78, (50, 62, 78)),
    ):
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*col, a))
    glow = glow.filter(ImageFilter.GaussianBlur(58))
    out = Image.alpha_composite(img.convert("RGBA"), ov)
    out = Image.alpha_composite(out, glow)
    return out.convert("RGB")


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
    """Crisp bold Hebrew directly on frame — drop shadow only, no box."""
    if opacity <= 0.02:
        return
    fnt = font(size, True)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    line_h = measure("מג", fnt)[1] + line_gap
    for i, ln in enumerate(lines):
        tw, th = measure(ln, fnt)
        x = (W - tw) // 2
        yy = y + i * line_h
        col = highlight_fill if highlight_line == i else fill
        # soft multi-pass shadow for readable RTL on photo
        for dx, dy, a in (
            (0, shadow + 1, int(160 * opacity)),
            (0, shadow, int(200 * opacity)),
            (1, shadow + 2, int(90 * opacity)),
            (-1, shadow + 1, int(70 * opacity)),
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


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.48) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((96, 96), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 128, H - 168), mark)
    return base.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 0.9) -> Image.Image:
    rng = np.random.default_rng(i * 11 + 5)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def frame_at(
    i: int,
    scalp: Image.Image,
    foam: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    t = i / FPS

    if t < S1:
        bg = grade(
            ken_burns(scalp, t, 0.0, S1, z0=1.42, z1=1.68, fx0=0.50, fx1=0.54, fy0=0.28, fy1=0.32),
            contrast=1.26,
            bright=0.86,
        )
        canvas = dark_wash(bg, 50, 205)
    elif t < S2:
        # Dark-graded foam/grooming visual — hair care, not starfield
        bg = grade(
            ken_burns(foam, t, S1, S2, z0=1.15, z1=1.32, fx0=0.48, fx1=0.52, fy0=0.42, fy1=0.38),
            contrast=1.18,
            bright=0.62,
            color=0.92,
        )
        canvas = dark_wash(bg, 90, 230)
        # soft navy gradient wash for readability
        canvas = Image.blend(canvas, dark_gradient(t), 0.35)
    elif t < S3:
        bg = grade(
            ken_burns(scalp, t, S2, S3, z0=1.62, z1=1.92, fx0=0.48, fx1=0.55, fy0=0.26, fy1=0.22),
            contrast=1.30,
            bright=0.80,
        )
        canvas = dark_wash(bg, 65, 215)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.rectangle((0, 0, W, H), outline=(255, 110, 55, 40), width=14)
        glow = glow.filter(ImageFilter.GaussianBlur(12))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
    elif t < S4:
        canvas = dark_gradient(t)
        ghost = grade(
            ken_burns(scalp, t, S3, S4, z0=1.55, z1=1.68, fx0=0.5, fx1=0.52, fy0=0.30, fy1=0.28),
            bright=0.45,
        )
        canvas = Image.blend(canvas, dark_wash(ghost, 100, 220), 0.28)
    else:
        canvas = dark_gradient(t)
        ghost = grade(
            ken_burns(foam, t, S4, DUR, z0=1.20, z1=1.30, fx0=0.5, fx1=0.48, fy0=0.40, fy1=0.36),
            bright=0.50,
            color=0.9,
        )
        canvas = Image.blend(canvas, dark_wash(ghost, 110, 235), 0.22)

    canvas = soft_grain(canvas, i, amount=0.85)
    series_badge(canvas, opacity=1.0 if t > 0.08 else ease_out(t / 0.08))

    if t < S1:
        op = ease_out(min(1.0, t / 0.2))
        overlay_text(
            canvas,
            int(H * 0.46),
            ["אזהרה לפני שאתם קונים", "מינוקסידיל:"],
            size=46,
            fill=AMBER,
            opacity=op,
            line_gap=18,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.62),
            ["הוא לא מחזיר שיער", "שכבר מת."],
            size=48,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
    elif t < S2:
        op = ease_out(min(1.0, (t - S1) / 0.18))
        overlay_text(
            canvas,
            int(H * 0.40),
            ["אז מה הוא כן עושה?"],
            size=52,
            fill=GOLD,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.54),
            ["מעיר זקיקים רדומים", "ומשפר זרימת דם לקרקפת."],
            size=42,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
    elif t < S3:
        op = ease_out(min(1.0, (t - S2) / 0.18))
        overlay_text(
            canvas,
            int(H * 0.40),
            ["ברגע שהזקיק מת סופית", "שום חומר בעולם לא יציל אותו."],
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
            int(H * 0.60),
            ["ככל שמחכים,", "חלון ההזדמנויות נסגר."],
            size=42,
            fill=AMBER,
            opacity=op,
            line_gap=16,
            shadow=5,
            highlight_line=1,
            highlight_fill=AMBER,
        )
    elif t < S4:
        op = ease_out(min(1.0, (t - S3) / 0.18))
        overlay_text(
            canvas,
            int(H * 0.36),
            ["איפה אצלך?"],
            size=56,
            fill=GOLD,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.48),
            ["1 = קרחת / דילול", "2 = זקן דליל", "3 = נשירה לנשים"],
            size=42,
            fill=WHITE,
            opacity=op,
            line_gap=20,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.72),
            ["כתבו מספר בתגובות"],
            size=36,
            fill=MUTED,
            opacity=op * 0.95,
            line_gap=12,
            shadow=4,
        )
    else:
        op = ease_out(min(1.0, (t - S4) / 0.18))
        overlay_text(
            canvas,
            int(H * 0.44),
            ["פרק 2 בקרוב:"],
            size=40,
            fill=GOLD,
            opacity=op,
            line_gap=14,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.54),
            ["הטעות שגורמת ל-80%", "להפסיק באמצע."],
            size=44,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
        )

    if t >= S2:
        canvas = logo_mark(canvas, logo, opacity=min(0.48, (t - S2) / 1.0 * 0.48))

    return canvas


def make_audio(path: Path) -> None:
    """Clean low bed + light transition ticks — no rumble/breath noise."""
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(41)
    t = np.arange(n) / sr

    # Very quiet smoothed tone bed (no broadband rumble)
    bed = (
        0.012 * np.sin(2 * np.pi * 55 * t)
        + 0.007 * np.sin(2 * np.pi * 82 * t + 0.4)
        + 0.004 * np.sin(2 * np.pi * 110 * t + 1.1)
    )
    # tiny filtered hush — far quieter than before
    hush = rng.standard_normal(n)
    hush = np.convolve(hush, np.ones(900) / 900, mode="same") * 0.006
    bed = bed + hush

    def tick(at: float, amp: float = 0.055) -> None:
        i0 = int(at * sr)
        length = min(int(0.045 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        # soft click + short mid tick
        click = np.sin(2 * np.pi * 920 * tt) * np.exp(-55 * tt)
        soft = np.sin(2 * np.pi * 180 * tt) * np.exp(-28 * tt) * 0.55
        bed[i0 : i0 + length] += amp * (click + soft)

    def soft_thump(at: float, amp: float = 0.07) -> None:
        i0 = int(at * sr)
        length = min(int(0.16 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        hit = np.sin(2 * np.pi * 48 * np.exp(-8 * tt) * tt + 0.2) * np.exp(-9 * tt)
        bed[i0 : i0 + length] += amp * hit

    soft_thump(0.04, 0.06)
    tick(S1, 0.05)
    tick(S2, 0.055)
    soft_thump(S2 + 0.02, 0.09)  # FOMO emphasis, still clean
    tick(S3, 0.05)
    tick(S4, 0.048)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = bed / peak * 0.55
    fade_in = int(0.08 * sr)
    fade_out = int(0.35 * sr)
    bed[:fade_in] *= np.linspace(0, 1, fade_in)
    bed[-fade_out:] *= np.linspace(1, 0, fade_out)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 26000)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    bg = grade(
        cover_window(scalp, zoom=1.58, focus_x=0.52, focus_y=0.29),
        contrast=1.28,
        bright=0.86,
    )
    canvas = dark_wash(bg, 55, 210)
    series_badge(canvas)
    overlay_text(
        canvas,
        int(H * 0.46),
        ["אזהרה לפני שאתם קונים", "מינוקסידיל:"],
        size=46,
        fill=AMBER,
        line_gap=18,
        shadow=5,
    )
    overlay_text(
        canvas,
        int(H * 0.62),
        ["הוא לא מחזיר שיער", "שכבר מת."],
        size=48,
        fill=WHITE,
        line_gap=16,
        shadow=5,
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
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, foam, logo)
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
    # Convenience alias matching user naming
    shutil.copy2(mp4, ship / "video_1.mp4")
    shutil.copy2(mp4, ART / "DOWNLOAD_video_1.mp4")

    cover.save(ART / "truth_v1_tight_cover.jpg", quality=95)
    for label, sec in (
        ("hook", 1.0),
        ("mech", 3.4),
        ("fomo", 6.0),
        ("poll", 9.0),
        ("teaser", 12.0),
    ):
        frame_at(int(sec * FPS), scalp, foam, logo).save(ART / f"truth_v1_tight_{label}.jpg", quality=92)

    # cleanup heavy frames
    shutil.rmtree(frames, ignore_errors=True)

    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
