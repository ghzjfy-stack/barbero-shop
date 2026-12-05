#!/usr/bin/env python3
"""YouTube Shorts v3 PRO — phone-in-phone, non-amateur craft.

Fixes vs v2:
- cohesive camera-roll (one aesthetic, crown/scalp only — no random faces)
- photoreal bezel + animated glass glare + soft contact shadow
- ease-in phone entrance (not hard pop)
- modern Hebrew type in frosted pills (no stroke outlines)
- premium dark end card (no muddy vignette box)
~14s · 1080×1920 · 30fps · free stock only
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-ugc-stock-v3"
RAW = OUT / "assets" / "raw"
VID = RAW / "vid"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
BONE = (245, 242, 236)
GOLD = (214, 178, 98)
INK = (12, 12, 14)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def font(size: int, *, regular: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS_R if regular else SANS, size)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def soft_grain(im: Image.Image, seed: int, amt: float = 0.1) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 5.0 * amt, (*arr.shape[:2], 1))
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def grade(arr: np.ndarray, *, contrast=1.12, sat=0.88, warm=0.22, vignette=0.32) -> np.ndarray:
    arr = arr.astype(np.float32)
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * sat
    arr = (arr - 127.5) * contrast + 127.5
    warm_c = np.array([255, 226, 198], np.float32)
    arr = arr * (1 - 0.08 * warm) + warm_c * (0.08 * warm)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.75)) ** 2 + ((yy - h * 0.4) / (h * 0.62)) ** 2)
    arr *= np.clip(1.08 - vignette * r, 0.58, 1.05)[..., None]
    return np.clip(arr, 0, 255)


def cover_fit(im: Image.Image, zoom: float = 1.0, fy: float = 0.38) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    sc = max(W / sw, H / sh) * zoom
    im = im.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = im.width // 2, int(im.height * fy)
    x0 = max(0, min(im.width - W, cx - W // 2))
    y0 = max(0, min(im.height - H, cy - H // 2))
    return im.crop((x0, y0, x0 + W, y0 + H))


def square_fit(im: Image.Image, size: int, *, fy: float = 0.38, zoom: float = 1.2) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    sc = max(size / sw, size / sh) * zoom
    im = im.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = im.width // 2, int(im.height * fy)
    x0 = max(0, min(im.width - size, cx - size // 2))
    y0 = max(0, min(im.height - size, cy - size // 2))
    return im.crop((x0, y0, x0 + size, y0 + size))


def frosted_pill(draw: ImageDraw.ImageDraw, xy, *, fill=(0, 0, 0, 130), radius=22):
    draw.rounded_rectangle(xy, radius=radius, fill=fill)


def text_layer(lines: list[str], *, size: int = 48, y: int = 210, fill=BONE, gold: bool = False) -> Image.Image:
    """Modern type — frosted pill, soft shadow, no stroke outline."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 10
    total_h = lh * len(lines)
    max_w = max(tw for tw, _, _ in sizes)
    pad_x, pad_y = 34, 18
    box = [
        (W - max_w) // 2 - pad_x,
        y - pad_y,
        (W + max_w) // 2 + pad_x,
        y + total_h + pad_y - 10,
    ]
    frosted_pill(d, box, fill=(0, 0, 0, 140), radius=26)
    col = GOLD if gold else fill
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * lh
        d.text((x + 1, yy + 2), ln, font=fnt, fill=(0, 0, 0, 160))
        d.text((x, yy), ln, font=fnt, fill=(*col, 255))
    return layer


