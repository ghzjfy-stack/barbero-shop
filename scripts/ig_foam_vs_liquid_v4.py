#!/usr/bin/env python3
"""IG Reel v4 — polish of v3 only (no new elements).

- Bottles +30% (still fully visible)
- Soft studio ground shadow under each bottle
- Sharp labels (LANCZOS + light unsharp)
- Bigger/bolder Hebrew (Noto Sans Hebrew)
- Float slower + smaller (~1cm)
- Pure #FFFFFF
- Exact same logo file as v3
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 8.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-foam-vs-liquid-v4"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

# Arimo Bold — clean modern Hebrew + punctuation (Instagram-like, no missing glyphs)
FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

# ~1cm hover — almost invisible, slow
FLOAT_AMP = 26
FLOAT_HZ = 0.18  # ~5.5s period

# +30% vs v3 — push fill while staying fully visible
SIZE = 1.30


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def pure_white() -> Image.Image:
    return Image.new("RGB", (W, H), (255, 255, 255))


def cutout_white(im: Image.Image, thresh: float = 248.0) -> Image.Image:
    """Tight product cutout from studio white — keeps labels sharp, no crop of bottle."""
    rgb = im.convert("RGB")
    arr = np.asarray(rgb)
    luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]).astype(np.float32)
    ff = rgb.copy()
    h, w = arr.shape[0], arr.shape[1]
    for s in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)):
        try:
            ImageDraw.floodfill(ff, s, (255, 0, 255), thresh=18)
        except Exception:
            pass
    ff_arr = np.asarray(ff)
    is_bg = ((ff_arr[:, :, 0] == 255) & (ff_arr[:, :, 1] == 0) & (ff_arr[:, :, 2] == 255)) | (luma >= thresh)
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)
    a_img = Image.fromarray(alpha, "L")
    a_img = a_img.filter(ImageFilter.MaxFilter(3))
    a_img = a_img.filter(ImageFilter.MinFilter(3))
    # harden core so label pixels stay opaque
    core = np.asarray(a_img).astype(np.float32)
    core = np.where((~is_bg) & (luma < thresh - 10), 255.0, core)
    a_img = Image.fromarray(np.clip(core, 0, 255).astype(np.uint8), "L")
    out = Image.merge("RGBA", (*rgb.split(), a_img))
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 2), max(0, y0 - 2), min(out.width, x1 + 2), min(out.height, y1 + 2)))
    return out


def fit_contain_sharp(im: Image.Image, tw: int, th: int) -> Image.Image:
    """Contain-fit with LANCZOS + light unsharp so labels stay crisp."""
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    out = im.resize((nw, nh), Image.Resampling.LANCZOS)
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.05, percent=90, threshold=2))
    a = out.split()[-1]
    return Image.merge("RGBA", (*rgb.split(), a))


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> Image.Image:
    base_rgba = base.convert("RGBA")
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(base_rgba, layer)


def paste_bottle_with_shadow(base: Image.Image, bottle: Image.Image, cx: int, cy: int) -> Image.Image:
    """Soft contact shadow glued to the bottle base (studio iPhone look)."""
    bw, bh = bottle.size
    sw = max(60, int(bw * 0.92))
    sh = max(22, int(max(bw, 120) * 0.14))
    shadow = Image.new("RGBA", (sw + 48, sh + 36), (0, 0, 0, 0))
    d = ImageDraw.Draw(shadow)
    # soft oval — visible on white but not a hard halo
    d.ellipse((24, 10, 24 + sw, 10 + sh), fill=(0, 0, 0, 95))
    shadow = shadow.filter(ImageFilter.GaussianBlur(11))
    bottle_bottom = cy + bh // 2
    sx = cx - shadow.width // 2
    # sit just under the real product base
    sy = bottle_bottom - shadow.height // 2 + 2
    layer = Image.new("RGBA", base.convert("RGBA").size, (0, 0, 0, 0))
    layer.paste(shadow, (sx, sy), shadow)
    base = Image.alpha_composite(base.convert("RGBA"), layer)
    return paste_center(base, bottle, cx, cy)


def float_dy(t: float, phase: float = 0.0) -> int:
    return int(math.sin(2 * math.pi * FLOAT_HZ * t + phase) * FLOAT_AMP)


def text_pill(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 72,
    alpha: float = 1.0,
    pad_x: int = 40,
    pad_y: int = 24,
    with_arrow: bool = False,
) -> None:
    if alpha <= 0.01:
        return
    clean = text.replace("👇", "").replace("⬇️", "").strip()
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), clean, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    arrow_w = 52 if with_arrow or "👇" in text else 0
    bw, bh = tw + pad_x * 2 + arrow_w, th + pad_y * 2
    x0 = (W - bw) // 2
    a = int(255 * clamp01(alpha))
    # high-contrast pill: pure white fill, near-black text, stronger edge
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, outline=(0, 0, 0, int(70 * alpha)), width=3)
    d.text((x0 + pad_x - bb[0], y + pad_y - bb[1]), clean, font=font, fill=(0, 0, 0, a), language="he")
    if arrow_w:
        ax = x0 + pad_x // 2 + 6
        ay = y + bh // 2
        d.rectangle((ax - 5, ay - 22, ax + 5, ay + 2), fill=(0, 0, 0, a))
        d.polygon([(ax, ay + 20), (ax - 15, ay - 2), (ax + 15, ay - 2)], fill=(0, 0, 0, a))
    canvas.alpha_composite(layer)


def text_pill_lines(canvas: Image.Image, lines: list[str], *, y: int, size: int = 64, alpha: float = 1.0) -> None:
    if alpha <= 0.01:
        return
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    widths, heights = [], []
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    gap = 12
    tw = max(widths)
    th = sum(heights) + gap * (len(lines) - 1)
    pad_x, pad_y = 44, 30
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=26, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=26, outline=(0, 0, 0, int(70 * alpha)), width=3)
    cy = y + pad_y
    for ln, ww, hh in zip(lines, widths, heights):
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        tx = x0 + (bw - ww) // 2 - bb[0]
        d.text((tx, cy - bb[1]), ln, font=font, fill=(0, 0, 0, a), language="he")
        cy += hh + gap
    canvas.alpha_composite(layer)


def side_label(canvas: Image.Image, text: str, cx: int, y: int = 64, size: int = 48) -> None:
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 26, 14
    x0 = cx - (tw + px * 2) // 2
    d.rounded_rectangle((x0, y, x0 + tw + px * 2, y + th + py * 2), radius=18, fill=(255, 255, 255, 255))
    d.rounded_rectangle((x0, y, x0 + tw + px * 2, y + th + py * 2), radius=18, outline=(0, 0, 0, 70), width=3)
    d.text((x0 + px - bb[0], y + py - bb[1]), text, font=font, fill=(0, 0, 0, 255), language="he")
    canvas.alpha_composite(layer)


def trendy_audio(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    rng = np.random.default_rng(7)
    bpm = 126.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    snare = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        env_len = int(0.11 * rate)
        e = np.linspace(1, 0, env_len, dtype=np.float32) ** 2
        ee = min(env_len, n - s)
        if i % 2 == 0:
            tt = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e[:ee] * np.sin(2 * math.pi * (90 * np.exp(-16 * tt)) * tt) * 0.5
        else:
            snare[s : s + ee] += e[:ee] * rng.normal(0, 1, ee).astype(np.float32) * 0.15
        for h in (0.0, beat * 0.5):
            hs = int((bt + h) * rate)
            if hs >= n:
                continue
            he = min(int(0.035 * rate), n - hs)
            hat[hs : hs + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(
                np.float32
            ) * 0.06

    notes = [65.4, 65.4, 82.4, 98.0, 65.4, 73.4, 82.4, 98.0]
    bass = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        freq = notes[i % len(notes)]
        s = int(bt * rate)
        ee = min(int(beat * 0.85 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        bass[s : s + ee] += np.linspace(1, 0.25, ee, dtype=np.float32) * np.sin(2 * math.pi * freq * tt) * 0.2

    m_notes = [261.6, 329.6, 392.0, 349.2, 329.6, 293.7, 261.6, 246.9]
    lead = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat * 0.5)):
        freq = m_notes[i % len(m_notes)]
        s = int(bt * rate)
        ee = min(int(0.16 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-11 * tt).astype(np.float32)
        lead[s : s + ee] += env * (np.sin(2 * math.pi * freq * tt) + 0.25 * np.sin(2 * math.pi * freq * 2 * tt)) * 0.08

    sig = np.tanh((kick + snare + hat + bass + lead) * 1.25).astype(np.float32) * 0.7
    fade = int(0.06 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    # tight cutouts so bottle fills the box and shadows sit under the real base
    foam = cutout_white(Image.open(ASSETS / "rogaine-foam.jpg"))
    liquid = cutout_white(Image.open(ASSETS / "rogaine-liquid.jpg"))
    logo = Image.open(ASSETS / "minox-logo.png").convert("RGBA")
    foam.save(OUT / "out" / "foam_cut.png")
    liquid.save(OUT / "out" / "liquid_cut.png")

    for i in range(N):
        t = i / FPS
        dy_l = float_dy(t, phase=0.0)
        dy_r = float_dy(t, phase=1.1)

        if t < 2.0:
            u = t / 2.0
            grow = 0.92 + 0.06 * ease(u)
            # fill frame: ~30% larger than v3, keep full bottle + text/shadow room
            max_w = int(W * 0.86 * grow)
            max_h = int(H * 0.76 * grow)
            bottle = fit_contain_sharp(foam, max_w, max_h)
            frame = pure_white().convert("RGBA")
            frame = paste_bottle_with_shadow(frame, bottle, W // 2, int(H * 0.55) + dy_l)
            # biggest text in the reel
            text_pill(frame, "קצף או נוזל?", y=int(H * 0.055), size=96, alpha=ease(clamp01((t - 0.1) / 0.3)), pad_x=46, pad_y=28)

        elif t < 5.0:
            half = W // 2
            frame = Image.new("RGBA", (W, H), (255, 255, 255, 255))
            pad_top, pad_bot, pad_x = 140, 50, 12
            box_w = half - pad_x * 2
            box_h = H - pad_top - pad_bot - FLOAT_AMP * 2 - 24
            left_b = fit_contain_sharp(foam, box_w, box_h)
            right_b = fit_contain_sharp(liquid, box_w, box_h)
            cy = pad_top + (H - pad_top - pad_bot) // 2
            frame = paste_bottle_with_shadow(frame, left_b, half // 2, cy + dy_l)
            frame = paste_bottle_with_shadow(frame, right_b, half + half // 2, cy + dy_r)
            d = ImageDraw.Draw(frame)
            d.rectangle((half - 3, 0, half + 2, H), fill=(255, 255, 255, 255))
            side_label(frame, "קצף", half // 2, size=50)
            side_label(frame, "נוזל", half + half // 2, size=50)

        elif t < 7.0:
            frame = pure_white().convert("RGBA")
            pop = 0.98 + 0.02 * ease(clamp01((t - 5.0) / 0.35))
            left_im = fit_contain_sharp(foam, int(520 * pop), int(980 * pop))
            right_im = fit_contain_sharp(liquid, int(520 * pop), int(980 * pop))
            cy = int(H * 0.43)
            frame = paste_bottle_with_shadow(frame, left_im, int(W * 0.28), cy + dy_l)
            frame = paste_bottle_with_shadow(frame, right_im, int(W * 0.72), cy + dy_r)
            text_pill_lines(
                frame,
                ["אותו חומר פעיל.", "הרגשה אחרת."],
                y=int(H * 0.80),
                size=66,
                alpha=ease(clamp01((t - 5.1) / 0.3)),
            )

        else:
            frame = pure_white().convert("RGBA")
            a = ease(clamp01((t - 7.0) / 0.25))
            # logo untouched — same fit as v3
            mark = logo.convert("RGBA")
            scale = min(720 / mark.width, 720 / mark.height)
            nw, nh = max(1, int(mark.width * scale)), max(1, int(mark.height * scale))
            mark = mark.resize((nw, nh), Image.Resampling.LANCZOS)
            if a < 0.99:
                r, g, b, al = mark.split()
                al = al.point(lambda v: int(v * a))
                mark = Image.merge("RGBA", (r, g, b, al))
            frame = paste_center(frame, mark, W // 2, int(H * 0.42))
            text_pill(
                frame,
                "השגרה המלאה בביו",
                y=int(H * 0.72),
                size=62,
                alpha=a,
                with_arrow=True,
            )

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.03)
        out = ImageEnhance.Sharpness(out).enhance(1.08)
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=95, optimize=True)
        if i in (15, 45, 90, 120, 165, 195, 225):
            out.save(ART / f"ig_foam_vs_liquid_v4_frame_{i:04d}.jpg", quality=93)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_ig_foam_vs_liquid_v4.mp4"
    subprocess.run(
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
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover_path = OUT / "MinoxShop_ig_foam_vs_liquid_v4_COVER.jpg"
    Image.open(FRAMES / "f_0020.jpg").save(cover_path, quality=94)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v4.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v4-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_vs_liquid_v4.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_ig_foam_vs_liquid_v4_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_vs_liquid_v4.mp4")], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    dl = ROOT / "apps" / "foam-vs-liquid-download"
    if dl.exists():
        subprocess.run(["cp", str(mp4), str(dl / "MinoxShop-foam-vs-liquid.mp4")], check=True)
        subprocess.run(["cp", str(cover_path), str(dl / "cover.jpg")], check=True)

    caption = """קצף או נוזל? 👇

אותו חומר פעיל.
הרגשה אחרת.

השגרה המלאה — לינק בביו.

#Rogaine #Minoxidil #MinoxShop #קצף #נוזל
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-ig-foam-vs-liquid-v4-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG foam vs liquid v4 (polish)

**וידאו (הורדה ישירה):**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-v4-polish-75a4/exports/MinoxShop-ig-foam-vs-liquid-v4.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-v4-polish-75a4/exports/MinoxShop-ig-foam-vs-liquid-v4.mp4

**קאבר:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-v4-polish-75a4/exports/MinoxShop-ig-foam-vs-liquid-v4-COVER.jpg
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
