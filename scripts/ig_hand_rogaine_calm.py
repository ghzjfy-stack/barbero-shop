#!/usr/bin/env python3
"""Calm premium polish — SAME filmed hand + Rogaine (no AI redraw).

Upright 9:16, brand-green thin bar, natural daylight grade, small corner logo.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
PLAY_DUR = 6.0
FREEZE = 0.5
OUT_DUR = PLAY_DUR + FREEZE
N = int(round(FPS * OUT_DUR))

SRC_START = 1.85
SRC_END = 7.2
SRC_DUR = SRC_END - SRC_START

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-hand-rogaine-calm"
ASSETS = OUT / "assets"
WORK = OUT / "out"
PLATE = WORK / "plate"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

SRC = ASSETS / "IMG_0232.mov"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# Brand bar
BAR_GREEN = (0x1A, 0x3A, 0x2A, 255)

# Crop on upright 1080×1920 plate — toothbrush / feet out
CROP_X, CROP_Y, CROP_W, CROP_H = 90, 560, 540, 960


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo(width: int = 210) -> Image.Image:
    """Exact Minox mark — ~50% of previous wow size, corner placement."""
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
    # 80% opacity
    r, g, b, a = out.split()
    a = a.point(lambda v: int(v * 0.80))
    out.putalpha(a)
    return out


def soft_bed(path: Path, seconds: float) -> None:
    """Quiet routine bed — no boom, no VO."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(19)
    bpm = 96.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.10 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.5
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (68 * np.exp(-14 * t2)) * t2) * 0.22
        he = min(int(0.025 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.6) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.022

    notes = [65.4, 73.4, 82.4, 98.0, 82.4, 73.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.8 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.25, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.10

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.012 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.09 * tt))
    pad += 0.008 * np.sin(2 * math.pi * 246.9 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.07 * tt + 0.8))

    sig = np.tanh((kick + hat + bass + pad) * 1.0).astype(np.float32) * 0.42
    fade = int(0.08 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def source_time_at(t_out: float) -> float:
    """Gentle pace: slight open push, soft label linger — not punchy Trial timing."""
    segs = [
        (0.0, 1.2, 1.15),
        (1.2, 3.4, 0.72),
        (3.4, 6.0, 1.05),
    ]
    t = max(0.0, min(PLAY_DUR, t_out))
    src = 0.0
    for a, b, rate in segs:
        if t <= a:
            break
        span = min(t, b) - a
        if span > 0:
            src += span * rate
        if t <= b:
            break
    return min(SRC_DUR - 1e-3, max(0.0, src))


def zoom_at(t: float) -> float:
    """Subtle settle into label — calm, not boom-zoom."""
    if t < 1.2:
        u = ease_out(t / 1.2)
        return 1.02 + 0.08 * u
    return 1.10 + 0.01 * math.sin(t * 1.6)


def grade_natural(rgb: Image.Image) -> Image.Image:
    """Natural daylight: clean white, soft warm wood — not orange, not blue."""
    arr = np.asarray(rgb).astype(np.float32)
    # Pull orange cast toward daylight neutrals
    arr[:, :, 0] = arr[:, :, 0] * 0.90 - 8
    arr[:, :, 1] = arr[:, :, 1] * 0.96 - 2
    arr[:, :, 2] = arr[:, :, 2] * 1.05 + 6
    arr = np.clip(arr, 0, 255)

    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    im = ImageEnhance.Color(im).enhance(0.84)
    im = ImageEnhance.Contrast(im).enhance(1.05)
    im = ImageEnhance.Brightness(im).enhance(1.02)
    im = ImageEnhance.Sharpness(im).enhance(1.10)

    arr = np.asarray(im).astype(np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    # Compress specular glare ~30% on bottle highlights
    hi = np.clip((luma - 180) / 65, 0, 1)[..., None]
    arr = arr - hi * (arr - 172) * 0.32
    # Soft clean lift — keep whites readable
    lift = np.clip((luma - 100) / 110, 0, 1)[..., None]
    arr = arr + lift * np.array([3.0, 3.5, 4.0])
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def apply_zoom(im: Image.Image, zoom: float) -> Image.Image:
    z = max(1.0, zoom)
    nw, nh = int(W * z), int(H * z)
    big = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - W) // 2
    y0 = (nh - H) // 2
    return big.crop((x0, y0, x0 + W, y0 + H))


def text_bar_green(
    canvas: Image.Image,
    text: str,
    *,
    y: int = 36,
    size: int = 52,
) -> None:
    """Thin elegant #1A3A2A bar — one line white Hebrew. No red/black/flash."""
    clean = text.strip()
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    size_use = size
    font = ImageFont.truetype(FONT_HE, size_use)
    for _ in range(40):
        font = ImageFont.truetype(FONT_HE, size_use)
        bb = d.textbbox((0, 0), clean, font=font, language="he")
        if bb[2] - bb[0] <= W * 0.90 or size_use <= 36:
            break
        size_use -= 2
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_y = 18
    bh = th + pad_y * 2
    # thin full-width brand bar
    d.rectangle((0, y, W, y + bh), fill=BAR_GREEN)
    tx = (W - tw) // 2 - bb[0]
    ty = y + pad_y - bb[1]
    # soft dark edge for legibility on green
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((tx + ox, ty + oy), clean, font=font, fill=(0, 0, 0, 90), language="he")
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255), language="he")
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> str | None:
    if t < 1.0:
        return "אל תעשו את הטעות הזאת!"
    if 1.0 <= t < 3.0:
        return "חודש 1 - כולם עושים את זה"
    if 3.0 <= t < OUT_DUR:
        return "הטעות? בחלק 2"
    return None