def phone_shell(screen: Image.Image, *, w: int = 520, h: int = 1060, glare_t: float = 0.0) -> Image.Image:
    """Chunky device chrome — thick metal rim + Island + home bar so it never reads as a stroke."""
    bezel = 28
    radius = 64
    phone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(phone)
    # metal body gradient via layered fills
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=(230, 230, 235, 255))
    d.rounded_rectangle([4, 4, w - 5, h - 5], radius=radius - 2, fill=(120, 120, 126, 255))
    d.rounded_rectangle([8, 8, w - 9, h - 9], radius=radius - 4, fill=(36, 36, 40, 255))
    d.rounded_rectangle([12, 12, w - 13, h - 13], radius=radius - 6, fill=(6, 6, 8, 255))
    # bright edge catch-light (left)
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    ed.rounded_rectangle([1, 8, 7, h - 9], radius=4, fill=(255, 255, 255, 90))
    ed.rounded_rectangle([w - 8, 8, w - 2, h - 9], radius=4, fill=(255, 255, 255, 40))
    phone.alpha_composite(edge.filter(ImageFilter.GaussianBlur(1.5)))
    sx0, sy0 = bezel, bezel + 8
    sx1, sy1 = w - bezel, h - bezel - 8
    sw, sh = sx1 - sx0, sy1 - sy0
    scr = screen.convert("RGB").resize((sw, sh), Image.Resampling.LANCZOS)
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw - 1, sh - 1], radius=36, fill=255)
    scr_rgba = Image.new("RGBA", (sw, sh))
    scr_rgba.paste(scr, (0, 0))
    scr_rgba.putalpha(mask)
    phone.alpha_composite(scr_rgba, (sx0, sy0))
    # Dynamic Island + speaker dots
    d.rounded_rectangle([w // 2 - 92, sy0 + 20, w // 2 + 92, sy0 + 52], radius=17, fill=(0, 0, 0, 255))
    d.ellipse([w // 2 + 58, sy0 + 28, w // 2 + 78, sy0 + 48], fill=(20, 22, 28, 255))
    # home indicator
    d.rounded_rectangle([w // 2 - 70, h - bezel - 22, w // 2 + 70, h - bezel - 12], radius=4, fill=(220, 220, 220, 200))
    # side buttons
    d.rounded_rectangle([0, 250, 7, 340], radius=2, fill=(200, 200, 206, 255))
    d.rounded_rectangle([0, 370, 7, 500], radius=2, fill=(200, 200, 206, 255))
    d.rounded_rectangle([w - 8, 320, w - 1, 470], radius=2, fill=(200, 200, 206, 255))
    # glass glare
    glare = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glare)
    gx = int(50 + (w - 160) * ((math.sin(glare_t * 1.4) + 1) * 0.5))
    gd.polygon(
        [(gx, 70), (gx + 100, 70), (gx - 10, h - 80), (gx - 120, h - 110)],
        fill=(255, 255, 255, 42),
    )
    phone.alpha_composite(glare.filter(ImageFilter.GaussianBlur(18)))
    return phone


def _find_coeffs(pa, pb):
    matrix = []
    for p1, p2 in zip(pa, pb):
        matrix.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
        matrix.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
    A = np.array(matrix, dtype=np.float64)
    B = np.array([x for p in pb for x in p], dtype=np.float64)
    res = np.linalg.lstsq(A, B, rcond=None)[0]
    return tuple(res.tolist())


def tilt_phone(phone: Image.Image, *, tilt: float = 0.055) -> Image.Image:
    pw, ph = phone.size
    pad = 36
    canvas = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    canvas.paste(phone, (pad, pad), phone)
    w, h = canvas.size
    dx = int(w * abs(tilt))
    if tilt >= 0:
        dest = [(dx, int(h * 0.015)), (w - 1, 0), (w - 1 - dx // 3, h - 1), (dx // 3, h - 1)]
    else:
        dest = [(0, 0), (w - 1 - dx, int(h * 0.015)), (w - 1 - dx // 3, h - 1), (dx // 3, h - 1)]
    coeffs = _find_coeffs(dest, [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)])
    return canvas.transform((w, h), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)


def album_variants(hero: Image.Image, crown: Image.Image, back: Image.Image) -> list[Image.Image]:
    """One-person camera roll: crops/grades of the same scalp story — not random faces."""
    base = [
        (hero, 1.35, 0.36),
        (hero, 1.55, 0.42),
        (crown, 1.25, 0.32),
        (back, 1.2, 0.4),
        (hero, 1.15, 0.34),  # center selected
        (crown, 1.4, 0.28),
        (back, 1.45, 0.35),
        (hero, 1.7, 0.4),
        (crown, 1.1, 0.45),
    ]
    out = []
    for i, (src, z, fy) in enumerate(base):
        tile = square_fit(src, 320, fy=fy, zoom=z)
        tile = Image.fromarray(grade(np.asarray(tile), contrast=1.1 + 0.02 * (i % 3), sat=0.85, warm=0.2).astype(np.uint8))
        if i != 4:
            tile = ImageEnhance.Brightness(tile).enhance(0.9)
        out.append(tile)
    return out


def camera_roll(hero: Image.Image, tiles: list[Image.Image], *, mode: str, t: float) -> Image.Image:
    bg = Image.new("RGB", (W, H), (0, 0, 0))
    # subtle dark wash
    arr = np.asarray(bg).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    arr += 14 * (0.5 + 0.5 * np.sin(xx / 200))[..., None]
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(bg)
    d.text((44, 28), "9:41", font=font(26, regular=True), fill=(230, 230, 230))
    d.text((W - 190, 28), "5G  ▮▮▮▮", font=font(24, regular=True), fill=(230, 230, 230))

    if mode == "grid":
        d.text((44, 96), "התמונות", font=font(42), fill=(250, 250, 250))
        tile, gap, cols = 320, 10, 3
        ox = (W - (cols * tile + (cols - 1) * gap)) // 2
        oy = 170
        for i, p in enumerate(tiles[:9]):
            r, c = divmod(i, cols)
            x = ox + c * (tile + gap)
            y = oy + r * (tile + gap)
            mask = Image.new("L", (tile, tile), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1], radius=8, fill=255)
            bg.paste(p.resize((tile, tile), Image.Resampling.LANCZOS), (x, y), mask)
            if i == 4:
                d.rounded_rectangle([x - 4, y - 4, x + tile + 3, y + tile + 3], radius=12, outline=(64, 156, 255), width=5)
                d.ellipse([x + tile - 48, y + 10, x + tile - 10, y + 48], fill=(50, 140, 255))
                d.text((x + tile - 38, y + 14), "✓", font=font(26), fill=(255, 255, 255))
        # tap pulse
        pulse = 0.5 + 0.5 * math.sin(t * 10)
        cx = ox + tile + gap + tile // 2
        cy = oy + tile + gap + tile // 2
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse(
            [cx - 22 - 8 * pulse, cy - 22 - 8 * pulse, cx + 22 + 8 * pulse, cy + 22 + 8 * pulse],
            fill=(255, 255, 255, int(40 + 35 * pulse)),
        )
        bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
        d = ImageDraw.Draw(bg)
        d.text((ox, oy + 3 * (tile + gap) + 16), "היום", font=font(24, regular=True), fill=(140, 140, 145))
    else:
        z = 1.18 + 0.04 * math.sin(t * 1.2)
        photo = cover_fit(hero, zoom=z, fy=0.36)
        photo = Image.fromarray(grade(np.asarray(photo), contrast=1.16, sat=0.9, warm=0.25).astype(np.uint8))
        bg.paste(photo, (0, 0))
        chrome = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(chrome)
        cd.rectangle([0, 0, W, 96], fill=(0, 0, 0, 190))
        cd.rectangle([0, H - 140, W, H], fill=(0, 0, 0, 200))
        bg = Image.alpha_composite(bg.convert("RGBA"), chrome).convert("RGB")
        d = ImageDraw.Draw(bg)
        d.text((40, 34), "‹ הקודם", font=font(30, regular=True), fill=(100, 168, 255))
        d.text((W // 2 - 40, H - 92), "שתף", font=font(30, regular=True), fill=(235, 235, 235))

    return soft_grain(bg, int(t * 50) + 1, 0.08)


def phone_pip(scene: Image.Image, photo: Image.Image, *, t: float, enter: float = 1.0, side: str = "right") -> Image.Image:
    """Cinematic phone — ease scale-in, spill, tilt, glare."""
    scene = cover_fit(scene, zoom=1.04, fy=0.43)
    scene = Image.fromarray(grade(np.asarray(scene), contrast=1.06, sat=0.78, warm=0.1, vignette=0.38).astype(np.uint8))
    scene = ImageEnhance.Brightness(scene).enhance(0.68)

    sw, sh = 420, 800
    scr = cover_fit(photo, zoom=1.28 + 0.03 * math.sin(t * 1.3), fy=0.36).resize((sw, sh), Image.Resampling.LANCZOS)
    scr = Image.fromarray(grade(np.asarray(scr), contrast=1.2, sat=0.94, warm=0.3).astype(np.uint8))
    sd = ImageDraw.Draw(scr)
    sd.rectangle([0, 0, sw, 86], fill=(0, 0, 0))
    sd.text((18, 50), "הקרקפת · היום", font=font(22, regular=True), fill=(230, 230, 230))
    sd.rectangle([0, sh - 64, sw, sh], fill=(0, 0, 0))
    sd.text((sw // 2 - 36, sh - 46), "שתף", font=font(24, regular=True), fill=(220, 220, 220))

    phone = phone_shell(scr, w=460, h=940, glare_t=t)
    phone = tilt_phone(phone, tilt=0.05 if side == "right" else -0.05)

    # ease entrance
    e = ease_out_cubic(enter)
    scale = 0.82 + 0.18 * e
    pw, ph = phone.size
    phone = phone.resize((max(1, int(pw * scale)), max(1, int(ph * scale))), Image.Resampling.LANCZOS)
    alpha = int(255 * e)

    if side == "right":
        ox = int(W * 0.44 + 6 * math.sin(t * 1.5))
        oy = int(H * 0.17 + 5 * math.cos(t * 1.2))
    else:
        ox = int(W * 0.06 + 5 * math.sin(t * 1.5))
        oy = int(H * 0.18 + 5 * math.cos(t * 1.2))

    out = scene.convert("RGBA")
    # warm spill from screen
    spill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx = ox + phone.width // 2
    cy = oy + int(phone.height * 0.35)
    ImageDraw.Draw(spill).ellipse([cx - 280, cy - 320, cx + 280, cy + 360], fill=(255, 205, 155, int(58 * e)))
    out.alpha_composite(spill.filter(ImageFilter.GaussianBlur(58)))
    # deep drop shadow + contact
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shad)
    sd.rounded_rectangle(
        [ox + 22, oy + 28, ox + phone.width + 18, oy + phone.height + 22],
        radius=50,
        fill=(0, 0, 0, int(160 * e)),
    )
    sd.ellipse(
        [ox + 40, oy + phone.height - 40, ox + phone.width - 20, oy + phone.height + 55],
        fill=(0, 0, 0, int(140 * e)),
    )
    out.alpha_composite(shad.filter(ImageFilter.GaussianBlur(28)))
    # phone with fade
    if alpha < 255:
        ph2 = phone.copy()
        a = ph2.split()[-1].point(lambda p: int(p * e))
        ph2.putalpha(a)
        out.alpha_composite(ph2, (ox, oy))
    else:
        out.alpha_composite(phone, (ox, oy))
    return soft_grain(out.convert("RGB"), int(t * 20) + 4, 0.1)


def still_kenburns(src: Path, dst: Path, *, t: float, z0=1.12, z1=1.32, fy=0.36) -> None:
    frames = max(1, int(round(t * FPS)))
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*{fy}-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.14:saturation=0.9:brightness=0.02,unsharp=5:5:0.45:5:5:0.0,format=yuv420p"
    )
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst)])


def extract_frames(src: Path, dst_dir: Path, *, ss: float, t: float) -> list[Path]:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for p in dst_dir.glob("f_*.jpg"):
        p.unlink()
    run(["ffmpeg", "-y", "-ss", str(ss), "-t", str(t), "-i", str(src),
         "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
         "-q:v", "2", str(dst_dir / "f_%05d.jpg")])
    return sorted(dst_dir.glob("f_*.jpg"))


def frames_to_clip(frame_dir: Path, dst: Path, n: int) -> None:
    run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frame_dir / "f_%05d.jpg"),
         "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst)])


def overlay_rgba(src: Path, dst: Path, layer: Image.Image) -> None:
    png = WORK / (dst.stem + "_ov.png")
    layer.save(png)
    run(["ffmpeg", "-y", "-i", str(src), "-i", str(png),
         "-filter_complex", "[0:v][1:v]overlay=0:0",
         "-r", str(FPS), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst)])


def blend_studio_white(im: Image.Image, bg_rgb=(22, 20, 18)) -> Image.Image:
    """Dissolve studio white into scene color — no jagged cutout edges."""
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    # how "studio white" is each pixel (keeps cans/box)
    mn = arr.min(axis=2)
    mx = arr.max(axis=2)
    whiteness = np.clip((mn - 210) / 40.0, 0, 1) * np.clip(1.0 - (mx - mn) / 18.0, 0, 1)
    bg = np.array(bg_rgb, np.float32)
    out = arr * (1.0 - whiteness[..., None]) + bg * whiteness[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def product_end(dst: Path, t: float) -> None:
    """Premium dark end — blended product (no white card / no jagged mask), CTA button."""
    men = blend_studio_white(Image.open(OUT / "assets" / "product_men.png"), bg_rgb=(24, 20, 17))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (16, 15, 14)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.35 - np.sqrt(((xx - W * 0.5) / (W * 0.52)) ** 2 + ((yy - H * 0.34) / (H * 0.48)) ** 2), 0, 1)
    arr += np.array((62, 48, 34), np.float32) * spot[..., None] ** 1.15
    floor = np.clip((yy - H * 0.55) / (H * 0.45), 0, 1)
    arr += np.array((28, 22, 16), np.float32) * (floor ** 1.4)[..., None] * 0.45
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")

    sw, sh = men.size
    sc = min(780 / sw, 700 / sh)
    kit = men.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS).convert("RGBA")
    ox = (W - kit.width) // 2
    oy = int(H * 0.2)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse(
        [ox + 60, oy + kit.height - 30, ox + kit.width - 60, oy + kit.height + 55],
        fill=(0, 0, 0, 150),
    )
    base.alpha_composite(shad.filter(ImageFilter.GaussianBlur(34)))
    base.alpha_composite(kit, (ox, oy))

    d = ImageDraw.Draw(base)
    d.rectangle([W // 2 - 36, oy + kit.height + 36, W // 2 + 36, oy + kit.height + 40], fill=(*GOLD, 230))
    btn = [W // 2 - 230, H - 300, W // 2 + 230, H - 210]
    d.rounded_rectangle(btn, radius=30, fill=(232, 198, 120, 255))
    d.rounded_rectangle(btn, radius=30, outline=(255, 230, 180, 90), width=2)
    fnt = font(36)
    label = "הקישור בתגובה"
    tw, th, bb = measure(label, fnt)
    d.text(((W - tw) // 2 - bb[0], H - 275), label, font=fnt, fill=(18, 14, 8, 255))
    sub = "עד הבית · מקורי מארה״ב"
    f2 = font(26, regular=True)
    tw2, _, bb2 = measure(sub, f2)
    d.text(((W - tw2) // 2 - bb2[0], H - 180), sub, font=f2, fill=(210, 205, 196, 255))

    still = WORK / "prod.jpg"
    soft_grain(base.convert("RGB"), 7, 0.08).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.0, z1=1.04, fy=0.42)


def concat(clips: list[Path], dst: Path) -> None:
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-r", str(FPS), "-an", str(dst)])


def write_audio(path: Path, dur: float) -> None:
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    a = 0.01
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.008
    pcm = (np.clip(out, -0.2, 0.2) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    hero = Image.open(RAW / "mphl.jpg").convert("RGB")
    crown = Image.open(RAW / "crown_clipper.jpg").convert("RGB")
    back = Image.open(RAW / "bald_back.jpg").convert("RGB")
    tiles = album_variants(hero, crown, back)

    t_see = text_layer(["רואה את זה?"], size=56, y=200)
    t_phone = text_layer(["התמונה בטלפון"], size=40, y=190, gold=True)
    t_shave = text_layer(["חשבתי לגלח", "ולגמור עם זה"], size=44, y=210)
    t_wait = text_layer(["רגע."], size=64, y=220)
    t_foam = text_layer(["קצף מקורי מארה״ב"], size=40, y=200, gold=True)

    # 0) cover hold
    s0 = WORK / "s0.mp4"
    still_kenburns(RAW / "mphl.jpg", s0, t=0.40, z0=1.4, z1=1.44, fy=0.36)
    s0t = WORK / "s0t.mp4"
    overlay_rgba(s0, s0t, t_see)

    # 1) hook
    s1 = WORK / "s1.mp4"
    still_kenburns(RAW / "mphl.jpg", s1, t=1.6, z0=1.15, z1=1.42, fy=0.36)
    s1t = WORK / "s1t.mp4"
    overlay_rgba(s1, s1t, t_see)

    # night + asian plates
    night_list = extract_frames(
        VID / "a-man-looking-at-his-phone-in-his-home-late-at-night-631_1080p.mp4",
        WORK / "night_frames",
        ss=0.9,
        t=3.5,
    )
    asian_list = extract_frames(
        VID / "asian-man-using-his-a-smartphone-as-a-mirror-5260_1080p.mp4",
        WORK / "asian_frames",
        ss=0.6,
        t=2.4,
    )

    # 2) continuous phone narrative ~8.5s
    hero_dir = WORK / "hero_frames"
    hero_dir.mkdir(parents=True, exist_ok=True)
    for p in hero_dir.glob("f_*.jpg"):
        p.unlink()

    hero_n = int(8.6 * FPS)
    for i in range(hero_n):
        t = i / FPS
        if t < 1.15:
            fr = camera_roll(hero, tiles, mode="grid", t=t)
            label = "grid"
        elif t < 2.4:
            fr = camera_roll(hero, tiles, mode="open", t=t)
            label = "open"
        elif t < 5.2:
            # night PiP — hero of the piece
            ni = min(len(night_list) - 1, int((t - 2.4) / 2.8 * max(1, len(night_list) - 1)))
            scene = Image.open(night_list[ni])
            enter = ease_out_cubic(min(1.0, (t - 2.4) / 0.45))
            pip = phone_pip(scene, hero, t=t, enter=enter, side="right")
            if t < 2.75:
                open_fr = camera_roll(hero, tiles, mode="open", t=t)
                fr = Image.blend(open_fr, pip, enter)
            else:
                fr = pip
            label = "pip"
        elif t < 6.6:
            # shave thought — still in phone, open crown photo
            u = ease_in_out(min(1.0, (t - 5.2) / 0.35))
            a = camera_roll(hero, tiles, mode="open", t=t)
            b = camera_roll(crown, tiles, mode="open", t=t)
            fr = Image.blend(a, b, u)
            label = "shave"
        else:
            ai = min(len(asian_list) - 1, int((t - 6.6) / 2.0 * max(1, len(asian_list) - 1)))
            scene = Image.open(asian_list[ai])
            enter = ease_out_cubic(min(1.0, (t - 6.6) / 0.4))
            fr = phone_pip(scene, hero, t=t, enter=enter, side="left")
            label = "wait"
        fr.save(hero_dir / f"f_{i:05d}.jpg", quality=94)
        if i % 30 == 0:
            print(f"  hero {i}/{hero_n} ({label})", flush=True)

    # split overlays by beat
    cuts = [
        ("h0", 0, int(2.4 * FPS), t_phone),
        ("h1", int(2.4 * FPS), int(5.2 * FPS) - int(2.4 * FPS), t_phone),
        ("h2", int(5.2 * FPS), int(6.6 * FPS) - int(5.2 * FPS), t_shave),
        ("h3", int(6.6 * FPS), hero_n - int(6.6 * FPS), t_wait),
    ]
    hero_clips = []
    for name, start, count, layer in cuts:
        d = WORK / f"{name}_frames"
        d.mkdir(parents=True, exist_ok=True)
        for p in d.glob("f_*.jpg"):
            p.unlink()
        for j in range(count):
            src = hero_dir / f"f_{start + j:05d}.jpg"
            (d / f"f_{j:05d}.jpg").write_bytes(src.read_bytes())
        raw = WORK / f"{name}.mp4"
        frames_to_clip(d, raw, count)
        out = WORK / f"{name}t.mp4"
        overlay_rgba(raw, out, layer)
        hero_clips.append(out)

    # 3) product
    s5 = WORK / "s5.mp4"
    product_end(s5, 3.0)
    s5t = WORK / "s5t.mp4"
    overlay_rgba(s5, s5t, t_foam)

    body = WORK / "body.mp4"
    concat([s0t, s1t, *hero_clips, s5t], body)

    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
            text=True,
        ).strip()
    )
    audio = WORK / "bed.wav"
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_ugc_stock_v3.mp4"
    run(["ffmpeg", "-y", "-i", str(body), "-i", str(audio),
         "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4)])

    # cover = best PiP
    cover_scene = Image.open(night_list[min(45, len(night_list) - 1)])
    cover = phone_pip(cover_scene, hero, t=0.9, enter=1.0, side="right")
    c = cover.convert("RGBA")
    c.alpha_composite(t_see)
    cover_path = OUT / "MinoxShop_yt_ugc_stock_v3_COVER.jpg"
    c.convert("RGB").save(cover_path, quality=94)

    for src, name in (
        (mp4, "DOWNLOAD_yt_ugc_stock_v3.mp4"),
        (mp4, "MinoxShop_yt_ugc_stock_v3.mp4"),
        (cover_path, "DOWNLOAD_yt_ugc_stock_v3_COVER.jpg"),
        (cover_path, "MinoxShop_yt_ugc_stock_v3_COVER.jpg"),
        (mp4, "recording_demo.mp4"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-ugc-stock-v3.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-ugc-stock-v3-cover.jpg")], check=True)
    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
