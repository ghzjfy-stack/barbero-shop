#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס | פרק 1 (wow / kinetic cut).

~15s · 1080×1920 · Hebrew RTL · cinematic story teaser.
Big type hierarchy, soft dissolves, punch motion — not a slide deck.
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

# Arimo covers Hebrew + Latin digits/punctuation (Noto Hebrew lacks 0-9/%/|)
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_FALLBACK = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

WHITE = (252, 250, 245)
OFF = (230, 228, 220)
AMBER = (255, 168, 64)
RED = (255, 88, 88)
GOLD = (255, 210, 88)

S1 = 3.2
S2 = 6.7
S3 = 10.2
S4 = 12.2  # final ~2.8s punch

# Stable RTL percent: LRI…PDI keeps 80% as an LTR island (no %80 / inverted dash).
# Hebrew maqaf (־) is the standard hyphen before digits: ל-80%.
PCT80 = "\u206880%\u2069"  # LRI + 80% + PDI
MAQAF = "\u05be"  # ־
RLM = "\u200f"
L80 = f"ל{MAQAF}{PCT80}"  # ל-80%


def rtl_end(text: str) -> str:
    """Keep trailing Western punctuation on the RTL end (left), not flipped to the start."""
    if not text:
        return text
    if text[-1] in ".:!?":
        return text[:-1] + RLM + text[-1]
    return text


CLIFF = rtl_end(f"בפרק 2: הטעות שגורמת {L80} להפסיק")
# Concise bottom hook — no orphan ASCII/maqaf hyphen that flips side
EP2_END = [
    rtl_end("פרק 2: איך לחזק נכון"),
    rtl_end(f"ומה הטעות של {PCT80} בהתחלה?"),
]


def _font_path(serif: bool = False) -> str:
    p = FONT_SERIF if serif else FONT_B
    return p if Path(p).exists() else FONT_FALLBACK


