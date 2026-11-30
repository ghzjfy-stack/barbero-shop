#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס | פרק 1 (variety cut).

~13s · 1080×1920 · Hebrew RTL · open typography.
Five distinct non-product BGs + Ken Burns · no Member's Mark bottles.
"""

from __future__ import annotations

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

GOLD = (255, 214, 90)
WHITE = (250, 248, 242)
MUTED = (205, 208, 216)
AMBER = (255, 170, 70)
RED_WARN = (255, 95, 95)

S1 = 2.5   # hook
S2 = 5.5   # mechanism
S3 = 8.5   # FOMO
S4 = 11.0  # poll
# → DUR teaser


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


def poll_option(
    canvas: Image.Image,
    y: int,
    num: str,
    label: str,
    *,
    opacity: float = 1.0,
) -> None:
    if opacity <= 0.02:
        return
    f_num = font(46, True)
    f_lab = font(40, True)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    left = f"{num} ="
    tw_n, _ = measure(left, f_num)
    tw_l, _ = measure(label, f_lab)
    gap = 14
    total = tw_n + gap + tw_l
    x0 = (W - total) // 2
    for dx, dy, a in ((0, 5, int(180 * opacity)), (0, 4, int(220 * opacity))):
        d.text((x0 + dx, y + dy), left, font=f_num, fill=(0, 0, 0, a))
        d.text((x0 + tw_n + gap + dx, y + dy + 2), label, font=f_lab, fill=(0, 0, 0, a))
    d.text((x0, y), left, font=f_num, fill=(*GOLD, int(255 * opacity)))
    d.text((x0 + tw_n + gap, y + 2), label, font=f_lab, fill=(*WHITE, int(255 * opacity)))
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


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.46) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((92, 92), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 124, H - 164), mark)
    return base.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 0.7) -> Image.Image:
    rng = np.random.default_rng(i * 11 + 5)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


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

    # Five distinct non-product plates — never reuse consecutively
    if t < S1:
        # crown / thinning scalp
        bg = grade(
            ken_burns(scalp, t, 0.0, S1, z0=1.38, z1=1.70, fx0=0.48, fx1=0.56, fy0=0.30, fy1=0.24),
            contrast=1.28,
            bright=0.84,
        )
        canvas = dark_wash(bg, 48, 208)
    elif t < S2:
        # salon shampoo / foam hands
        bg = grade(
            ken_burns(foam, t, S1, S2, z0=1.12, z1=1.34, fx0=0.46, fx1=0.54, fy0=0.44, fy1=0.36),
            contrast=1.20,
            bright=0.68,
            color=0.94,
        )
        canvas = dark_wash(bg, 85, 225)
    elif t < S3:
        # clipper over thinning crown — FOMO urgency (NO product bottles)
        bg = grade(
            ken_burns(clipper, t, S2, S3, z0=1.15, z1=1.42, fx0=0.50, fx1=0.46, fy0=0.36, fy1=0.28),
            contrast=1.26,
            bright=0.74,
            color=0.96,
        )
        canvas = dark_wash(bg, 72, 218)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.rectangle((0, 0, W, H), outline=(255, 100, 50, 38), width=12)
        glow = glow.filter(ImageFilter.GaussianBlur(11))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")
    elif t < S4:
        # barber temple / grooming close-up
        bg = grade(
            ken_burns(temple, t, S3, S4, z0=1.08, z1=1.28, fx0=0.52, fx1=0.44, fy0=0.42, fy1=0.34),
            contrast=1.18,
            bright=0.66,
            color=0.95,
        )
        canvas = dark_wash(bg, 78, 222)
    else:
        # woman hands in hair — distinct closing visual
        bg = grade(
            ken_burns(hands, t, S4, DUR, z0=1.10, z1=1.30, fx0=0.48, fx1=0.54, fy0=0.36, fy1=0.28),
            contrast=1.16,
            bright=0.62,
            color=0.90,
        )
        canvas = dark_wash(bg, 88, 228)

    canvas = soft_grain(canvas, i, amount=0.7)
    series_badge(canvas, opacity=1.0 if t > 0.08 else ease_out(t / 0.08))

    if t < S1:
        op = ease_out(min(1.0, t / 0.2))
        overlay_text(
            canvas,
            int(H * 0.42),
            ["אם המפרצים או הדילול", "כבר התחילו —"],
            size=44,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
        overlay_text(
            canvas,
            int(H * 0.60),
            ["אזהרה: מינוקסידיל", "לא מחזיר שיער שמת."],
            size=44,
            fill=AMBER,
            opacity=op,
            line_gap=16,
            shadow=5,
            highlight_line=0,
            highlight_fill=RED_WARN,
        )
    elif t < S2:
        op = ease_out(min(1.0, (t - S1) / 0.18))
        overlay_text(
            canvas,
            int(H * 0.40),
            ["מה הוא כן עושה?"],
            size=54,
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
            int(H * 0.38),
            ["ברגע שהזקיק מת סופית —", "אין דרך להחזיר אותו."],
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
            ["ככל שמחכים,", "חלון הזמן נסגר."],
            size=44,
            fill=AMBER,
            opacity=op,
            line_gap=16,
            shadow=5,
            highlight_line=1,
            highlight_fill=AMBER,
        )
    elif t < S4:
        op = ease_out(min(1.0, (t - S3) / 0.16))
        overlay_text(
            canvas,
            int(H * 0.32),
            ["איפה זה תופס אותך?", "כתוב בתגובה:"],
            size=44,
            fill=GOLD,
            opacity=op,
            line_gap=16,
            shadow=5,
        )
        u = max(0.0, t - S3)
        poll_option(canvas, int(H * 0.50), "1", "מפרצים / דילול", opacity=op * ease_out(min(1.0, u / 0.2)))
        poll_option(canvas, int(H * 0.58), "2", "זקן דליל", opacity=op * ease_out(min(1.0, max(0.0, u - 0.12) / 0.2)))
        poll_option(canvas, int(H * 0.66), "3", "נשירה לנשים", opacity=op * ease_out(min(1.0, max(0.0, u - 0.24) / 0.2)))
    else:
        op = ease_out(min(1.0, (t - S4) / 0.16))
        overlay_text(
            canvas,
            int(H * 0.40),
            ["פרק 2 בקרוב:", "הטעות שגורמת ל-80%", "להפסיק באמצע."],
            size=42,
            fill=WHITE,
            opacity=op,
            line_gap=16,
            shadow=5,
            highlight_line=0,
            highlight_fill=GOLD,
        )
        overlay_text(
            canvas,
            int(H * 0.66),
            ["לייק ושמירה אם זה פגע בול."],
            size=38,
            fill=AMBER,
            opacity=op,
            line_gap=12,
            shadow=5,
        )

    if t >= S2:
        canvas = logo_mark(canvas, logo, opacity=min(0.46, (t - S2) / 0.9 * 0.46))

    return canvas


def make_audio(path: Path) -> None:
    """Subtle dark tension bed + one clean warning hit — no raw thuds."""
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(91)
    t = np.arange(n) / sr

    # Soft evolving pad (music-like, low volume)
    pad = (
        0.010 * np.sin(2 * np.pi * (46 + 0.6 * np.sin(2 * np.pi * 0.05 * t)) * t)
        + 0.007 * np.sin(2 * np.pi * (69 + 0.5 * np.sin(2 * np.pi * 0.08 * t + 0.7)) * t + 0.5)
        + 0.005 * np.sin(2 * np.pi * 92 * t + 1.2)
        + 0.0035 * np.sin(2 * np.pi * 138 * t + 0.4)
        + 0.0025 * np.sin(2 * np.pi * 184 * t + 1.8)
    )
    # gentle high shimmer layer
    shimmer = 0.0018 * np.sin(2 * np.pi * 420 * t + 0.2 * np.sin(2 * np.pi * 0.15 * t))
    air = np.convolve(rng.standard_normal(n), np.ones(1800) / 1800, mode="same") * 0.003
    # slow cinematic swell (not a pulse)
    swell = 0.70 + 0.30 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.055 * t - 0.6))
    bed = (pad + shimmer + air) * swell

    def soft_tick(at: float, amp: float = 0.035) -> None:
        """Light transition tick — not a thud."""
        i0 = int(at * sr)
        length = min(int(0.055 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        tick = np.sin(2 * np.pi * 1280 * tt) * np.exp(-85 * tt)
        soft = np.sin(2 * np.pi * 240 * tt) * np.exp(-40 * tt) * 0.35
        bed[i0 : i0 + length] += amp * (tick + soft)

    def warn_hit(at: float) -> None:
        """Clean accent on warning line only."""
        i0 = int(at * sr)
        length = min(int(0.18 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        glass = np.sin(2 * np.pi * 1560 * tt) * np.exp(-55 * tt)
        tone = np.sin(2 * np.pi * 210 * tt) * np.exp(-14 * tt) * 0.55
        bed[i0 : i0 + length] += 0.07 * (glass + tone)

    soft_tick(0.06, 0.028)
    soft_tick(S1, 0.032)
    soft_tick(S2, 0.030)
    warn_hit(S2 + 0.08)  # FOMO warning accent
    soft_tick(S3, 0.030)
    soft_tick(S4, 0.028)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = bed / peak * 0.48  # keep low under visuals
    fade_in = int(0.12 * sr)
    fade_out = int(0.45 * sr)
    bed[:fade_in] *= np.linspace(0, 1, fade_in)
    bed[-fade_out:] *= np.linspace(1, 0, fade_out)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 26000)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    bg = grade(
        cover_window(scalp, zoom=1.55, focus_x=0.52, focus_y=0.28),
        contrast=1.28,
        bright=0.84,
    )
    canvas = dark_wash(bg, 50, 210)
    series_badge(canvas)
    overlay_text(
        canvas,
        int(H * 0.42),
        ["אם המפרצים או הדילול", "כבר התחילו —"],
        size=44,
        fill=WHITE,
        line_gap=16,
        shadow=5,
    )
    overlay_text(
        canvas,
        int(H * 0.60),
        ["אזהרה: מינוקסידיל", "לא מחזיר שיער שמת."],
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

    cover.save(ART / "truth_v1_variety_cover.jpg", quality=95)
    for label, sec in (
        ("hook", 1.1),
        ("mech", 3.8),
        ("fomo", 6.8),
        ("poll", 9.5),
        ("teaser", 12.0),
    ):
        frame_at(int(sec * FPS), scalp, foam, clipper, temple, hands, logo).save(
            ART / f"truth_v1_variety_{label}.jpg", quality=92
        )

    shutil.rmtree(frames, ignore_errors=True)
    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
