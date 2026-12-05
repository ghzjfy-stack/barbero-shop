#!/usr/bin/env python3
"""YouTube Shorts v2.1 — phone-in-phone elevated to premium.

Direction kept (video-inside-video). Craft raised:
- varied real camera-roll photos (not 9× same still)
- live PiP phone floating over night footage
- sharper crown/clipper beat from better Coverr cut
- cinematic grade, no AI morph
~16s · 1080×1920 · 30fps
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
DUR = 16.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-ugc-stock-v2"
RAW = OUT / "assets" / "raw"
VID = RAW / "vid"
STILLS = RAW / "stills"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"
SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (248, 244, 236)
GOLD = (232, 198, 120)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS, size)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def text_png(path: Path, lines: list[str], *, size: int = 52, y: int = 220, fill=BONE) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 14
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * lh
        # soft plate behind text for readability
        pad = 18
        d.rounded_rectangle(
            [x - pad, yy - 8, x + tw + pad, yy + th + 10],
            radius=16,
            fill=(0, 0, 0, 95),
        )
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, 220))
        d.text((x, yy), ln, font=fnt, fill=(*fill, 255))
    layer.save(path)


def grade_arr(arr: np.ndarray, *, contrast=1.14, sat=0.92, warm=0.28) -> np.ndarray:
    arr = arr.astype(np.float32)
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * sat
    arr = (arr - 127.5) * contrast + 127.5
    warm_c = np.array([255, 228, 196], np.float32)
    arr = arr * (1 - 0.09 * warm) + warm_c * (0.09 * warm)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.4) / (h * 0.58)) ** 2)
    arr *= np.clip(1.12 - 0.38 * r, 0.55, 1.05)[..., None]
    return np.clip(arr, 0, 255)


def soft_grain(im: Image.Image, seed: int, amt: float = 0.16) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 6.5 * amt, (*arr.shape[:2], 1))
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def cover_fit(im: Image.Image, zoom: float = 1.0, fy: float = 0.4) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    sc = max(W / sw, H / sh) * zoom
    im = im.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = im.width // 2, int(im.height * fy)
    x0 = max(0, min(im.width - W, cx - W // 2))
    y0 = max(0, min(im.height - H, cy - H // 2))
    return im.crop((x0, y0, x0 + W, y0 + H))


def square_fit(im: Image.Image, size: int, *, fy: float = 0.4, zoom: float = 1.15) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    sc = max(size / sw, size / sh) * zoom
    im = im.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = im.width // 2, int(im.height * fy)
    x0 = max(0, min(im.width - size, cx - size // 2))
    y0 = max(0, min(im.height - size, cy - size // 2))
    return im.crop((x0, y0, x0 + size, y0 + size))


def phone_shell(screen: Image.Image, *, w: int = 540, h: int = 1040) -> Image.Image:
    """Premium phone bezel — titanium edge, Dynamic Island, subtle glare."""
    bezel = 16
    radius = 52
    phone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(phone)
    # titanium rim
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=(62, 62, 66, 255))
    d.rounded_rectangle([2, 2, w - 3, h - 3], radius=radius - 2, fill=(12, 12, 14, 255))
    d.rounded_rectangle([5, 5, w - 6, h - 6], radius=radius - 4, fill=(6, 6, 8, 255))
    sx0, sy0 = bezel, bezel + 6
    sx1, sy1 = w - bezel, h - bezel - 6
    sw, sh = sx1 - sx0, sy1 - sy0
    scr = screen.convert("RGB").resize((sw, sh), Image.Resampling.LANCZOS)
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw - 1, sh - 1], radius=34, fill=255)
    scr_rgba = Image.new("RGBA", (sw, sh))
    scr_rgba.paste(scr, (0, 0))
    scr_rgba.putalpha(mask)
    phone.alpha_composite(scr_rgba, (sx0, sy0))
    # Dynamic Island
    d.rounded_rectangle([w // 2 - 78, sy0 + 14, w // 2 + 78, sy0 + 40], radius=14, fill=(2, 2, 2, 255))
    # side buttons
    d.rounded_rectangle([0, 210, 5, 290], radius=2, fill=(90, 90, 94, 255))
    d.rounded_rectangle([0, 320, 5, 420], radius=2, fill=(90, 90, 94, 255))
    d.rounded_rectangle([w - 6, 280, w - 1, 400], radius=2, fill=(90, 90, 94, 255))
    # glass glare
    glare = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glare)
    gd.polygon([(40, 40), (180, 40), (90, h - 40), (20, h - 80)], fill=(255, 255, 255, 18))
    glare = glare.filter(ImageFilter.GaussianBlur(12))
    phone.alpha_composite(glare)
    return phone


def load_roll_photos() -> list[Image.Image]:
    paths = [
        RAW / "mphl.jpg",
        RAW / "roll_front.jpg",
        RAW / "roll_back.jpg",
        RAW / "roll_midcut.jpg",
        RAW / "roll_long.jpg",
        RAW / "roll_braids.jpg",
        RAW / "bathroom_mirror.jpg",
        STILLS / "crown_clipper.jpg",
        STILLS / "car_hair.jpg",
        STILLS / "mirror_check.jpg",
        STILLS / "comb_detail.jpg",
        RAW / "roll_classic.jpg",
    ]
    out: list[Image.Image] = []
    for p in paths:
        if p.exists():
            out.append(Image.open(p).convert("RGB"))
    # ensure ≥9
    while len(out) < 9:
        out.append(out[0])
    return out


def camera_roll_ui(photos: list[Image.Image], hero: Image.Image, *, mode: str, t: float) -> Image.Image:
    """Full-bleed Photos app — varied tiles, then open hero."""
    bg = Image.new("RGB", (W, H), (8, 8, 10))
    # subtle mesh wallpaper
    arr = np.asarray(bg).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    arr += np.array([22, 20, 28], np.float32) * (0.25 + 0.12 * np.sin(xx / 90 + t))[..., None]
    bg = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(bg)

    d.rectangle([0, 0, W, 72], fill=(8, 8, 10))
    d.text((42, 24), "9:41", font=font(28), fill=(235, 235, 235))
    d.text((W - 200, 24), "5G  ▮▮▮▮", font=font(26), fill=(235, 235, 235))

    if mode == "grid":
        d.text((42, 100), "התמונות", font=font(44), fill=(250, 250, 250))
        d.text((W - 220, 112), "בחר", font=font(30), fill=(90, 170, 255))
        tile, gap, cols = 312, 12, 3
        ox = (W - (cols * tile + (cols - 1) * gap)) // 2
        oy = 176
        # center tile = hero scalp
        tiles = []
        for i in range(9):
            if i == 4:
                tiles.append(square_fit(hero, tile, fy=0.38, zoom=1.35))
            else:
                src = photos[i if i < 4 else i]
                # varied crops so grid feels like a real camera roll
                fy = 0.32 + 0.08 * ((i * 3) % 4)
                zoom = 1.05 + 0.08 * (i % 3)
                p = square_fit(src, tile, fy=fy, zoom=zoom)
                if i % 2 == 0:
                    p = ImageEnhance.Brightness(p).enhance(0.92)
                tiles.append(p)
        for i, p in enumerate(tiles):
            r, c = divmod(i, cols)
            x = ox + c * (tile + gap)
            y = oy + r * (tile + gap)
            # slight radius via paste on mask
            mask = Image.new("L", (tile, tile), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1], radius=10, fill=255)
            bg.paste(p, (x, y), mask)
            if i == 4:
                d.rounded_rectangle(
                    [x - 5, y - 5, x + tile + 4, y + tile + 4],
                    radius=14,
                    outline=(70, 150, 255),
                    width=6,
                )
                # checkmark badge
                d.ellipse([x + tile - 52, y + 12, x + tile - 12, y + 52], fill=(50, 140, 255))
                d.text((x + tile - 42, y + 16), "✓", font=font(28), fill=(255, 255, 255))
        # finger tap
        pulse = 0.5 + 0.5 * math.sin(t * 11)
        cx = ox + 1 * (tile + gap) + tile // 2
        cy = oy + 1 * (tile + gap) + tile // 2
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        rr = int(26 + 12 * pulse)
        gd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 255, 255, int(45 + 50 * pulse)))
        bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
        # date strip
        d = ImageDraw.Draw(bg)
        d.text((ox, oy + 3 * (tile + gap) + 18), "היום · קרקפת", font=font(26), fill=(160, 160, 165))
    else:
        # opened photo — immersive, almost full bleed
        d.rectangle([0, 0, W, 88], fill=(0, 0, 0))
        d.text((36, 28), "‹ הקודם", font=font(32), fill=(110, 175, 255))
        d.text((W - 160, 28), "עריכה", font=font(30), fill=(240, 240, 240))
        z = 1.22 + 0.06 * math.sin(t * 1.4)
        photo_full = cover_fit(hero, zoom=z, fy=0.36)
        photo_full = Image.fromarray(
            grade_arr(np.asarray(photo_full), contrast=1.18, sat=0.9, warm=0.22).astype(np.uint8)
        )
        bg.paste(photo_full, (0, 0))
        # re-draw chrome over photo
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.rectangle([0, 0, W, 88], fill=(0, 0, 0, 200))
        od.rectangle([0, H - 150, W, H], fill=(0, 0, 0, 210))
        bg = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
        d = ImageDraw.Draw(bg)
        d.text((36, 28), "‹ הקודם", font=font(32), fill=(110, 175, 255))
        d.text((W // 2 - 50, H - 100), "שתף", font=font(34), fill=(240, 240, 240))
        d.text((W - 200, H - 100), "מחק", font=font(32), fill=(240, 100, 100))

    return soft_grain(bg, int(t * 40) + 7, 0.1)


def _perspective_phone(phone: Image.Image, *, tilt: float = 0.08) -> Image.Image:
    """Slight 3D tilt so the handset isn't a flat sticker."""
    pw, ph = phone.size
    # expand canvas for warp
    pad = 40
    canvas = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    canvas.paste(phone, (pad, pad), phone)
    w, h = canvas.size
    dx = int(w * tilt)
    # destination quad (clockwise from TL)
    coeffs = _find_coeffs(
        [(dx, int(h * 0.02)), (w - 1, 0), (w - 1 - dx // 2, h - 1), (dx // 2, h - 1 - int(h * 0.01))],
        [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)],
    )
    return canvas.transform((w, h), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)


def _find_coeffs(pa, pb):
    """Map pb → pa for PIL perspective."""
    matrix = []
    for p1, p2 in zip(pa, pb):
        matrix.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
        matrix.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
    A = np.array(matrix, dtype=np.float64)
    B = np.array([x for p in pb for x in p], dtype=np.float64)
    res = np.linalg.lstsq(A, B, rcond=None)[0]
    return tuple(res.tolist())


def phone_pip_over_scene(scene: Image.Image, photo: Image.Image, *, t: float, side: str = "right") -> Image.Image:
    """Cinematic floating phone — perspective + screen spill (the beat the user loved)."""
    scene = cover_fit(scene, zoom=1.05 + 0.015 * math.sin(t * 0.7), fy=0.42)
    scene = Image.fromarray(grade_arr(np.asarray(scene), contrast=1.08, sat=0.8, warm=0.12).astype(np.uint8))
    scene = ImageEnhance.Brightness(scene).enhance(0.72)

    sw, sh = 430, 820
    scr = cover_fit(photo, zoom=1.3 + 0.035 * math.sin(t * 1.5), fy=0.37).resize((sw, sh), Image.Resampling.LANCZOS)
    scr = Image.fromarray(grade_arr(np.asarray(scr), contrast=1.22, sat=0.96, warm=0.32).astype(np.uint8))
    sd = ImageDraw.Draw(scr)
    # keep status chrome below Dynamic Island (~48px into screen)
    sd.rectangle([0, 0, sw, 78], fill=(0, 0, 0))
    sd.text((18, 44), "הקרקפת · היום", font=font(24), fill=(235, 235, 235))
    sd.rectangle([0, sh - 70, sw, sh], fill=(0, 0, 0))
    sd.text((sw // 2 - 40, sh - 50), "שתף", font=font(26), fill=(220, 220, 220))

    phone = phone_shell(scr, w=470, h=920)
    phone = _perspective_phone(phone, tilt=0.07 if side == "right" else -0.07)

    if side == "right":
        ox = int(W * 0.42 + 8 * math.sin(t * 1.7))
        oy = int(H * 0.16 + 6 * math.cos(t * 1.3))
    else:
        ox = int(W * 0.04 + 6 * math.sin(t * 1.7))
        oy = int(H * 0.18 + 6 * math.cos(t * 1.3))

    out = scene.convert("RGBA")
    # warm screen spill onto the scene (grounds the phone)
    spill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd2 = ImageDraw.Draw(spill)
    cx = ox + phone.width // 2
    cy = oy + int(phone.height * 0.35)
    sd2.ellipse([cx - 280, cy - 320, cx + 280, cy + 360], fill=(255, 210, 160, 55))
    spill = spill.filter(ImageFilter.GaussianBlur(60))
    out.alpha_composite(spill)
    # cool rim glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle(
        [ox - 18, oy - 18, ox + phone.width + 18, oy + phone.height + 18],
        radius=64,
        fill=(140, 190, 255, 28),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    out.alpha_composite(glow)
    # contact shadow
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse(
        [ox + 40, oy + phone.height - 40, ox + phone.width - 20, oy + phone.height + 50],
        fill=(0, 0, 0, 110),
    )
    shad = shad.filter(ImageFilter.GaussianBlur(28))
    out.alpha_composite(shad)
    out.alpha_composite(phone, (ox, oy))
    return soft_grain(out.convert("RGB"), int(t * 30) + 2, 0.12)


def still_kenburns(src: Path, dst: Path, *, t: float, z0=1.15, z1=1.35, fy=0.38) -> None:
    frames = max(1, int(round(t * FPS)))
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*{fy}-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.14:saturation=0.92:brightness=0.03,unsharp=5:5:0.5:5:5:0.0,format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(src), "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def verticalize(src: Path, dst: Path, *, ss: float, t: float, bright: float = 0.04) -> None:
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"eq=contrast=1.12:saturation=0.95:brightness={bright},unsharp=5:5:0.55:5:5:0.0"
    )
    run(
        [
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(t), "-i", str(src), "-vf", vf, "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def extract_frames(src: Path, dst_dir: Path, *, ss: float, t: float) -> int:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for p in dst_dir.glob("f_*.jpg"):
        p.unlink()
    run(
        [
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(t), "-i", str(src),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
            "-q:v", "2", str(dst_dir / "f_%05d.jpg"),
        ]
    )
    return len(sorted(dst_dir.glob("f_*.jpg")))


def overlay(src: Path, dst: Path, png: Path) -> None:
    run(
        [
            "ffmpeg", "-y", "-i", str(src), "-i", str(png),
            "-filter_complex", "[0:v][1:v]overlay=0:0",
            "-r", str(FPS), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def frames_to_clip(frame_dir: Path, dst: Path, n: int) -> None:
    run(
        [
            "ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frame_dir / "f_%05d.jpg"),
            "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def product_clip(dst: Path, t: float) -> None:
    men = Image.open(OUT / "assets" / "product_men.png").convert("RGB")
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (14, 12, 11)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.25 - np.sqrt(((xx - W * 0.5) / (W * 0.48)) ** 2 + ((yy - H * 0.38) / (H * 0.45)) ** 2), 0, 1)
    arr += np.array((78, 52, 32), np.float32) * spot[..., None] ** 1.15
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    card_w, card_h = 900, 900
    card = Image.new("RGB", (card_w, card_h), (248, 244, 238))
    sw, sh = men.size
    sc = min((card_w - 80) / sw, (card_h - 80) / sh)
    kit = men.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    card.paste(kit, ((card_w - kit.width) // 2, (card_h - kit.height) // 2))
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=44, fill=255)
    rgba = Image.new("RGBA", (card_w, card_h))
    rgba.paste(card, (0, 0))
    rgba.putalpha(mask)
    canv = base.convert("RGBA")
    ox, oy = (W - card_w) // 2, int(H * 0.22)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 16, oy + 24, ox + card_w + 16, oy + card_h + 24], radius=44, fill=(0, 0, 0, 120)
    )
    shad = shad.filter(ImageFilter.GaussianBlur(28))
    canv.alpha_composite(shad)
    canv.alpha_composite(rgba, (ox, oy))
    still = WORK / "prod.jpg"
    soft_grain(canv.convert("RGB"), 11, 0.1).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.0, z1=1.06, fy=0.45)


def concat(clips: list[Path], dst: Path) -> None:
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-r", str(FPS), "-an", str(dst),
        ]
    )


def write_audio(path: Path, dur: float) -> None:
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(21)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    a = 0.012
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.01
    pcm = (np.clip(out, -0.25, 0.25) * 32767).astype(np.int16)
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
    # prefer higher-res flickr only if it's actually a scalp — it's not; keep mphl as hero
    photos = load_roll_photos()

    t_see = WORK / "t_see.png"
    t_phone = WORK / "t_phone.png"
    t_shave = WORK / "t_shave.png"
    t_wait = WORK / "t_wait.png"
    t_foam = WORK / "t_foam.png"
    t_cta = WORK / "t_cta.png"
    text_png(t_see, ["רואה את זה?"], size=62, y=200)
    text_png(t_phone, ["התמונה בטלפון"], size=44, y=190, fill=GOLD)
    text_png(t_shave, ["חשבתי לגלח", "ולגמור עם זה"], size=50, y=220)
    text_png(t_wait, ["רגע."], size=72, y=230)
    text_png(t_foam, ["קצף מקורי מארה״ב"], size=46, y=200)
    text_png(t_cta, ["הקישור בתגובה", "עד הבית"], size=46, y=H - 300)

    # 0) cover hold — baked Shorts cover = strongest PiP still later; here brief hook
    s0 = WORK / "s0.mp4"
    still_kenburns(RAW / "mphl.jpg", s0, t=0.40, z0=1.38, z1=1.42, fy=0.36)
    s0t = WORK / "s0t.mp4"
    overlay(s0, s0t, t_see)

    # 1) hook scalp
    s1 = WORK / "s1.mp4"
    still_kenburns(RAW / "mphl.jpg", s1, t=1.7, z0=1.18, z1=1.48, fy=0.36)
    s1t = WORK / "s1t.mp4"
    overlay(s1, s1t, t_see)

    # 2) HERO arc stays inside phone world:
    # grid → open scalp → live PiP night → swipe to barber photo in-phone → wait PiP
    night_vid = VID / "a-man-looking-at-his-phone-in-his-home-late-at-night-631_1080p.mp4"
    night_frames = WORK / "night_frames"
    n_night = extract_frames(night_vid, night_frames, ss=0.8, t=4.0)
    night_list = sorted(night_frames.glob("f_*.jpg"))

    asian = VID / "asian-man-using-his-a-smartphone-as-a-mirror-5260_1080p.mp4"
    asian_frames = WORK / "asian_frames"
    extract_frames(asian, asian_frames, ss=0.5, t=2.6)
    a_list = sorted(asian_frames.glob("f_*.jpg"))

    shave_photo = Image.open(STILLS / "crown_clipper.jpg").convert("RGB") if (STILLS / "crown_clipper.jpg").exists() else photos[7]
    midcut = Image.open(RAW / "roll_midcut.jpg").convert("RGB") if (RAW / "roll_midcut.jpg").exists() else shave_photo

    hero_dir = WORK / "hero_frames"
    hero_dir.mkdir(parents=True, exist_ok=True)
    for p in hero_dir.glob("f_*.jpg"):
        p.unlink()

    # ~9.2s continuous phone narrative
    hero_n = int(9.2 * FPS)
    for i in range(hero_n):
        t = i / FPS
        if t < 1.2:
            fr = camera_roll_ui(photos, hero, mode="grid", t=t)
            label = "grid"
        elif t < 2.5:
            fr = camera_roll_ui(photos, hero, mode="open", t=t)
            label = "open"
        elif t < 5.0:
            # live PiP over night — peak video-in-video
            ni = min(len(night_list) - 1, int((t - 2.5) / 2.5 * max(1, len(night_list) - 1)))
            scene = Image.open(night_list[ni])
            pip = phone_pip_over_scene(scene, hero, t=t, side="right")
            if t < 2.85:
                u = (t - 2.5) / 0.35
                open_fr = camera_roll_ui(photos, hero, mode="open", t=t)
                fr = Image.blend(open_fr, pip, u)
            else:
                fr = pip
            label = "pip"
        elif t < 7.0:
            # stay in phone: swipe to barbershop crown photo (shave thought) — no hard stock cut
            u = min(1.0, (t - 5.0) / 0.35)
            a = camera_roll_ui(photos, hero, mode="open", t=t)
            b = camera_roll_ui(photos, shave_photo, mode="open", t=t + 0.4)
            # also mix midcut face for first beat of swipe
            if t < 5.5:
                mid = camera_roll_ui(photos, midcut, mode="open", t=t)
                fr = Image.blend(a, mid, min(1.0, (t - 5.0) / 0.3))
                fr = Image.blend(fr, b, max(0.0, (t - 5.35) / 0.35))
            else:
                fr = Image.blend(a, b, 1.0)
            label = "shave-in-phone"
        else:
            # wait — asian night + floating phone (same language)
            ai = min(len(a_list) - 1, int((t - 7.0) / 2.2 * max(1, len(a_list) - 1)))
            scene = Image.open(a_list[ai])
            pip = phone_pip_over_scene(scene, hero, t=t, side="left")
            if t < 7.35:
                base = cover_fit(scene, zoom=1.05, fy=0.45)
                base = Image.fromarray(
                    grade_arr(np.asarray(base), contrast=1.08, sat=0.88, warm=0.12).astype(np.uint8)
                )
                fr = Image.blend(base, pip, (t - 7.0) / 0.35)
            else:
                fr = pip
            label = "wait"
        fr.save(hero_dir / f"f_{i:05d}.jpg", quality=93)
        if i % 30 == 0:
            print(f"  hero {i}/{hero_n} ({label})", flush=True)

    s2 = WORK / "s2_hero.mp4"
    frames_to_clip(hero_dir, s2, hero_n)

    # split text overlays across hero by time via partial overlays
    # Apply phone text for first 5s, shave text 5-7s, wait text 7-end — bake as three clips
    s2a_n = int(5.0 * FPS)
    s2b_n = int(2.0 * FPS)
    s2c_n = hero_n - s2a_n - s2b_n
    for name, start, count in (("s2a", 0, s2a_n), ("s2b", s2a_n, s2b_n), ("s2c", s2a_n + s2b_n, s2c_n)):
        d = WORK / f"{name}_frames"
        d.mkdir(parents=True, exist_ok=True)
        for p in d.glob("f_*.jpg"):
            p.unlink()
        for j in range(count):
            src = hero_dir / f"f_{start + j:05d}.jpg"
            (d / f"f_{j:05d}.jpg").write_bytes(src.read_bytes())
        clip = WORK / f"{name}.mp4"
        frames_to_clip(d, clip, count)

    s2at = WORK / "s2at.mp4"
    s2bt = WORK / "s2bt.mp4"
    s2ct = WORK / "s2ct.mp4"
    overlay(WORK / "s2a.mp4", s2at, t_phone)
    overlay(WORK / "s2b.mp4", s2bt, t_shave)
    overlay(WORK / "s2c.mp4", s2ct, t_wait)

    # 3) product — stay premium, no generic barber B-roll break
    s5b = WORK / "s5b.mp4"
    product_clip(s5b, 3.0)
    s5bt = WORK / "s5bt.mp4"
    # stack foam + cta on product
    mid = WORK / "s5b_foam.mp4"
    overlay(s5b, mid, t_foam)
    overlay(mid, s5bt, t_cta)

    body = WORK / "body.mp4"
    concat([s0t, s1t, s2at, s2bt, s2ct, s5bt], body)

    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
        text=True,
    ).strip()
    dur = float(probe)
    audio = WORK / "bed.wav"
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_ugc_stock_v2.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4),
        ]
    )

    # cover = best PiP frame (night + phone)
    cover_scene = Image.open(night_list[min(40, len(night_list) - 1)])
    cover = phone_pip_over_scene(cover_scene, hero, t=0.8, side="right")
    ov = Image.open(t_see).convert("RGBA")
    c = cover.convert("RGBA")
    c.alpha_composite(ov)
    cover_path = OUT / "MinoxShop_yt_ugc_stock_v2_COVER.jpg"
    c.convert("RGB").save(cover_path, quality=94)

    for src, name in (
        (mp4, "DOWNLOAD_yt_ugc_stock_v2.mp4"),
        (mp4, "MinoxShop_yt_ugc_stock_v2.mp4"),
        (cover_path, "DOWNLOAD_yt_ugc_stock_v2_COVER.jpg"),
        (cover_path, "MinoxShop_yt_ugc_stock_v2_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-ugc-stock-v2.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-ugc-stock-v2-cover.jpg")], check=True)
    # also keep compact twin for raw github if needed
    subprocess.run(["cp", str(mp4), str(OUT / "video_1.mp4")], check=True)
    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s night_frames={n_night}", flush=True)


if __name__ == "__main__":
    main()
