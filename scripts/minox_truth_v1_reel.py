#!/usr/bin/env python3
"""MinoxShop — «אמת על מינוקס» ep.1 polish.

19s · 1080×1920 · Minoxidil named in first beat · clearer poll ·
application cut · natural Hebrew · spark atmosphere · comment bait.
No hard price spam. No miracle / sleazy fear claims.
"""

from __future__ import annotations

import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H, FPS, DUR = 1080, 1920, 30, 19.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-truth-v1" / "out"
ART = Path("/opt/cursor/artifacts")

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

NAVY = (8, 14, 28)
GOLD = (255, 214, 90)
GOLD_SOFT = (214, 180, 100)
WHITE = (250, 248, 242)
MUTED = (190, 196, 210)
RED_X = (255, 110, 110)
GREEN_OK = (120, 220, 160)

# Beat map (seconds) — cover-grade hook loop, no product sticker on scalp
HOOK_END = 2.2          # מינוקסידיל
HOOK_MYTH_END = 4.0     # לא מחזיר שיער מת
HOOK_Q_END = 5.6        # אז מה כן עושה?
MYTH_END = 8.2
TRUTH_END = 12.0
PRODUCT_END = 15.4
# bait → end


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def grade(im: Image.Image, contrast: float = 1.12, bright: float = 0.92, color: float = 1.06) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright)


