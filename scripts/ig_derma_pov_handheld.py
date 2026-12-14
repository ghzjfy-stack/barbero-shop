#!/usr/bin/env python3
"""IG Trial Reel — NEW 7s POV handheld derma curiosity (real photos only).

Same exact roller (black handle, purple head). Aggressive phone-feel motion:
fast punch-in → slow needle rotate → fast zoom-out bathroom reveal.
No AI redraw, no stock, no skin use, no result claims.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT_DUR = 7.0
N = int(round(FPS * OUT_DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-derma-pov-handheld"
ASSETS = OUT / "assets"
WORK = OUT / "out"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

PLATE_CLOSE = ASSETS / "plate_close.jpg"
PLATE_WIDE = ASSETS / "plate_wide.jpg"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BAR_GREEN = (0x1A, 0x3A, 0x2A, 255)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


def ease_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = clamp01(t)
    return t * t


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prepare_logo(width: int = 112) -> Image.Image:
    logo = Image.open(LOGO).convert("RGBA")
    la = np.asarray(logo).astype(np.float32)
    r, g, b, a = la[:, :, 0], la[:, :, 1], la[:, :, 2], la[:, :, 3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    sat = np.divide(mx - mn, mx, out=np.zeros_like(mx), where=mx > 1)
    is_disc = (luma > 200) & (sat < 0.12) & (a > 0)
    la[:, :, 3] = np.where(is_disc, 0, a)
    out = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")
    aa = out.split()[-1].filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    out.putalpha(aa)
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    scale = width / out.width
    out = out.resize((width, max(1, int(out.height * scale))), Image.Resampling.LANCZOS)
    r, g, b, a = out.split()
    a = a.point(lambda v: int(v * 0.80))
    out.putalpha(a)
    return out


def bed_water_beat(path: Path, seconds: float) -> None:
    """Quiet beat + water droplet plinks throughout (stronger at open)."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(41)
    bpm = 100.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.08 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.5
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (68 * np.exp(-14 * t2)) * t2) * 0.16
        he = min(int(0.018 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.016

    notes = [73.4, 82.4, 98.0, 82.4, 65.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.65 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.2, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.07

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.009 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.11 * tt))

    drops = np.zeros(n, np.float32)
    drop_events = [
        (0.04, 2500, 0.28),
        (0.16, 2100, 0.20),
        (0.30, 2700, 0.16),
        (0.48, 1900, 0.12),
        (0.85, 2300, 0.10),
        (1.4, 2000, 0.09),
        (2.1, 2450, 0.11),
        (2.7, 2150, 0.08),
        (3.3, 2550, 0.10),
        (4.2, 2000, 0.07),
        (5.1, 2300, 0.08),
        (5.8, 2100, 0.06),
    ]
    for start, freq, amp in drop_events:
        s0 = int(start * rate)
        ee = min(int(0.1 * rate), n - s0)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-26 * t2)
        drops[s0 : s0 + ee] += env * np.sin(2 * math.pi * freq * np.exp(-3.2 * t2) * t2) * amp

    sig = np.tanh((kick + hat + bass + pad + drops) * 1.0).astype(np.float32) * 0.44
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def sample_window(
    src: Image.Image,
    *,
    cx: float,
    cy: float,
    zoom_w: float,
    rot_deg: float = 0.0,
) -> Image.Image:
    sw, sh = src.size
    zw = float(zoom_w)
    zh = zw * (H / W)
    if zh > sh * 0.98:
        zh = sh * 0.98
        zw = zh * (W / H)
    if zw > sw * 0.98:
        zw = sw * 0.98
        zh = zw * (H / W)
    cx = float(np.clip(cx, zw / 2 + 1, sw - zw / 2 - 1))
    cy = float(np.clip(cy, zh / 2 + 1, sh - zh / 2 - 1))
    pad = int(max(zw, zh) * 0.45) + 24
    arr = np.asarray(src)
    canvas_arr = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    canvas = Image.fromarray(canvas_arr)
    x0p = cx - zw / 2 + pad
    y0p = cy - zh / 2 + pad
    if abs(rot_deg) > 0.04:
        fill = tuple(int(x) for x in arr[int(cy) % sh, int(cx) % sw].tolist())
        canvas = canvas.rotate(
            rot_deg, resample=Image.Resampling.BICUBIC, center=(cx + pad, cy + pad), fillcolor=fill
        )
    crop = canvas.crop((x0p, y0p, x0p + zw, y0p + zh))
    return crop.resize((W, H), Image.Resampling.LANCZOS)


