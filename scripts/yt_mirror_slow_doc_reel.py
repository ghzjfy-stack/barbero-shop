#!/usr/bin/env python3
"""YouTube Shorts — slow documentary from real mirror photos.

Opposite of the punchy montage: soft dissolves, 3 photos, quiet Hebrew,
product end. No flashes, no fake UI, no stock faces.
~12s · 1080×1920 · 30fps
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-mirror-slow"
ASSETS = OUT / "assets"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
BONE = (242, 238, 230)
GOLD = (214, 178, 98)


def font(size: int, *, regular: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS_R if regular else SANS, size)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def soft_grain(im: Image.Image, seed: int, amt: float = 0.16) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 5.5 * amt, (*arr.shape[:2], 1))
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def grade(arr: np.ndarray) -> np.ndarray:
    arr = arr.astype(np.float32)
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * 0.88
    arr = (arr - 127.5) * 1.1 + 127.5
    warm = np.array([255, 228, 200], np.float32)
    arr = arr * 0.94 + warm * 0.06
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.78)) ** 2 + ((yy - h * 0.35) / (h * 0.58)) ** 2)
    arr *= np.clip(1.08 - 0.34 * r, 0.55, 1.02)[..., None]
    return np.clip(arr, 0, 255)


def vert_crop(im: Image.Image, *, fx: float, fy: float, zoom: float) -> Image.Image:
    im = ImageOps.exif_transpose(im).convert("RGB")
    sw, sh = im.size
    tw = int(sh * 9 / 16 / zoom)
    th = int(sh / zoom)
    tw, th = min(tw, sw), min(th, sh)
    cx, cy = int(sw * fx), int(sh * fy)
    x0 = max(0, min(sw - tw, cx - tw // 2))
    y0 = max(0, min(sh - th, cy - th // 2))
    return im.crop((x0, y0, x0 + tw, y0 + th)).resize((W, H), Image.Resampling.LANCZOS)


def prep(path: Path, *, fx: float, fy: float, zoom: float) -> Image.Image:
    im = vert_crop(Image.open(path), fx=fx, fy=fy, zoom=zoom)
    im = Image.fromarray(grade(np.asarray(im)).astype(np.uint8))
    return soft_grain(im, hash(path.name) % 9999, 0.14)


def text_layer(lines: list[str], *, size: int = 46, y: int = 220, gold: bool = False) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 14
    max_w = max(tw for tw, _, _ in sizes)
    pad_x, pad_y = 32, 18
    box = [
        (W - max_w) // 2 - pad_x,
        y - pad_y,
        (W + max_w) // 2 + pad_x,
        y + lh * len(lines) + pad_y - 12,
    ]
    d.rounded_rectangle(box, radius=24, fill=(0, 0, 0, 145))
    col = GOLD if gold else BONE
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * lh
        d.text((x + 1, yy + 2), ln, font=fnt, fill=(0, 0, 0, 160))
        d.text((x, yy), ln, font=fnt, fill=(*col, 255))
    return layer


def still_kb(im: Image.Image, dst: Path, t: float, *, z0: float, z1: float) -> None:
    still = WORK / (dst.stem + ".jpg")
    im.save(still, quality=94)
    frames = max(1, int(round(t * FPS)))
    vf = (
        f"scale={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*0.34-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(still), "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def overlay(src: Path, dst: Path, layer: Image.Image) -> None:
    png = WORK / (dst.stem + "_ov.png")
    layer.save(png)
    run(
        [
            "ffmpeg", "-y", "-i", str(src), "-i", str(png),
            "-filter_complex", "[0:v][1:v]overlay=0:0",
            "-r", str(FPS), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def xfade(a: Path, b: Path, dst: Path, *, overlap: float = 0.55) -> None:
    """Soft dissolve between two clips."""
    da = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(a)],
            text=True,
        ).strip()
    )
    offset = max(0.05, da - overlap)
    run(
        [
            "ffmpeg", "-y", "-i", str(a), "-i", str(b),
            "-filter_complex",
            f"[0:v][1:v]xfade=transition=fade:duration={overlap}:offset={offset},format=yuv420p",
            "-an", "-c:v", "libx264", "-crf", "17", "-r", str(FPS), str(dst),
        ]
    )


def cut_white_alpha(im: Image.Image) -> Image.Image:
    rgb = im.convert("RGB")
    arr = np.asarray(rgb).astype(np.float32)
    mn, mx = arr.min(axis=2), arr.max(axis=2)
    whiteness = np.clip((mn - 205) / 45.0, 0, 1) * np.clip(1.0 - (mx - mn) / 20.0, 0, 1)
    alpha = (np.clip(1.0 - whiteness, 0, 1) * 255).astype(np.uint8)
    a_im = Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.6))
    out = Image.new("RGBA", rgb.size)
    out.paste(rgb, (0, 0))
    out.putalpha(a_im)
    return out


def product_end(dst: Path, t: float) -> None:
    men = cut_white_alpha(Image.open(ASSETS / "product-main.png"))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (12, 11, 10)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.3 - np.sqrt(((xx - W * 0.5) / (W * 0.5)) ** 2 + ((yy - H * 0.36) / (H * 0.48)) ** 2), 0, 1)
    arr += np.array((62, 46, 32), np.float32) * spot[..., None] ** 1.1
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    sw, sh = men.size
    sc = min(800 / sw, 700 / sh)
    kit = men.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    ox, oy = (W - kit.width) // 2, int(H * 0.2)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse(
        [ox + 70, oy + kit.height - 15, ox + kit.width - 70, oy + kit.height + 45],
        fill=(0, 0, 0, 140),
    )
    base.alpha_composite(shad.filter(ImageFilter.GaussianBlur(30)))
    base.alpha_composite(kit, (ox, oy))
    d = ImageDraw.Draw(base)
    d.rectangle([W // 2 - 28, oy + kit.height + 34, W // 2 + 28, oy + kit.height + 37], fill=(*GOLD, 220))
    btn = [W // 2 - 220, H - 290, W // 2 + 220, H - 205]
    d.rounded_rectangle(btn, radius=28, fill=(232, 198, 120, 255))
    fnt = font(34)
    label = "הקישור בתגובה"
    tw, _, bb = measure(label, fnt)
    d.text(((W - tw) // 2 - bb[0], H - 265), label, font=fnt, fill=(18, 14, 8, 255))
    sub = "עד הבית · מקורי מארהב"
    f2 = font(24, regular=True)
    tw2, _, bb2 = measure(sub, f2)
    d.text(((W - tw2) // 2 - bb2[0], H - 165), sub, font=f2, fill=(200, 196, 188, 255))
    still = WORK / "prod.jpg"
    soft_grain(base.convert("RGB"), 2, 0.08).save(still, quality=95)
    still_kb(Image.open(still), dst, t, z0=1.0, z1=1.04)


def write_audio(path: Path, dur: float) -> None:
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(3)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    a = 0.008
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.006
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

    # 3 photos only — slow
    a = prep(ASSETS / "m05.jpg", fx=0.40, fy=0.28, zoom=1.25)
    b = prep(ASSETS / "m02.jpg", fx=0.38, fy=0.28, zoom=1.15)
    c = prep(ASSETS / "m01.jpg", fx=0.34, fy=0.30, zoom=1.08)

    # cover hold
    s0 = WORK / "s0.mp4"
    still_kb(a, s0, 0.40, z0=1.15, z1=1.18)
    s0t = WORK / "s0t.mp4"
    overlay(s0, s0t, text_layer(["רואה את זה?"], size=50, y=210))

    # photo A — long
    s1 = WORK / "s1.mp4"
    still_kb(a, s1, 2.8, z0=1.05, z1=1.18)
    s1t = WORK / "s1t.mp4"
    overlay(s1, s1t, text_layer(["זה מתחיל במראה"], size=42, y=210))

    # photo B
    s2 = WORK / "s2.mp4"
    still_kb(b, s2, 2.6, z0=1.02, z1=1.14)
    s2t = WORK / "s2t.mp4"
    overlay(s2, s2t, text_layer(["חשבתי לגלח"], size=48, y=210, gold=True))

    # photo C — face
    s3 = WORK / "s3.mp4"
    still_kb(c, s3, 2.4, z0=1.0, z1=1.08)
    s3t = WORK / "s3t.mp4"
    overlay(s3, s3t, text_layer(["רגע"], size=56, y=220))

    # dissolve chain
    d01 = WORK / "d01.mp4"
    xfade(s1t, s2t, d01, overlap=0.6)
    d012 = WORK / "d012.mp4"
    xfade(d01, s3t, d012, overlap=0.55)

    # product
    s4 = WORK / "s4.mp4"
    product_end(s4, 3.2)
    body_mid = WORK / "body_mid.mp4"
    xfade(d012, s4, body_mid, overlap=0.5)

    # prepend cover
    # concat cover + faded body (hard cut after cover is OK for Shorts thumb)
    lst = WORK / "list.txt"
    lst.write_text(f"file '{s0t.resolve()}'\nfile '{body_mid.resolve()}'\n")
    body = WORK / "body.mp4"
    run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-r", str(FPS), "-an", str(body),
        ]
    )

    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
            text=True,
        ).strip()
    )
    audio = WORK / "bed.wav"
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_mirror_slow.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4),
        ]
    )

    cover = a.convert("RGBA")
    cover.alpha_composite(text_layer(["רואה את זה?"], size=50, y=210))
    cover_path = OUT / "MinoxShop_yt_mirror_slow_COVER.jpg"
    cover.convert("RGB").save(cover_path, quality=94)

    for src, name in (
        (mp4, "DOWNLOAD_yt_mirror_slow.mp4"),
        (mp4, "MinoxShop_yt_mirror_slow.mp4"),
        (cover_path, "DOWNLOAD_yt_mirror_slow_COVER.jpg"),
        (cover_path, "MinoxShop_yt_mirror_slow_COVER.jpg"),
        (mp4, "recording_demo.mp4"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-mirror-slow.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-mirror-slow-cover.jpg")], check=True)
    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
