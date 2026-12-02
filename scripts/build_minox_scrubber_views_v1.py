#!/usr/bin/env python3
"""MinoxShop scrubber views-v1 — max retention before/after.

~12s · 1080×1920 · one hook line · dominant scrubber · short product CTA.
Built for views: eyes understand without reading.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC_BA = ROOT / "exports" / "scrubber-kirkland-assets"
SRC_LOGO = ROOT / "minoxshop-growth-hero" / "assets" / "main-logo.png"
OUT_DIR = ROOT / "reels" / "minox-scrubber-views-v1"
ASSETS = OUT_DIR / "assets"
FRAMES = OUT_DIR / "out" / "frames"
QA = OUT_DIR / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

W, H = 1080, 1920
FPS = 30
DURATION = 12.0
N = int(DURATION * FPS)

NAVY = (10, 22, 40)
GOLD = (196, 158, 86)
GOLD_SOFT = (226, 199, 135)
IVORY = (243, 245, 248)
CREAM = (245, 240, 232)
INK = (22, 26, 38)

FONT_HE = "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf"
FONT_LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
# Arimo handles Hebrew + Latin digits cleanly
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"


def font(size: int, *, he: bool = True) -> ImageFont.FreeTypeFont:
    path = FONT_B if Path(FONT_B).exists() else (FONT_HE if he else FONT_LAT)
    if not Path(path).exists():
        path = FONT_LAT
    return ImageFont.truetype(path, size)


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


def polish_after(im: Image.Image) -> Image.Image:
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    sat = (mx - mn) / (mx + 1e-3)
    h, w = lum.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cy, cx = h * 0.48, w * 0.50
    r = np.sqrt(((xx - cx) / (w * 0.38)) ** 2 + ((yy - cy) / (h * 0.34)) ** 2)
    center = np.clip(1.15 - r, 0, 1)
    glare = np.clip((lum - 85) / 85, 0, 1) * np.clip((0.45 - sat) / 0.38, 0, 1)
    glare = glare * (0.6 + 0.4 * center)
    g_im = Image.fromarray((np.clip(glare, 0, 1) * 255).astype(np.uint8), "L").filter(
        ImageFilter.GaussianBlur(16)
    )
    glare = np.asarray(g_im).astype(np.float32) / 255.0
    dark = lum < 70
    hair_target = np.median(arr[dark], axis=0) if dark.any() else np.array([42, 28, 22], np.float32)
    strength = 0.42
    arr2 = arr * (1 - glare[:, :, None] * strength) + hair_target * (glare[:, :, None] * strength)
    arr2 = arr2 * (1 - 0.07 * center[:, :, None] * np.clip((lum - 40) / 110, 0, 1)[:, :, None])
    return Image.fromarray(np.clip(arr2, 0, 255).astype(np.uint8), "RGB")


def fit_cover(im: Image.Image, tw: int, th: int, zoom: float = 1.0, y_bias: float = 0.40) -> Image.Image:
    w, h = im.size
    scale = max(tw / w, th / h) * zoom
    nw, nh = int(w * scale + 0.5), int(h * scale + 0.5)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (nw - tw) // 2
    y = max(0, min(nh - th, int((nh - th) * y_bias)))
    return im.crop((x, y, x + tw, y + th))


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def navy_field(spotlight: float = 1.0) -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.5)) ** 2 + ((yy - H * 0.34) / (H * 0.36)) ** 2)
    spot = (np.clip(1.0 - r, 0, 1)[..., None] ** 1.3) * spotlight
    arr = arr + np.array((34, 62, 110), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def cream_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = CREAM
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.42) / (H * 0.9)) ** 2)
    mix = np.clip(1 - 0.15 * r, 0.8, 1.0)
    arr = arr * mix[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def apply_logo(im: Image.Image, logo: Image.Image, alpha: float, y: int = 28, size: int = 72) -> None:
    if alpha < 0.05:
        return
    mark = logo.copy()
    mark.thumbnail((size, size), Image.Resampling.LANCZOS)
    if alpha < 0.99:
        mark.putalpha(mark.split()[-1].point(lambda a: int(a * alpha)))
    im.alpha_composite(mark, ((W - mark.size[0]) // 2, y))


def text_center(
    im: Image.Image,
    txt: str,
    y: int,
    size: int,
    fill: tuple[int, int, int],
    alpha: int = 255,
    *,
    backdrop: bool = False,
) -> None:
    fnt = font(size)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw, th, bb = measure(txt, fnt)
    x = (W - tw) // 2 - bb[0]
    if backdrop:
        pad_x, pad_y = 28, 14
        d.rounded_rectangle(
            [x + bb[0] - pad_x, y - pad_y, x + bb[0] + tw + pad_x, y + th + pad_y],
            16,
            fill=(0, 0, 0, int(170 * alpha / 255)),
        )
    d.text((x + 2, y + 3), txt, font=fnt, fill=(0, 0, 0, int(90 * alpha / 255)))
    d.text((x, y), txt, font=fnt, fill=(*fill, alpha))
    im.alpha_composite(layer)


def journey_months(t: float) -> float:
    """0→6 with holds at 0,2,4,6 for readability."""
    t0, t1 = 0.85, 8.2
    if t <= t0:
        return 0.0
    u = min(1.0, (t - t0) / (t1 - t0))
    keys = [
        (0.00, 0.0),
        (0.08, 0.0),
        (0.20, 2.0),
        (0.34, 2.0),
        (0.46, 4.0),
        (0.60, 4.0),
        (0.74, 6.0),
        (1.00, 6.0),
    ]
    for (u0, m0), (u1, m1) in zip(keys, keys[1:]):
        if u <= u1:
            if u1 == u0 or m0 == m1:
                return m0
            local = ease_in_out((u - u0) / (u1 - u0))
            return m0 + (m1 - m0) * local
    return 6.0


def months_to_progress(m: float) -> float:
    return max(0.0, min(1.0, m / 6.0)) ** 0.82


def month_label(m: float) -> tuple[str, str]:
    if m < 1.0:
        return "0", "התחלה"
    if m < 3.0:
        return "2", "חודשיים"
    if m < 5.2:
        return "4", "חודשים"
    return "6", "חודשים"


def draw_scrubber(
    im: Image.Image,
    before: Image.Image,
    after: Image.Image,
    progress: float,
    months: float,
    alpha: float,
    zoom: float,
) -> None:
    plane_y0, plane_y1 = 160, 1480
    pw, ph = W, plane_y1 - plane_y0
    b = fit_cover(before, pw, ph, zoom=zoom).convert("RGBA")
    a = fit_cover(after, pw, ph, zoom=zoom * 0.995).convert("RGBA")
    px = int(progress * pw)
    feather = 36
    xs = np.arange(pw, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    mask = Image.fromarray(np.tile(mask_1d * 255, (ph, 1)).astype(np.uint8), "L")
    plane = b.copy()
    plane.paste(a, (0, 0), mask)

    # vignette for text readability
    ov = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for i in range(120):
        od.line([(0, i), (pw, i)], fill=(4, 10, 20, int(150 * (1 - i / 120))))
    for i in range(220):
        od.line([(0, ph - 220 + i), (pw, ph - 220 + i)], fill=(4, 10, 20, int(190 * (i / 220))))
    plane.alpha_composite(ov)

    d = ImageDraw.Draw(plane)
    f_tag = font(28)
    # AFTER on left (revealed side), BEFORE on right — matches RTL eye flow + progress L→R
    for txt, left, bg, fg in (
        ("אחרי", True, (*GOLD, 240), (18, 14, 6, 255)),
        ("לפני", False, (8, 14, 26, 210), (*IVORY, 255)),
    ):
        tw, th, bb = measure(txt, f_tag)
        pad_x, pad_y = 16, 10
        bw, bh = tw + pad_x * 2, th + pad_y * 2
        x0 = 36 if left else pw - 36 - bw
        d.rounded_rectangle([x0, 36, x0 + bw, 36 + bh], 18, fill=bg)
        d.text((x0 + pad_x - bb[0], 36 + pad_y - bb[1]), txt, font=f_tag, fill=fg)

    hx = max(3, min(pw - 3, px))
    d.line([(hx, 40), (hx, ph - 40)], fill=(255, 255, 255, 245), width=4)
    kr = 38
    d.ellipse([hx - kr, ph // 2 - kr, hx + kr, ph // 2 + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=5)
    cy = ph // 2
    d.polygon([(hx - 14, cy), (hx - 4, cy - 10), (hx - 4, cy + 10)], fill=(*NAVY, 255))
    d.polygon([(hx + 14, cy), (hx + 4, cy - 10), (hx + 4, cy + 10)], fill=(*NAVY, 255))

    digit, word = month_label(months)
    f_num = font(92, he=False)
    f_word = font(36)
    nw, nh, nbb = measure(digit, f_num)
    ww, wh, wbb = measure(word, f_word)
    sy = ph - 200
    d.text(((pw - nw) // 2 - nbb[0], sy - nbb[1]), digit, font=f_num, fill=(*GOLD_SOFT, 255))
    draw_y = sy + nh
    d.text(((pw - ww) // 2 - wbb[0], draw_y - wbb[1]), word, font=f_word, fill=(*IVORY, 250))

    # month ticks
    rail_y = ph - 48
    d.line([(72, rail_y), (pw - 72, rail_y)], fill=(255, 255, 255, 60), width=2)
    for mark in (0, 2, 4, 6):
        tx = int(72 + months_to_progress(mark) * (pw - 144))
        active = abs(months - mark) < 0.55 or (mark == 6 and months > 5.4)
        r = 7 if active else 3
        d.ellipse(
            [tx - r, rail_y - r, tx + r, rail_y + r],
            fill=(*GOLD, 255) if active else (255, 255, 255, 130),
        )

    if alpha < 0.99:
        plane.putalpha(plane.split()[-1].point(lambda a: int(a * alpha)))
    im.alpha_composite(plane, (0, plane_y0))


def draw_hook(im: Image.Image, t: float) -> None:
    """One clear curiosity line — then get out of the way."""
    u = ease_out(min(1.0, max(0.0, (t - 0.12) / 0.28)))
    if t > 1.55:
        u *= max(0.0, 1.0 - (t - 1.55) / 0.35)
    if u < 0.05:
        return
    text_center(
        im,
        "תראה מה קורה אחרי 6 חודשים",
        96,
        42,
        (255, 220, 70),
        int(245 * u),
        backdrop=True,
    )


def house_outro(t_out: float, pack: Image.Image, logo: Image.Image) -> Image.Image:
    im = cream_field()
    ta = int(255 * ease_out(min(1, t_out / 0.22)))
    text_center(im, "מארז כפול קירקלנד", 190, 46, INK, ta)
    if ta > 40:
        d = ImageDraw.Draw(im)
        rw = int(140 * ease_out(min(1, (t_out - 0.08) / 0.22)))
        d.rounded_rectangle([(W - rw) // 2, 260, (W + rw) // 2, 264], 2, fill=GOLD + (ta,))
    text_center(im, "שנה של טיפול · מקורי מארה״ב", 290, 28, (70, 74, 88), int(ta * 0.9))

    pop = ease_out_back(min(1.0, max(0.0, (t_out - 0.12) / 0.32)))
    p = pack.copy()
    p = ImageEnhance.Brightness(p).enhance(1.08)
    p.thumbnail((720, 560), Image.Resampling.LANCZOS)
    pw = max(1, int(p.size[0] * (0.9 + 0.1 * pop)))
    ph = max(1, int(p.size[1] * (0.9 + 0.1 * pop)))
    pp = p.resize((pw, ph), Image.Resampling.LANCZOS)
    if pop < 1:
        pp.putalpha(pp.split()[-1].point(lambda a: int(a * pop)))
    px = (W - pw) // 2
    py = 380 + int((1 - pop) * 80)
    # soft shadow
    sh = Image.new("RGBA", (pw + 80, 70), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 10, pw + 60, 50], fill=(30, 22, 14, int(110 * pop)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)), (px - 40, py + ph - 16))
    im.alpha_composite(pp, (px, py))

    price_a = ease_out(min(1.0, max(0.0, (t_out - 0.4) / 0.25)))
    if price_a > 0.05:
        text_center(im, "₪765", 1000, 52, INK, int(255 * price_a))
        text_center(im, "במקום ₪1050", 1070, 26, (120, 124, 136), int(220 * price_a))

    cta_a = ease_out(min(1.0, max(0.0, (t_out - 0.6) / 0.28)))
    if cta_a > 0.05:
        for idx, (txt, yy, navy) in enumerate(
            [("להזמנה עכשיו", 1280, True), ("משלוח עד הבית", 1390, False)]
        ):
            fnt = font(34 if idx == 0 else 28)
            tw, th, bb = measure(txt, fnt)
            pw2, ph2 = tw + 64, th + 28
            pill = Image.new("RGBA", (pw2, ph2), (0, 0, 0, 0))
            fill = NAVY + (int(245 * cta_a),) if navy else (255, 255, 255, int(245 * cta_a))
            fg = (255, 255, 255, int(255 * cta_a)) if navy else INK + (int(255 * cta_a),)
            ImageDraw.Draw(pill).rounded_rectangle([0, 0, pw2 - 1, ph2 - 1], ph2 // 2, fill=fill)
            if not navy:
                ImageDraw.Draw(pill).rounded_rectangle(
                    [1, 1, pw2 - 2, ph2 - 2], ph2 // 2, outline=NAVY + (int(160 * cta_a),), width=2
                )
            ImageDraw.Draw(pill).text((32 - bb[0], 14 - bb[1]), txt, font=fnt, fill=fg)
            im.alpha_composite(pill, ((W - pw2) // 2, yy + int((1 - cta_a) * 24)))

    text_center(im, "תוצאות משתנות בין אנשים", 1680, 18, (120, 124, 136), int(170 * cta_a))
    apply_logo(im, logo, 0.95 * min(1, t_out / 0.25), y=36, size=88)
    return im


def frame_at(
    t: float,
    before: Image.Image,
    after: Image.Image,
    pack: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    if t >= 8.8:
        return house_outro(t - 8.8, pack, logo)

    scrub_fade = 1.0
    if t >= 8.25:
        scrub_fade = max(0.0, 1.0 - (t - 8.25) / 0.55)

    im = navy_field(0.85 + 0.15 * ease_out(min(1, t / 0.6)))

    # Opening beat: full before scalp so the problem hits instantly
    if t < 1.15:
        zoom = 1.18 - 0.10 * ease_out(min(1, t / 0.9))
        scalp = fit_cover(before, W, int(H * 0.82), zoom=zoom, y_bias=0.36).convert("RGBA")
        fade = Image.new("L", scalp.size, 255)
        fd = ImageDraw.Draw(fade)
        for i in range(140):
            fd.line([(0, scalp.size[1] - 140 + i), (W, scalp.size[1] - 140 + i)], fill=int(255 * (1 - i / 140)))
        scalp.putalpha(fade)
        im.alpha_composite(scalp, (0, 150))
        # BEFORE chip
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        f_tag = font(30)
        tw, th, bb = measure("לפני", f_tag)
        x0, y0 = W - 48 - tw - 32, 200
        d.rounded_rectangle([x0, y0, x0 + tw + 32, y0 + th + 20], 18, fill=(8, 14, 26, 210))
        d.text((x0 + 16 - bb[0], y0 + 10 - bb[1]), "לפני", font=f_tag, fill=(*IVORY, 255))
        im.alpha_composite(layer)

    draw_hook(im, t)

    if t >= 0.7 and scrub_fade > 0.03:
        if t >= 1.15:
            im = navy_field(0.92)
        months = journey_months(t)
        progress = months_to_progress(months)
        zoom = 1.02 + 0.03 * ease_in_out(min(1.0, max(0, (t - 0.7) / 7.0)))
        body_a = scrub_fade
        if t < 1.25:
            body_a *= ease_out((t - 0.7) / 0.55)
        draw_scrubber(im, before, after, progress, months, body_a, zoom)

    apply_logo(im, logo, min(1, t / 0.35) * 0.9, y=28, size=70)

    if 8.4 < t < 8.8:
        flash = Image.new("RGBA", (W, H), (*CREAM, int(255 * ((t - 8.4) / 0.4))))
        im.alpha_composite(flash)

    return im


def make_cover(before: Image.Image, after: Image.Image) -> Image.Image:
    """Grid-stopping split cover — before/after + handle + one hook."""
    im = navy_field(0.95)
    plane_y0, plane_y1 = 220, 1500
    pw, ph = W, plane_y1 - plane_y0
    b = fit_cover(before, pw, ph, zoom=1.05).convert("RGBA")
    a = fit_cover(after, pw, ph, zoom=1.04).convert("RGBA")
    px = int(pw * 0.48)
    feather = 28
    xs = np.arange(pw, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    mask = Image.fromarray(np.tile(mask_1d * 255, (ph, 1)).astype(np.uint8), "L")
    plane = b.copy()
    plane.paste(a, (0, 0), mask)
    d = ImageDraw.Draw(plane)
    f_tag = font(30)
    for txt, left, bg, fg in (
        ("אחרי", True, (*GOLD, 240), (18, 14, 6, 255)),
        ("לפני", False, (8, 14, 26, 210), (*IVORY, 255)),
    ):
        tw, th, bb = measure(txt, f_tag)
        bw, bh = tw + 32, th + 20
        x0 = 36 if left else pw - 36 - bw
        d.rounded_rectangle([x0, 40, x0 + bw, 40 + bh], 18, fill=bg)
        d.text((x0 + 16 - bb[0], 40 + 10 - bb[1]), txt, font=f_tag, fill=fg)
    hx = px
    d.line([(hx, 50), (hx, ph - 50)], fill=(255, 255, 255, 245), width=4)
    kr = 40
    d.ellipse([hx - kr, ph // 2 - kr, hx + kr, ph // 2 + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=5)
    im.alpha_composite(plane, (0, plane_y0))
    text_center(im, "תראה מה קורה אחרי 6 חודשים", 110, 40, (255, 220, 70), 250, backdrop=True)
    text_center(im, "מינוקס · לפני / אחרי", 1580, 34, GOLD_SOFT, 240, backdrop=True)
    return im.convert("RGB")


def encode(frames_dir: Path, out_mp4: Path) -> None:
    wav = frames_dir.parent / "silence.wav"
    # soft silence track keeps platforms happy
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
            "-t", str(DURATION), wav.as_posix(),
        ],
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
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            out_mp4.as_posix(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    # stage assets into reel folder
    for name in ("ba-before.jpg", "ba-after.jpg", "kirkland-double-composed.png"):
        src = SRC_BA / name
        shutil.copy2(src, ASSETS / name)
    shutil.copy2(SRC_LOGO, ASSETS / "main-logo.png")

    before = ImageEnhance.Contrast(Image.open(ASSETS / "ba-before.jpg").convert("RGB")).enhance(1.1)
    after = polish_after(Image.open(ASSETS / "ba-after.jpg").convert("RGB"))
    after = ImageEnhance.Contrast(after).enhance(1.12)
    after = ImageEnhance.Color(after).enhance(1.03)
    after = ImageEnhance.Brightness(after).enhance(0.98)
    pack = Image.open(ASSETS / "kirkland-double-composed.png").convert("RGBA")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    print(f"scrubber views-v1 · {N}f @{FPS}")
    for i in range(N):
        t = i / FPS
        fr = frame_at(t, before, after, pack, logo).convert("RGB")
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}  t={t:.1f}s")
        if i in (0, 20, 60, 120, 180, 240, 300, 340):
            fr.save(QA / f"qa_{i:04d}.jpg", quality=92)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"scrubber_views_qa_{i:04d}.jpg")

    mp4 = OUT_DIR / "MinoxShop_scrubber_views_v1_12s.mp4"
    cover = OUT_DIR / "MinoxShop_scrubber_views_v1_COVER.jpg"
    encode(FRAMES, mp4)
    cover_im = make_cover(before, after)
    cover_im.save(cover, quality=95, optimize=True)

    shutil.copy2(mp4, OUT_DIR / "video_1.mp4")
    shutil.copy2(mp4, SOCIAL / "minox-scrubber-views-v1.mp4")
    shutil.copy2(cover, SOCIAL / "minox-scrubber-views-v1-cover.jpg")
    shutil.copy2(mp4, ART / "DOWNLOAD_MinoxShop_scrubber_views_v1_12s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_scrubber_views_v1_COVER.jpg")
    print("Wrote", mp4)
    print("Wrote", cover)


if __name__ == "__main__":
    main()
