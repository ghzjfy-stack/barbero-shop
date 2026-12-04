#!/usr/bin/env python3
"""YouTube Shorts — viral hook v2: \"הלהב עוד לא נגע\".

Clean full-bleed stills only. NO phone/app UI. Silent + punchy Hebrew.
18s · 1080×1920 · loops back to frame 0.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 18.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "yt-viral-hook-v2" / "assets"
OUT = ROOT / "reels" / "yt-viral-hook-v2"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

# Arimo has Hebrew + Latin punctuation (Noto Hebrew Bold drops '.' → tofu □)
FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (246, 243, 236)
GOLD = (198, 161, 91)
INK = (14, 14, 12)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def grade(im: Image.Image) -> Image.Image:
    """One cinematic grade: warm, slightly desaturated, dark floor."""
    im = ImageEnhance.Color(im).enhance(0.85)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Brightness(im).enhance(0.78)
    # warm lift
    arr = np.array(im).astype(np.float32)
    arr[..., 0] = np.clip(arr[..., 0] * 1.04, 0, 255)
    arr[..., 2] = np.clip(arr[..., 2] * 0.92, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    # soft vignette
    vig = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(vig)
    d.ellipse((-200, -280, W + 200, H + 280), fill=210)
    vig = vig.filter(ImageFilter.GaussianBlur(90))
    black = Image.new("RGB", (W, H), INK)
    return Image.composite(out, black, vig)


def cover_push(im: Image.Image, u: float, *, fx: float, fy: float, zoom0: float = 1.08, zoom1: float = 1.16) -> Image.Image:
    """Single slow push — same direction/speed language every shot."""
    z = zoom0 + (zoom1 - zoom0) * ease(u)
    scale = max(W / im.width, H / im.height) * z
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * fx)))
    y = int(max(0, min(max_y, max_y * fy)))
    return grade(r.crop((x, y, x + W, y + H)))


def text_plate(lines: list[str], *, size: int = 96, fill=BONE, gold_last: bool = False) -> Image.Image:
    f = font(size)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbs = [probe.textbbox((0, 0), ln, font=f, direction="rtl", language="he") for ln in lines]
    heights = [bb[3] - bb[1] for bb in bbs]
    widths = [bb[2] - bb[0] for bb in bbs]
    gap = int(size * 0.22)
    block_h = sum(heights) + gap * (len(lines) - 1)
    block_w = max(widths) if widths else 0
    pad_x, pad_y = 36, 28
    plate_w = block_w + pad_x * 2
    plate_h = block_h + pad_y * 2
    plate = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    # soft black plate for readability (no hard card)
    soft = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(soft)
    sd.rounded_rectangle((0, 0, plate_w - 1, plate_h - 1), radius=18, fill=(0, 0, 0, 150))
    soft = soft.filter(ImageFilter.GaussianBlur(1.2))
    plate = Image.alpha_composite(plate, soft)
    d = ImageDraw.Draw(plate)
    y = pad_y
    for i, ln in enumerate(lines):
        col = GOLD if (gold_last and i == len(lines) - 1) else fill
        # no stroke stack — clean bone on soft plate
        d.text(
            (plate_w // 2, y + heights[i] // 2),
            ln,
            font=f,
            fill=(*col, 255),
            anchor="mm",
            direction="rtl",
            language="he",
        )
        y += heights[i] + gap
    return plate


def paste_center(canvas: Image.Image, plate: Image.Image, *, cy: int = 860, alpha: float = 1.0) -> None:
    if alpha <= 0.02:
        return
    if alpha < 0.999:
        a = np.array(plate)
        a[..., 3] = (a[..., 3].astype(np.float32) * alpha).astype(np.uint8)
        plate = Image.fromarray(a, "RGBA")
    x = (W - plate.width) // 2
    y = cy - plate.height // 2
    # stay above Shorts caption band (~bottom 320) and below top chrome
    y = max(200, min(H - 360 - plate.height, y))
    canvas.alpha_composite(plate, (x, y))


def fit_product(im: Image.Image, max_w: int, max_h: int) -> Image.Image:
    s = min(max_w / im.width, max_h / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.Resampling.LANCZOS)


def metallic_tick(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    sig = np.zeros(n, dtype=np.float32)
    # dry tick at 0.20s
    i0 = int(0.20 * rate)
    length = int(0.035 * rate)
    t = np.arange(length, dtype=np.float32) / rate
    click = np.sin(2 * math.pi * 2200 * t) * np.exp(-t * 90) * 0.55
    click += np.sin(2 * math.pi * 900 * t) * np.exp(-t * 70) * 0.25
    end = min(n, i0 + length)
    sig[i0:end] += click[: end - i0]
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def opacity(t: float, t0: float, t1: float, fade: float = 0.12) -> float:
    if t < t0 or t > t1:
        return 0.0
    if t < t0 + fade:
        return ease((t - t0) / fade)
    if t > t1 - fade:
        return ease((t1 - t) / fade)
    return 1.0


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    clipper = Image.open(ASSETS / "clipper_crown.jpg").convert("RGB")
    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    temple = Image.open(ASSETS / "barber_temple.jpg").convert("RGB")
    cans = Image.open(ASSETS / "members-mark-foam-4cans_cut.png").convert("RGBA")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    # Prebuild text plates — no trailing ASCII periods (avoid tofu / broken RTL marks)
    p_stop = text_plate(["עצור"], size=118)
    p_blade = text_plate(["הלהב עוד לא נגע"], size=92)
    p_thin = text_plate(["הדילול יושב כאן"], size=92)
    p_mirror = text_plate(["מול המראה", "לבד"], size=92)
    p_noshave = text_plate(["בלי לגלח"], size=100)
    p_ask = text_plate(["מה עושים במקום"], size=92, gold_last=True)

    product = fit_product(cans, 720, 560)
    logo_sm = fit_product(logo, 160, 160)

    for i in range(N):
        t = i / FPS
        # Loop seam: last 1.2s mirrors opening visual + "עצור."
        loop = t >= 16.8
        tt = t - 16.8 if loop else t

        if loop or t < 4.2:
            # clipper hero push
            u = (tt if loop else t) / 4.2
            bg = cover_push(clipper, min(1.0, u), fx=0.52, fy=0.28, zoom0=1.10, zoom1=1.18)
        elif t < 7.6:
            u = (t - 4.2) / 3.4
            bg = cover_push(scalp, u, fx=0.48, fy=0.34, zoom0=1.12, zoom1=1.20)
        elif t < 11.2:
            # Male temple / hairline check — NOT long female hair
            u = (t - 7.6) / 3.6
            bg = cover_push(temple, u, fx=0.48, fy=0.38, zoom0=1.12, zoom1=1.19)
        else:
            # darkened scalp + product composite
            u = (t - 11.2) / 5.6
            bg = cover_push(scalp, min(1.0, u), fx=0.50, fy=0.36, zoom0=1.14, zoom1=1.20)
            bg = ImageEnhance.Brightness(bg).enhance(0.70)

        frame = bg.convert("RGBA")

        # product in scene (11.2–16.8), cropped by bottom — not a pack shot card
        if 11.2 <= t < 16.8:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            # soft contact shadow
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            sd.ellipse((220, 1480, 860, 1680), fill=(0, 0, 0, 110))
            sh = sh.filter(ImageFilter.GaussianBlur(28))
            layer = Image.alpha_composite(layer, sh)
            px = (W - product.width) // 2
            py = 1380  # bleeds toward bottom crop
            # slight parallax
            px += int(8 * math.sin((t - 11.2) * 1.2))
            py += int(4 * math.cos((t - 11.2) * 0.9))
            layer.alpha_composite(product, (px, py))
            # fade in
            a = opacity(t, 11.2, 16.8, fade=0.35)
            arr = np.array(layer)
            arr[..., 3] = (arr[..., 3].astype(np.float32) * a).astype(np.uint8)
            frame = Image.alpha_composite(frame, Image.fromarray(arr, "RGBA"))

            # tiny logo only in CTA beat
            if t >= 14.4:
                lo = opacity(t, 14.4, 16.8, fade=0.2)
                ll = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                lx = (W - logo_sm.width) // 2
                ly = 240
                ll.alpha_composite(logo_sm, (lx, ly))
                la = np.array(ll)
                la[..., 3] = (la[..., 3].astype(np.float32) * lo * 0.9).astype(np.uint8)
                frame = Image.alpha_composite(frame, Image.fromarray(la, "RGBA"))

        # Text beats
        if loop or t < 1.4:
            paste_center(frame, p_stop, cy=820, alpha=1.0 if loop else opacity(t, 0.15, 1.45, 0.08))
        elif t < 4.2:
            paste_center(frame, p_blade, cy=820, alpha=opacity(t, 1.35, 4.25, 0.12))
        elif t < 7.6:
            paste_center(frame, p_thin, cy=820, alpha=opacity(t, 4.2, 7.65, 0.12))
        elif t < 11.2:
            paste_center(frame, p_mirror, cy=820, alpha=opacity(t, 7.6, 11.25, 0.12))
        elif t < 14.4:
            paste_center(frame, p_noshave, cy=720, alpha=opacity(t, 11.2, 14.45, 0.12))
        else:
            paste_center(frame, p_ask, cy=720, alpha=opacity(t, 14.35, 16.85, 0.12))

        rgb = frame.convert("RGB")
        rgb.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (8, 60, 150, 270, 400, 520):
            rgb.save(ART / f"yt_viral_v2_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "tick.wav"
    metallic_tick(audio, DUR)

    mp4 = OUT / "MinoxShop_yt_viral_hook_v2.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES / "f_%04d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover = Image.open(FRAMES / "f_0060.jpg")
    cover_path = OUT / "MinoxShop_yt_viral_hook_v2_COVER.jpg"
    cover.save(cover_path, quality=93)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_yt_viral_hook_v2.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_yt_viral_hook_v2_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_yt_viral_hook_v2.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "DOWNLOAD_yt_viral_hook_v2_COVER.jpg")], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    print("cover", cover_path)
    return mp4


if __name__ == "__main__":
    build()
