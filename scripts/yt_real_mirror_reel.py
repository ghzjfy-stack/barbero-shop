#!/usr/bin/env python3
"""YouTube Shorts — REAL mirror UGC reel.

Built only from the user's bathroom mirror photos (no stock faces, no fake phone UI).
Punchy hard cuts + hairline zoom + product CTA.
~11s · 1080×1920 · 30fps
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-real-mirror"
ASSETS = OUT / "assets"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
BONE = (248, 244, 236)
GOLD = (232, 198, 120)


def font(size: int, *, regular: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS_R if regular else SANS, size)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def soft_grain(im: Image.Image, seed: int, amt: float = 0.14) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 6.0 * amt, (*arr.shape[:2], 1))
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def grade(arr: np.ndarray, *, contrast=1.18, sat=0.92, warm=0.2) -> np.ndarray:
    arr = arr.astype(np.float32)
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * sat
    arr = (arr - 127.5) * contrast + 127.5
    warm_c = np.array([255, 230, 205], np.float32)
    arr = arr * (1 - 0.07 * warm) + warm_c * (0.07 * warm)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.75)) ** 2 + ((yy - h * 0.35) / (h * 0.55)) ** 2)
    arr *= np.clip(1.12 - 0.3 * r, 0.6, 1.05)[..., None]
    return np.clip(arr, 0, 255)


def vert_crop(im: Image.Image, *, fx: float = 0.35, fy: float = 0.32, zoom: float = 1.0) -> Image.Image:
    """Landscape mirror → 9:16 focused on hairline / pull-hand."""
    im = ImageOps.exif_transpose(im).convert("RGB")
    sw, sh = im.size
    # target window in source
    tw = int(sh * 9 / 16 / zoom)
    th = int(sh / zoom)
    tw = min(tw, sw)
    th = min(th, sh)
    cx = int(sw * fx)
    cy = int(sh * fy)
    x0 = max(0, min(sw - tw, cx - tw // 2))
    y0 = max(0, min(sh - th, cy - th // 2))
    crop = im.crop((x0, y0, x0 + tw, y0 + th))
    return crop.resize((W, H), Image.Resampling.LANCZOS)


def prep(path: Path, *, fx: float, fy: float, zoom: float, punch: float = 1.0) -> Image.Image:
    im = vert_crop(Image.open(path), fx=fx, fy=fy, zoom=zoom * punch)
    im = Image.fromarray(grade(np.asarray(im)).astype(np.uint8))
    return soft_grain(im, hash(path.name) % 10_000, 0.12)


def text_layer(lines: list[str], *, size: int = 52, y: int = 200, gold: bool = False) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 12
    max_w = max(tw for tw, _, _ in sizes)
    pad_x, pad_y = 30, 16
    box = [
        (W - max_w) // 2 - pad_x,
        y - pad_y,
        (W + max_w) // 2 + pad_x,
        y + lh * len(lines) + pad_y - 10,
    ]
    d.rounded_rectangle(box, radius=22, fill=(0, 0, 0, 160))
    col = GOLD if gold else BONE
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * lh
        d.text((x + 1, yy + 2), ln, font=fnt, fill=(0, 0, 0, 170))
        d.text((x, yy), ln, font=fnt, fill=(*col, 255))
    return layer


def still_clip(im: Image.Image, dst: Path, t: float, *, z0=1.0, z1=1.12) -> None:
    still = WORK / (dst.stem + ".jpg")
    im.save(still, quality=94)
    frames = max(1, int(round(t * FPS)))
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*0.35-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(still), "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def flash_clip(dst: Path, t: float = 0.05) -> None:
    """Soft impact flash between punches (not pure white)."""
    im = Image.new("RGB", (W, H), (210, 205, 198))
    still_clip(im, dst, t, z0=1.0, z1=1.0)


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


def cut_studio_white_alpha(im: Image.Image) -> Image.Image:
    rgb = im.convert("RGB")
    arr = np.asarray(rgb).astype(np.float32)
    mn = arr.min(axis=2)
    mx = arr.max(axis=2)
    whiteness = np.clip((mn - 205) / 45.0, 0, 1) * np.clip(1.0 - (mx - mn) / 20.0, 0, 1)
    alpha = (np.clip(1.0 - whiteness, 0, 1) * 255).astype(np.uint8)
    a_im = Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.6))
    out = Image.new("RGBA", rgb.size)
    out.paste(rgb, (0, 0))
    out.putalpha(a_im)
    return out


def product_end(dst: Path, t: float) -> None:
    men = cut_studio_white_alpha(Image.open(ASSETS / "product-main.png"))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (12, 11, 10)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.3 - np.sqrt(((xx - W * 0.5) / (W * 0.5)) ** 2 + ((yy - H * 0.36) / (H * 0.48)) ** 2), 0, 1)
    arr += np.array((68, 48, 32), np.float32) * spot[..., None] ** 1.1
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    sw, sh = men.size
    sc = min(820 / sw, 720 / sh)
    kit = men.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    ox, oy = (W - kit.width) // 2, int(H * 0.18)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse(
        [ox + 70, oy + kit.height - 20, ox + kit.width - 70, oy + kit.height + 50],
        fill=(0, 0, 0, 150),
    )
    base.alpha_composite(shad.filter(ImageFilter.GaussianBlur(32)))
    base.alpha_composite(kit, (ox, oy))
    d = ImageDraw.Draw(base)
    d.rectangle([W // 2 - 32, oy + kit.height + 36, W // 2 + 32, oy + kit.height + 40], fill=(*GOLD, 230))
    btn = [W // 2 - 230, H - 300, W // 2 + 230, H - 210]
    d.rounded_rectangle(btn, radius=28, fill=(232, 198, 120, 255))
    fnt = font(36)
    label = "הקישור בתגובה"
    tw, _, bb = measure(label, fnt)
    d.text(((W - tw) // 2 - bb[0], H - 275), label, font=fnt, fill=(18, 14, 8, 255))
    sub = "עד הבית · מקורי מארהב"
    f2 = font(26, regular=True)
    tw2, _, bb2 = measure(sub, f2)
    d.text(((W - tw2) // 2 - bb2[0], H - 170), sub, font=f2, fill=(210, 205, 196, 255))
    still = WORK / "prod.jpg"
    soft_grain(base.convert("RGB"), 4, 0.08).save(still, quality=95)
    still_clip(Image.open(still), dst, t, z0=1.0, z1=1.05)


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
    """Near-silent bed + soft punch ticks on cuts for energy (no music)."""
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(9)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    a = 0.012
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.007
    # soft click accents ~ every 0.45s in first 6s
    for k in range(14):
        t = 0.35 + k * 0.42
        if t >= min(6.5, dur - 0.05):
            break
        i0 = int(t * sr)
        length = int(0.012 * sr)
        env = np.linspace(1, 0, length, dtype=np.float32)
        click = env * rng.normal(0, 0.08, length).astype(np.float32)
        out[i0 : i0 + length] += click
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

    # Best punch sequence — hairline-focused crops
    # (path, fx, fy, zoom)
    shots = [
        (ASSETS / "m02.jpg", 0.38, 0.28, 1.15),  # temple pull
        (ASSETS / "m03.jpg", 0.40, 0.26, 1.25),
        (ASSETS / "m05.jpg", 0.42, 0.28, 1.2),
        (ASSETS / "m06.jpg", 0.40, 0.30, 1.3),
        (ASSETS / "m07.jpg", 0.38, 0.28, 1.35),
        (ASSETS / "m08.jpg", 0.36, 0.30, 1.2),
        (ASSETS / "m04.jpg", 0.45, 0.35, 1.4),  # extreme
        (ASSETS / "m01.jpg", 0.32, 0.28, 1.1),  # face beat
    ]

    clips: list[Path] = []

    # 0) cover hold — strongest hairline
    cover_im = prep(ASSETS / "m05.jpg", fx=0.4, fy=0.27, zoom=1.35)
    s0 = WORK / "s0.mp4"
    still_clip(cover_im, s0, 0.40, z0=1.2, z1=1.25)
    s0t = WORK / "s0t.mp4"
    overlay(s0, s0t, text_layer(["רואה את זה?"], size=56, y=200))
    clips.append(s0t)

    # 1) rapid punch montage
    punch_dur = [0.55, 0.48, 0.52, 0.45, 0.50, 0.58, 0.70]
    text_map = {
        0: (["זה מתחיל פה"], False),
        2: (["קו השיער"], False),
        4: (["חשבתי לגלח"], True),
        6: (["רגע"], True),
    }

    for i, ((path, fx, fy, zoom), dur) in enumerate(zip(shots[:7], punch_dur)):
        punch = 1.0 + 0.03 * math.sin(i * 2.1)
        im = prep(path, fx=fx, fy=fy, zoom=zoom, punch=punch)
        if i % 2 == 1:
            im = ImageEnhance.Contrast(im).enhance(1.08)
            im = ImageEnhance.Brightness(im).enhance(1.04)
        raw = WORK / f"p{i}.mp4"
        still_clip(im, raw, dur, z0=1.0, z1=1.12 + 0.03 * (i % 3))
        if i in text_map:
            lines, gold = text_map[i]
            out = WORK / f"p{i}t.mp4"
            overlay(raw, out, text_layer(lines, size=50 if len(lines[0]) < 12 else 44, y=190, gold=gold))
            clips.append(out)
        else:
            clips.append(raw)
        # soft gray flash (less harsh than pure white)
        if i < 6 and i % 2 == 1:
            fl = WORK / f"f{i}.mp4"
            flash_clip(fl, 0.05)
            clips.append(fl)

    # 2) hold on face moment
    face = prep(ASSETS / "m01.jpg", fx=0.34, fy=0.30, zoom=1.15)
    s_face = WORK / "face.mp4"
    still_clip(face, s_face, 1.6, z0=1.04, z1=1.12)
    s_facet = WORK / "facet.mp4"
    overlay(s_face, s_facet, text_layer(["לא מוותר"], size=52, y=210, gold=True))
    clips.append(s_facet)

    # 3) product
    s_prod = WORK / "prod.mp4"
    product_end(s_prod, 3.4)
    clips.append(s_prod)

    body = WORK / "body.mp4"
    concat(clips, body)
    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
            text=True,
        ).strip()
    )
    audio = WORK / "bed.wav"
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_real_mirror.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4),
        ]
    )

    # cover
    cover = cover_im.convert("RGBA")
    cover.alpha_composite(text_layer(["רואה את זה?"], size=56, y=200))
    cover_path = OUT / "MinoxShop_yt_real_mirror_COVER.jpg"
    cover.convert("RGB").save(cover_path, quality=94)

    for src, name in (
        (mp4, "DOWNLOAD_yt_real_mirror.mp4"),
        (mp4, "MinoxShop_yt_real_mirror.mp4"),
        (cover_path, "DOWNLOAD_yt_real_mirror_COVER.jpg"),
        (cover_path, "MinoxShop_yt_real_mirror_COVER.jpg"),
        (mp4, "recording_demo.mp4"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-real-mirror.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-real-mirror-cover.jpg")], check=True)
    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