def font(size: int, *, serif: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(_font_path(serif), size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def pop(t: float) -> float:
    """Overshoot scale for kinetic type."""
    t = max(0.0, min(1.0, t))
    if t < 0.55:
        u = t / 0.55
        return 0.82 + 0.26 * ease_out(u)
    u = (t - 0.55) / 0.45
    return 1.08 - 0.08 * ease_out(u)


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
    return cover_window(
        im,
        zoom=z0 + (z1 - z0) * u,
        focus_x=fx0 + (fx1 - fx0) * u,
        focus_y=fy0 + (fy1 - fy0) * u,
    )


def grade(im: Image.Image, contrast: float = 1.2, bright: float = 0.86, color: float = 0.98) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright)


def cinematic_wash(bg: Image.Image, strength: float = 1.0) -> Image.Image:
    """Heavy film wash: top/bottom crush + center readable pocket."""
    base = bg.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for y in range(H):
        # letterbox crush
        edge = min(y / (H * 0.18), (H - 1 - y) / (H * 0.22), 1.0)
        a = int((210 - 145 * edge) * strength)
        # mid pocket slightly lighter for type
        mid = abs(y / H - 0.48)
        a = int(a + 35 * max(0.0, mid - 0.12) ** 1.2 * strength)
        d.line((0, y, W, y), fill=(0, 0, 0, min(230, a)))
    # soft side vignette
    side = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(side)
    for x in range(W):
        e = min(x / (W * 0.14), (W - 1 - x) / (W * 0.14), 1.0)
        a = int(70 * (1 - e) * strength)
        if a:
            sd.line((x, 0, x, H), fill=(0, 0, 0, a))
    out = Image.alpha_composite(base, wash)
    out = Image.alpha_composite(out, side)
    return out.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 1.1) -> Image.Image:
    rng = np.random.default_rng(i * 17 + 3)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def draw_lines(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int,
    fill,
    opacity: float,
    scale: float = 1.0,
    line_gap: int = 10,
    align: str = "center",  # center | leftish | rightish
    serif: bool = False,
    tracking_boost: bool = False,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(max(18, int(size * scale)), serif=serif)
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = (sizes[0][1] if sizes else size) + line_gap
    block_h = line_h * len(lines)
    block_w = max((w for w, _ in sizes), default=0) + 8

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        tw, th = sizes[i]
        if align == "leftish":
            x = int(W * 0.10)
        elif align == "rightish":
            x = int(W * 0.90 - tw)
        else:
            x = (W - tw) // 2
        yy = y + i * line_h
        # deep multi-pass shadow (readable without boxes)
        for dx, dy, a in (
            (0, 6, int(150 * opacity)),
            (0, 4, int(190 * opacity)),
            (2, 7, int(80 * opacity)),
            (-2, 5, int(70 * opacity)),
        ):
            d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, a))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
        if tracking_boost and i == 0:
            # thin underline accent under first punch line
            uy = yy + th + 10
            pad = 18
            d.rounded_rectangle(
                (x + tw // 2 - 28, uy, x + tw // 2 + 28, uy + 4),
                radius=2,
                fill=(*AMBER, int(200 * opacity)),
            )

    # optional kinetic scale around block center
    if abs(scale - 1.0) > 0.02:
        cx, cy = W // 2, y + block_h // 2
        # crop around text block and scale
        pad = 40
        box = (
            max(0, (W - block_w) // 2 - pad),
            max(0, y - pad),
            min(W, (W + block_w) // 2 + pad),
            min(H, y + block_h + pad),
        )
        # simpler: scale whole layer from center
        sw, sh = int(W * scale), int(H * scale)
        scaled = layer.resize((sw, sh), Image.Resampling.BILINEAR)
        ox = (W - sw) // 2
        oy = int((H - sh) // 2 - (scale - 1.0) * (cy - H / 2) * 0.15)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.paste(scaled, (ox, oy), scaled)
        layer = base

    canvas.paste(layer, (0, 0), layer)


def series_mark(canvas: Image.Image, opacity: float = 1.0) -> None:
    """Thin editorial eyebrow — not a yellow template pill."""
    if opacity < 0.05:
        return
    fnt = font(22)
    text = "האמת על מינוקס  |  פרק 1"
    tw, th = measure(text, fnt)
    x = (W - tw) // 2
    y = 96
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # soft dark plate behind tiny eyebrow only
    d.rounded_rectangle(
        (x - 18, y - 10, x + tw + 18, y + th + 10),
        radius=14,
        fill=(0, 0, 0, int(110 * opacity)),
    )
    d.text((x, y), text, font=fnt, fill=(*OFF, int(230 * opacity)))
    # gold hairline under
    d.rectangle(
        (x + tw // 2 - 22, y + th + 8, x + tw // 2 + 22, y + th + 10),
        fill=(*GOLD, int(200 * opacity)),
    )
    canvas.paste(layer, (0, 0), layer)


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.38) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((78, 78), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 112, H - 148), mark)
    return base.convert("RGB")


def beat_op(t: float, t0: float, t1: float, fade: float = 0.42) -> float:
    if t < t0 or t >= t1:
        return 0.0
    return min(ease_out(min(1.0, (t - t0) / fade)), ease_out(min(1.0, (t1 - t) / (fade * 0.9))))


def plate(im, t, t0, t1, **kb) -> Image.Image:
    g = kb.pop("grade", {})
    wash = kb.pop("wash", 1.0)
    bg = grade(ken_burns(im, t, t0, t1, **kb), **g)
    bg = bg.filter(ImageFilter.UnsharpMask(radius=1.2, percent=115, threshold=2))
    return cinematic_wash(bg, wash)


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a, b, u)


def flash_red(canvas: Image.Image, amount: float) -> Image.Image:
    if amount <= 0.02:
        return canvas
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), outline=(255, 70, 50, int(55 * amount)), width=16)
    ov = ov.filter(ImageFilter.GaussianBlur(14))
    edge = Image.new("RGBA", (W, H), (40, 0, 0, int(28 * amount)))
    out = Image.alpha_composite(canvas.convert("RGBA"), edge)
    out = Image.alpha_composite(out, ov)
    return out.convert("RGB")