def navy_stage() -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(H):
        a = int(70 * (y / H) ** 1.2)
        d.line((0, y, W, y), fill=(0, 0, 0, a))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in ((520, 70), (340, 90), (200, 110)):
        gd.ellipse(
            (W // 2 - r, int(H * 0.42) - r, W // 2 + r, int(H * 0.42) + r),
            fill=(30, 55, 95, a),
        )
    glow = glow.filter(ImageFilter.GaussianBlur(50))
    out = Image.alpha_composite(img.convert("RGBA"), ov)
    out = Image.alpha_composite(out, glow)
    return out.convert("RGB")


def draw_sparkles(base: Image.Image, t: float, density: int = 28, seed: int = 7) -> Image.Image:
    rng = random.Random(seed + int(t * 10))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(density):
        x = rng.randint(40, W - 40)
        y = rng.randint(80, H - 120)
        phase = (t * 1.7 + i * 0.37) % 1.0
        pulse = 0.35 + 0.65 * abs(math.sin(phase * math.pi))
        size = int(2 + (i % 5) * pulse)
        alpha = int(50 + 170 * pulse)
        col = (*GOLD, alpha) if i % 3 else (*WHITE, int(alpha * 0.75))
        d.ellipse((x - size, y - size, x + size, y + size), fill=col)
        if i % 4 == 0:
            arm = size + 5
            d.line((x - arm, y, x + arm, y), fill=col, width=1)
            d.line((x, y - arm, x, y + arm), fill=col, width=1)
    layer = layer.filter(ImageFilter.GaussianBlur(0.55))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def dark_wash(bg: Image.Image, top_a: int = 70, bot_a: int = 200) -> Image.Image:
    """Light top (scalp reads) + deep bottom wash for premium text hierarchy."""
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    for y in range(H):
        if y < int(H * 0.42):
            a = int(top_a * (y / max(1, int(H * 0.42))))
        else:
            t = (y - int(H * 0.42)) / max(1, H - int(H * 0.42))
            a = int(top_a + (bot_a - top_a) * (t ** 0.85))
        wd.line((0, y, W, y), fill=(0, 0, 0, a))
    return Image.alpha_composite(bg.convert("RGBA"), wash).convert("RGB")


def chip(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int = 48,
    fill=WHITE,
    opacity: float = 1.0,
    slide: float = 0.0,
    accent: tuple[int, int, int] | None = None,
    outline_w: int = 2,
    pad_y: int = 18,
    hero: bool = False,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(size, True)
    widths = [measure(ln, fnt)[0] for ln in lines]
    max_w = max(widths) if widths else 0
    line_h = measure("מג", fnt)[1] + (16 if hero else 12)
    box_w = min(W - 64, max_w + (72 if hero else 56))
    box_h = line_h * len(lines) + pad_y * 2
    x = (W - box_w) // 2 + int(slide)
    plate = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    alpha = int((200 if hero else 185) * opacity)
    pd.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=24 if hero else 20, fill=(8, 12, 22, alpha))
    outline = accent or GOLD_SOFT
    pd.rounded_rectangle(
        (0, 0, box_w - 1, box_h - 1),
        radius=24 if hero else 20,
        outline=(*outline, int(230 * opacity)),
        width=outline_w,
    )
    for i, ln in enumerate(lines):
        tw, _ = measure(ln, fnt)
        pd.text(((box_w - tw) // 2, pad_y + i * line_h), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    canvas.paste(plate, (x, y), plate)


def cover_sparks(base: Image.Image, seed: int = 41) -> Image.Image:
    """4–6 restrained sparks near thinning focus — never on letterforms."""
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    spots = [
        (int(W * 0.38), int(H * 0.28)),
        (int(W * 0.62), int(H * 0.26)),
        (int(W * 0.48), int(H * 0.34)),
        (int(W * 0.55), int(H * 0.22)),
        (int(W * 0.42), int(H * 0.40)),
        (int(W * 0.58), int(H * 0.38)),
    ]
    for i, (x, y) in enumerate(spots):
        x += rng.randint(-12, 12)
        y += rng.randint(-10, 10)
        size = 2 + (i % 2)
        alpha = 140 if i % 2 == 0 else 90
        col = (*GOLD, alpha)
        d.ellipse((x - size, y - size, x + size, y + size), fill=col)
        if i % 3 == 0:
            d.line((x - size - 3, y, x + size + 3, y), fill=col, width=1)
            d.line((x, y - size - 3, x, y + size + 3), fill=col, width=1)
    layer = layer.filter(ImageFilter.GaussianBlur(0.45))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def soft_product_plate(product: Image.Image, scale: float = 1.0) -> Image.Image:
    fitted = ImageOps.contain(product, (int(820 * scale), int(720 * scale)), Image.Resampling.LANCZOS)
    plate_w, plate_h = fitted.width + 48, fitted.height + 48
    plate = Image.new("RGBA", (plate_w, plate_h), (255, 255, 255, 245))
    mask = Image.new("L", (plate_w, plate_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, plate_w - 1, plate_h - 1), radius=28, fill=255)
    plate.putalpha(mask)
    plate.paste(fitted, (24, 24))
    return plate


def series_badge(canvas: Image.Image, opacity: float = 1.0) -> None:
    if opacity < 0.05:
        return
    fnt = font(28, True)
    text = "אמת על מינוקס · פרק 1"
    tw, th = measure(text, fnt)
    pad_x, pad_y = 22, 12
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=18, fill=(255, 214, 90, int(220 * opacity)))
    d.text((pad_x, pad_y - 2), text, font=fnt, fill=(18, 16, 12, int(255 * opacity)))
    canvas.paste(badge, ((W - bw) // 2, 96), badge)


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.9) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((140, 140), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 170, H - 210), mark)
    return base.convert("RGB")


def frame_at(
    i: int,
    scalp: Image.Image,
    product: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    t = i / FPS

    if t < HOOK_Q_END:
        # Problem close-up through the open question — cinematic, NO product sticker
        z = 1.48 + 0.38 * ease_out(min(1.0, t / HOOK_Q_END))
        bg = grade(
            cover_window(scalp, zoom=z, focus_x=0.52, focus_y=0.30 + 0.03 * math.sin(t)),
            contrast=1.26,
            bright=0.86,
        )
        canvas = dark_wash(bg, 55, 205)
        if t > 0.4:
            canvas = cover_sparks(canvas, seed=41 + int(t * 3))
    elif t < MYTH_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=22, seed=3)
    elif t < TRUTH_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=36, seed=11)
    elif t < PRODUCT_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=42, seed=21)
        enter = ease_out(min(1.0, (t - TRUTH_END) / 0.65))
        plate = soft_product_plate(product, scale=0.78 + 0.12 * enter)
        px = (W - plate.width) // 2
        py = int(H * 0.26) + int((1 - enter) * 36)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.ellipse(
            (px + 40, py + plate.height - 28, px + plate.width - 40, py + plate.height + 34),
            fill=(0, 0, 0, 95),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(18))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow)
        canvas.paste(plate, (px, py), plate)
        canvas = canvas.convert("RGB")
    else:
        # Clean engagement end-card — no men's pack while asking about women
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=52, seed=29)

    # Subtle film grain on background ONLY (never on text — caused stripe artifacts)
    rng = np.random.default_rng(i * 13 + 2)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * 1.6
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    canvas = Image.fromarray(arr.astype(np.uint8), "RGB")

    series_badge(canvas, opacity=1.0 if t > 0.12 else ease_out(t / 0.12))

    # --- Text (clean, no grain) ---
    if t < HOOK_END:
        op = ease_out(min(1.0, t / 0.25))
        chip(
            canvas,
            int(H * 0.50),
            ["מינוקסידיל"],
            size=72,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
            outline_w=4,
            pad_y=22,
            hero=True,
        )
    elif t < HOOK_MYTH_END:
        op = ease_out(min(1.0, (t - HOOK_END) / 0.2))
        chip(
            canvas,
            int(H * 0.50),
            ["מינוקסידיל"],
            size=64,
            opacity=0.55,
            fill=GOLD,
            accent=GOLD_SOFT,
            outline_w=2,
            hero=True,
        )
        chip(canvas, int(H * 0.64), ["לא מחזיר שיער מת"], size=44, opacity=op, fill=WHITE, outline_w=2)
    elif t < HOOK_Q_END:
        op = ease_out(min(1.0, (t - HOOK_MYTH_END) / 0.2))
        chip(canvas, int(H * 0.52), ["לא מחזיר שיער מת"], size=40, opacity=0.45, fill=MUTED, outline_w=2)
        chip(
            canvas,
            int(H * 0.64),
            ["אז מה כן עושה?"],
            size=50,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
            outline_w=3,
            hero=True,
        )
    elif t < MYTH_END:
        op = ease_out(min(1.0, (t - HOOK_Q_END) / 0.22))
        chip(canvas, int(H * 0.38), ["מיתוס"], size=42, opacity=op, fill=MUTED)
        chip(
            canvas,
            int(H * 0.48),
            ["מחזיר שיער שכבר מת?", "לא. פשוט לא."],
            size=44,
            opacity=op,
            fill=WHITE,
            accent=RED_X,
        )
    elif t < TRUTH_END:
        op = ease_out(min(1.0, (t - MYTH_END) / 0.28))
        chip(canvas, int(H * 0.34), ["האמת"], size=42, opacity=op, fill=GOLD, accent=GOLD)
        chip(
            canvas,
            int(H * 0.44),
            ["מעיר זקיקים רדומים", "ומשפר זרימת דם לאזור"],
            size=44,
            opacity=op,
            fill=WHITE,
            accent=GREEN_OK,
        )
        chip(
            canvas,
            int(H * 0.66),
            ["ככל שמחכים", "פחות קל לעצור את הדילול"],
            size=38,
            opacity=op * 0.95,
            fill=MUTED,
        )
    elif t < PRODUCT_END:
        op = ease_out(min(1.0, (t - TRUTH_END) / 0.3))
        chip(
            canvas,
            int(H * 0.66),
            ["מינוקסידיל 5%", "מקורי מארה״ב"],
            size=46,
            opacity=op,
            fill=WHITE,
            accent=GOLD,
        )
        chip(canvas, int(H * 0.82), ["MinoxShop"], size=40, opacity=op * 0.92, fill=GOLD)
    else:
        op = ease_out(min(1.0, (t - PRODUCT_END) / 0.28))
        chip(canvas, int(H * 0.36), ["איפה אצלך?"], size=54, opacity=op, fill=GOLD, accent=GOLD)
        chip(
            canvas,
            int(H * 0.48),
            ["1 = קרחת / דילול", "2 = זקן דליל", "3 = נשירה לנשים"],
            size=40,
            opacity=op,
            fill=WHITE,
        )
        chip(
            canvas,
            int(H * 0.70),
            ["כתבו מספר בתגובות", "הלינק בפרופיל"],
            size=38,
            opacity=op * 0.95,
            fill=MUTED,
        )

    if t >= TRUTH_END:
        canvas = logo_mark(canvas, logo, opacity=min(0.9, (t - TRUTH_END) / 0.55))

    return canvas