def sharpness_score(im: Image.Image) -> float:
    g = np.asarray(im.convert("L"), dtype=np.float32)
    return float(np.var(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]))


def build_plate(*, force: bool = True) -> list[Path]:
    """Bake phone -90° upright via transpose=1, stabilize, crop — real footage only."""
    WORK.mkdir(parents=True, exist_ok=True)
    PLATE.mkdir(parents=True, exist_ok=True)
    if not force:
        existing = sorted(PLATE.glob("p_*.jpg"))
        if len(existing) >= 100:
            print("reuse plate frames", len(existing))
            return existing
    for p in PLATE.glob("*.jpg"):
        p.unlink()

    cut = WORK / "cut.mp4"
    upright_dir = WORK / "upright"
    upright_dir.mkdir(parents=True, exist_ok=True)
    for p in upright_dir.glob("*.jpg"):
        p.unlink()
    # Source is 1920×1080 + displaymatrix -90 → transpose=1 (90° CW) → upright 1080×1920.
    # Export via JPEG sequence so H.264 displaymatrix SEI cannot survive into vidstab.
    run(
        [
            "ffmpeg",
            "-y",
            "-noautorotate",
            "-i",
            str(SRC),
            "-ss",
            str(SRC_START),
            "-t",
            str(SRC_DUR),
            "-vf",
            "transpose=1,scale=1080:1920:flags=lanczos,setsar=1",
            "-q:v",
            "2",
            str(upright_dir / "u_%04d.jpg"),
        ]
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(upright_dir / "u_%04d.jpg"),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-map_metadata",
            "-1",
            str(cut),
        ]
    )

    trf = WORK / "transforms.trf"
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(cut),
            "-vf",
            f"vidstabdetect=shakiness=5:accuracy=12:result={trf}",
            "-f",
            "null",
            "-",
        ]
    )
    stab = WORK / "stab.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(cut),
            "-vf",
            f"vidstabtransform=input={trf}:smoothing=20:crop=black:zoom=1:optzoom=1",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "15",
            "-preset",
            "fast",
            str(stab),
        ]
    )

    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(stab),
        ],
        text=True,
    ).strip()
    sw, sh = [int(x) for x in probe.split(",")]
    sx, sy = sw / 1080.0, sh / 1920.0
    x = max(0, min(sw - 2, int(CROP_X * sx) // 2 * 2))
    y = max(0, min(sh - 2, int(CROP_Y * sy) // 2 * 2))
    cw = max(2, int(CROP_W * sx) // 2 * 2)
    ch = max(2, int(CROP_H * sy) // 2 * 2)
    if x + cw > sw:
        cw = (sw - x) // 2 * 2
    if y + ch > sh:
        ch = (sh - y) // 2 * 2

    cropped = WORK / "cropped.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(stab),
            "-vf",
            f"crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "14",
            "-preset",
            "medium",
            str(cropped),
        ]
    )
    run(["ffmpeg", "-y", "-i", str(cropped), "-vf", f"fps={FPS}", str(PLATE / "p_%04d.jpg")])
    plates = sorted(PLATE.glob("p_*.jpg"))
    if len(plates) < 10:
        raise RuntimeError("plate extract failed")
    print("plate frames", len(plates), f"crop {cw}x{ch}@{x},{y} on {sw}x{sh}")
    return plates


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    plates = build_plate(force=False)  # reuse upright plates; grade/logo iterate fast
    n_plate = len(plates)
    # ~50% of wow 560 → discreet corner mark (keep off bottle)
    logo = prepare_logo(128)

    def compose(t: float, plate_idx: int) -> Image.Image:
        base = Image.open(plates[plate_idx]).convert("RGB")
        base = grade_natural(base)
        framed = apply_zoom(base, zoom_at(min(t, PLAY_DUR - 1e-3)))
        canvas = framed.convert("RGBA")
        txt = overlay_for_time(t)
        if txt:
            size = 46 if len(txt) > 22 else 52
            text_bar_green(canvas, txt, y=36, size=size)
        # bottom RIGHT corner only — clear of hand/bottle
        lx = W - logo.width - 22
        ly = H - logo.height - 22
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        return canvas.convert("RGB")

    best_idx, best_score = 0, -1.0
    for probe_t in np.linspace(1.4, 3.2, 36):
        src_t = source_time_at(float(probe_t))
        idx = max(0, min(n_plate - 1, int(round(src_t * FPS))))
        sc = sharpness_score(Image.open(plates[idx]))
        if sc > best_score:
            best_score, best_idx = sc, idx
    freeze_frame = compose(5.5, best_idx)
    print("freeze plate idx", best_idx, "sharp", round(best_score, 1))

    for i in range(N):
        t = i / FPS
        if t >= PLAY_DUR:
            out = freeze_frame
        else:
            src_t = source_time_at(t)
            idx = max(0, min(n_plate - 1, int(round(src_t * FPS))))
            out = compose(t, idx)
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i in (3, 15, 30, 60, 90, 120, 150, N - 1):
            out.save(ART / f"ig_hand_rogaine_calm_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    soft_bed(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_hand_rogaine_calm.mp4"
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

    cover = OUT / "MinoxShop_ig_hand_rogaine_calm_COVER.jpg"
    Image.open(FRAMES / f"f_{min(45, N - 1):04d}.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-hand-rogaine-calm.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-hand-rogaine-calm-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_hand_rogaine_calm.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_hand_rogaine_calm_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_hand_rogaine_calm.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """אל תעשו את הטעות הזאת!

חודש 1 - כולם עושים את זה
הטעות? בחלק 2

#Rogaine #Minoxidil #MinoxShop
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-hand-rogaine-calm-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG hand Rogaine calm (filmed)

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-hand-rogaine-calm-75a4/exports/MinoxShop-ig-hand-rogaine-calm.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-hand-rogaine-calm-75a4/exports/MinoxShop-ig-hand-rogaine-calm.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
