#!/usr/bin/env python3
"""MinoxShop — «אמת על מינוקס» series ep.1 (education + curiosity, not catalog).

18s · 1080×1920 · Hebrew · spark atmosphere · comment bait.
Hook → myth smash → plain-truth → soft product → 1/2/3 comments.
No hard price spam. No miracle claims.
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

W, H, FPS, DUR = 1080, 1920, 30, 18.0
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

# Beat map (seconds)
HOOK_END = 2.6
HOOK2_END = 4.4
MYTH_END = 7.2
TRUTH_END = 11.0
PRODUCT_END = 14.4
# bait to end


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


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
        gd.ellipse((W // 2 - r, int(H * 0.42) - r, W // 2 + r, int(H * 0.42) + r), fill=(30, 55, 95, a))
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
        alpha = int(40 + 160 * pulse)
        col = (*GOLD, alpha) if i % 3 else (*WHITE, int(alpha * 0.7))
        d.ellipse((x - size, y - size, x + size, y + size), fill=col)
        if i % 4 == 0:
            arm = size + 4
            d.line((x - arm, y, x + arm, y), fill=col, width=1)
            d.line((x, y - arm, x, y + arm), fill=col, width=1)
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def chip(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int = 52,
    fill=WHITE,
    opacity: float = 1.0,
    slide: float = 0.0,
    accent: tuple[int, int, int] | None = None,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(size, True)
    widths = [measure(ln, fnt)[0] for ln in lines]
    max_w = max(widths) if widths else 0
    line_h = measure("מג", fnt)[1] + 10
    box_w = max_w + 56
    box_h = line_h * len(lines) + 36
    x = (W - box_w) // 2 + int(slide)
    plate = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    alpha = int(175 * opacity)
    pd.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=22, fill=(10, 16, 28, alpha))
    if accent:
        pd.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=22, outline=(*accent, int(220 * opacity)), width=3)
    else:
        pd.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=22, outline=(*GOLD_SOFT, int(160 * opacity)), width=2)
    for i, ln in enumerate(lines):
        tw, th = measure(ln, fnt)
        col = (*fill, int(255 * opacity))
        pd.text(((box_w - tw) // 2, 18 + i * line_h), ln, font=fnt, fill=col)
    canvas.paste(plate, (x, y), plate)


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
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=18, fill=(255, 214, 90, int(210 * opacity)))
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
    foam_hands: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    t = i / FPS
    # --- Background by beat ---
    if t < HOOK2_END:
        z = 1.35 + 0.45 * ease_out(min(1.0, t / HOOK_END))
        focus_y = 0.28 + 0.08 * math.sin(t * 1.2)
        bg = grade(cover_window(scalp, zoom=z, focus_x=0.52, focus_y=focus_y), contrast=1.2, bright=0.88)
        # dark wash for text
        wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wash)
        wd.rectangle((0, 0, W, int(H * 0.55)), fill=(0, 0, 0, 110))
        wd.rectangle((0, int(H * 0.55), W, H), fill=(0, 0, 0, 160))
        canvas = Image.alpha_composite(bg.convert("RGBA"), wash).convert("RGB")
    elif t < MYTH_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=18, seed=3)
    elif t < TRUTH_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=34, seed=11)
        # subtle hands lifestyle under text
        life = grade(cover_window(foam_hands, zoom=1.15, focus_x=0.5, focus_y=0.45), bright=0.7, contrast=1.05)
        life = Image.blend(Image.new("RGB", (W, H), NAVY), life, 0.28)
        canvas = Image.blend(canvas, life, 0.35)
        canvas = draw_sparkles(canvas, t, density=20, seed=19)
    elif t < PRODUCT_END:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=40, seed=21)
        enter = ease_out(min(1.0, (t - TRUTH_END) / 0.7))
        plate = soft_product_plate(product, scale=0.78 + 0.12 * enter)
        px = (W - plate.width) // 2
        py = int(H * 0.28) + int((1 - enter) * 40)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.ellipse((px + 40, py + plate.height - 30, px + plate.width - 40, py + plate.height + 36), fill=(0, 0, 0, 90))
        shadow = shadow.filter(ImageFilter.GaussianBlur(18))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow)
        canvas.paste(plate, (px, py), plate)
        canvas = canvas.convert("RGB")
    else:
        canvas = navy_stage()
        canvas = draw_sparkles(canvas, t, density=46, seed=29)
        # keep small product ghost
        plate = soft_product_plate(product, scale=0.55)
        px = (W - plate.width) // 2
        py = int(H * 0.22)
        ghost = plate.copy()
        a = ghost.split()[-1].point(lambda p: int(p * 0.55))
        ghost.putalpha(a)
        canvas_r = canvas.convert("RGBA")
        canvas_r.paste(ghost, (px, py), ghost)
        canvas = canvas_r.convert("RGB")

    series_badge(canvas, opacity=1.0 if t > 0.15 else ease_out(t / 0.15))

    # --- Text beats ---
    if t < HOOK_END:
        op = ease_out(min(1.0, t / 0.35))
        chip(canvas, int(H * 0.62), ["שמים את זה על הראש…"], size=56, opacity=op, fill=WHITE)
    elif t < HOOK2_END:
        op = ease_out(min(1.0, (t - HOOK_END) / 0.25))
        chip(
            canvas,
            int(H * 0.58),
            ["ואף אחד לא מסביר", "מה זה באמת עושה"],
            size=50,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
        )
    elif t < MYTH_END:
        op = ease_out(min(1.0, (t - HOOK2_END) / 0.3))
        chip(
            canvas,
            int(H * 0.40),
            ["לא — זה לא מחזיר", "שיער שכבר מת"],
            size=48,
            opacity=op,
            fill=WHITE,
            accent=RED_X,
        )
        chip(
            canvas,
            int(H * 0.58),
            ["מיתוס שנשמע טוב", "ופשוט לא נכון"],
            size=40,
            opacity=op * 0.95,
            fill=MUTED,
        )
    elif t < TRUTH_END:
        op = ease_out(min(1.0, (t - MYTH_END) / 0.35))
        chip(
            canvas,
            int(H * 0.36),
            ["האמת:"],
            size=44,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
        )
        chip(
            canvas,
            int(H * 0.48),
            ["מעיר זקיקים ישנים", "ומשפר זרימת דם"],
            size=48,
            opacity=op,
            fill=WHITE,
            accent=GREEN_OK,
        )
        chip(
            canvas,
            int(H * 0.68),
            ["ראש · זקן · נשים", "אותו עיקרון — מינון שונה"],
            size=36,
            opacity=op * 0.95,
            fill=MUTED,
        )
    elif t < PRODUCT_END:
        op = ease_out(min(1.0, (t - TRUTH_END) / 0.35))
        chip(
            canvas,
            int(H * 0.68),
            ["מינוקסידיל 5%", "מקורי מארה״ב"],
            size=46,
            opacity=op,
            fill=WHITE,
            accent=GOLD,
        )
        chip(
            canvas,
            int(H * 0.82),
            ["MinoxShop"],
            size=40,
            opacity=op * 0.9,
            fill=GOLD,
        )
    else:
        op = ease_out(min(1.0, (t - PRODUCT_END) / 0.3))
        chip(
            canvas,
            int(H * 0.52),
            ["איפה אצלכם?"],
            size=50,
            opacity=op,
            fill=GOLD,
            accent=GOLD,
        )
        chip(
            canvas,
            int(H * 0.64),
            ["1 = ראש   2 = זקן   3 = אישה"],
            size=40,
            opacity=op,
            fill=WHITE,
        )
        chip(
            canvas,
            int(H * 0.78),
            ["כתבו מספר בתגובה", "הלינק בפרופיל"],
            size=36,
            opacity=op * 0.95,
            fill=MUTED,
        )

    if t >= TRUTH_END:
        canvas = logo_mark(canvas, logo, opacity=min(0.9, (t - TRUTH_END) / 0.6))

    # film grain
    rng = np.random.default_rng(i * 13 + 2)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * 4.5
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def make_audio(path: Path) -> None:
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(11)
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

    def shimmer(at: float, amp: float = 0.02, length_s: float = 0.45) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        tone = np.sin(2 * np.pi * 880 * tt) * np.exp(-5 * tt)
        tone += 0.5 * np.sin(2 * np.pi * 1320 * tt) * np.exp(-7 * tt)
        bed[i0 : i0 + length] += amp * tone

    thump(0.08, 0.16, 48)
    thump(HOOK_END, 0.12, 70)
    thump(HOOK2_END, 0.14, 52)
    shimmer(MYTH_END, 0.025)
    thump(MYTH_END, 0.11, 90)
    shimmer(TRUTH_END, 0.03)
    thump(TRUTH_END, 0.13, 50)
    thump(PRODUCT_END, 0.12, 62)
    shimmer(PRODUCT_END + 0.2, 0.022)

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


def render() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = OUT / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir()

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    product = Image.open(ASSETS / "rogaine-foam-men.png").convert("RGB")
    foam_hands = Image.open(ASSETS / "foam_hands.jpg").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(i, scalp, product, foam_hands, logo)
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

    # cover = mid-hook curiosity face
    cover = frame_at(int(1.4 * FPS), scalp, product, foam_hands, logo)
    cover_path = OUT / "MinoxShop_truth_v1_COVER.jpg"
    cover.save(cover_path, quality=95)

    ART.mkdir(parents=True, exist_ok=True)
    shutil.copy2(mp4, ART / "DOWNLOAD_MinoxShop_truth_v1_18s.mp4")
    shutil.copy2(cover_path, ART / "DOWNLOAD_MinoxShop_truth_v1_COVER.jpg")
    for label, sec in (
        ("hook", 1.4),
        ("hook2", 3.5),
        ("myth", 5.8),
        ("truth", 9.0),
        ("product", 12.8),
        ("bait", 16.0),
    ):
        frame_at(int(sec * FPS), scalp, product, foam_hands, logo).save(
            ART / f"truth_v1_preview_{label}.jpg", quality=92
        )

    # also keep ship copies in reel folder
    ship = ROOT / "reels" / "minox-truth-v1"
    shutil.copy2(mp4, ship / "MinoxShop_truth_v1_18s.mp4")
    shutil.copy2(cover_path, ship / "MinoxShop_truth_v1_COVER.jpg")

    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