def frame_at(i, scalp, foam, clipper, product, logo) -> Image.Image:
    t = i / FPS
    # Soft dissolves BETWEEN beats — but never bleed clipper into mechanism
    xfade = 0.40
    cut = 0.22  # short dissolve starting AT urgency, not before

    p1 = plate(
        scalp, t, 0.0, S1 + xfade,
        z0=1.45, z1=1.85, fx0=0.46, fx1=0.58, fy0=0.32, fy1=0.22,
        grade={"contrast": 1.38, "bright": 0.82, "color": 0.98}, wash=1.02,
    )
    # Foam holds through full mechanism sentence (until S2)
    p2 = plate(
        foam, t, S1 - xfade, S2 + cut,
        z0=1.14, z1=1.38, fx0=0.44, fx1=0.56, fy0=0.46, fy1=0.34,
        grade={"contrast": 1.28, "bright": 0.66, "color": 0.96}, wash=1.06,
    )
    # Clipper begins with urgency line — not during mechanism
    p3 = plate(
        clipper, t, S2, S3 + xfade,
        z0=1.18, z1=1.52, fx0=0.52, fx1=0.42, fy0=0.38, fy1=0.26,
        grade={"contrast": 1.36, "bright": 0.72, "color": 0.96}, wash=1.04,
    )
    # Product pack for Ep.2 cliff — treatment they quit too early
    p4 = plate(
        product, t, S3 - xfade, S4 + xfade,
        z0=1.08, z1=1.28, fx0=0.50, fx1=0.46, fy0=0.48, fy1=0.40,
        grade={"contrast": 1.30, "bright": 0.72, "color": 1.05}, wash=1.12,
    )
    # Male thinning scalp bookend for poll (not lifestyle woman shot)
    p5 = plate(
        scalp, t, S4 - xfade, DUR + 0.1,
        z0=1.55, z1=1.78, fx0=0.42, fx1=0.58, fy0=0.28, fy1=0.36,
        grade={"contrast": 1.32, "bright": 0.74, "color": 0.94}, wash=1.08,
    )

    if t < S1:
        u = ease_in_out((t - (S1 - xfade)) / xfade) if t > S1 - xfade else 0.0
        canvas = crossfade(p1, p2, u)
    elif t < S2:
        # Pure wash visual through end of mechanism copy
        canvas = p2
    elif t < S3:
        # Clipper lands with urgency; tiny dissolve after the cut point only
        u = ease_in_out((t - S2) / cut) if t < S2 + cut else 1.0
        canvas = crossfade(p2, p3, u)
        pulse = beat_op(t, S2, S3, 0.5)
        canvas = flash_red(canvas, pulse * 0.85)
    elif t < S4:
        u = ease_in_out((t - (S4 - xfade)) / xfade) if t > S4 - xfade else (
            ease_in_out((t - S3) / xfade) if t < S3 + xfade else 0.0
        )
        if t < S3 + xfade:
            canvas = crossfade(p3, p4, ease_in_out((t - S3) / xfade))
        elif t > S4 - xfade:
            canvas = crossfade(p4, p5, ease_in_out((t - (S4 - xfade)) / xfade))
        else:
            canvas = p4
    else:
        canvas = p5

    canvas = soft_grain(canvas, i, amount=1.05)
    series_mark(canvas, opacity=0.92 if t > 0.12 else ease_out(t / 0.12))

    # —— kinetic story type ——
    if t < S1:
        # Pattern-interrupt hook: line1 @0.0s, highlighted line2 @~0.6s
        o1 = beat_op(t, 0.0, S1, 0.22)
        o2 = beat_op(t, 0.6, S1, 0.28)
        sc = pop(min(1.0, t / 0.35))
        draw_lines(
            canvas, int(H * 0.40),
            ["רוב האנשים קונים", "מינוקסידיל"],
            size=50, fill=WHITE, opacity=o1, scale=sc, line_gap=12, align="center",
        )
        draw_lines(
            canvas, int(H * 0.60),
            [rtl_end("ומפספסים את האמת הזאת:")],
            size=44, fill=AMBER, opacity=o2, scale=1.0, line_gap=10, align="center",
            tracking_boost=True,
        )
    elif t < S2:
        o1 = beat_op(t, S1, S2, 0.38)
        o2 = beat_op(t, S1 + 0.7, S2, 0.35)
        sc = pop(min(1.0, (t - S1) / 0.4))
        draw_lines(
            canvas, int(H * 0.36),
            ["הוא מעיר רק", "זקיקים שעוד חיים"],
            size=54, fill=WHITE, opacity=o1, scale=sc, line_gap=14, align="center",
        )
        draw_lines(
            canvas, int(H * 0.58),
            ["ומשפר זרימת דם", "לקרקפת"],
            size=44, fill=OFF, opacity=o2, line_gap=12, align="center",
        )
    elif t < S3:
        o1 = beat_op(t, S2, S3, 0.36)
        o2 = beat_op(t, S2 + 0.7, S3, 0.34)
        sc = pop(min(1.0, (t - S2) / 0.38))
        draw_lines(
            canvas, int(H * 0.34),
            ["ברגע שהזקיק מת סופית"],
            size=42, fill=RED, opacity=o1, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.44),
            ["אין דרך חזרה"],
            size=58, fill=WHITE, opacity=o1, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.60),
            ["כל חודש של דחייה", "סוגר עוד דלת"],
            size=44, fill=AMBER, opacity=o2, line_gap=12, align="center",
        )
    elif t < S4:
        o1 = beat_op(t, S3, S4, 0.36)
        o2 = beat_op(t, S3 + 0.55, S4, 0.34)
        sc = pop(min(1.0, (t - S3) / 0.4))
        draw_lines(
            canvas, int(H * 0.36),
            [CLIFF],
            size=36, fill=GOLD, opacity=o1, scale=sc, line_gap=10, serif=True, align="center",
        )
        draw_lines(
            canvas, int(H * 0.50),
            ["דווקא רגע לפני", "שהתוצאות מתחילות"],
            size=46, fill=WHITE, opacity=o2, line_gap=12, align="center",
        )
    else:
        # Final ~2.8s: clean poll first, one concise Ep.2 line below
        o1 = beat_op(t, S4, DUR, 0.28)
        o2 = beat_op(t, S4 + 0.65, DUR, 0.28)
        sc = pop(min(1.0, (t - S4) / 0.32))
        draw_lines(
            canvas, int(H * 0.34),
            [rtl_end("איפה זה תופס אותך?")],
            size=48, fill=WHITE, opacity=o1, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.46),
            ["1 מפרצים  |  2 זקן  |  3 נשירה"],
            size=38, fill=GOLD, opacity=o1, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.66),
            EP2_END,
            size=34, fill=AMBER, opacity=o2, line_gap=12, align="center",
        )

    if t >= S3:
        canvas = logo_mark(canvas, logo, opacity=min(0.36, (t - S3) / 0.8 * 0.36))

    return canvas


