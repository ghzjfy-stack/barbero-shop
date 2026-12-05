#!/usr/bin/env python3
"""YouTube Shorts — Foam Truth PRO (new direction).

Abandons phone-in-phone / stock-face collage entirely.
Premium product cinema: black type → foam macro → pack hero → CTA.
No fake UI, no PiP, no morph, no random people.
~12.5s · 1080×1920 · 30fps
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
OUT = ROOT / "reels" / "yt-foam-truth-pro"
ASSETS = OUT / "assets"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
SERIF = "/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"
BONE = (244, 240, 232)
GOLD = (214, 178, 98)
INK = (10, 10, 12)


def font(size: int, *, serif: bool = False, regular: bool = False) -> ImageFont.FreeTypeFont:
    if serif:
        return ImageFont.truetype(SERIF, size)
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


def grade(arr: np.ndarray, *, contrast=1.12, sat=0.9, warm=0.25, vignette=0.28) -> np.ndarray:
    arr = arr.astype(np.float32)
    mean = arr.mean(axis=2, keepdims=True)
    arr = mean + (arr - mean) * sat
    arr = (arr - 127.5) * contrast + 127.5
    warm_c = np.array([255, 228, 200], np.float32)
    arr = arr * (1 - 0.08 * warm) + warm_c * (0.08 * warm)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.42) / (h * 0.6)) ** 2)
    arr *= np.clip(1.1 - vignette * r, 0.55, 1.05)[..., None]
    return np.clip(arr, 0, 255)


def cover_fit(im: Image.Image, zoom: float = 1.0, fy: float = 0.45) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    sc = max(W / sw, H / sh) * zoom
    im = im.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = im.width // 2, int(im.height * fy)
    x0 = max(0, min(im.width - W, cx - W // 2))
    y0 = max(0, min(im.height - H, cy - H // 2))
    return im.crop((x0, y0, x0 + W, y0 + H))


def cut_studio_white_alpha(im: Image.Image) -> Image.Image:
    """White studio → transparent so product sits on the scene gradient (no black plate)."""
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


def dark_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (8, 8, 9)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.2 - np.sqrt(((xx - W * 0.5) / (W * 0.7)) ** 2 + ((yy - H * 0.4) / (H * 0.55)) ** 2), 0, 1)
    arr += np.array((36, 28, 20), np.float32) * spot[..., None] ** 1.2
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def type_card(lines: list[str], *, size: int = 64, serif: bool = True, gold: bool = False, y: float = 0.42) -> Image.Image:
    """Full-bleed dark type card — editorial, no stroke, no UI chrome."""
    base = dark_field()
    layer = base.convert("RGBA")
    d = ImageDraw.Draw(layer)
    fnt = font(size, serif=serif)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 18
    total = lh * len(lines)
    yy0 = int(H * y) - total // 2
    col = GOLD if gold else BONE
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = yy0 + i * lh
        d.text((x + 1, yy + 2), ln, font=fnt, fill=(0, 0, 0, 180))
        d.text((x, yy), ln, font=fnt, fill=(*col, 255))
    # gold hairline accent under block
    line_y = yy0 + total + 28
    d.rectangle([W // 2 - 28, line_y, W // 2 + 28, line_y + 3], fill=(*GOLD, 220))
    return soft_grain(layer.convert("RGB"), 3, 0.08)


def still_kenburns(src: Path | Image.Image, dst: Path, *, t: float, z0=1.05, z1=1.18, fy=0.45) -> None:
    if isinstance(src, Image.Image):
        tmp = WORK / (dst.stem + "_still.jpg")
        src.convert("RGB").save(tmp, quality=95)
        src_path = tmp
    else:
        src_path = src
    frames = max(1, int(round(t * FPS)))
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*{fy}-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.12:saturation=0.92:brightness=0.02,unsharp=5:5:0.4:5:5:0.0,format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(src_path), "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def frames_to_clip(frame_dir: Path, dst: Path, n: int) -> None:
    run(
        [
            "ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frame_dir / "f_%05d.jpg"),
            "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def overlay_text(src: Path, dst: Path, lines: list[str], *, size=44, y=210, gold=False) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    lh = max(th for _, th, _ in sizes) + 12
    max_w = max(tw for tw, _, _ in sizes)
    pad_x, pad_y = 28, 16
    box = [
        (W - max_w) // 2 - pad_x,
        y - pad_y,
        (W + max_w) // 2 + pad_x,
        y + lh * len(lines) + pad_y - 10,
    ]
    d.rounded_rectangle(box, radius=22, fill=(0, 0, 0, 150))
    col = GOLD if gold else BONE
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * lh
        d.text((x + 1, yy + 2), ln, font=fnt, fill=(0, 0, 0, 160))
        d.text((x, yy), ln, font=fnt, fill=(*col, 255))
    png = WORK / (dst.stem + "_ov.png")
    layer.save(png)
    run(
        [
            "ffmpeg", "-y", "-i", str(src), "-i", str(png),
            "-filter_complex", "[0:v][1:v]overlay=0:0",
            "-r", str(FPS), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst),
        ]
    )


def foam_macro_clip(dst: Path, t: float) -> None:
    """Foam dollop on dark — cinematic macro feel."""
    dollop = Image.open(ASSETS / "foam_dollop.png").convert("RGBA")
    photo = Image.open(ASSETS / "foam_dollop_photo.jpg").convert("RGB")
    # prefer photo if rich; composite dollop as accent
    base = cover_fit(photo, zoom=1.15, fy=0.5)
    base = Image.fromarray(grade(np.asarray(base), contrast=1.18, sat=0.85, warm=0.35, vignette=0.4).astype(np.uint8))
    # soft vignette already in grade; add dollop lower-center if useful
    dw = int(W * 0.55)
    dh = int(dw * dollop.height / dollop.width)
    d_resized = dollop.resize((dw, dh), Image.Resampling.LANCZOS)
    # slight opacity blend of dollop
    canvas = base.convert("RGBA")
    ox = (W - dw) // 2
    oy = int(H * 0.55)
    # only if photo isn't already foam-heavy — light overlay
    d_resized.putalpha(d_resized.split()[-1].point(lambda a: int(a * 0.35)))
    canvas.alpha_composite(d_resized, (ox, oy))
    still = WORK / "foam_macro.jpg"
    soft_grain(canvas.convert("RGB"), 5, 0.12).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.08, z1=1.22, fy=0.48)


def foam_hands_clip(dst: Path, t: float) -> None:
    src = ASSETS / "foam_hands.jpg"
    im = cover_fit(Image.open(src), zoom=1.12, fy=0.42)
    im = Image.fromarray(grade(np.asarray(im), contrast=1.14, sat=0.88, warm=0.3).astype(np.uint8))
    still = WORK / "foam_hands.jpg"
    soft_grain(im, 8, 0.1).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.05, z1=1.16, fy=0.4)


def foam_on_clip(dst: Path, t: float) -> None:
    src = ASSETS / "foam_on.jpg"
    im = cover_fit(Image.open(src), zoom=1.1, fy=0.4)
    im = Image.fromarray(grade(np.asarray(im), contrast=1.12, sat=0.9, warm=0.28).astype(np.uint8))
    still = WORK / "foam_on.jpg"
    soft_grain(im, 9, 0.1).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.06, z1=1.18, fy=0.38)


def product_hero(dst: Path, t: float) -> None:
    men = cut_studio_white_alpha(Image.open(ASSETS / "product-main.png"))
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (14, 13, 12)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.35 - np.sqrt(((xx - W * 0.5) / (W * 0.5)) ** 2 + ((yy - H * 0.36) / (H * 0.46)) ** 2), 0, 1)
    arr += np.array((70, 52, 34), np.float32) * spot[..., None] ** 1.1
    floor = np.clip((yy - H * 0.58) / (H * 0.42), 0, 1)
    arr += np.array((30, 24, 18), np.float32) * (floor ** 1.5)[..., None] * 0.5
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")

    sw, sh = men.size
    sc = min(820 / sw, 740 / sh)
    kit = men.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    ox = (W - kit.width) // 2
    oy = int(H * 0.18)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).ellipse(
        [ox + 80, oy + kit.height - 20, ox + kit.width - 80, oy + kit.height + 55],
        fill=(0, 0, 0, 150),
    )
    base.alpha_composite(shad.filter(ImageFilter.GaussianBlur(36)))
    base.alpha_composite(kit, (ox, oy))

    d = ImageDraw.Draw(base)
    d.rectangle([W // 2 - 32, oy + kit.height + 40, W // 2 + 32, oy + kit.height + 43], fill=(*GOLD, 230))

    # CTA button
    btn = [W // 2 - 240, H - 290, W // 2 + 240, H - 195]
    d.rounded_rectangle(btn, radius=30, fill=(232, 198, 120, 255))
    fnt = font(36)
    label = "הקישור בתגובה"
    tw, _, bb = measure(label, fnt)
    d.text(((W - tw) // 2 - bb[0], H - 262), label, font=fnt, fill=(18, 14, 8, 255))
    sub = "עד הבית · מקורי מארה״ב"
    f2 = font(26, regular=True)
    tw2, _, bb2 = measure(sub, f2)
    d.text(((W - tw2) // 2 - bb2[0], H - 160), sub, font=f2, fill=(205, 200, 190, 255))

    still = WORK / "product.jpg"
    soft_grain(base.convert("RGB"), 11, 0.08).save(still, quality=95)
    still_kenburns(still, dst, t=t, z0=1.0, z1=1.05, fy=0.4)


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
    rng = np.random.default_rng(17)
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


def card_clip(lines: list[str], dst: Path, t: float, **kw) -> None:
    still = type_card(lines, **kw)
    still_kenburns(still, dst, t=t, z0=1.0, z1=1.03, fy=0.45)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    # 1) type hook
    s1 = WORK / "s1.mp4"
    card_clip(["חשבתי לגלח"], s1, 1.6, size=72, serif=True)

    # 2) foam macro (hero visual)
    s2 = WORK / "s2.mp4"
    foam_macro_clip(s2, 2.4)
    s2t = WORK / "s2t.mp4"
    overlay_text(s2, s2t, ["רגע"], size=56, y=220)

    # 3) type bridge — no people / no salon stock
    s3 = WORK / "s3.mp4"
    card_clip(["זה לא ספריי", "זה קצף"], s3, 1.8, size=52, serif=True, gold=True)

    # 4) second foam angle (same premium macro family)
    s4 = WORK / "s4.mp4"
    # tighter crop of foam photo
    photo = cover_fit(Image.open(ASSETS / "foam_dollop_photo.jpg"), zoom=1.45, fy=0.55)
    photo = Image.fromarray(grade(np.asarray(photo), contrast=1.2, sat=0.82, warm=0.4, vignette=0.45).astype(np.uint8))
    still4 = WORK / "foam_tight.jpg"
    soft_grain(photo, 12, 0.12).save(still4, quality=95)
    still_kenburns(still4, s4, t=2.2, z0=1.1, z1=1.28, fy=0.5)
    s4t = WORK / "s4t.mp4"
    overlay_text(s4, s4t, ["מקורי מארה״ב"], size=44, y=210, gold=True)

    # 5) product + CTA
    s5 = WORK / "s5.mp4"
    product_hero(s5, 3.4)

    # baked cover — Arimo only (serif was breaking glyphs)
    cover_img = Image.open(WORK / "product.jpg")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    fnt = font(48, serif=False)
    lines = ["לא לגלח", "קצף"]
    y = 180
    for i, label in enumerate(lines):
        tw, th, bb = measure(label, fnt)
        x = (W - tw) // 2 - bb[0]
        yy = y + i * (th + 14)
        if i == 0:
            d.rounded_rectangle(
                [min(x - 30, W // 2 - 160), y - 18, max(x + tw + 30, W // 2 + 160), y + 2 * (th + 14) + 8],
                radius=24,
                fill=(0, 0, 0, 155),
            )
        d.text((x + 1, yy + 2), label, font=fnt, fill=(0, 0, 0, 180))
        d.text((x, yy), label, font=fnt, fill=(*(GOLD if i == 1 else BONE), 255))
    cover = Image.alpha_composite(cover_img.convert("RGBA"), ov).convert("RGB")
    cover_path = OUT / "MinoxShop_yt_foam_truth_pro_COVER.jpg"
    cover.save(cover_path, quality=94)

    s0_still = WORK / "cover_hold.jpg"
    cover.save(s0_still, quality=94)
    s0c = WORK / "s0c.mp4"
    still_kenburns(s0_still, s0c, t=0.40, z0=1.0, z1=1.02, fy=0.4)

    body = WORK / "body.mp4"
    concat([s0c, s1, s2t, s3, s4t, s5], body)

    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
            text=True,
        ).strip()
    )
    audio = WORK / "bed.wav"
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_foam_truth_pro.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(mp4),
        ]
    )

    for src, name in (
        (mp4, "DOWNLOAD_yt_foam_truth_pro.mp4"),
        (mp4, "MinoxShop_yt_foam_truth_pro.mp4"),
        (cover_path, "DOWNLOAD_yt_foam_truth_pro_COVER.jpg"),
        (cover_path, "MinoxShop_yt_foam_truth_pro_COVER.jpg"),
        (mp4, "recording_demo.mp4"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-foam-truth-pro.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-foam-truth-pro-cover.jpg")], check=True)
    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
