#!/usr/bin/env python3
"""MinoxShop scrubber views-v2 — cinematic reel, not a UI widget.

~12s · 1080×1920 · 60fps · full-bleed scrub · living camera · dark product end.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "exports" / "scrubber-kirkland-assets"
LOGO_SRC = ROOT / "minoxshop-growth-hero" / "assets" / "main-logo.png"
OUT = ROOT / "reels" / "minox-scrubber-views-v2"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

W, H = 1080, 1920
FPS = 60
DURATION = 12.0
N = int(DURATION * FPS)

NAVY = (8, 16, 32)
GOLD = (210, 172, 92)
GOLD_SOFT = (236, 210, 150)
IVORY = (248, 246, 240)
INK = (18, 22, 32)
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size: int) -> ImageFont.FreeTypeFont:
    p = FONT_B if Path(FONT_B).exists() else FONT_LAT
    return ImageFont.truetype(p, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 0.5 * (1 - math.cos(math.pi * t))


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def prep_plates(before_raw: Image.Image, after_raw: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Sharpen + grade so the BA difference reads on mobile."""
    before = before_raw.convert("RGB")
    after = after_raw.convert("RGB")
    # Mild denoise via tiny blur then unsharp — kills compression mush
    before = before.filter(ImageFilter.GaussianBlur(0.45))
    after = after.filter(ImageFilter.GaussianBlur(0.45))
    before = before.filter(ImageFilter.UnsharpMask(radius=1.6, percent=145, threshold=2))
    after = after.filter(ImageFilter.UnsharpMask(radius=1.6, percent=155, threshold=2))
    before = ImageEnhance.Contrast(before).enhance(1.14)
    before = ImageEnhance.Color(before).enhance(0.92)
    before = ImageEnhance.Brightness(before).enhance(0.96)
    # After: denser read — pull midtones darker (hair) + slight sat
    after = ImageEnhance.Contrast(after).enhance(1.22)
    after = ImageEnhance.Color(after).enhance(1.08)
    after = ImageEnhance.Brightness(after).enhance(0.94)
    return before, after


def fit_cover(im: Image.Image, tw: int, th: int, zoom: float = 1.0, fx: float = 0.5, fy: float = 0.42) -> Image.Image:
    w, h = im.size
    scale = max(tw / w, th / h) * zoom
    nw, nh = max(tw + 2, int(w * scale + 0.5)), max(th + 2, int(h * scale + 0.5))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - tw, (nw - tw) * fx)))
    y = int(max(0, min(nh - th, (nh - th) * fy)))
    return r.crop((x, y, x + tw, y + th))


def live_focus(t: float, t0: float) -> tuple[float, float, float]:
    """Breathing camera so stills feel like video."""
    local = max(0.0, t - t0)
    zoom = 1.08 + 0.06 * ease_in_out(min(1.0, local / 9.0)) + 0.012 * math.sin(local * 1.35)
    fx = 0.50 + 0.025 * math.sin(local * 0.95 + 0.3)
    fy = 0.40 + 0.018 * math.cos(local * 1.1)
    return zoom, fx, fy


def navy() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.38) / (H * 0.4)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.4)
    arr = arr + np.array((28, 52, 96), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.35) -> Image.Image:
    if amount < 0.05:
        return im
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 7 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def journey_months(t: float) -> float:
    t0, t1 = 0.55, 8.35
    if t <= t0:
        return 0.0
    u = min(1.0, (t - t0) / (t1 - t0))
    keys = [
        (0.00, 0.0),
        (0.06, 0.0),
        (0.18, 2.0),
        (0.30, 2.0),
        (0.44, 4.0),
        (0.58, 4.0),
        (0.74, 6.0),
        (1.00, 6.0),
    ]
    for (u0, m0), (u1, m1) in zip(keys, keys[1:]):
        if u <= u1:
            if u1 == u0 or m0 == m1:
                return m0
            return m0 + (m1 - m0) * ease_in_out((u - u0) / (u1 - u0))
    return 6.0


def months_to_progress(m: float) -> float:
    return max(0.0, min(1.0, m / 6.0)) ** 0.78


def month_bits(m: float) -> tuple[str, str]:
    if m < 1.0:
        return "0", "התחלה"
    if m < 3.0:
        return "2", "חודשיים"
    if m < 5.0:
        return "4", "חודשים"
    return "6", "חודשים"


