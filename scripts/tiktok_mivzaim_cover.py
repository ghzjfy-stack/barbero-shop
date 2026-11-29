#!/usr/bin/env python3
"""TikTok highlight cover for מבצעים — matches TikTok נשים style.

Style (from live TikTok profile):
- Navy fill
- Thin gold ring near edge
- White product plate (centered)
- Large white Hebrew title below plate
- Small gold subtitle under title
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "reels" / "bf-last-hours-story"
PRODUCT = OUT_DIR / "assets" / "rogaine-foam-men.png"

SIZE = 1080
NAVY = (10, 24, 52)
GOLD_RING = (214, 180, 100)
GOLD_TEXT = (255, 214, 90)  # brighter — readable on navy (not swallowed)
WHITE = (255, 255, 255)
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_width(text: str, fnt: ImageFont.ImageFont) -> int:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0]


def text_bottom(text: str, fnt: ImageFont.ImageFont) -> int:
    """Ink bottom relative to draw.text origin (Pillow getbbox)."""
    return fnt.getbbox(text)[3]


def make_cover() -> Image.Image:
    img = Image.new("RGB", (SIZE, SIZE), NAVY)
    draw = ImageDraw.Draw(img)

    # Thin gold rings (match נשים)
    cx = cy = SIZE // 2
    for r, width in ((500, 3), (486, 2)):
        draw.ellipse(
            (cx - r, cy - r, cx + r, cy + r),
            outline=GOLD_RING,
            width=width,
        )

    # White product plate — compact like TikTok נשים (small square, upper center)
    plate = 360
    plate_x = (SIZE - plate) // 2
    plate_y = 220
    product = Image.open(PRODUCT).convert("RGB")
    fitted = ImageOps.contain(product, (plate - 36, plate - 36), Image.Resampling.LANCZOS)
    plate_img = Image.new("RGB", (plate, plate), WHITE)
    px = (plate - fitted.width) // 2
    py = (plate - fitted.height) // 2
    plate_img.paste(fitted, (px, py))
    mask = Image.new("L", (plate, plate), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, plate - 1, plate - 1), radius=12, fill=255)
    img.paste(plate_img, (plate_x, plate_y), mask)

    # Title + subtitle — clear gap so price is not swallowed by title ink
    title = "מבצעים"
    # Visual Hebrew order with shekel + digits (Arimo has full glyphs)
    sub = "החל מ־375₪"
    f_title = font(FONT_B, 100)
    f_sub = font(FONT_B, 44)
    tw = text_width(title, f_title)
    sw = text_width(sub, f_sub)
    title_y = plate_y + plate + 52
    draw.text(((SIZE - tw) // 2, title_y), title, font=f_title, fill=WHITE)
    # Use full ink bottom (+ gap), not height-only — avoids overlap with descent
    sub_y = title_y + text_bottom(title, f_title) + 28
    draw.text(((SIZE - sw) // 2, sub_y), sub, font=f_sub, fill=GOLD_TEXT)

    return img


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cover = make_cover()
    jpg = OUT_DIR / "tiktok-highlight-mivzaim-cover.jpg"
    png = OUT_DIR / "tiktok-highlight-mivzaim-cover.png"
    cover.save(jpg, quality=95, optimize=True)
    cover.save(png)
    # Circle-cropped preview (how TikTok crops it)
    circle = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    rgba = cover.convert("RGBA")
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).ellipse((8, 8, SIZE - 9, SIZE - 9), fill=255)
    circle.paste(rgba, (0, 0), mask)
    preview = OUT_DIR / "tiktok-highlight-mivzaim-cover-circle.png"
    circle.save(preview)
    print(f"wrote {jpg}")
    print(f"wrote {png}")
    print(f"wrote {preview}")


if __name__ == "__main__":
    main()
