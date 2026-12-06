#!/usr/bin/env python3
"""YouTube Shorts slideshow from Meta Reach v3 carousel stills.

Square pharmacy slides → vertical 1080x1920 presentation with soft
Ken Burns + crossfades + gentle music bed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SLIDES_DIR = ROOT / "public" / "social" / "meta-content-pack"
OUT_DIR = ROOT / "reels" / "yt-carousel-reach-slides"
WORK = OUT_DIR / "out"
PUBLIC = ROOT / "public" / "social"
BED = ROOT / "reels" / "yt-foam-weeks-v19" / "out" / "bed.wav"

W, H, FPS = 1080, 1920, 30
SLIDE_DUR = 2.95
XFADE = 0.5
NAVY = (8, 18, 42)

# (filename, z0, z1, extra_hold_seconds)
SLIDES = [
    ("carousel_R1_hook.jpg", 1.00, 1.06, 0.35),
    ("carousel_R2_men.jpg", 1.05, 1.00, 0.0),
    ("carousel_R3_bestseller.jpg", 1.00, 1.055, 0.15),
    ("carousel_R3b_women.jpg", 1.05, 1.00, 0.0),
    ("carousel_R4_reviews.jpg", 1.00, 1.04, 1.35),  # readable reviews
    ("carousel_R5_cta.jpg", 1.00, 1.06, 0.55),
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd[:8]), "...")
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


def vertical_plate(src: Path) -> Image.Image:
    """Square slide centered on tall navy canvas with soft card shadow."""
    card = ImageOps.contain(Image.open(src).convert("RGB"), (980, 980))
    canvas = Image.new("RGB", (W, H), NAVY)
    # subtle top→bottom lift
    draw = ImageDraw.Draw(canvas)
    for y in range(H):
        t = y / H
        r = int(NAVY[0] + 10 * t)
        g = int(NAVY[1] + 14 * t)
        b = int(NAVY[2] + 22 * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    x0 = (W - card.width) // 2
    y0 = (H - card.height) // 2 - 40
    sd.rounded_rectangle(
        [x0 - 8, y0 + 18, x0 + card.width + 8, y0 + card.height + 28],
        radius=28,
        fill=(0, 0, 0, 110),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow)

    rounded = Image.new("RGBA", card.size, (0, 0, 0, 0))
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, card.width - 1, card.height - 1], radius=22, fill=255
    )
    rounded.paste(card.convert("RGBA"), (0, 0))
    rounded.putalpha(mask)
    canvas.alpha_composite(rounded, (x0, y0))

    # subtle brand footer (Latin — always crisp)
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28
        )
    except OSError:
        font = ImageFont.load_default()
    foot = ImageDraw.Draw(canvas)
    label = "MinoxShop  ·  minox-shop.co.il"
    bbox = foot.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    foot.text(
        ((W - tw) // 2, H - 130),
        label,
        font=font,
        fill=(212, 175, 95, 230),
    )
    return canvas.convert("RGB")


def still_kb(im: Image.Image, dst: Path, t: float, *, z0: float, z1: float) -> None:
    still = WORK / f"{dst.stem}_still.jpg"
    im.save(still, quality=95)
    frames = max(1, int(round(t * FPS)))
    # zoompan needs oversized input; scale first then pan
    vf = (
        f"scale=8000:-1,"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(still),
            "-vf",
            vf,
            "-t",
            str(t),
            "-r",
            str(FPS),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            str(dst),
        ]
    )


def xfade(a: Path, b: Path, dst: Path, *, overlap: float = XFADE) -> None:
    da = duration(a)
    offset = max(0.05, da - overlap)
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(a),
            "-i",
            str(b),
            "-filter_complex",
            f"[0:v][1:v]xfade=transition=fade:duration={overlap}:offset={offset},format=yuv420p",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-r",
            str(FPS),
            str(dst),
        ]
    )


def mux_audio(video: Path, bed: Path, dst: Path) -> None:
    vd = duration(video)
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video),
            "-stream_loop",
            "-1",
            "-i",
            str(bed),
            "-filter_complex",
            f"[1:a]volume=0.22,afade=t=in:st=0:d=0.8,afade=t=out:st={max(0.2, vd - 1.2)}:d=1.2[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-t",
            str(vd),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-shortest",
            str(dst),
        ]
    )


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    for i, (name, z0, z1, extra) in enumerate(SLIDES, start=1):
        src = SLIDES_DIR / name
        if not src.exists():
            raise SystemExit(f"missing slide: {src}")
        plate = vertical_plate(src)
        plate_path = WORK / f"plate_{i:02d}.jpg"
        plate.save(plate_path, quality=95)
        clip = WORK / f"clip_{i:02d}.mp4"
        dur = SLIDE_DUR + extra
        still_kb(plate, clip, dur, z0=z0, z1=z1)
        clips.append(clip)

    merged = clips[0]
    for i, nxt in enumerate(clips[1:], start=1):
        out = WORK / f"merge_{i:02d}.mp4"
        xfade(merged, nxt, out)
        merged = out

    final = OUT_DIR / "MinoxShop_yt_carousel_reach_slides.mp4"
    if BED.exists():
        mux_audio(merged, BED, final)
    else:
        shutil.copy2(merged, final)

    # cover = first slide vertical plate
    cover = OUT_DIR / "MinoxShop_yt_carousel_reach_slides_COVER.jpg"
    Image.open(WORK / "plate_01.jpg").save(cover, quality=94)
    public_mp4 = PUBLIC / "yt-carousel-reach-slides.mp4"
    public_cover = PUBLIC / "yt-carousel-reach-slides-cover.jpg"
    shutil.copy2(final, public_mp4)
    shutil.copy2(cover, public_cover)

    print("DONE", final)
    print("dur", duration(final))
    print("public", public_mp4)


if __name__ == "__main__":
    main()