def chip(
    canvas: Image.Image,
    txt: str,
    x: int,
    y: int,
    *,
    bg: tuple,
    fg: tuple,
    size: int = 30,
    alpha: float = 1.0,
) -> None:
    if alpha < 0.05:
        return
    fnt = font(size)
    tw, th, bb = measure(txt, fnt)
    pad_x, pad_y = 18, 11
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    fill = (*bg[:3], int(bg[3] * alpha) if len(bg) > 3 else a)
    d.rounded_rectangle([x, y, x + bw, y + bh], 20, fill=fill)
    d.text((x + pad_x - bb[0], y + pad_y - bb[1]), txt, font=fnt, fill=(*fg[:3], a))
    canvas.alpha_composite(layer)


def text_bar(canvas: Image.Image, txt: str, y: int, size: int, fill: tuple, alpha: float) -> None:
    if alpha < 0.05:
        return
    fnt = font(size)
    tw, th, bb = measure(txt, fnt)
    pad_x, pad_y = 30, 16
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(245 * alpha)
    d.rounded_rectangle([x0, y, x0 + bw, y + bh], 18, fill=(0, 0, 0, int(175 * alpha)))
    d.text((x0 + pad_x - bb[0] + 2, y + pad_y - bb[1] + 2), txt, font=fnt, fill=(0, 0, 0, int(80 * alpha)))
    d.text((x0 + pad_x - bb[0], y + pad_y - bb[1]), txt, font=fnt, fill=(*fill, a))
    canvas.alpha_composite(layer)