def make_audio(path: Path) -> None:
    """Cinematic low tension bed — swells, no metronome."""
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(211)
    t = np.arange(n) / sr

    pad = (
        0.011 * np.sin(2 * np.pi * (40 + 0.5 * np.sin(2 * np.pi * 0.035 * t)) * t)
        + 0.008 * np.sin(2 * np.pi * (58 + 0.4 * np.sin(2 * np.pi * 0.05 * t + 1.0)) * t + 0.5)
        + 0.0055 * np.sin(2 * np.pi * 82 * t + 1.3)
        + 0.004 * np.sin(2 * np.pi * 116 * t + 0.7)
        + 0.0028 * np.sin(2 * np.pi * 164 * t + 1.9)
        + 0.0016 * np.sin(2 * np.pi * 246 * t + 0.2)
    )
    # distant fifth/harmony for “music” feel
    harm = 0.003 * np.sin(2 * np.pi * 98 * t + 0.4) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t))
    air = np.convolve(rng.standard_normal(n), np.ones(2400) / 2400, mode="same") * 0.0022
    swell = (
        0.58
        + 0.26 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.04 * t - 0.4))
        + 0.16 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.085 * t + 1.1))
    )
    bed = (pad + harm + air) * swell

    def rise(at: float, amp: float = 0.03, length_s: float = 0.75) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = np.sin(np.pi * tt / length_s) ** 1.5
        tone = np.sin(2 * np.pi * (160 + 40 * tt / length_s) * tt)
        bed[i0 : i0 + length] += amp * tone * env

    def impact(at: float) -> None:
        i0 = int(at * sr)
        length = min(int(0.55 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        sub = np.sin(2 * np.pi * 46 * tt) * np.exp(-3.5 * tt)
        airy = np.sin(2 * np.pi * 720 * tt) * np.exp(-14 * tt) * 0.22
        bed[i0 : i0 + length] += 0.055 * (sub + airy)

    def tension_build(at: float, amp: float = 0.04, length_s: float = 1.35) -> None:
        """Rising tension into warning / Ep.2 — still soft, not a thud."""
        i0 = int(max(0.0, at) * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = (tt / length_s) ** 1.35
        tone = (
            np.sin(2 * np.pi * (120 + 90 * tt / length_s) * tt)
            + 0.45 * np.sin(2 * np.pi * (180 + 70 * tt / length_s) * tt + 0.4)
        )
        bed[i0 : i0 + length] += amp * tone * env

    rise(0.2, 0.025, 0.9)
    rise(S1, 0.028, 0.7)
    # Build into urgency warning, then impact
    tension_build(S2 - 1.2, amp=0.038, length_s=1.25)
    rise(S2, 0.030, 0.7)
    impact(S2 + 0.1)
    rise(S3, 0.027, 0.7)
    # Build into Ep.2 teaser / final punch
    tension_build(S4 - 1.1, amp=0.042, length_s=1.3)
    rise(S4, 0.030, 0.7)
    impact(S4 + 0.08)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = bed / peak * 0.48
    fi, fo = int(0.22 * sr), int(0.6 * sr)
    bed[:fi] *= np.linspace(0, 1, fi)
    bed[-fo:] *= np.linspace(1, 0, fo)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 25500)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    bg = grade(
        cover_window(scalp, zoom=1.62, focus_x=0.52, focus_y=0.28),
        contrast=1.32,
        bright=0.80,
        color=0.95,
    )
    canvas = cinematic_wash(bg, 1.05)
    series_mark(canvas)
    draw_lines(
        canvas, int(H * 0.40),
        ["רוב האנשים קונים", "מינוקסידיל"],
        size=50, fill=WHITE, opacity=1.0, line_gap=12,
    )
    draw_lines(
        canvas, int(H * 0.60),
        [rtl_end("ומפספסים את האמת הזאת:")],
        size=44, fill=AMBER, opacity=1.0, line_gap=10, tracking_boost=True,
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
    product = Image.open(ASSETS / "foam_gall.jpg").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, foam, clipper, product, logo)
        im.save(frames / f"f_{i:05d}.png")
        if i % 60 == 0:
            print(f"  {i}/{N}")

    audio = OUT / "audio.wav"
    make_audio(audio)

    mp4 = OUT / "MinoxShop_truth_v1_18s.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(frames / f"f_%05d.png"),
        "-i", str(audio),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(mp4),
    ]
    subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cover = make_cover_still(scalp)
    cover_path = OUT / "MinoxShop_truth_v1_COVER.jpg"
    cover.save(cover_path, quality=95, optimize=True)

    ART.mkdir(parents=True, exist_ok=True)
    ship = ROOT / "reels" / "minox-truth-v1"
    for src, name in ((mp4, "MinoxShop_truth_v1_18s.mp4"), (cover_path, "MinoxShop_truth_v1_COVER.jpg")):
        shutil.copy2(src, ship / name)
        shutil.copy2(src, ART / f"DOWNLOAD_{name}")
    shutil.copy2(mp4, ship / "video_1.mp4")
    shutil.copy2(mp4, ART / "DOWNLOAD_video_1.mp4")

    cover.save(ART / "truth_v1_wow_cover.jpg", quality=95)
    for label, sec in (("hook", 1.2), ("mech", 5.8), ("fomo", 7.2), ("cliff", 11.0), ("engage", 13.6)):
        frame_at(int(sec * FPS), scalp, foam, clipper, product, logo).save(
            ART / f"truth_v1_hook_{label}.jpg", quality=92
        )

    shutil.rmtree(frames, ignore_errors=True)
    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
