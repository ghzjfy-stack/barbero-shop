#!/usr/bin/env python3
"""Regenerate reviews creatives from live MinoxShop post-delivery reviews."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/social/meta-content-pack"
FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

NAVY = (10, 16, 28)
GOLD = (214, 178, 98)
WHITE = (255, 255, 255)
INK = (18, 16, 14)
MUTED = (90, 90, 98)

# Best live reviews from list-post-delivery-reviews (site average 4.7 / 11).
REVIEWS = [
    {
        "name": "חיים ג.",
        "rating": 5,
        "text": "שירות יוצא מן הכלל. המשלוח הגיע במהירות גם לקיבוץ בדרום, ארוז כראוי ובאיכות מעולה.",
    },
    {
        "name": "שרון כ.",
        "rating": 5,
        "text": "הזמנתי קצף של רוגיין — המוצר מקורי לחלוטין. מקום אמין, אחזור להזמין כאן שוב.",
    },
    {
        "name": "דניאל ל.",
        "rating": 5,
        "text": "אחלה מוצר עובד מעולה — קנייה שנייה שלי פה.",
    },
]
AVG = "4.7"
COUNT = "11"


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT if bold else FONT_REG, size)


def navy_bg(w: int = 1080, h: int = 1080) -> Image.Image:
    arr = np.zeros((h, w, 3), np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:h, 0:w]
    r = ((xx - w * 0.5) / (w * 0.55)) ** 2 + ((yy - h * 0.42) / (h * 0.42)) ** 2
    spot = np.clip(1 - r, 0, 1)[..., None] ** 1.4
    arr = arr + np.array([28, 48, 92], np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def draw_star(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rad = r if i % 2 == 0 else r * 0.42
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=fnt, language="he") <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def center(draw, text, y, fnt, fill, width, stroke=0):
    tw = draw.textlength(text, font=fnt, language="he")
    x = (width - tw) / 2
    if stroke:
        draw.text(
            (x, y),
            text,
            font=fnt,
            fill=(0, 0, 0),
            language="he",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0),
        )
    draw.text((x, y), text, font=fnt, fill=fill, language="he")


def render_reviews_slide(name: str = "carousel_R4_reviews.jpg") -> Path:
    W = H = 1080
    im = navy_bg(W, H)
    d = ImageDraw.Draw(im)

    center(d, "מה אומרים לקוחות", 56, font(54), WHITE, W)
    for i in range(5):
        draw_star(d, W / 2 - 88 + i * 44, 148, 16, GOLD)
    center(d, f"{AVG} ממוצע · {COUNT} ביקורות מהאתר", 176, font(28, bold=False), GOLD, W)

    card_x0, card_x1 = 70, W - 70
    y = 240
    card_h = 210
    gap = 22
    for rev in REVIEWS:
        d.rounded_rectangle(
            [card_x0, y, card_x1, y + card_h],
            radius=22,
            fill=WHITE,
        )
        # name + stars
        d.text((card_x0 + 36, y + 28), rev["name"], font=font(30), fill=GOLD, language="he")
        for i in range(5):
            fill = GOLD if i < rev["rating"] else (210, 210, 215)
            draw_star(d, card_x0 + 36 + i * 34, y + 88, 12, fill)
        body = font(26, bold=False)
        lines = wrap(d, rev["text"], body, card_x1 - card_x0 - 72)
        ty = y + 118
        for line in lines[:3]:
            d.text((card_x0 + 36, ty), line, font=body, fill=INK, language="he")
            ty += 34
        y += card_h + gap

    center(d, "מקורי מארה״ב · משלוח עד הבית", H - 58, font(24, bold=False), GOLD, W)
    path = OUT / name
    im.save(path, quality=94)
    print("wrote", path)
    return path


def patch_r1_rating() -> None:
    """Replace 4.8 rating line on the designed hook with live 4.7."""
    path = OUT / "carousel_R1_hook.jpg"
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    # Cover old rating strip under stars
    d.rectangle([160, 930, 920, 990], fill=NAVY)
    # slight navy blend from surrounding — use a soft band
    band = Image.new("RGB", (760, 60), NAVY)
    im.paste(band, (160, 930))
    d = ImageDraw.Draw(im)
    fnt = font(28, bold=False)
    text = f"{AVG} דירוג מהאתר · גללו לראות מחיר"
    tw = d.textlength(text, font=fnt, language="he")
    d.text(((1080 - tw) / 2, 942), text, font=fnt, fill=GOLD, language="he")
    im.save(path, quality=94)
    print("patched", path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    render_reviews_slide("carousel_R4_reviews.jpg")
    render_reviews_slide("carousel_S4_reviews.jpg")
    patch_r1_rating()


if __name__ == "__main__":
    main()
