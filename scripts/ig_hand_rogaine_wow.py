#!/usr/bin/env python3
"""WOW Trial Reel polish — SAME filmed hand + Rogaine clip (no AI redraw).

Punch zoom, boom shake, solid black text bars, speed map, freeze end.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
# 6.0s play + 0.5s freeze on last label frame
PLAY_DUR = 6.0
FREEZE = 0.5
OUT_DUR = PLAY_DUR + FREEZE
N = int(round(FPS * OUT_DUR))

# Wider source window so 1.5x + 0.5x slow-mo still has footage
SRC_START = 1.85
SRC_END = 7.4
SRC_DUR = SRC_END - SRC_START

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-hand-rogaine-wow"
ASSETS = OUT / "assets"
WORK = OUT / "out"
PLATE = WORK / "plate"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

SRC = ASSETS / "IMG_0232.mov"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# Same crop window as v1 (upright 1080×1920) — toothbrush/feet out
CROP_X, CROP_Y, CROP_W, CROP_H = 90, 600, 540, 960


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo(width: int = 336) -> Image.Image:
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
    return out.resize((width, max(1, int(out.height * scale))), Image.Resampling.LANCZOS)


def punch_beat(path: Path, seconds: float) -> None:
    """Louder punchy bed — still no VO."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(11)
    bpm = 118.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    snare = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    # opening boom
    boom_len = int(0.22 * rate)
    tt = np.arange(boom_len, dtype=np.float32) / rate
    kick[:boom_len] += (np.exp(-14 * tt) * np.sin(2 * math.pi * (55 * np.exp(-10 * tt)) * tt) * 0.85).astype(
        np.float32
    )

    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.11 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.2
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (78 * np.exp(-15 * t2)) * t2) * 0.42
        else:
            snare[s : s + ee] += e * rng.normal(0, 1, ee).astype(np.float32) * 0.12
        he = min(int(0.03 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.04

    notes = [65.4, 82.4, 98.0, 82.4, 73.4, 65.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.8 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.2, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.16

    sig = np.tanh((kick + snare + hat + bass) * 1.15).astype(np.float32) * 0.58
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def source_time_at(t_out: float) -> float:
    """Map output play time → source-relative time (0..SRC_DUR).

    Punch: first second @1.5x, then slow-mo @0.5x while label faces camera.
    """
    # Absolute source sweet-spot for readable label was ~3.0–4.2s → relative ~1.15–2.35
    segs = [
        (0.0, 1.0, 1.5),  # boom + punch zoom window
        (1.0, 1.5, 1.0),
        (1.5, 3.5, 0.5),  # crystal label slow-mo (~2s out)
        (3.5, 6.0, 1.15),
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
    """Slightly out at 0, FAST punch into label by ~1.0s."""
    if t < 0.15:
        return 1.02
    if t < 1.05:
        u = ease_in_out((t - 0.15) / 0.90)
        return 1.02 + 0.48 * u  # → ~1.50
    # hold tight, tiny breathing
    return 1.50 + 0.02 * math.sin(t * 3.2)


def shake_at(t: float) -> tuple[int, int]:
    """Boom shake at open (~0.25s)."""
    if t > 0.28:
        return 0, 0
    amp = 22 * (1.0 - t / 0.28) ** 1.4
    return int(math.sin(t * 90) * amp), int(math.cos(t * 70) * amp * 0.7)


def grade_pop(rgb: Image.Image) -> Image.Image:
    """+~20% brightness feel, contrast, warm wood, white label pop."""
    im = ImageEnhance.Brightness(rgb).enhance(1.28)
    im = ImageEnhance.Contrast(im).enhance(1.34)
    im = ImageEnhance.Color(im).enhance(1.20)
    im = ImageEnhance.Sharpness(im).enhance(1.35)
    arr = np.asarray(im).astype(np.float32)
    # warm lift — wood rich, not dull grey
    arr[:, :, 0] = arr[:, :, 0] * 1.07 + 10
    arr[:, :, 1] = arr[:, :, 1] * 1.02 + 4
    arr[:, :, 2] = arr[:, :, 2] * 0.92
    # soft highlight lift for white label
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    hi = np.clip((luma - 145) / 100, 0, 1)[..., None]
    arr = arr + hi * 28
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def apply_zoom_shake(im: Image.Image, zoom: float, dx: int, dy: int) -> Image.Image:
    """Center crop zoom + shake offset, always fill WxH."""
    z = max(1.0, zoom)
    nw, nh = int(W * z), int(H * z)
    big = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - W) // 2 + dx
    y0 = (nh - H) // 2 + dy
    x0 = max(0, min(nw - W, x0))
    y0 = max(0, min(nh - H, y0))
    return big.crop((x0, y0, x0 + W, y0 + H))


def _he_lines(text: str) -> list[str]:
    """Fixed 1–2 line breaks for known Trial Reel hooks (keeps type huge)."""
    known = {
        "אל תעשו את הטעות הזאת!": ["אל תעשו את", "הטעות הזאת!"],
        "חודש 1 - כולם עושים את זה": ["חודש 1", "כולם עושים את זה"],
        "הטעות? בחלק 2": ["הטעות? בחלק 2"],
    }
    if text in known:
        return known[text]
    if " - " in text:
        a, b = text.split(" - ", 1)
        return [a.strip(), b.strip()]
    if "? " in text:
        a, b = text.split("? ", 1)
        return [a.strip() + "?", b.strip()]
    words = text.split()
    if len(words) >= 4:
        mid = (len(words) + 1) // 2
        return [" ".join(words[:mid]), " ".join(words[mid:])]
    return [text]


def text_bar(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int,
    alpha: float = 1.0,
    flash_red: bool = False,
) -> None:
    """FULL-WIDTH solid bar — black (or red flash). Scroll-stop readable."""
    if alpha <= 0.01:
        return
    clean = text.replace("👇", "").strip()
    arrow = "👇" in text
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = _he_lines(clean)
    size_use = size
    font = ImageFont.truetype(FONT_HE, size_use)
    for _ in range(80):
        font = ImageFont.truetype(FONT_HE, size_use)
        widest = 0
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=font, language="he")
            widest = max(widest, bb[2] - bb[0])
        extra = 90 if arrow else 0
        if widest + extra <= W * 0.94 or size_use <= 92:
            break
        size_use -= 4
    line_bbs = [d.textbbox((0, 0), ln, font=font, language="he") for ln in lines]
    line_h = max(bb[3] - bb[1] for bb in line_bbs)
    gap = 12 if len(lines) > 1 else 0
    th = line_h * len(lines) + gap * (len(lines) - 1)
    pad_y = 40
    bh = th + pad_y * 2
    a = int(255 * clamp01(alpha))
    fill = (210, 16, 24, a) if flash_red else (0, 0, 0, a)
    d.rectangle((0, y, W, y + bh), fill=fill)
    stroke = ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3))
    cy = y + pad_y
    for i, ln in enumerate(lines):
        bb = line_bbs[i]
        tw = bb[2] - bb[0]
        extra = 90 if arrow and i == len(lines) - 1 else 0
        tx = (W - tw - extra) // 2 - bb[0]
        ty = cy - bb[1]
        for ox, oy in stroke:
            d.text((tx + ox, ty + oy), ln, font=font, fill=(0, 0, 0, a), language="he")
        d.text((tx, ty), ln, font=font, fill=(255, 255, 255, a), language="he")
        if arrow and i == len(lines) - 1:
            ax = tx + tw + 28
            ay = ty + bb[1] + (bb[3] - bb[1]) // 2
            d.rectangle((ax - 9, ay - 36, ax + 9, ay + 6), fill=(255, 255, 255, a))
            d.polygon([(ax, ay + 42), (ax - 26, ay - 4), (ax + 26, ay - 4)], fill=(255, 255, 255, a))
        cy += line_h + gap
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> tuple[str | None, float, bool]:
    """(text, alpha, flash_red) on output timeline."""
    if t < 1.0:
        return "אל תעשו את הטעות הזאת!", 1.0, True
    if 1.0 <= t < 3.0:
        return "חודש 1 - כולם עושים את זה", 1.0, False
    if 3.0 <= t < 6.0:
        return "הטעות? בחלק 2 👇", 1.0, False
    return "הטעות? בחלק 2 👇", 1.0, False