def phone_shake(t: float, amp: float = 1.0) -> tuple[float, float, float]:
    """Return (dx, dy, drot) — real phone handheld, not floaty."""
    dx = amp * (3.8 * math.sin(t * 13.1) + 2.2 * math.sin(t * 19.4 + 0.6) + 1.4 * math.sin(t * 7.3 + 1.1))
    dy = amp * (3.2 * math.cos(t * 11.7 + 0.4) + 1.9 * math.sin(t * 16.2 + 0.9) + 1.1 * math.cos(t * 8.5))
    drot = amp * (0.55 * math.sin(t * 9.2 + 0.3) + 0.35 * math.cos(t * 14.6))
    return dx, dy, drot


def cam_at(t: float) -> tuple[str, float, float, float, float]:
    """(plate, cx, cy, zoom_w, rot) on plate_close (~470×800) / plate_wide (~350×620).

    Close purple head ~ (20, 365); full roller ~ (180, 400).
    Wide purple ~ (40, 400); handle extends right.
    """
    # 0:00–0:02 — fast punch-in POV, wet wood, handheld
    if t < 2.0:
        if t < 0.45:
            uu = ease_in(t / 0.45)
            return "close", 22, 370, lerp(88, 65, uu), lerp(2.8, -1.8, uu)
        uu = ease_in_out((t - 0.45) / 1.55)
        return "close", lerp(22, 55, uu), lerp(370, 395, uu), lerp(65, 150, uu), lerp(-1.8, 2.2, uu)

    # 0:02–0:04 — slow rotate, needles sparkle
    if t < 4.0:
        u = (t - 2.0) / 2.0
        roll = math.sin(u * math.pi) * 13.0  # one premium turn
        return (
            "close",
            lerp(55, 25, u),
            lerp(395, 375, u),
            lerp(150, 95, ease_in_out(u)),
            roll,
        )

    # 0:04–0:07 — put-down feel: fast pull-back → bathroom (mirror/towel on close plate)
    u = ease_out((t - 4.0) / 3.0)
    return (
        "close",
        lerp(25, 220, u),
        lerp(375, 360, u),
        lerp(95, 450, u),
        lerp(0.0, 0.8, u),
    )


