#!/usr/bin/env python3
"""Edit filmed bathroom clip — real hand + real Rogaine only.

Source: reels/ig-hand-rogaine-edit/assets/IMG_0232.mov
- Rotate to upright 9:16 (honor coded orientation + display matrix)
- Cut 2.0s–6.0s, time-stretch to 6.0s output
- Stabilize, crop out toothbrush + feet, mild warm grade
- Burn huge Hebrew overlays + exact Minox logo (bottom-right)
- Quiet trending bed — no voiceover
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, OUT_DUR = 1080, 1920, 30, 6.0
N = int(round(FPS * OUT_DUR))
SRC_START = 2.0
SRC_END = 6.0
SRC_DUR = SRC_END - SRC_START  # 4.0 → stretched to 6.0

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-hand-rogaine-edit"
ASSETS = OUT / "assets"
WORK = OUT / "out"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

SRC = ASSETS / "IMG_0232.mov"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# Exact 9:16 crop on upright plate (1080×1920 after transpose).
# Tuned to drop toothbrush (top) + feet/slippers (bottom).
CROP_X, CROP_Y, CROP_W, CROP_H = 90, 600, 540, 960


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo() -> Image.Image:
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
    # small corner mark
    tw = 168
    scale = tw / out.width
    return out.resize((tw, max(1, int(out.height * scale))), Image.Resampling.LANCZOS)


def quiet_beat(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(7)
    bpm = 100.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.12 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.4
        if i % 2 == 0:
            tt = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (70 * np.exp(-14 * tt)) * tt) * 0.28
        he = min(int(0.028 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.7) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.028

    notes = [65.4, 73.4, 82.4, 98.0, 82.4, 73.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.85 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.2, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * tt
        ) * 0.12

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.014 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.11 * tt))
    pad += 0.010 * np.sin(2 * math.pi * 246.9 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.08 * tt + 1.1))

    sig = np.tanh((kick + hat + bass + pad) * 1.05).astype(np.float32) * 0.48
    fade = int(0.08 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def text_huge(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 78,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    clean = text.replace("👇", "").strip()
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    arrow = "👇" in text
    extra = 56 if arrow else 0
    x = (W - tw - extra) // 2
    a = int(255 * clamp01(alpha))
    # thick black shadow for readability (no soft pill — bold overlay look)
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2), (0, 4), (0, 5)):
        d.text((x - bb[0] + dx, y - bb[1] + dy), clean, font=font, fill=(0, 0, 0, a), language="he")
    d.text((x - bb[0], y - bb[1]), clean, font=font, fill=(255, 255, 255, a), language="he")
    if arrow:
        ax = x + tw + 10
        ay = y + th // 2
        d.rectangle((ax + 10, ay - 26, ax + 22, ay + 2), fill=(255, 255, 255, a))
        d.polygon([(ax + 16, ay + 28), (ax - 2, ay + 2), (ax + 34, ay + 2)], fill=(255, 255, 255, a))
        for dx, dy in ((1, 1), (2, 2)):
            d.polygon(
                [(ax + 16 + dx, ay + 28 + dy), (ax - 2 + dx, ay + 2 + dy), (ax + 34 + dx, ay + 2 + dy)],
                fill=(0, 0, 0, int(a * 0.55)),
            )
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> tuple[str | None, float]:
    """Return (text, alpha) for output timeline seconds."""
    if t < 1.0:
        a = ease(t / 0.18) if t < 0.18 else (1.0 if t < 0.85 else ease((1.0 - t) / 0.15))
        return "אל תעשו את הטעות הזאת!", a
    if 2.0 <= t < 4.0:
        u = t - 2.0
        a = ease(u / 0.2) if u < 0.2 else (1.0 if u < 1.75 else ease((2.0 - u) / 0.25))
        return "חודש 1 - כולם עושים את זה", a
    if 4.0 <= t <= 6.0:
        u = t - 4.0
        a = ease(u / 0.2) if u < 0.2 else 1.0
        return "הטעות? בחלק 2 👇", a
    return None, 0.0


def ffmpeg_base(stable_mp4: Path) -> None:
    """Rotate, cut, stabilize, crop, color, stretch → clean base mp4 (no text)."""
    WORK.mkdir(parents=True, exist_ok=True)
    cut = WORK / "cut.mp4"
    # Honor phone displaymatrix (-90°) via ffmpeg autorotate → upright 1080×1920
    # (do NOT use -noautorotate + transpose — that mismatches phone playback)
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(SRC),
            "-ss",
            str(SRC_START),
            "-t",
            str(SRC_DUR),
            "-vf",
            "scale=1080:1920",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-preset",
            "fast",
            "-metadata:s:v:0",
            "rotate=0",
            str(cut),
        ]
    )

    # Stabilize (two-pass)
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
            f"vidstabtransform=input={trf}:smoothing=18:crop=black:zoom=1:optzoom=1,unsharp=5:5:0.6:5:5:0.0",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-preset",
            "fast",
            str(stab),
        ]
    )

    # Probe stab size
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
    # Scale absolute crop from reference 1080×1920 to actual stab size
    sx = sw / 1080.0
    sy = sh / 1920.0
    x = int(CROP_X * sx) // 2 * 2
    y = int(CROP_Y * sy) // 2 * 2
    cw = int(CROP_W * sx) // 2 * 2
    ch = int(CROP_H * sy) // 2 * 2
    x = max(0, min(sw - cw, x))
    y = max(0, min(sh - ch, y))
    scale_filter = (
        f"crop={cw}:{ch}:{x}:{y},"
        f"scale={W}:{H},"
        # mild warm brighten — keep real bathroom, not filter look
        "eq=brightness=0.055:contrast=1.06:saturation=1.08,"
        "colorbalance=rs=0.05:gs=0.012:bs=-0.04:rm=0.035:bm=-0.03,"
        # stretch 4s → 6s
        f"setpts=PTS*({OUT_DUR}/{SRC_DUR}),"
        f"fps={FPS}"
    )
    print(f"crop window {cw}x{ch} @ {x},{y} on {sw}x{sh}")
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(stab),
            "-vf",
            scale_filter,
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "15",
            "-preset",
            "medium",
            "-t",
            str(OUT_DUR),
            str(stable_mp4),
        ]
    )


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    base = WORK / "base_6s.mp4"
    ffmpeg_base(base)

    # Extract frames for text/logo burn
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(base),
            "-vf",
            f"fps={FPS}",
            str(FRAMES / "f_%04d.jpg"),
        ]
    )
    frames = sorted(FRAMES.glob("f_*.jpg"))
    if len(frames) < N - 2:
        raise RuntimeError(f"expected ~{N} frames, got {len(frames)}")

    logo = prepare_logo()
    lx = W - logo.width - 36
    ly = H - logo.height - 48

    for i, fp in enumerate(frames[:N]):
        t = i / FPS
        im = Image.open(fp).convert("RGBA")
        # slight lift already in ffmpeg; tiny local contrast for label readability without redraw
        rgb = ImageEnhance.Sharpness(im.convert("RGB")).enhance(1.08)
        canvas = rgb.convert("RGBA")

        txt, a = overlay_for_time(t)
        if txt:
            # two-line capable: keep single line huge; wrap if needed for long Hebrew
            size = 72 if len(txt) > 22 else 80
            text_huge(canvas, txt, y=int(H * 0.10), size=size, alpha=a)

        # exact logo bottom-right
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)

        out = canvas.convert("RGB")
        out.save(fp, quality=94, optimize=True)
        if i in (5, 20, 45, 75, 105, 140, 165):
            out.save(ART / f"ig_hand_rogaine_edit_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    quiet_beat(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_hand_rogaine_edit.mp4"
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

    cover = OUT / "MinoxShop_ig_hand_rogaine_edit_COVER.jpg"
    Image.open(frames[min(45, len(frames) - 1)]).save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-hand-rogaine-edit.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-hand-rogaine-edit-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_hand_rogaine_edit.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_hand_rogaine_edit_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_hand_rogaine_edit.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """אל תעשו את הטעות הזאת! 👇

חודש 1 - כולם עושים את זה
הטעות? בחלק 2 👇

#Rogaine #Minoxidil #MinoxShop #קצף
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-hand-rogaine-edit-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG hand Rogaine edit (filmed)

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-hand-rogaine-edit-75a4/exports/MinoxShop-ig-hand-rogaine-edit.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-hand-rogaine-edit-75a4/exports/MinoxShop-ig-hand-rogaine-edit.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
