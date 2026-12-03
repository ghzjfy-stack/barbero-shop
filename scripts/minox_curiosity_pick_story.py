#!/usr/bin/env python3
"""MinoxShop — curiosity pick Instagram Story (numbered 1–4).

ADD-ON only: does not touch foam-melt reels.
Format inspired by nail-swatch polls: numbered options + open question.
1080×1920 still (+ optional quiet mp4 for upload).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1080, 1920
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-curiosity-pick-story"
ASSETS = OUT / "assets"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
WHITE = (252, 250, 245)
GOLD = (255, 210, 88)
INK = (12, 14, 22)
NAVY = (8, 14, 28)
RLM = "\u200f"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B, size)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover_crop(im: Image.Image, box: tuple[float, float, float, float], size: tuple[int, int]) -> Image.Image:
    """box = (left, top, right, bottom) as fractions of source."""
    im = im.convert("RGB")
    x0, y0, x1, y1 = box
    crop = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    # cover into tile
    tw, th = size
    scale = max(tw / crop.width, th / crop.height)
    nw, nh = max(tw, int(crop.width * scale)), max(th, int(crop.height * scale))
    r = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (nw - tw) // 2
    y = (nh - th) // 2
    return r.crop((x, y, x + tw, y + th))


def grade(im: Image.Image, contrast=1.18, bright=0.9, color=0.95) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=120, threshold=2))


def soft_vignette(im: Image.Image, strength: float = 0.55) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    w, h = im.size
    for i in range(90):
        a = int(140 * strength * (i / 90) ** 1.4)
        d.rectangle([i, i, w - 1 - i, h - 1 - i], outline=(0, 0, 0, a))
    wash = wash.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(base, wash).convert("RGB")


def number_badge(n: int, size: int = 72) -> Image.Image:
    """Black rounded square + white number — nail-poll style."""
    pad = 4
    layer = Image.new("RGBA", (size + pad * 2, size + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([pad, pad, pad + size, pad + size], 14, fill=(8, 8, 10, 235))
    fnt = font(int(size * 0.55))
    txt = str(n)
    tw, th, bb = measure(txt, fnt)
    x = pad + (size - tw) // 2 - bb[0]
    y = pad + (size - th) // 2 - bb[1] - 2
    d.text((x, y), txt, font=fnt, fill=(*WHITE, 255))
    return layer


def build_tiles() -> list[tuple[Image.Image, str]]:
    before = Image.open(ASSETS / "ba-before.jpg")
    after = Image.open(ASSETS / "ba-after.jpg")
    scalp = Image.open(ASSETS / "scalp.jpg")

    # Four “which looks like you” reads — all identifiable scalps (nail-poll style)
    tiles = [
        (cover_crop(before, (0.28, 0.22, 0.72, 0.66), (500, 520)), "tight"),   # 1 tighter crown
        (cover_crop(before, (0.12, 0.05, 0.88, 0.80), (500, 520)), "wide"),    # 2 wider frame
        (cover_crop(scalp, (0.10, 0.06, 0.90, 0.72), (500, 520)), "close"),    # 3 extreme scalp
        (cover_crop(after, (0.20, 0.12, 0.80, 0.72), (500, 520)), "alt"),      # 4 second look
    ]
    out = []
    for im, tag in tiles:
        im = grade(im, 1.22, 0.88, 0.92)
        im = soft_vignette(im, 0.4)
        out.append((im, tag))
    return out


def compose() -> Image.Image:
    # Atmosphere — navy field, not flat white
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.7)) ** 2 + ((yy - H * 0.35) / (H * 0.55)) ** 2)
    arr = arr + np.array((28, 48, 88), np.float32) * (np.clip(1.05 - r, 0, 1)[..., None] ** 1.4)
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Brand — small, top (story UI safe)
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    logo.thumbnail((78, 78), Image.Resampling.LANCZOS)
    canvas.alpha_composite(logo, ((W - logo.width) // 2, 52))

    # Headline — curiosity, not a sales dump
    d = ImageDraw.Draw(canvas)
    title = RLM + "איזה דומה לך?"
    fnt = font(54)
    tw, th, bb = measure(title, fnt)
    tx = (W - tw) // 2 - bb[0]
    ty = 148 - bb[1]
    # soft backdrop
    d.rounded_rectangle([tx - 28, ty - 14, tx + tw + 28, ty + th + 14], 18, fill=(0, 0, 0, 170))
    d.text((tx + 2, ty + 2), title, font=fnt, fill=(0, 0, 0, 180))
    d.text((tx, ty), title, font=fnt, fill=(*WHITE, 255))

    tiles = build_tiles()
    # 2×2 grid
    gap = 18
    tile_w, tile_h = 500, 520
    grid_w = tile_w * 2 + gap
    grid_x0 = (W - grid_w) // 2
    grid_y0 = 240
    labels = ["1", "2", "3", "4"]  # badge only — nail style

    for i, ((tile, _tag), _lab) in enumerate(zip(tiles, labels)):
        col, row = i % 2, i // 2
        x = grid_x0 + col * (tile_w + gap)
        y = grid_y0 + row * (tile_h + gap)
        # rounded mask
        mask = Image.new("L", (tile_w, tile_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile_w - 1, tile_h - 1], 28, fill=255)
        rounded = Image.new("RGBA", (tile_w, tile_h), (0, 0, 0, 0))
        rounded.paste(tile.convert("RGBA"), (0, 0))
        rounded.putalpha(mask)
        # subtle ring
        ring = Image.new("RGBA", (tile_w, tile_h), (0, 0, 0, 0))
        ImageDraw.Draw(ring).rounded_rectangle([1, 1, tile_w - 2, tile_h - 2], 28, outline=(255, 255, 255, 40), width=2)
        rounded = Image.alpha_composite(rounded, ring)
        canvas.alpha_composite(rounded, (x, y))
        badge = number_badge(i + 1, 70)
        canvas.alpha_composite(badge, (x + 18, y + 18))

    # Leave bottom clear for the real IG Question sticker (don't fake the UI)
    sub = "כתוב מספר  " + "\u200e1–4"  # LRM keeps digits LTR in RTL line
    sf = font(36)
    sw, sh, sbb = measure(sub, sf)
    sx = (W - sw) // 2 - sbb[0]
    sy = grid_y0 + 2 * (tile_h + gap) + 36 - sbb[1]
    d.rounded_rectangle([sx - 28, sy - 14, sx + sw + 28, sy + sh + 14], 18, fill=(0, 0, 0, 165))
    d.text((sx, sy), sub, font=sf, fill=(*GOLD, 255))

    # Soft grain
    rng = np.random.default_rng(9)
    rgb = np.asarray(canvas.convert("RGB")).astype(np.float32)
    noise = rng.normal(0, 3.5, (H, W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(rgb + noise, 0, 255).astype(np.uint8), "RGB")


def encode_still_mp4(still: Path, out_mp4: Path, seconds: float = 5.0) -> None:
    """Quiet loop so Story upload works as video if needed."""
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(still),
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v", "libx264", "-t", str(seconds), "-pix_fmt", "yuv420p", "-crf", "20",
            "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    still = compose()
    jpg = OUT / "MinoxShop_curiosity_pick_story.jpg"
    cover = OUT / "MinoxShop_curiosity_pick_COVER.jpg"
    still.save(jpg, quality=95, optimize=True)
    still.save(cover, quality=95, optimize=True)
    shutil.copy2(jpg, ART / "DOWNLOAD_MinoxShop_curiosity_pick_story.jpg")
    shutil.copy2(jpg, ART / "curiosity_pick_story.jpg")
    shutil.copy2(jpg, SOCIAL / "minox-curiosity-pick-story.jpg")
    shutil.copy2(cover, SOCIAL / "minox-curiosity-pick-story-cover.jpg")

    mp4 = OUT / "MinoxShop_curiosity_pick_story_5s.mp4"
    encode_still_mp4(jpg, mp4, 5.0)
    shutil.copy2(mp4, SOCIAL / "minox-curiosity-pick-story.mp4")
    shutil.copy2(mp4, ART / "DOWNLOAD_MinoxShop_curiosity_pick_story_5s.mp4")
    print("Wrote", jpg, jpg.stat().st_size, "·", mp4, mp4.stat().st_size)


if __name__ == "__main__":
    main()