def make_audio(path: Path) -> None:
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(17)
    bed = rng.standard_normal(n)
    bed = np.convolve(bed, np.ones(220) / 220, mode="same") * 0.03

    def thump(at: float, amp: float, f0: float = 55.0, length_s: float = 0.22) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        hit = np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-10 * tt) + 24) / sr) * np.exp(-6.5 * tt)
        bed[i0 : i0 + length] += amp * hit

    def shimmer(at: float, amp: float = 0.022, length_s: float = 0.4) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        tone = np.sin(2 * np.pi * 880 * tt) * np.exp(-5 * tt)
        tone += 0.45 * np.sin(2 * np.pi * 1320 * tt) * np.exp(-7 * tt)
        bed[i0 : i0 + length] += amp * tone

    thump(0.06, 0.15, 48)
    thump(HOOK_END, 0.12, 70)
    shimmer(HOOK_END + 0.05)
    thump(HOOK_MYTH_END, 0.11, 58)
    thump(HOOK_Q_END, 0.13, 52)
    shimmer(HOOK_Q_END)
    thump(MYTH_END, 0.12, 88)
    shimmer(MYTH_END)
    thump(TRUTH_END, 0.13, 50)
    shimmer(TRUTH_END + 0.1, 0.028)
    thump(PRODUCT_END, 0.12, 62)
    shimmer(PRODUCT_END + 0.15)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = np.tanh(bed / peak * 0.7) * 0.85
    fade_in = int(0.12 * sr)
    fade_out = int(0.45 * sr)
    bed[:fade_in] *= np.linspace(0, 1, fade_in)
    bed[-fade_out:] *= np.linspace(1, 0, fade_out)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 28000)) for x in np.clip(bed, -1, 1)))


