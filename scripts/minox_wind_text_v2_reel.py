#!/usr/bin/env python3
"""MinoxShop — CapCut-style Hebrew wind text v2.

True CapCut \"Wave\" / מתנופף ברוח: clean bold glyphs that bob on a traveling
sine (per-character Y + slight rotate). NOT a pixel liquify warp.
~6.5s · 1080×1920 · counters the pumpkin-seed-oil TikTok vibe.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 6.5
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-wind-text-v2" / "assets"
OUT = ROOT / "reels" / "minox-wind-text-v2"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

# Arimo covers Hebrew + Latin (Noto Sans Hebrew has no Latin → tofu on MinoxShop)
FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# Counter-narrative to the Liv pumpkin-seed TikTok the user shared
BEATS: list[tuple[float, float, list[str], tuple[int, int, int]]] = [
    # t0, t1, lines, fill
    (0.10, 2.20, ["שמן דלעת", "לא מחליף מינוקסידיל"], (255, 255, 255)),
    (2.15, 4.30, ["מינוקסידיל מקורי", "מארה״ב"], (255, 255, 255)),
    (4.25, 6.50, ["MinoxShop", "הקישור בביו"], (255, 230, 120)),
]


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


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


def opacity_ramp(t: float, t0: float, t1: float, fade_in: float = 0.18, fade_out: float = 0.18) -> float:
    if t < t0 or t > t1:
        return 0.0
    if t < t0 + fade_in:
        return ease_out((t - t0) / fade_in)
    if t > t1 - fade_out:
        return ease_out((t1 - t) / fade_out)
    return 1.0


def punch_scale(t: float, t0: float, win: float = 0.28) -> float:
    if t < t0:
        return 0.72
    if t > t0 + win:
        return 1.0
    return 0.72 + 0.28 * ease_out_back((t - t0) / win)


def draw_stroked_char(
    ch: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    stroke: int = 5,
) -> tuple[Image.Image, int, int]:
    """Render one glyph with CapCut stroke. Returns (rgba, advance, ascent_pad)."""
    if ch == " ":
        adv = max(12, int(fnt.getlength(" ")))
        return Image.new("RGBA", (adv, 2), (0, 0, 0, 0)), adv, 0
    bb = fnt.getbbox(ch)
    adv = max(1, int(round(fnt.getlength(ch))))
    pad = stroke + 8
    cw = max(adv, bb[2] - bb[0]) + pad * 2
    ch_h = max(1, bb[3] - bb[1]) + pad * 2
    im = Image.new("RGBA", (cw, ch_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x, y = pad - bb[0], pad - bb[1]
    d.text((x + 2, y + 4), ch, font=fnt, fill=(0, 0, 0, 150))
    for dx in range(-stroke, stroke + 1):
        for dy in range(-stroke, stroke + 1):
            if dx * dx + dy * dy <= stroke * stroke:
                d.text((x + dx, y + dy), ch, font=fnt, fill=(0, 0, 0, 255))
    d.text((x, y), ch, font=fnt, fill=(*fill, 255))
    # crop horizontally to advance + stroke pad so tracking stays natural
    left = max(0, pad - stroke - 1)
    right = min(cw, left + adv + stroke * 2 + 2)
    cropped = im.crop((left, 0, right, ch_h))
    return cropped, adv, pad


def wind_text_layer(
    lines: list[str],
    t: float,
    *,
    fill: tuple[int, int, int],
    size: int = 78,
    amp: float = 28.0,
    speed: float = 3.4,
    phase_step: float = 0.55,
    rot_amp: float = 5.5,
    scale: float = 1.0,
    line_gap: int = 22,
    tracking: int = 0,
) -> Image.Image:
    """CapCut Wave: each glyph stays sharp; Y + slight rotate travel as a sine."""
    fnt = font(size)
    # (image, advance_px, height)
    line_glyphs: list[list[tuple[Image.Image, int, int]]] = []
    line_widths: list[int] = []
    line_heights: list[int] = []
    for ln in lines:
        glyphs = [draw_stroked_char(ch, fnt, fill) for ch in ln]
        packed = [(im, adv, im.height) for im, adv, _ in glyphs]
        line_glyphs.append(packed)
        n = len(packed)
        tw = sum(adv for _, adv, _ in packed) + tracking * max(0, n - 1)
        line_widths.append(tw)
        line_heights.append(max((h for _, _, h in packed), default=size))

    def is_hebrew_line(s: str) -> bool:
        return any("\u0590" <= c <= "\u05FF" for c in s)

    block_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y0 = (H - int(block_h * scale)) // 2 - 30
    glyph_i = 0
    y_cursor = 0.0
    for li, glyphs in enumerate(line_glyphs):
        line_w = int(line_widths[li] * scale)
        rtl = is_hebrew_line(lines[li])
        # Logical string order: Hebrew places first char at the right.
        x_cursor = (W + line_w) // 2 if rtl else (W - line_w) // 2
        for g, adv, gh0 in glyphs:
            phase = t * speed + glyph_i * phase_step
            dy = amp * math.sin(phase)
            ang = rot_amp * math.sin(phase + 0.4)
            dx = 3.0 * math.sin(phase * 0.85 + 0.7)

            piece = g
            if abs(scale - 1.0) > 0.01:
                nw = max(1, int(g.width * scale))
                nh = max(1, int(g.height * scale))
                piece = g.resize((nw, nh), Image.Resampling.LANCZOS)
            piece = piece.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)

            ga = int(adv * scale)
            gh = int(gh0 * scale)
            if rtl:
                x_cursor -= ga
            px = int(x_cursor + dx + (ga - piece.width) / 2)
            py = int(y0 + y_cursor * scale + dy - (piece.height - gh) / 2)
            layer.alpha_composite(piece, (px, max(0, min(H - piece.height, py))))
            if rtl:
                x_cursor -= tracking
            else:
                x_cursor += ga + tracking
            glyph_i += 1
        y_cursor += line_heights[li] + line_gap

    return layer


def soft_room_tone(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros_like(noise)
    prev = 0.0
    for i, x in enumerate(noise):
        prev = 0.9 * prev + 0.1 * x
        out[i] = prev
    # light low whoosh every ~1.1s for wind feel
    t = np.arange(n) / rate
    whoosh = (np.sin(2 * math.pi * t / 1.15) ** 8) * 0.35
    out = out * (0.55 + whoosh)
    out = (out / (np.abs(out).max() + 1e-6) * 1800).astype(np.int16)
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
    crown = Image.open(ASSETS / "clipper_crown.jpg").convert("RGB")

    for i in range(N):
        t = i / FPS
        # Ken Burns + shot changes for energy
        if t < 2.2:
            u = t / 2.2
            bg = cover_window(
                scalp,
                zoom=1.18 + 0.10 * u,
                focus_x=0.47 + 0.03 * math.sin(t * 1.1),
                focus_y=0.36 + 0.04 * u,
            )
        elif t < 4.3:
            u = (t - 2.2) / 2.1
            bg = cover_window(
                crown,
                zoom=1.20 + 0.08 * u,
                focus_x=0.50,
                focus_y=0.40 + 0.03 * u,
            )
        else:
            u = (t - 4.3) / 2.2
            bg = cover_window(
                hair,
                zoom=1.14 + 0.07 * u,
                focus_x=0.50,
                focus_y=0.42,
            )

        bg = ImageEnhance.Contrast(bg).enhance(1.08)
        bg = ImageEnhance.Brightness(bg).enhance(0.78)  # dark so white type pops
        # vignette-ish veil
        veil = Image.new("RGBA", (W, H), (0, 0, 0, 95))
        frame = Image.alpha_composite(bg.convert("RGBA"), veil)

        for t0, t1, lines, fill in BEATS:
            o = opacity_ramp(t, t0, t1, fade_in=0.16, fade_out=0.16)
            if o < 0.03:
                continue
            sc = punch_scale(t, t0, win=0.30)
            txt = wind_text_layer(
                lines,
                t,
                fill=fill,
                size=82 if len(lines[0]) < 14 else 70,
                amp=30.0,
                speed=3.6,
                phase_step=0.58,
                rot_amp=6.0,
                scale=sc,
            )
            a = np.array(txt)
            a[:, :, 3] = (a[:, :, 3].astype(np.float32) * o).astype(np.uint8)
            frame = Image.alpha_composite(frame, Image.fromarray(a, "RGBA"))

        rgb = frame.convert("RGB")
        rgb.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (18, 55, 95, 150, 180):
            rgb.save(ART / f"wind_v2_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "room.wav"
    soft_room_tone(audio, DUR)

    mp4 = OUT / "MinoxShop_wind_text_v2.mp4"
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

    cover = Image.open(FRAMES / "f_0055.jpg")
    cover.save(OUT / "MinoxShop_wind_text_v2_COVER.jpg", quality=93)
    cover.save(ART / "DOWNLOAD_wind_text_v2_COVER.jpg", quality=93)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_wind_text_v2.mp4")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_wind_text_v2.mp4")], check=True)
    subprocess.run(
        ["cp", str(OUT / "MinoxShop_wind_text_v2_COVER.jpg"), str(ART / "MinoxShop_wind_text_v2_COVER.jpg")],
        check=True,
    )

    compact = OUT / "video_1.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(compact)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
