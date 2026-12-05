#!/usr/bin/env python3
"""MinoxShop — viral static FEED post: wig confession → foam.

1080×1350 (IG/FB feed). Typography-first, one real lace visual, real product.
No video. No stock smiling faces. No personal photos.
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

W, H = 1080, 1350  # feed

INK = (8, 8, 10)
BONE = (248, 244, 236)
GOLD = (212, 175, 95)
GOLD_HOT = (255, 214, 120)
MUTED = (170, 164, 152)

# Arimo covers Hebrew + Latin + digits (Noto Sans Hebrew drops ₪ / numbers → tofu)
FONT_SANS_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
FONT_SERIF_B = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"


def font(size: int, *, bold: bool = True, serif: bool = False) -> ImageFont.FreeTypeFont:
    # Serif Hebrew has no digits — only use for pure-Hebrew display lines
    if serif:
        try:
            return ImageFont.truetype(FONT_SERIF_B, size)
        except OSError:
            pass
    path = FONT_SANS_B if bold else FONT_SANS_R
    return ImageFont.truetype(path, size)


def text_size(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text, language="he")
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_he(
    layer: Image.Image,
    text: str,
    *,
    y: int,
    size: int,
    fill: tuple[int, int, int],
    bold: bool = True,
    serif: bool = False,
    stroke: int = 0,
    stroke_fill: tuple[int, int, int] = (0, 0, 0),
    x_center: bool = True,
    x: int | None = None,
) -> int:
    """Draw Hebrew line; return height used."""
    fnt = font(size, bold=bold, serif=serif)
    tw, th, bb = text_size(text, fnt)
    d = ImageDraw.Draw(layer)
    if x_center:
        px = (W - tw) // 2 - bb[0]
    else:
        px = (x or 0) - bb[0]
    py = y - bb[1]
    if stroke:
        d.text(
            (px, py),
            text,
            font=fnt,
            fill=fill,
            language="he",
            stroke_width=stroke,
            stroke_fill=stroke_fill,
        )
    else:
        d.text((px, py), text, font=fnt, fill=fill, language="he")
    return th


def cover(im: Image.Image, tw: int, th: int, focus_y: float = 0.45) -> Image.Image:
    im = im.convert("RGB")
    scale = max(tw / im.width, th / im.height)
    nw, nh = max(tw, int(im.width * scale)), max(th, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (nw - tw) // 2
    y = int(max(0, min(nh - th, (nh - th) * focus_y)))
    return r.crop((x, y, x + tw, y + th))


def soft_grain(im: Image.Image, amount: float = 8.0) -> Image.Image:
    arr = np.array(im).astype(np.float32)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, amount, arr.shape[:2])
    for c in range(3):
        arr[:, :, c] = np.clip(arr[:, :, c] + noise, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def product_cut(path: Path) -> Image.Image:
    """Soft plate: keep studio white, no jagged cutout."""
    kit = Image.open(path).convert("RGB")
    return kit


def compose_feed() -> Image.Image:
    lace = cover(Image.open(ASSETS / "lace.jpg"), W, H, focus_y=0.52)
    lace = ImageEnhance.Contrast(lace).enhance(1.15)
    lace = ImageEnhance.Brightness(lace).enhance(0.55)
    lace = ImageEnhance.Color(lace).enhance(0.75)

    # Dark cinematic wash — readable type, lace still readable as “fake hair tell”
    arr = np.array(lace, dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    # stronger dark at bottom for product, keep mid for lace tell
    top_dark = (yy / H) ** 0.55
    side = np.abs(xx - W / 2) / (W * 0.55)
    vig = np.clip(0.35 + 0.55 * top_dark + 0.25 * side**1.4, 0, 1)
    arr = arr * (1.0 - vig * 0.82)[..., None]
    # navy tint
    arr = arr * 0.72 + np.array((6, 10, 22), np.float32) * 0.28
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Extra bottom gradient plate for product clarity
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for i in range(520):
        a = int(210 * (i / 520) ** 1.35)
        y = H - 520 + i
        gd.line([(0, y), (W, y)], fill=(4, 6, 12, a))
    base.alpha_composite(grad)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # Brand logo
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    lw = 150
    lh = int(logo.height * (lw / logo.width))
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    base.alpha_composite(logo, ((W - lw) // 2, 36))

    y = 120
    # Eyebrow
    y += draw_he(layer, "האמת על הפאה", y=y, size=28, fill=GOLD, bold=True) + 18

    # HOOK — huge (serif only on pure Hebrew; digits stay Arimo)
    y += draw_he(layer, "קניתי פאה", y=y, size=92, fill=BONE, bold=True, serif=True, stroke=1) + 8
    y += draw_he(layer, "ב-400 שקל", y=y, size=72, fill=BONE, bold=True, serif=False) + 28

    # Punch
    y += draw_he(layer, "הרוח לקחה אותה", y=y, size=56, fill=GOLD_HOT, bold=True) + 6
    y += draw_he(layer, "ב-4 שניות", y=y, size=56, fill=GOLD_HOT, bold=True) + 34

    # Divider
    d = ImageDraw.Draw(layer)
    d.line([(W // 2 - 70, y), (W // 2 + 70, y)], fill=(*GOLD, 160), width=2)
    y += 28

    y += draw_he(layer, "אז עברתי לקצף", y=y, size=48, fill=BONE, bold=True) + 4
    y += draw_he(layer, "מקורי. השיער שלי.", y=y, size=48, fill=BONE, bold=True) + 18

    base.alpha_composite(layer)

    # Product on soft ivory plate
    kit = product_cut(ASSETS / "product-main.png")
    plate_w, plate_h = 720, 420
    plate = Image.new("RGB", (plate_w, plate_h), (244, 241, 236))
    sw, sh = kit.size
    sc = min((plate_w - 50) / sw, (plate_h - 40) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    kit_r = kit.resize((nw, nh), Image.Resampling.LANCZOS)
    plate.paste(kit_r, ((plate_w - nw) // 2, (plate_h - nh) // 2))
    mask = Image.new("L", (plate_w, plate_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, plate_w - 1, plate_h - 1], 28, fill=255)
    pr = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    pr.paste(plate, (0, 0))
    pr.putalpha(mask)

    ox, oy = (W - plate_w) // 2, H - plate_h - 130
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 8, oy + 12, ox + plate_w + 8, oy + plate_h + 12], 28, fill=(0, 0, 0, 120)
    )
    shad = shad.filter(ImageFilter.GaussianBlur(18))
    base.alpha_composite(shad)
    base.alpha_composite(pr, (ox, oy))

    # Footer CTA
    foot = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_he(foot, "עד הבית | הקישור בתגובה", y=H - 88, size=30, fill=MUTED, bold=True)
    draw_he(foot, "MinoxShop", y=H - 48, size=22, fill=GOLD, bold=True)
    base.alpha_composite(foot)

    out = soft_grain(base.convert("RGB"), 6.5)
    out = ImageEnhance.Contrast(out).enhance(1.06)
    return out


def compose_story() -> Image.Image:
    """1080×1920 story crop of the same idea — taller lace + same copy stack."""
    SW, SH = 1080, 1920
    lace = cover(Image.open(ASSETS / "lace2.jpg"), SW, SH, focus_y=0.40)
    lace = ImageEnhance.Contrast(lace).enhance(1.12)
    lace = ImageEnhance.Brightness(lace).enhance(0.50)
    lace = ImageEnhance.Color(lace).enhance(0.72)

    arr = np.array(lace, dtype=np.float32)
    yy, xx = np.mgrid[0:SH, 0:SW]
    vig = np.clip(0.25 + 0.7 * (yy / SH) ** 0.7 + 0.2 * (np.abs(xx - SW / 2) / (SW * 0.55)) ** 1.3, 0, 1)
    arr = arr * (1.0 - vig * 0.85)[..., None]
    arr = arr * 0.7 + np.array((6, 10, 22), np.float32) * 0.3
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Reuse feed composition scaled conceptually — rebuild for story safe zones
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
    lw = 140
    lh = int(logo.height * (lw / logo.width))
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    base.alpha_composite(logo, ((SW - lw) // 2, 96))

    # Temporarily swap globals for draw helper by local draw
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))

    def dhe(text, y, size, fill, serif=False, stroke=0):
        fnt = font(size, bold=True, serif=serif)
        tw, th, bb = text_size(text, fnt)
        d = ImageDraw.Draw(layer)
        px = (SW - tw) // 2 - bb[0]
        py = y - bb[1]
        if stroke:
            d.text((px, py), text, font=fnt, fill=fill, language="he", stroke_width=stroke, stroke_fill=(0, 0, 0))
        else:
            d.text((px, py), text, font=fnt, fill=fill, language="he")
        return th

    y = 220
    y += dhe("האמת על הפאה", y, 30, GOLD) + 22
    y += dhe("קניתי פאה", y, 96, BONE, serif=True, stroke=1) + 10
    y += dhe("ב-400 שקל", y, 76, BONE, serif=False) + 36
    y += dhe("הרוח לקחה אותה", y, 58, GOLD_HOT) + 8
    y += dhe("ב-4 שניות", y, 58, GOLD_HOT) + 40
    d = ImageDraw.Draw(layer)
    d.line([(SW // 2 - 70, y), (SW // 2 + 70, y)], fill=(*GOLD, 160), width=2)
    y += 32
    y += dhe("אז עברתי לקצף", y, 50, BONE) + 6
    y += dhe("מקורי. השיער שלי.", y, 50, BONE)
    base.alpha_composite(layer)

    kit = product_cut(ASSETS / "product-main.png")
    plate_w, plate_h = 780, 460
    plate = Image.new("RGB", (plate_w, plate_h), (244, 241, 236))
    sw, sh = kit.size
    sc = min((plate_w - 50) / sw, (plate_h - 40) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    plate.paste(kit.resize((nw, nh), Image.Resampling.LANCZOS), ((plate_w - nw) // 2, (plate_h - nh) // 2))
    mask = Image.new("L", (plate_w, plate_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, plate_w - 1, plate_h - 1], 30, fill=255)
    pr = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    pr.paste(plate, (0, 0))
    pr.putalpha(mask)
    ox, oy = (SW - plate_w) // 2, SH - plate_h - 220
    shad = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 8, oy + 14, ox + plate_w + 8, oy + plate_h + 14], 30, fill=(0, 0, 0, 120)
    )
    shad = shad.filter(ImageFilter.GaussianBlur(20))
    base.alpha_composite(shad)
    base.alpha_composite(pr, (ox, oy))

    foot = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    # local footer draw
    for text, yy, size, fill in (
        ("עד הבית | הקישור בתגובה", SH - 150, 32, MUTED),
        ("MinoxShop", SH - 100, 24, GOLD),
    ):
        fnt = font(size, bold=True)
        tw, th, bb = text_size(text, fnt)
        ImageDraw.Draw(foot).text(
            ((SW - tw) // 2 - bb[0], yy - bb[1]),
            text,
            font=fnt,
            fill=fill,
            language="he",
        )
    base.alpha_composite(foot)

    out = soft_grain(base.convert("RGB"), 6.5)
    return ImageEnhance.Contrast(out).enhance(1.06)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    feed = compose_feed()
    story = compose_story()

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
        (feed_path, "MinoxShop_static_wig_truth_FEED.jpg"),
        (story_path, "MinoxShop_static_wig_truth_STORY.jpg"),
    ):
        shutil.copy2(src, ART / name)

    print(f"FEED  → {feed_path} {feed.size}")
    print(f"STORY → {story_path} {story.size}")


if __name__ == "__main__":
    main()