def grade_phone(rgb: Image.Image, *, purple_boost: bool = True) -> Image.Image:
    """Warm wood, clean daylight, purple pop — phone look, not studio."""
    arr = np.asarray(rgb).astype(np.float32)
    if purple_boost:
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        purple = (r > 90) & (b > 90) & (r > g + 20) & (b > g * 0.85) & ((r + b) > g * 2.0)
        purple |= (r > 120) & (b > 80) & (g < 140) & (r > g + 30)
        arr = arr * np.where(purple, 1.14, 1.0)[..., None]
        wood = ~purple
        arr[:, :, 0] = np.where(wood, arr[:, :, 0] * 1.025 + 2, arr[:, :, 0])
        arr[:, :, 1] = np.where(wood, arr[:, :, 1] * 1.01 + 1, arr[:, :, 1])
        arr[:, :, 2] = np.where(wood, arr[:, :, 2] * 0.985, arr[:, :, 2])
    arr = np.clip(arr, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    im = ImageEnhance.Color(im).enhance(1.03)
    im = ImageEnhance.Contrast(im).enhance(1.07)
    im = ImageEnhance.Brightness(im).enhance(1.02)
    im = ImageEnhance.Sharpness(im).enhance(1.16)
    a = np.asarray(im).astype(np.float32)
    rng = np.random.default_rng(11)
    a = a + rng.normal(0, 1.8, a.shape)
    # soft vignette (phone lens)
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = W / 2, H / 2
    rr = np.sqrt(((xx - cx) / (W * 0.72)) ** 2 + ((yy - cy) / (H * 0.72)) ** 2)
    vig = np.clip(1.0 - 0.18 * np.clip(rr - 0.55, 0, None) ** 1.4, 0.82, 1.0)
    a = a * vig[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def text_bar_green(
    canvas: Image.Image,
    text: str,
    *,
    y: int = 32,
    size: int = 58,
    pulse: float = 1.0,
) -> None:
    clean = text.replace("👇", "").strip()
    arrow = "👇" in text
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    size_use = size
    for _ in range(40):
        font = ImageFont.truetype(FONT_HE, size_use)
        bb = d.textbbox((0, 0), clean, font=font, language="he")
        extra = 84 if arrow else 0
        if bb[2] - bb[0] + extra <= W * 0.93 or size_use <= 42:
            break
        size_use -= 2
    font = ImageFont.truetype(FONT_HE, size_use)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_y = 20
    bh = th + pad_y * 2
    d.rectangle((0, y, W, y + bh), fill=BAR_GREEN)
    extra = 84 if arrow else 0
    tx = (W - tw - extra) // 2 - bb[0]
    ty = y + pad_y - bb[1]
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        d.text((tx + ox, ty + oy), clean, font=font, fill=(0, 0, 0, 100), language="he")
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255), language="he")
    if arrow:
        s = 0.88 + 0.32 * pulse
        ax = tx + tw + 30
        ay = y + bh // 2 + int(5 * math.sin(pulse * math.pi))
        aw = int(18 * s)
        ah = int(28 * s)
        d.rectangle((ax - 5, ay - ah // 2, ax + 5, ay + 5), fill=(255, 255, 255, 255))
        d.polygon(
            [(ax, ay + ah // 2 + 10), (ax - aw, ay - 2), (ax + aw, ay - 2)],
            fill=(255, 255, 255, 255),
        )
    canvas.alpha_composite(layer)


def overlay_for_time(t: float) -> str:
    if t < 2.0:
        return "אל תיגעו בזה לפני..."
    if t < 4.0:
        return "שאתם יודעים מה זה"
    return "התשובה בעמוד 👇"


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    return Image.blend(a, b, clamp01(u))


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    close = Image.open(PLATE_CLOSE).convert("RGB")
    wide = Image.open(PLATE_WIDE).convert("RGB")
    srcs = {"close": close, "wide": wide}
    logo = prepare_logo(112)

    for i in range(N):
        t = i / FPS
        key, cx, cy, zw, rot = cam_at(t)
        # heavier shake early (POV), calmer on reveal
        amp = 1.35 if t < 2.0 else (1.05 if t < 4.0 else 0.75)
        dx, dy, drot = phone_shake(t, amp=amp)
        frame = sample_window(srcs[key], cx=cx + dx, cy=cy + dy, zoom_w=zw, rot_deg=rot + drot)
        frame = grade_phone(frame)
        if t < 0.5:
            frame = ImageEnhance.Sharpness(frame).enhance(1.2)
        canvas = frame.convert("RGBA")
        txt = overlay_for_time(t)
        pulse = 0.5 + 0.5 * math.sin(t * 8.0) if "👇" in txt else 1.0
        size = 62 if len(txt) < 20 else 54
        text_bar_green(canvas, txt, y=30, size=size, pulse=pulse)

        lx = W - logo.width - 22
        ly = H - logo.height - 24
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        out = canvas.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (1, 15, 30, 60, 90, 120, 150, 180, N - 1):
            out.save(ART / f"ig_derma_pov_handheld_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    bed_water_beat(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_derma_pov_handheld.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAMES / "f_%04d.jpg"),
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
            "-movflags",
            "+faststart",
            "-shortest",
            "-t",
            str(OUT_DUR),
            str(mp4),
        ]
    )

    cover = OUT / "MinoxShop_ig_derma_pov_handheld_COVER.jpg"
    Image.open(FRAMES / "f_0015.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-derma-pov-handheld.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-derma-pov-handheld-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_derma_pov_handheld.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_derma_pov_handheld_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_derma_pov_handheld.mp4")])
    run(["cp", str(mp4), str(ART / "derma_pov_7s.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """אל תיגעו בזה לפני...

שאתם יודעים מה זה
התשובה בעמוד 👇

#MinoxShop #דרמהרולר
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-derma-pov-handheld-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG derma POV handheld Trial Reel

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-derma-pov-handheld-75a4/exports/MinoxShop-ig-derma-pov-handheld.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-derma-pov-handheld-75a4/exports/MinoxShop-ig-derma-pov-handheld.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