def sharpness_score(im: Image.Image) -> float:
    g = np.asarray(im.convert("L"), dtype=np.float32)
    # Laplacian-ish via simple second difference
    return float(np.var(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]))


def build_plate(*, force: bool = False) -> list[Path]:
    """Upright stabilize + crop → plate frames at source FPS (real footage only)."""
    WORK.mkdir(parents=True, exist_ok=True)
    PLATE.mkdir(parents=True, exist_ok=True)
    existing = sorted(PLATE.glob("p_*.jpg"))
    if not force and len(existing) >= 100:
        print("reuse plate frames", len(existing))
        return existing
    for p in PLATE.glob("*.jpg"):
        p.unlink()

    cut = WORK / "cut.mp4"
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
            "15",
            "-preset",
            "fast",
            "-metadata:s:v:0",
            "rotate=0",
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
            f"vidstabtransform=input={trf}:smoothing=18:crop=black:zoom=1:optzoom=1",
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
            f"crop={cw}:{ch}:{x}:{y},scale={W}:{H}",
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

    plates = build_plate()
    n_plate = len(plates)
    logo = prepare_logo(560)  # 2×+ vs tiny corner; bottom-center presence

    def compose(t: float, plate_idx: int) -> Image.Image:
        base = Image.open(plates[plate_idx]).convert("RGB")
        base = grade_pop(base)
        z = zoom_at(min(t, PLAY_DUR - 1e-3))
        dx, dy = shake_at(t) if t < PLAY_DUR else (0, 0)
        framed = apply_zoom_shake(base, z, dx, dy)
        canvas = framed.convert("RGBA")
        txt, a, flash = overlay_for_time(t)
        if txt:
            # ~3× body copy — wrap keeps it huge on long Hebrew lines
            size = 168 if len(txt) > 18 else 188
            use_red = False
            if flash:
                use_red = t < 0.55 or (t < 1.0 and (int(t * 20) % 2 == 0))
            text_bar(canvas, txt, y=int(H * 0.028), size=size, alpha=a, flash_red=use_red)
        lx = (W - logo.width) // 2
        ly = H - logo.height - 22
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        return canvas.convert("RGB")

    # Pick sharpest frame during slow-mo window for end freeze
    best_idx, best_score = 0, -1.0
    for probe_t in np.linspace(1.6, 3.4, 40):
        src_t = source_time_at(float(probe_t))
        idx = max(0, min(n_plate - 1, int(round(src_t * FPS))))
        sc = sharpness_score(Image.open(plates[idx]))
        if sc > best_score:
            best_score, best_idx = sc, idx
    freeze_frame = compose(5.9, best_idx)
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
        if i in (3, 15, 30, 60, 75, 105, 150, 180, N - 1):
            out.save(ART / f"ig_hand_rogaine_wow_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    punch_beat(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_hand_rogaine_wow.mp4"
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
            "168k",
            "-movflags",
            "+faststart",
            "-shortest",
            "-t",
            str(OUT_DUR),
            str(mp4),
        ]
    )

    cover = OUT / "MinoxShop_ig_hand_rogaine_wow_COVER.jpg"
    Image.open(FRAMES / f"f_{min(75, N-1):04d}.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-hand-rogaine-wow.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-hand-rogaine-wow-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_hand_rogaine_wow.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_hand_rogaine_wow_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_hand_rogaine_wow.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """אל תעשו את הטעות הזאת! 👇

חודש 1 - כולם עושים את זה
הטעות? בחלק 2 👇

#Rogaine #Minoxidil #MinoxShop #קצף
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-hand-rogaine-wow-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG hand Rogaine WOW (filmed)

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-hand-rogaine-wow-75a4/exports/MinoxShop-ig-hand-rogaine-wow.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-hand-rogaine-wow-75a4/exports/MinoxShop-ig-hand-rogaine-wow.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
