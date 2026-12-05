#!/usr/bin/env python3
"""MinoxShop — clean viral static: פאה vs קצף (v2 copy).

Spoken Hebrew. Less ad-speak. More air.
1080×1350 feed + 1080×1920 story.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reels" / "static-wig-truth"
ASSETS = OUT_DIR / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

W, H = 1080, 1350

BONE = (250, 247, 240)
GOLD = (214, 178, 98)
MUTED = (168, 162, 150)
SOFT = (210, 205, 195)

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(size: int, *, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def text_size(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_line(
    im: Image.Image,
    text: str,
    *,
    y: int,
    size: int,
    fill: tuple[int, int, int],
    bold: bool = True,
    canvas_w: int | None = None,
) -> int:
    cw = canvas_w or im.width
    fnt = font(size, bold=bold)
    tw, th, bb = text_size(text, fnt)
    d = ImageDraw.Draw(im)
    d.text(((cw - tw) // 2 - bb[0], y - bb[1]), text, font=fnt, fill=fill, language="he")
    return th


def cover(im: Image.Image, tw: int, th: int, focus_y: float = 0.45) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height)
    nw, nh = max(tw, int(im.width * scale)), max(th, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (nw - tw) // 2
    y = int(max(0, min(nh - th, (nh - th) * focus_y)))
    return r.crop((x, y, x + tw, y + th))


def soft_grain(im: Image.Image, amount: float = 5.0) -> Image.Image:
    arr = np.array(im).astype(np.float32)
    rng = np.random.default_rng(3)
    noise = rng.normal(0, amount, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def atmosphere(w: int, h: int, lace_path: Path, *, focus_y: float) -> Image.Image:
    """Quiet dark field — lace barely there as texture, not the hero."""
    lace = cover(Image.open(lace_path), w, h, focus_y=focus_y)
    lace = ImageEnhance.Brightness(lace).enhance(0.28)
    lace = ImageEnhance.Color(lace).enhance(0.45)
    lace = ImageEnhance.Contrast(lace).enhance(1.05)
    lace = lace.filter(ImageFilter.GaussianBlur(1.2))

    arr = np.array(lace, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    # deep navy wash
    navy = np.zeros_like(arr)
    navy[:] = (7, 10, 20)
    spot = np.clip(
        1.05 - np.sqrt(((xx - w * 0.5) / (w * 0.7)) ** 2 + ((yy - h * 0.32) / (h * 0.55)) ** 2),
        0,
        1,
    )
    navy += np.array((22, 34, 58), np.float32) * spot[..., None] ** 1.3
    # mix: mostly navy, lace only as whisper
    mix = navy * 0.82 + arr * 0.18
    # bottom fade for product
    bot = (yy / h) ** 1.6
    mix = mix * (1.0 - bot * 0.35)[..., None]
    return Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def product_plate(kit_path: Path, plate_w: int, plate_h: int) -> Image.Image:
    kit = Image.open(kit_path).convert("RGB")
    plate = Image.new("RGB", (plate_w, plate_h), (246, 243, 238))
    sw, sh = kit.size
    sc = min((plate_w - 56) / sw, (plate_h - 44) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    plate.paste(kit.resize((nw, nh), Image.Resampling.LANCZOS), ((plate_w - nw) // 2, (plate_h - nh) // 2))
    mask = Image.new("L", (plate_w, plate_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, plate_w - 1, plate_h - 1], 26, fill=255)
    out = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    out.paste(plate, (0, 0))
    out.putalpha(mask)
    return out


def compose(w: int, h: int, *, story: bool) -> Image.Image:
    lace = ASSETS / ("lace2.jpg" if story else "lace.jpg")
    base = atmosphere(w, h, lace, focus_y=0.42 if story else 0.50)

    # Logo — small, calm
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    lw = 120 if story else 130
    lh = int(logo.height * (lw / logo.width))
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    top = 110 if story else 42
    base.alpha_composite(logo, ((w - lw) // 2, top))

    # --- Clean spoken copy ---
    # פאה זה לא שיער.
    # זה מחזיק עד שהרוח מגיעה.
    # קצף — זה שלך.
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = 200 if story else 160

    y += draw_line(layer, "פאה זה לא שיער.", y=y, size=64 if story else 58, fill=BONE) + (28 if story else 22)
    y += draw_line(layer, "זה מחזיק", y=y, size=44 if story else 40, fill=SOFT, bold=False) + 8
    y += draw_line(layer, "עד שהרוח מגיעה.", y=y, size=44 if story else 40, fill=SOFT, bold=False) + (40 if story else 32)

    # thin gold rule
    d = ImageDraw.Draw(layer)
    d.line([(w // 2 - 48, y), (w // 2 + 48, y)], fill=(*GOLD, 170), width=2)
    y += 28 if story else 24

    y += draw_line(layer, "קצף — זה שלך.", y=y, size=52 if story else 48, fill=GOLD) + 6
    y += draw_line(layer, "מקורי. עד הבית.", y=y, size=34 if story else 30, fill=MUTED, bold=False)

    base.alpha_composite(layer)

    # Product — quieter, lower
    pw, ph = (760, 430) if story else (680, 380)
    plate = product_plate(ASSETS / "product-main.png", pw, ph)
    ox = (w - pw) // 2
    oy = h - ph - (200 if story else 110)
    shad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 6, oy + 10, ox + pw + 6, oy + ph + 10], 26, fill=(0, 0, 0, 100)
    )
    shad = shad.filter(ImageFilter.GaussianBlur(16))
    base.alpha_composite(shad)
    base.alpha_composite(plate, (ox, oy))

    # Footer — one quiet line
    foot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fy = h - (130 if story else 58)
    draw_line(foot, "הקישור בתגובה", y=fy, size=26 if story else 24, fill=MUTED, bold=False, canvas_w=w)
    base.alpha_composite(foot)

    out = soft_grain(base.convert("RGB"), 4.5)
    return ImageEnhance.Contrast(out).enhance(1.04)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose(1080, 1350, story=False)
    story = compose(1080, 1920, story=True)

    feed_path = OUT_DIR / "MinoxShop_static_wig_truth_FEED.jpg"
    story_path = OUT_DIR / "MinoxShop_static_wig_truth_STORY.jpg"
    feed.save(feed_path, quality=94, optimize=True)
    story.save(story_path, quality=94, optimize=True)

    shutil.copy2(feed_path, SOCIAL / "static-wig-truth-feed.jpg")
    shutil.copy2(story_path, SOCIAL / "static-wig-truth-story.jpg")
    shutil.copy2(feed_path, EXPORTS / "MinoxShop-static-wig-truth-FEED.jpg")
    shutil.copy2(story_path, EXPORTS / "MinoxShop-static-wig-truth-STORY.jpg")
    for src, name in (
        (feed_path, "DOWNLOAD_static_wig_truth_FEED.jpg"),
        (story_path, "DOWNLOAD_static_wig_truth_STORY.jpg"),
    ):
        shutil.copy2(src, ART / name)

    print(f"FEED  → {feed_path}")
    print(f"STORY → {story_path}")


if __name__ == "__main__":
    main()