def make_cover_still(scalp: Image.Image) -> Image.Image:
    """Dedicated 10/10 cover: name → myth smash → open loop question."""
    bg = grade(cover_window(scalp, zoom=1.52, focus_x=0.52, focus_y=0.30), contrast=1.28, bright=0.87)
    canvas = dark_wash(bg, 50, 210)
    canvas = cover_sparks(canvas, seed=77)
    series_badge(canvas, opacity=1.0)
    chip(
        canvas,
        int(H * 0.50),
        ["מינוקסידיל"],
        size=72,
        fill=GOLD,
        accent=GOLD,
        outline_w=4,
        pad_y=22,
        hero=True,
    )
    chip(canvas, int(H * 0.64), ["לא מחזיר שיער מת"], size=44, fill=WHITE, outline_w=2)
    chip(
        canvas,
        int(H * 0.76),
        ["אז מה כן עושה?"],
        size=46,
        fill=GOLD,
        accent=GOLD,
        outline_w=3,
        hero=True,
    )
    return canvas


def render() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = OUT / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir()

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    product = Image.open(ASSETS / "rogaine-foam-men.png").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, product, logo)
        im.save(frames / f"f_{i:05d}.png")
        if i % 60 == 0:
            print(f"  {i}/{N}")

    audio = OUT / "audio.wav"
    make_audio(audio)

    mp4 = OUT / "MinoxShop_truth_v1_18s.mp4"
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(FPS),
        "-i",
        str(frames / f"f_%05d.png"),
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
        "-shortest",
        "-movflags",
        "+faststart",
        str(mp4),
    ]
    subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cover = make_cover_still(scalp)
    cover_path = OUT / "MinoxShop_truth_v1_COVER.jpg"
    cover.save(cover_path, quality=95, optimize=True)

    ART.mkdir(parents=True, exist_ok=True)
    ship = ROOT / "reels" / "minox-truth-v1"
    for src, name in (
        (mp4, "MinoxShop_truth_v1_18s.mp4"),
        (cover_path, "MinoxShop_truth_v1_COVER.jpg"),
    ):
        shutil.copy2(src, ship / name)
        shutil.copy2(src, ART / f"DOWNLOAD_{name}")

    cover.save(ART / "truth_v1_cover10.jpg", quality=95)
    for label, sec in (
        ("hook", 1.1),
        ("mythline", 3.1),
        ("question", 4.8),
        ("myth", 6.8),
        ("truth", 10.0),
        ("product", 13.6),
        ("bait", 16.8),
    ):
        frame_at(int(sec * FPS), scalp, product, logo).save(
            ART / f"truth_v10_preview_{label}.jpg", quality=92
        )

    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
