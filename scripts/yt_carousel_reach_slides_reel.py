#!/usr/bin/env python3
"""YouTube Shorts — explosive Reach carousel presentation (cold audience).

Full-bleed plates, hard-cut punches, kinetic Hebrew captions.
Silent export (add YouTube Shorts music in editor). No VO / no bed.
Progress dots removed — they read as IG UI on YouTube.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SLIDES_DIR = ROOT / "public" / "social" / "meta-content-pack"
OUT_DIR = ROOT / "reels" / "yt-carousel-reach-slides"
WORK = OUT_DIR / "out"
PUBLIC = ROOT / "public" / "social"

W, H, FPS = 1080, 1920, 30
NAVY = (6, 14, 34)
GOLD = (232, 190, 72)
WHITE = (255, 255, 255)
# Arimo covers Hebrew + digits + ₪ (NotoSansHebrew lacks ASCII digits)
HE_BOLD = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
HE_REG = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

# 9.2 polish: keep designed 6-card start (no raw scalp).
# Gains: gold cut flash, caption overshoot, clearer rating, stronger CTA.
BEATS: list[dict] = [
    {
        # Clean open = YouTube Shorts auto-thumbnail (no custom cover).
        "src": "carousel_R1_hook.jpg",
        "dur": 2.55,
        "z0": 1.00,
        "z1": 1.12,
        "caps": ["עצרו פה", "רואים קרקפת? זה לא נעלם לבד"],
        "gold": {0},
        "flash": 0.0,  # no gold wash on start — thumb must read before/after
        "mode": "fill",
        "stars": False,
        "thumb_hold": True,  # first ~0.45s: full captions, no punch
    },
    {
        "src": "carousel_R2_men.jpg",
        "dur": 1.65,
        "z0": 1.12,
        "z1": 1.00,
        "caps": ["400 שח", "מארז גברים - 3 חודשים"],
        "gold": {0},
        "flash": 0.85,
        "mode": "fill",
        "stars": False,
    },
    {
        "src": "carousel_R3_bestseller.jpg",
        "dur": 1.90,
        "z0": 1.00,
        "z1": 1.13,
        "caps": ["758 שח - נמכר ביותר", "חיסכון 240 שח"],
        "gold": {0, 1},
        "flash": 0.95,
        "mode": "fill",
        "stars": False,
    },
    {
        "src": "carousel_R3b_women.jpg",
        "dur": 1.55,
        "z0": 1.11,
        "z1": 1.00,
        "caps": ["400 שח לנשים", "פעם ביום - 4 חודשים"],
        "gold": {0},
        "flash": 0.75,
        "mode": "fill",
        "stars": False,
    },
    {
        "src": "carousel_R4_reviews.jpg",
        "dur": 3.20,
        "z0": 1.00,
        "z1": 1.09,
        "caps": ["דירוג 4.7 מתוך 5", "ביקורות אמיתיות מהאתר"],
        "gold": {0},
        "flash": 0.8,
        "mode": "card",
        "stars": True,
    },
    {
        "src": "carousel_R5_cta.jpg",
        "dur": 2.70,
        "z0": 1.00,
        "z1": 1.14,
        "caps": ["כתבו רוצה עכשיו", "לינק בתגובה או באתר"],
        "gold": {0},
        "flash": 1.0,
        "mode": "fill",
        "stars": False,
        "pulse": True,
    },
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(str(c) for c in cmd[:10]), "...")
    subprocess.run(cmd, check=True)


def duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(path),
            ],
            text=True,
        ).strip()
    )


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    path = HE_BOLD if bold else HE_REG
    return ImageFont.truetype(path, size)


def he_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    *,
    fnt: ImageFont.ImageFont,
    fill,
    stroke: int = 0,
    stroke_fill=(0, 0, 0),
) -> None:
    x, y = xy
    draw.text(
        (x, y),
        text,
        font=fnt,
        fill=fill,
        language="he",
        stroke_width=stroke,
        stroke_fill=stroke_fill,
        anchor="mm",
    )


def text_w(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont) -> int:
    bb = draw.textbbox((0, 0), text, font=fnt, language="he")
    return bb[2] - bb[0]


def blurred_fill(src: Image.Image) -> Image.Image:
    """Sharp card on clean navy — never blur the slide itself (ghost Hebrew)."""
    # Solid navy gradient bg (no blurred text bleed from the square creative).
    bg = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H
        d.line(
            [(0, y), (W, y)],
            fill=(
                int(NAVY[0] + 10 * t),
                int(NAVY[1] + 14 * t),
                int(NAVY[2] + 22 * t),
            ),
        )
    card = ImageOps.contain(src.convert("RGB"), (1040, 1040))
    x0 = (W - card.width) // 2
    y0 = (H - card.height) // 2 - 70
    out = bg.convert("RGBA")
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [x0 - 6, y0 + 16, x0 + card.width + 6, y0 + card.height + 26],
        radius=26,
        fill=(0, 0, 0, 140),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    out = Image.alpha_composite(out, shadow)
    rounded = Image.new("RGBA", card.size, (0, 0, 0, 0))
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, card.width - 1, card.height - 1], radius=20, fill=255
    )
    rounded.paste(card.convert("RGBA"), (0, 0))
    rounded.putalpha(mask)
    out.alpha_composite(rounded, (x0, y0))
    return out.convert("RGB")


def full_bleed(src: Image.Image) -> Image.Image:
    """Edge-to-edge cover crop — native Shorts feel."""
    return ImageOps.fit(src.convert("RGB"), (W, H), centering=(0.5, 0.38))


def card_on_navy(src: Image.Image) -> Image.Image:
    canvas = Image.new("RGB", (W, H), NAVY)
    draw = ImageDraw.Draw(canvas)
    for y in range(H):
        t = y / H
        draw.line(
            [(0, y), (W, y)],
            fill=(
                int(NAVY[0] + 12 * t),
                int(NAVY[1] + 16 * t),
                int(NAVY[2] + 26 * t),
            ),
        )
    card = ImageOps.contain(src.convert("RGB"), (1000, 1000))
    x0 = (W - card.width) // 2
    y0 = (H - card.height) // 2 - 60
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [x0 - 8, y0 + 18, x0 + card.width + 8, y0 + card.height + 28],
        radius=28,
        fill=(0, 0, 0, 120),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    out = Image.alpha_composite(canvas.convert("RGBA"), shadow)
    rounded = Image.new("RGBA", card.size, (0, 0, 0, 0))
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, card.width - 1, card.height - 1], radius=22, fill=255
    )
    rounded.paste(card.convert("RGBA"), (0, 0))
    rounded.putalpha(mask)
    out.alpha_composite(rounded, (x0, y0))
    return out.convert("RGB")


def draw_footer(im: Image.Image) -> Image.Image:
    out = im.convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # bottom bar
    d.rectangle([0, H - 168, W, H], fill=(0, 0, 0, 150))
    fnt = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30
    )
    label = "MinoxShop  |  minox-shop.co.il"
    bb = d.textbbox((0, 0), label, font=fnt)
    tw = bb[2] - bb[0]
    d.text(((W - tw) // 2, H - 112), label, font=fnt, fill=(*GOLD, 245))
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def draw_star(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    """Vector gold star — never tofu."""
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.42
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


def draw_captions(
    im: Image.Image,
    lines: list[str],
    gold_idx: set[int],
    *,
    pop: float,
    stars: bool = False,
) -> Image.Image:
    """Bottom punch captions (above footer) — sound-off, no header clash."""
    out = im.convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # overshoot pop: 0→1.12→1.0
    if pop < 0.55:
        scale = 0.82 + 0.30 * (pop / 0.55)
    else:
        scale = 1.12 - 0.12 * min(1.0, (pop - 0.55) / 0.45)
    sizes = [int(78 * scale), int(52 * scale), int(46 * scale)]
    line_h = [86, 62, 54]
    star_h = 52 if stars else 0
    plate_h = 40 + star_h + sum(line_h[min(i, 2)] for i in range(len(lines)))
    top = H - 188 - plate_h
    d.rounded_rectangle(
        [24, top, W - 24, top + plate_h],
        radius=26,
        fill=(0, 0, 0, int(190 + 45 * min(1.0, pop))),
        outline=(*GOLD, 240),
        width=4,
    )
    y = top + 22
    if stars:
        gap = 54
        x0 = W // 2 - 2 * gap
        for i in range(5):
            # 4 full + 5th slightly smaller = reads as 4.8
            r = 20 if i < 4 else 16
            draw_star(d, x0 + i * gap, y + 22, r, (*GOLD, 255))
        y += star_h
    for i, line in enumerate(lines):
        fnt = font(sizes[min(i, len(sizes) - 1)], bold=True)
        col = GOLD if i in gold_idx else WHITE
        he_text(
            d,
            (W // 2, y + line_h[min(i, 2)] // 2),
            line,
            fnt=fnt,
            fill=(*col, 255),
            stroke=3,
            stroke_fill=(0, 0, 0, 230),
        )
        y += line_h[min(i, 2)]
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def zoom_punch(im: Image.Image, amount: float) -> Image.Image:
    if amount <= 0.01:
        return im
    z = 1.0 + 0.20 * amount
    nw, nh = int(W * z), int(H * z)
    big = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - W) // 2
    y0 = (nh - H) // 2
    return big.crop((x0, y0, x0 + W, y0 + H))


def flash_cut(im: Image.Image, amount: float) -> Image.Image:
    """Brand gold flash on hard cuts — snappier than white."""
    if amount <= 0.02:
        return im
    gold = Image.new("RGB", (W, H), GOLD)
    return Image.blend(im, gold, min(0.62, amount * 0.72))


def resolve_src(beat: dict) -> Path:
    src = beat["src"]
    if isinstance(src, Path):
        return src
    return SLIDES_DIR / src


def render_beat_frames(beat: dict, idx: int, n: int) -> Path:
    del n  # kept for call-site compatibility
    src = Image.open(resolve_src(beat)).convert("RGB")
    mode = beat["mode"]
    if mode == "bleed":
        base = full_bleed(src)
    elif mode == "fill":
        base = blurred_fill(src)
    else:
        base = card_on_navy(src)
    base = draw_footer(base)

    frames_dir = WORK / f"frames_{idx:02d}"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    total = max(1, int(round(beat["dur"] * FPS)))
    z0, z1 = beat["z0"], beat["z1"]

    for f in range(total):
        t = f / max(1, total - 1)
        # ease
        u = t * t * (3 - 2 * t)
        z = z0 + (z1 - z0) * u
        # zoom via crop
        nw, nh = int(W * z), int(H * z)
        big = base.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (nw - W) // 2
        y0 = max(0, (nh - H) // 2 - int(20 * (z - 1)))
        frame = big.crop((x0, y0, x0 + W, y0 + H))

        hold_n = int(0.45 * FPS) if beat.get("thumb_hold") else 0
        if beat.get("thumb_hold") and f < hold_n:
            # Thumbnail-safe open: sharp R1 + full captions, no flash/punch.
            punch = 0.0
            pop = 1.0
        else:
            # punch-in first 6 frames (after optional thumb hold)
            local_f = f - hold_n
            punch = max(0.0, 1.0 - local_f / 6.0) * beat["flash"]
            pop = min(1.0, local_f / max(1, int(0.28 * FPS)))
            if beat.get("thumb_hold"):
                pop = 1.0  # keep hook text readable through the whole open
        frame = zoom_punch(frame, punch)
        frame = flash_cut(frame, punch)

        # optional end pulse on CTA
        if beat.get("pulse") and f > total - int(0.65 * FPS):
            pop = 0.82 + 0.18 * abs(((total - f) % 7) / 3.5 - 1.0)
        frame = draw_captions(
            frame,
            beat["caps"],
            beat["gold"],
            pop=pop,
            stars=bool(beat.get("stars")),
        )

        frame.save(frames_dir / f"f_{f:04d}.jpg", quality=93)

    clip = WORK / f"clip_{idx:02d}.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(frames_dir / "f_%04d.jpg"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-r",
            str(FPS),
            str(clip),
        ]
    )
    return clip


def concat_hard(clips: list[Path], dst: Path) -> None:
    lst = WORK / "concat.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-r",
            str(FPS),
            str(dst),
        ]
    )


def write_punch_bed(total: float, wav_path: Path) -> Path:
    """Interesting no-VO bed: dark pulse + cut hits + light melody."""
    sr = 44100
    n = int(sr * total)
    t = np.arange(n, dtype=np.float64) / sr

    # breathing dark pad
    pad = (
        0.045 * np.sin(2 * np.pi * 55 * t)
        + 0.028 * np.sin(2 * np.pi * 82.5 * t)
        + 0.018 * np.sin(2 * np.pi * 110 * t)
    ) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.22 * t))

    # rhythmic pulse ~100 BPM
    bpm = 100.0
    beat = (t * bpm / 60.0) % 1.0
    kick_env = np.exp(-beat * 14.0) * (beat < 0.35)
    kick = kick_env * 0.22 * np.sin(2 * np.pi * (70 - 25 * beat) * t)
    hat = ((beat > 0.48) & (beat < 0.56)).astype(np.float64) * 0.035 * np.sin(
        2 * np.pi * 4200 * t
    )

    # light suspense motif (minor)
    motif = np.zeros(n, dtype=np.float64)
    notes = [130.81, 155.56, 196.0, 233.08]  # C3 Eb3 G3 Bb3
    for i, f0 in enumerate(notes):
        start = 0.35 + i * 0.55
        for rep in range(int(total / 2.4) + 1):
            s = start + rep * 2.4
            if s >= total:
                break
            idx0 = int(s * sr)
            span = int(0.42 * sr)
            if idx0 + span > n:
                continue
            tt = np.arange(span) / sr
            env = np.sin(np.pi * np.clip(tt / 0.42, 0, 1)) ** 1.2
            motif[idx0 : idx0 + span] += 0.05 * env * np.sin(2 * np.pi * f0 * tt)

    audio = (pad + kick + hat + motif).astype(np.float32)

    # hard cut thumps aligned to slide starts
    t0 = 0.0
    for beat_i, b in enumerate(BEATS):
        idx = int(t0 * sr)
        span = int(0.07 * sr)
        if idx + span < n:
            amp = 0.28 if beat_i == 0 else 0.18
            freq = 95 if beat_i == 0 else (140 if beat_i % 2 else 88)
            click = np.sin(2 * np.pi * freq * np.arange(span) / sr) * np.linspace(
                amp, 0, span
            )
            audio[idx : idx + span] += click.astype(np.float32)
        t0 += float(b["dur"])

    # fade out
    fade = int(1.1 * sr)
    if fade < n:
        audio[-fade:] *= np.linspace(1.0, 0.0, fade).astype(np.float32)
    audio[: int(0.25 * sr)] *= np.linspace(0.0, 1.0, int(0.25 * sr)).astype(np.float32)

    audio = np.clip(audio * 1.35, -0.92, 0.92)
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())

    # also write aac mix for mux convenience
    aac = wav_path.with_suffix(".m4a")
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(wav_path),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(aac),
        ]
    )
    return aac


def build_audio(total: float, dst: Path) -> None:
    """No VO — punchy custom bed only."""
    wav = WORK / "punch_bed.wav"
    aac = write_punch_bed(total, wav)
    if Path(aac) != dst:
        shutil.copy2(aac, dst)


def mux(video: Path, audio: Path, dst: Path) -> None:
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
            str(dst),
        ]
    )


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    n = len(BEATS)
    clips = [render_beat_frames(b, i, n) for i, b in enumerate(BEATS)]
    body = WORK / "body.mp4"
    concat_hard(clips, body)
    final = OUT_DIR / "MinoxShop_yt_carousel_reach_slides.mp4"
    # Silent master — add YouTube Shorts music in the upload editor
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(body),
            "-an",
            "-c:v",
            "copy",
            "-movflags",
            "+faststart",
            str(final),
        ]
    )

    cover = OUT_DIR / "MinoxShop_yt_carousel_reach_slides_COVER.jpg"
    # Same as frame 0 — YouTube Shorts has no custom cover; start IS the thumb.
    hook = next(b for b in BEATS if str(b["src"]).endswith("carousel_R1_hook.jpg"))
    first = blurred_fill(Image.open(resolve_src(hook)))
    first = draw_footer(first)
    first = draw_captions(first, hook["caps"], hook["gold"], pop=1.0, stars=False)
    first.save(cover, quality=94)

    shutil.copy2(final, PUBLIC / "yt-carousel-reach-slides.mp4")
    shutil.copy2(cover, PUBLIC / "yt-carousel-reach-slides-cover.jpg")
    print("DONE", final, "dur", duration(final))


if __name__ == "__main__":
    main()
