#!/usr/bin/env python3
"""YouTube Shorts — explosive Reach carousel presentation (cold audience).

Full-bleed plates, hard-cut punches, kinetic Hebrew captions, VO + bed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SLIDES_DIR = ROOT / "public" / "social" / "meta-content-pack"
OUT_DIR = ROOT / "reels" / "yt-carousel-reach-slides"
WORK = OUT_DIR / "out"
PUBLIC = ROOT / "public" / "social"
BED = ROOT / "reels" / "yt-foam-weeks-v19" / "out" / "bed.wav"
VO_DIR = ROOT / "reels" / "yt-foam-weeks-v19" / "assets" / "vo"

W, H, FPS = 1080, 1920, 30
NAVY = (6, 14, 34)
GOLD = (232, 190, 72)
WHITE = (255, 255, 255)
# Arimo covers Hebrew + digits + ₪ (NotoSansHebrew lacks ASCII digits)
HE_BOLD = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
HE_REG = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

# beat: (src, dur, z0, z1, caption_lines, caption_gold_idx, flash)
BEATS: list[dict] = [
    {
        "src": "carousel_R1_hook.jpg",
        "dur": 2.15,
        "z0": 1.00,
        "z1": 1.10,
        "caps": ["עצרו פה", "רואים קרקפת? זה לא נעלם לבד"],
        "gold": {0},
        "flash": 0.9,
        "mode": "fill",
    },
    {
        "src": "carousel_R2_men.jpg",
        "dur": 1.85,
        "z0": 1.08,
        "z1": 1.00,
        "caps": ["₪400", "מארז גברים · 3 חודשים"],
        "gold": {0},
        "flash": 0.6,
        "mode": "fill",
    },
    {
        "src": "carousel_R3_bestseller.jpg",
        "dur": 2.05,
        "z0": 1.00,
        "z1": 1.09,
        "caps": ["₪758 · נמכר ביותר", "חיסכון 240 ₪"],
        "gold": {0, 1},
        "flash": 0.75,
        "mode": "fill",
    },
    {
        "src": "carousel_R3b_women.jpg",
        "dur": 1.75,
        "z0": 1.07,
        "z1": 1.00,
        "caps": ["₪400 לנשים", "פעם ביום · 4 חודשים"],
        "gold": {0},
        "flash": 0.55,
        "mode": "fill",
    },
    {
        "src": "carousel_R4_reviews.jpg",
        "dur": 3.35,
        "z0": 1.00,
        "z1": 1.05,
        "caps": ["4.8 מהאתר", "שינוי אמיתי אחרי 3 חודשים"],
        "gold": {0},
        "flash": 0.5,
        "mode": "card",
    },
    {
        "src": "carousel_R5_cta.jpg",
        "dur": 2.85,
        "z0": 1.00,
        "z1": 1.08,
        "caps": ["כתבו רוצה", "לינק בתגובה / באתר"],
        "gold": {0},
        "flash": 0.8,
        "mode": "fill",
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
    """Full-bleed photo: blurred cover bg + sharp contain card."""
    cover = ImageOps.fit(src.convert("RGB"), (W, H), centering=(0.5, 0.42))
    bg = cover.filter(ImageFilter.GaussianBlur(28))
    # darken
    arr = np.asarray(bg).astype(np.float32) * 0.42
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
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
    label = "MinoxShop  ·  minox-shop.co.il"
    bb = d.textbbox((0, 0), label, font=fnt)
    tw = bb[2] - bb[0]
    d.text(((W - tw) // 2, H - 112), label, font=fnt, fill=(*GOLD, 245))
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def draw_progress(im: Image.Image, idx: int, n: int) -> Image.Image:
    out = im.convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    gap, r = 16, 7
    total = n * (2 * r) + (n - 1) * gap
    x = (W - total) // 2 + r
    y = 48  # top — free of bottom captions/footer
    for i in range(n):
        if i == idx:
            d.ellipse([x - r - 2, y - r - 2, x + r + 2, y + r + 2], fill=(*GOLD, 255))
        else:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 100))
        x += 2 * r + gap
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def draw_captions(
    im: Image.Image,
    lines: list[str],
    gold_idx: set[int],
    *,
    pop: float,
) -> Image.Image:
    """Bottom punch captions (above footer) — sound-off, no header clash."""
    out = im.convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    scale = 0.88 + 0.12 * min(1.0, pop)
    sizes = [int(68 * scale), int(48 * scale), int(44 * scale)]
    line_h = [78, 58, 54]
    plate_h = 36 + sum(line_h[min(i, 2)] for i in range(len(lines)))
    top = H - 188 - plate_h
    # gold edge bar
    d.rounded_rectangle(
        [36, top, W - 36, top + plate_h],
        radius=24,
        fill=(0, 0, 0, int(175 + 50 * min(1.0, pop))),
        outline=(*GOLD, 220),
        width=3,
    )
    y = top + 28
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
    z = 1.0 + 0.14 * amount
    nw, nh = int(W * z), int(H * z)
    big = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - W) // 2
    y0 = (nh - H) // 2
    return big.crop((x0, y0, x0 + W, y0 + H))


def flash_white(im: Image.Image, amount: float) -> Image.Image:
    if amount <= 0.02:
        return im
    white = Image.new("RGB", (W, H), (255, 255, 255))
    return Image.blend(im, white, min(0.75, amount))


def render_beat_frames(beat: dict, idx: int, n: int) -> Path:
    src = Image.open(SLIDES_DIR / beat["src"]).convert("RGB")
    base = blurred_fill(src) if beat["mode"] == "fill" else card_on_navy(src)
    base = draw_footer(base)
    base = draw_progress(base, idx, n)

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

        # punch-in first 6 frames
        punch = max(0.0, 1.0 - f / 6.0) * beat["flash"]
        frame = zoom_punch(frame, punch)
        frame = flash_white(frame, punch * 0.55)

        # captions pop in first 0.35s then hold
        pop = min(1.0, f / max(1, int(0.28 * FPS)))
        frame = draw_captions(frame, beat["caps"], beat["gold"], pop=pop)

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


def build_audio(total: float, dst: Path) -> None:
    """Bed + hook/alone/price VO stingers, ducked."""
    vo_hook = VO_DIR / "01_hook.mp3"
    vo_alone = VO_DIR / "02_alone.mp3"
    vo_price = VO_DIR / "09_price.mp3"
    # timeline: hook@0, alone@1.9, price@4.2
    fc = (
        f"[1:a]aresample=44100,volume=1.15,afade=t=in:st=0:d=0.05,afade=t=out:st=1.2:d=0.25[v0];"
        f"[2:a]aresample=44100,volume=1.05,adelay=1900|1900,afade=t=out:st=1.6:d=0.3[v1];"
        f"[3:a]aresample=44100,volume=1.1,adelay=4200|4200,afade=t=out:st=0.85:d=0.25[v2];"
        f"[0:a]aresample=44100,volume=0.28,afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.3, total - 1.1)}:d=1.0[bed];"
        f"[bed][v0][v1][v2]amix=inputs=4:duration=first:dropout_transition=0:normalize=0[aout]"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(BED),
            "-i",
            str(vo_hook),
            "-i",
            str(vo_alone),
            "-i",
            str(vo_price),
            "-filter_complex",
            fc,
            "-map",
            "[aout]",
            "-t",
            str(total),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(dst),
        ]
    )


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
    total = duration(body)
    audio = WORK / "mix.m4a"
    build_audio(total, audio)
    final = OUT_DIR / "MinoxShop_yt_carousel_reach_slides.mp4"
    mux(body, audio, final)

    cover = OUT_DIR / "MinoxShop_yt_carousel_reach_slides_COVER.jpg"
    # explosive cover = first frame with captions
    first = blurred_fill(Image.open(SLIDES_DIR / BEATS[0]["src"]))
    first = draw_footer(first)
    first = draw_progress(first, 0, n)
    first = draw_captions(first, BEATS[0]["caps"], BEATS[0]["gold"], pop=1.0)
    first = zoom_punch(first, 0.35)
    first.save(cover, quality=94)

    shutil.copy2(final, PUBLIC / "yt-carousel-reach-slides.mp4")
    shutil.copy2(cover, PUBLIC / "yt-carousel-reach-slides-cover.jpg")
    print("DONE", final, "dur", duration(final))


if __name__ == "__main__":
    main()