def apply_logo(im: Image.Image, logo: Image.Image, alpha: float, y: int = 36, size: int = 78) -> None:
    if alpha < 0.05:
        return
    mark = logo.copy()
    mark.thumbnail((size, size), Image.Resampling.LANCZOS)
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * alpha)))
    im.alpha_composite(mark, ((W - mark.size[0]) // 2, y))


def draw_fullbleed_scrub(
    before: Image.Image,
    after: Image.Image,
    progress: float,
    months: float,
    t: float,
    alpha: float,
) -> Image.Image:
    zoom, fx, fy = live_focus(t, 0.0)
    b = fit_cover(before, W, H, zoom=zoom, fx=fx, fy=fy).convert("RGBA")
    a = fit_cover(after, W, H, zoom=zoom * 0.995, fx=fx + 0.01, fy=fy - 0.005).convert("RGBA")
    px = int(progress * W)
    feather = 48
    xs = np.arange(W, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    mask = Image.fromarray(np.tile(mask_1d * 255, (H, 1)).astype(np.uint8), "L")
    plane = b.copy()
    plane.paste(a, (0, 0), mask)

    # Cinematic top/bottom wash only — keep center sharp
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    for i in range(180):
        wd.line([(0, i), (W, i)], fill=(0, 0, 0, int(130 * (1 - i / 180))))
    for i in range(320):
        wd.line([(0, H - 320 + i), (W, H - 320 + i)], fill=(0, 0, 0, int(175 * (i / 320))))
    plane.alpha_composite(wash)

    # Handle
    d = ImageDraw.Draw(plane)
    hx = max(4, min(W - 4, px))
    d.line([(hx, 120), (hx, H - 160)], fill=(255, 255, 255, 250), width=5)
    kr = 42
    cy = int(H * 0.46)
    d.ellipse([hx - kr, cy - kr, hx + kr, cy + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=5)
    d.polygon([(hx - 15, cy), (hx - 4, cy - 11), (hx - 4, cy + 11)], fill=(*NAVY, 255))
    d.polygon([(hx + 15, cy), (hx + 4, cy - 11), (hx + 4, cy + 11)], fill=(*NAVY, 255))

    # Tags
    chip(plane, "אחרי", 40, 150, bg=(*GOLD, 240), fg=(16, 12, 4), size=32, alpha=alpha)
    tw, _, _ = measure("לפני", font(32))
    chip(plane, "לפני", W - 40 - tw - 36, 150, bg=(6, 10, 20, 215), fg=IVORY, size=32, alpha=alpha)

    # Month HUD
    digit, word = month_bits(months)
    f_num = font(110)
    f_word = font(40)
    nw, nh, nbb = measure(digit, f_num)
    ww, wh, wbb = measure(word, f_word)
    sy = H - 280
    d.text(((W - nw) // 2 - nbb[0], sy - nbb[1]), digit, font=f_num, fill=(*GOLD_SOFT, int(255 * alpha)))
    d.text(((W - ww) // 2 - wbb[0], sy + nh - 4 - wbb[1]), word, font=f_word, fill=(*IVORY, int(250 * alpha)))

    # ticks
    rail_y = H - 120
    d.line([(90, rail_y), (W - 90, rail_y)], fill=(255, 255, 255, int(70 * alpha)), width=3)
    for mark in (0, 2, 4, 6):
        tx = int(90 + months_to_progress(mark) * (W - 180))
        active = abs(months - mark) < 0.5 or (mark == 6 and months > 5.4)
        r = 8 if active else 4
        d.ellipse(
            [tx - r, rail_y - r, tx + r, rail_y + r],
            fill=(*GOLD, int(255 * alpha)) if active else (255, 255, 255, int(140 * alpha)),
        )

    if alpha < 0.99:
        plane.putalpha(plane.split()[-1].point(lambda a: int(a * alpha)))
    return plane


def dark_outro(t_out: float, pack: Image.Image, logo: Image.Image) -> Image.Image:
    im = navy()
    ta = ease_out(min(1.0, t_out / 0.28))
    text_bar(im, "מארז כפול קירקלנד", 200, 48, GOLD_SOFT, ta)
    text_bar(im, "שנה של טיפול · מקורי מארה״ב", 290, 30, IVORY, ta * 0.92)

    pop = ease_out_back(min(1.0, max(0.0, (t_out - 0.15) / 0.35)))
    p = pack.copy()
    p = ImageEnhance.Brightness(p).enhance(1.12)
    p = ImageEnhance.Contrast(p).enhance(1.08)
    p.thumbnail((780, 620), Image.Resampling.LANCZOS)
    # gentle float
    drift = 1.0 + 0.02 * math.sin(t_out * 1.6)
    pw = max(1, int(p.size[0] * (0.88 + 0.12 * pop) * drift))
    ph = max(1, int(p.size[1] * (0.88 + 0.12 * pop) * drift))
    pp = p.resize((pw, ph), Image.Resampling.LANCZOS)
    if pop < 1:
        pp.putalpha(pp.split()[-1].point(lambda a: int(a * pop)))
    px = (W - pw) // 2
    py = 420 + int((1 - pop) * 70)
    sh = Image.new("RGBA", (pw + 100, 90), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 20, pw + 80, 70], fill=(0, 0, 0, int(160 * pop)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)), (px - 50, py + ph - 20))
    im.alpha_composite(pp, (px, py))

    pa = ease_out(min(1.0, max(0.0, (t_out - 0.45) / 0.28)))
    text_bar(im, "₪765", 1080, 56, IVORY, pa)
    text_bar(im, "במקום ₪1050", 1170, 28, GOLD, pa * 0.9)

    cta = ease_out(min(1.0, max(0.0, (t_out - 0.7) / 0.3)))
    if cta > 0.05:
        for idx, (txt, yy, solid) in enumerate(
            [("להזמנה עכשיו", 1360, True), ("משלוח עד הבית", 1475, False)]
        ):
            fnt = font(36 if idx == 0 else 28)
            tw, th, bb = measure(txt, fnt)
            pw2, ph2 = tw + 70, th + 30
            pill = Image.new("RGBA", (pw2, ph2), (0, 0, 0, 0))
            if solid:
                ImageDraw.Draw(pill).rounded_rectangle(
                    [0, 0, pw2 - 1, ph2 - 1], ph2 // 2, fill=(*GOLD, int(250 * cta))
                )
                fg = (16, 12, 4, int(255 * cta))
            else:
                ImageDraw.Draw(pill).rounded_rectangle(
                    [0, 0, pw2 - 1, ph2 - 1], ph2 // 2, fill=(255, 255, 255, int(28 * cta))
                )
                ImageDraw.Draw(pill).rounded_rectangle(
                    [2, 2, pw2 - 3, ph2 - 3], ph2 // 2, outline=(*IVORY, int(200 * cta)), width=2
                )
                fg = (*IVORY, int(255 * cta))
            ImageDraw.Draw(pill).text((35 - bb[0], 15 - bb[1]), txt, font=fnt, fill=fg)
            im.alpha_composite(pill, ((W - pw2) // 2, yy + int((1 - cta) * 28)))

    text_bar(im, "תוצאות משתנות בין אנשים", 1700, 20, (160, 168, 180), cta * 0.7)
    apply_logo(im, logo, 0.95 * min(1, t_out / 0.25), y=40, size=90)
    return soft_grain(im.convert("RGB"), int(t_out * 60), 0.25).convert("RGBA")


def frame_at(t: float, before: Image.Image, after: Image.Image, pack: Image.Image, logo: Image.Image) -> Image.Image:
    if t >= 8.9:
        return dark_outro(t - 8.9, pack, logo)

    fade = 1.0
    if t >= 8.35:
        fade = max(0.0, 1.0 - (t - 8.35) / 0.55)

    months = journey_months(t)
    progress = months_to_progress(months)

    # Full-bleed scrub from the first frames — this is a VIDEO
    body_a = fade
    if t < 0.45:
        body_a *= ease_out(t / 0.45)
    plane = draw_fullbleed_scrub(before, after, progress, months, t, body_a)
    im = navy()
    im.alpha_composite(plane)

    # Hook only first ~1.4s
    hook_a = 1.0
    if t < 0.15:
        hook_a = ease_out(t / 0.15)
    elif t > 1.35:
        hook_a = max(0.0, 1.0 - (t - 1.35) / 0.35)
    text_bar(im, "תראה מה קורה אחרי 6 חודשים", 70, 40, (255, 224, 96), hook_a)

    apply_logo(im, logo, min(1.0, t / 0.3) * 0.88 * fade, y=28, size=72)

    if 8.5 < t < 8.9:
        flash = Image.new("RGBA", (W, H), (*NAVY, int(220 * ((t - 8.5) / 0.4))))
        im.alpha_composite(flash)

    return soft_grain(im.convert("RGB"), int(t * FPS), 0.28).convert("RGBA")


def make_cover(before: Image.Image, after: Image.Image) -> Image.Image:
    zoom, fx, fy = 1.12, 0.5, 0.4
    b = fit_cover(before, W, H, zoom=zoom, fx=fx, fy=fy).convert("RGBA")
    a = fit_cover(after, W, H, zoom=zoom, fx=fx, fy=fy).convert("RGBA")
    px = int(W * 0.5)
    feather = 40
    xs = np.arange(W, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    mask = Image.fromarray(np.tile(mask_1d * 255, (H, 1)).astype(np.uint8), "L")
    plane = b.copy()
    plane.paste(a, (0, 0), mask)
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wash)
    for i in range(160):
        wd.line([(0, i), (W, i)], fill=(0, 0, 0, int(120 * (1 - i / 160))))
    for i in range(280):
        wd.line([(0, H - 280 + i), (W, H - 280 + i)], fill=(0, 0, 0, int(160 * (i / 280))))
    plane.alpha_composite(wash)
    d = ImageDraw.Draw(plane)
    hx = px
    d.line([(hx, 140), (hx, H - 180)], fill=(255, 255, 255, 250), width=5)
    kr = 44
    cy = int(H * 0.46)
    d.ellipse([hx - kr, cy - kr, hx + kr, cy + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=5)
    chip(plane, "אחרי", 40, 160, bg=(*GOLD, 240), fg=(16, 12, 4), size=34)
    tw, _, _ = measure("לפני", font(34))
    chip(plane, "לפני", W - 40 - tw - 36, 160, bg=(6, 10, 20, 215), fg=IVORY, size=34)
    text_bar(plane, "תראה מה קורה אחרי 6 חודשים", 80, 40, (255, 224, 96), 1.0)
    text_bar(plane, "לפני / אחרי · מינוקס", H - 200, 36, GOLD_SOFT, 1.0)
    return soft_grain(plane.convert("RGB"), 7, 0.25)


def encode(frames_dir: Path, out_mp4: Path) -> None:
    wav = frames_dir.parent / "silence.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(DURATION), wav.as_posix()],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%04d.jpg"),
            "-i", wav.as_posix(),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            out_mp4.as_posix(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    for name in ("ba-before.jpg", "ba-after.jpg", "kirkland-double-composed.png"):
        shutil.copy2(SRC / name, ASSETS / name)
    shutil.copy2(LOGO_SRC, ASSETS / "main-logo.png")

    before, after = prep_plates(
        Image.open(ASSETS / "ba-before.jpg"),
        Image.open(ASSETS / "ba-after.jpg"),
    )
    pack = Image.open(ASSETS / "kirkland-double-composed.png").convert("RGBA")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"scrubber views-v2 cinematic · {N}f @{FPS}")
    for i in range(N):
        t = i / FPS
        fr = frame_at(t, before, after, pack, logo).convert("RGB")
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i % 120 == 0:
            print(f"  {i}/{N}  t={t:.1f}s")
        if i in (0, 40, 120, 240, 360, 480, 560, 640):
            fr.save(QA / f"qa_{i:04d}.jpg", quality=93)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"scrubber_v2_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_scrubber_views_v2_12s.mp4"
    cover = OUT / "MinoxShop_scrubber_views_v2_COVER.jpg"
    encode(FRAMES, mp4)
    make_cover(before, after).save(cover, quality=95, optimize=True)
    shutil.copy2(mp4, OUT / "video_1.mp4")
    shutil.copy2(mp4, SOCIAL / "minox-scrubber-views-v2.mp4")
    shutil.copy2(cover, SOCIAL / "minox-scrubber-views-v2-cover.jpg")
    shutil.copy2(mp4, ART / "DOWNLOAD_MinoxShop_scrubber_views_v2_12s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_scrubber_views_v2_COVER.jpg")
    print("Wrote", mp4)
    print("Wrote", cover)


if __name__ == "__main__":
    main()
