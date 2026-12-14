#!/usr/bin/env python3
"""IG Trial Reel — FOAM VS LIQUID BATTLE, 7s 1080×1920.

Real Rogaine Foam + Liquid product photos on real bathroom shelf plate.
Energetic slam → foam zoom → liquid zoom → side-by-side ask.
No AI redraw, no stock, no skin use. Comment bait only.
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
OUT = ROOT / "reels" / "ig-foam-vs-liquid-battle"
ASSETS = OUT / "assets"
WORK = OUT / "out"
FRAMES = WORK / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

FOAM = ASSETS / "rogaine-foam.jpg"
LIQUID = ASSETS / "rogaine-liquid.jpg"
PLATE = ASSETS / "bath_empty_plate.jpg"
LOGO = ASSETS / "minox-logo.png"
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BAR_GREEN = (0x1A, 0x3A, 0x2A, 255)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_out(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = clamp01(t)
    return t * t


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    return 3 * t * t - 2 * t * t * t


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cutout_product(im: Image.Image) -> Image.Image:
    """Real product cutout via rembg (keeps labels sharp, kills white studio bg)."""
    from rembg import remove

    rgba = remove(im.convert("RGBA"))
    if not isinstance(rgba, Image.Image):
        rgba = Image.open(rgba).convert("RGBA")  # type: ignore[arg-type]
    else:
        rgba = rgba.convert("RGBA")
    # harden alpha so labels stay solid
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    a = np.where(a > 40, 255.0, a)
    a_img = Image.fromarray(a.astype(np.uint8), "L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    out = Image.merge("RGBA", (*rgba.convert("RGB").split(), a_img))
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 2), max(0, y0 - 2), min(out.width, x1 + 2), min(out.height, y1 + 2)))
    return out


def fit_contain_sharp(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    out = im.resize((nw, nh), Image.Resampling.LANCZOS)
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.05, percent=95, threshold=2))
    return Image.merge("RGBA", (*rgb.split(), out.split()[-1]))


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> Image.Image:
    base_rgba = base.convert("RGBA")
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(base_rgba, layer)


def soft_shadow(bottle: Image.Image, blur: float = 14.0, opacity: float = 0.38) -> Image.Image:
    a = bottle.split()[-1]
    sh = Image.new("RGBA", bottle.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: int(v * opacity)))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    return sh


def cover_crop(im: Image.Image, tw: int, th: int, fx: float = 0.5, fy: float = 0.55, zoom: float = 1.0) -> Image.Image:
    im = im.convert("RGB")
    z = max(1.0, zoom)
    scale = max(tw / im.width, th / im.height) * z
    nw, nh = max(tw, int(im.width * scale)), max(th, int(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int((nw - tw) * fx)
    y0 = int((nh - th) * fy)
    x0 = max(0, min(nw - tw, x0))
    y0 = max(0, min(nh - th, y0))
    return resized.crop((x0, y0, x0 + tw, y0 + th))


def detect_shelf_top(plate_rgb: Image.Image) -> int:
    arr = np.asarray(plate_rgb.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]
    gy = np.abs(arr[1:, :, :].mean(2) - arr[:-1, :, :].mean(2)).mean(1)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    brown = ((r > 85) & (r < 210) & (g > 50) & (g < 170) & (b < 130) & (r > g) & (r > b)).mean(axis=1)
    y0, y1 = int(h * 0.52), int(h * 0.78)
    score = gy[y0:y1] * (0.35 + brown[y0:y1])
    return int(y0 + int(np.argmax(score)))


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
    a = a.point(lambda v: int(v * 0.82))
    out.putalpha(a)
    return out


def bed_battle(path: Path, seconds: float) -> None:
    """Energetic quiet beat + slam boom at open + soft hits on cuts."""
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(77)
    bpm = 112.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        ee = min(int(0.08 * rate), n - s)
        e = np.linspace(1, 0, ee, dtype=np.float32) ** 2.2
        if i % 2 == 0:
            t2 = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e * np.sin(2 * math.pi * (78 * np.exp(-12 * t2)) * t2) * 0.22
        he = min(int(0.018 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.4) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.022

    notes = [82.4, 98.0, 110.0, 98.0, 73.4]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        ee = min(int(beat * 0.55 * rate), n - s)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.15, ee, dtype=np.float32) * np.sin(
            2 * math.pi * notes[i % len(notes)] * t2
        ) * 0.09

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.012 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.14 * tt))

    # Slam BOOM ~0.55s when bottles land
    boom = np.zeros(n, np.float32)
    for start, amp in ((0.52, 0.55), (0.58, 0.28), (2.02, 0.18), (4.02, 0.18), (6.02, 0.12)):
        s0 = int(start * rate)
        ee = min(int(0.22 * rate), n - s0)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-14 * t2)
        boom[s0 : s0 + ee] += env * np.sin(2 * math.pi * (55 * np.exp(-8 * t2)) * t2) * amp
        boom[s0 : s0 + ee] += env * rng.normal(0, 1, ee).astype(np.float32) * amp * 0.25

    sig = np.tanh((kick + hat + bass + pad + boom) * 1.05).astype(np.float32) * 0.48
    fade = int(0.05 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def text_bar_green(
    canvas: Image.Image,
    text: str,
    *,
    y: int = 34,
    size: int = 68,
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
        if bb[2] - bb[0] + extra <= W * 0.94 or size_use <= 44:
            break
        size_use -= 2
    font = ImageFont.truetype(FONT_HE, size_use)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_y = 22
    bh = th + pad_y * 2
    d.rectangle((0, y, W, y + bh), fill=BAR_GREEN)
    extra = 84 if arrow else 0
    tx = (W - tw - extra) // 2 - bb[0]
    ty = y + pad_y - bb[1]
    for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
        d.text((tx + ox, ty + oy), clean, font=font, fill=(0, 0, 0, 120), language="he")
    d.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255), language="he")
    if arrow:
        s = 0.9 + 0.35 * pulse
        ax = tx + tw + 32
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
        return "קצף VS נוזל!"
    if t < 4.0:
        return "קבוצת קצף 👇"
    if t < 6.0:
        return "קבוצת נוזל 👇"
    return "אתם באיזו קבוצה?"


def grade_warm(rgb: Image.Image) -> Image.Image:
    im = ImageEnhance.Color(rgb).enhance(1.04)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    im = ImageEnhance.Brightness(im).enhance(1.02)
    im = ImageEnhance.Sharpness(im).enhance(1.08)
    a = np.asarray(im).astype(np.float32)
    a[:, :, 0] = np.clip(a[:, :, 0] * 1.02 + 2, 0, 255)
    a[:, :, 2] = np.clip(a[:, :, 2] * 0.99, 0, 255)
    rng = np.random.default_rng(19)
    a = a + rng.normal(0, 1.2, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    plate_src = Image.open(PLATE).convert("RGB")

    foam_cut = cutout_product(Image.open(FOAM))
    liquid_full = cutout_product(Image.open(LIQUID))
    # Liquid studio shot includes dropper on the left — keep bottle only
    lb = liquid_full.getbbox() or (0, 0, liquid_full.width, liquid_full.height)
    x0 = lb[0] + int((lb[2] - lb[0]) * 0.38)
    liquid_cut = liquid_full.crop((x0, lb[1], lb[2], lb[3]))
    foam_cut.save(ASSETS / "foam_cut.png")
    liquid_cut.save(ASSETS / "liquid_cut.png")

    logo = prepare_logo(112)

    # Pre-fit bottles
    duo_w, duo_h = int(W * 0.30), int(H * 0.38)
    foam_duo = fit_contain_sharp(foam_cut, duo_w, duo_h)
    liq_duo = fit_contain_sharp(liquid_cut, duo_w, duo_h)

    for i in range(N):
        t = i / FPS
        # camera shake amp by beat
        if t < 0.7:
            amp = 2.2 if t > 0.5 else 0.8
        elif t < 2.0:
            amp = 1.4
        elif t < 4.0:
            amp = 1.8
        elif t < 6.0:
            amp = 1.8
        else:
            amp = 1.0
        shake_x = amp * (2.4 * math.sin(t * 17.0) + 1.5 * math.sin(t * 23.0 + 0.5))
        shake_y = amp * (2.0 * math.cos(t * 14.0 + 0.3) + 1.2 * math.sin(t * 19.0))
        # slam impact punch
        if 0.5 <= t <= 0.85:
            u = (t - 0.5) / 0.35
            shake_y += 18 * math.sin(u * math.pi) * (1 - u)
            shake_x += 8 * math.sin(u * math.pi * 2)

        zoom = 1.0
        fx, fy = 0.42, 0.58
        if t < 2.0:
            # slight push-in during slam settle
            zoom = lerp(1.02, 1.12, ease_out(t / 2.0))
        elif t < 4.0:
            # energetic foam zoom
            u = (t - 2.0) / 2.0
            zoom = lerp(1.18, 1.55, ease_out(u))
            fx, fy = lerp(0.42, 0.28, u), lerp(0.58, 0.62, u)
        elif t < 6.0:
            u = (t - 4.0) / 2.0
            zoom = lerp(1.18, 1.55, ease_out(u))
            fx, fy = lerp(0.42, 0.62, u), lerp(0.58, 0.62, u)
        else:
            u = (t - 6.0) / 1.0
            zoom = lerp(1.20, 1.08, ease_out(u))
            fx, fy = 0.45, 0.58

        base = cover_crop(plate_src, W, H, fx=fx, fy=fy, zoom=zoom)
        # apply shake via offset crop from slightly larger
        canvas = base.convert("RGBA")

        # Shelf top in framed plate (wood lip sits low in plate)
        shelf_top = int(H * 0.78 + shake_y)

        def seat_cy(bottle_h: int) -> int:
            # bottom of bottle sits on shelf top
            return int(shelf_top - bottle_h // 2)

        if t < 2.0:
            # SLAM: both enter from sides/top and land ON wood
            if t < 0.55:
                u = ease_in(t / 0.55)
                fcx = int(lerp(-220, W * 0.30, u) + shake_x)
                lcx = int(lerp(W + 220, W * 0.70, u) + shake_x)
                land_f = seat_cy(foam_duo.height)
                land_l = seat_cy(liq_duo.height)
                fcy = int(lerp(-280, land_f, u) + shake_y)
                lcy = int(lerp(-280, land_l, u) + shake_y)
                sc = lerp(1.35, 1.0, u)
            else:
                fcx = int(W * 0.30 + shake_x)
                lcx = int(W * 0.70 + shake_x)
                fcy = seat_cy(foam_duo.height)
                lcy = seat_cy(liq_duo.height)
                sc = 1.0
            fw = fit_contain_sharp(foam_cut, int(duo_w * sc), int(duo_h * sc)) if sc != 1.0 else foam_duo
            lw = fit_contain_sharp(liquid_cut, int(duo_w * sc), int(duo_h * sc)) if sc != 1.0 else liq_duo
            if sc != 1.0:
                fcy = seat_cy(fw.height) if t >= 0.55 else fcy
                lcy = seat_cy(lw.height) if t >= 0.55 else lcy
            canvas = paste_center(canvas, soft_shadow(fw), fcx + 8, fcy + int(fw.height * 0.42))
            canvas = paste_center(canvas, soft_shadow(lw), lcx + 8, lcy + int(lw.height * 0.42))
            canvas = paste_center(canvas, fw, fcx, fcy)
            canvas = paste_center(canvas, lw, lcx, lcy)

        elif t < 4.0:
            # FOAM solo — punch grow, still seated
            u = ease_out((t - 2.0) / 2.0)
            sc = lerp(1.05, 1.28, u)
            fw = fit_contain_sharp(foam_cut, int(W * 0.58 * sc), int(H * 0.62 * sc))
            cx = int(W * 0.48 + shake_x)
            cy = seat_cy(fw.height)
            canvas = paste_center(canvas, soft_shadow(fw, 20, 0.45), cx + 10, cy + int(fw.height * 0.42))
            canvas = paste_center(canvas, fw, cx, cy)

        elif t < 6.0:
            # LIQUID solo
            u = ease_out((t - 4.0) / 2.0)
            sc = lerp(1.05, 1.28, u)
            lw = fit_contain_sharp(liquid_cut, int(W * 0.58 * sc), int(H * 0.62 * sc))
            cx = int(W * 0.52 + shake_x)
            cy = seat_cy(lw.height)
            canvas = paste_center(canvas, soft_shadow(lw, 20, 0.45), cx + 10, cy + int(lw.height * 0.42))
            canvas = paste_center(canvas, lw, cx, cy)

        else:
            # Both side by side — ask side
            u = ease_out((t - 6.0) / 1.0)
            sc = lerp(0.98, 1.05, u)
            fw = fit_contain_sharp(foam_cut, int(duo_w * 1.08 * sc), int(duo_h * 1.08 * sc))
            lw = fit_contain_sharp(liquid_cut, int(duo_w * 1.08 * sc), int(duo_h * 1.08 * sc))
            fcx = int(W * 0.28 + shake_x)
            lcx = int(W * 0.72 + shake_x)
            fcy = seat_cy(fw.height)
            lcy = seat_cy(lw.height)
            canvas = paste_center(canvas, soft_shadow(fw), fcx + 8, fcy + int(fw.height * 0.42))
            canvas = paste_center(canvas, soft_shadow(lw), lcx + 8, lcy + int(lw.height * 0.42))
            canvas = paste_center(canvas, fw, fcx, fcy)
            canvas = paste_center(canvas, lw, lcx, lcy)

        frame = grade_warm(canvas.convert("RGB")).convert("RGBA")
        txt = overlay_for_time(t)
        pulse = 0.5 + 0.5 * math.sin(t * 9.0) if "👇" in txt else 1.0
        size = 74 if t < 2.0 else (66 if "קבוצת" in txt else 64)
        text_bar_green(frame, txt, y=30, size=size, pulse=pulse)

        lx = W - logo.width - 22
        ly = H - logo.height - 24
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        frame = Image.alpha_composite(frame, layer)
        out = frame.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (1, 16, 30, 60, 90, 120, 150, 180, N - 1):
            out.save(ART / f"ig_foam_vs_liquid_battle_frame_{i:04d}.jpg", quality=92)

    audio = WORK / "bed.wav"
    bed_battle(audio, OUT_DUR)

    mp4 = OUT / "MinoxShop_ig_foam_vs_liquid_battle.mp4"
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

    cover = OUT / "MinoxShop_ig_foam_vs_liquid_battle_COVER.jpg"
    Image.open(FRAMES / "f_0016.jpg").save(cover, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-vs-liquid-battle.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-vs-liquid-battle-COVER.jpg"
    run(["cp", str(mp4), str(exp_mp4)])
    run(["cp", str(cover), str(exp_cover)])
    run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_vs_liquid_battle.mp4")])
    run(["cp", str(cover), str(ART / "MinoxShop_ig_foam_vs_liquid_battle_COVER.jpg")])
    run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_vs_liquid_battle.mp4")])
    run(["cp", str(mp4), str(ART / "foam_vs_liquid_battle_7s.mp4")])
    run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")])

    caption = """קצף VS נוזל! 🥊

קבוצת קצף 👇
או
קבוצת נוזל 👇

אתם באיזו קבוצה?

#MinoxShop #קצף #נוזל #Rogaine
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-foam-vs-liquid-battle-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG Foam VS Liquid BATTLE

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-battle-75a4/exports/MinoxShop-ig-foam-vs-liquid-battle.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-battle-75a4/exports/MinoxShop-ig-foam-vs-liquid-battle.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR)
    return mp4


if __name__ == "__main__":
    build()
