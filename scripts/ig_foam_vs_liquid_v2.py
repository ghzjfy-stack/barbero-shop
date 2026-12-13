#!/usr/bin/env python3
"""IG Reel v2 — Foam vs Liquid, clean product-only, 8s 1080x1920.

ONLY uses:
  - rogaine-foam.jpg
  - rogaine-liquid.jpg
  - minox-logo.png (exact attached brand logo, no redraw)

No hands, no skin, no foam blobs, no shadows, no floating cutouts.
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 8.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "ig-foam-vs-liquid-v2"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

FONT_HE = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def pure_white() -> Image.Image:
    return Image.new("RGB", (W, H), (255, 255, 255))


def cover_zoom(im: Image.Image, zoom: float, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
    """Fill frame with image at zoom >= 1, center crop."""
    im = im.convert("RGB")
    z = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * z
    nw, nh = max(W, int(im.width * scale)), max(H, int(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int((nw - W) * fx)
    y0 = int((nh - H) * fy)
    x0 = max(0, min(nw - W, x0))
    y0 = max(0, min(nh - H, y0))
    return resized.crop((x0, y0, x0 + W, y0 + H))


def cover_half(im: Image.Image, tw: int, th: int, zoom: float = 1.0, fx: float = 0.5, fy: float = 0.5) -> Image.Image:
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


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> Image.Image:
    """Composite overlay onto base; always returns RGBA."""
    base_rgba = base.convert("RGBA")
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(base_rgba, layer)


def text_pill(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int = 72,
    alpha: float = 1.0,
    pad_x: int = 36,
    pad_y: int = 22,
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
    arrow_w = 48 if with_arrow or "👇" in text else 0
    bw, bh = tw + pad_x * 2 + arrow_w, th + pad_y * 2
    x0 = (W - bw) // 2
    y0 = y
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=22, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=22, outline=(0, 0, 0, int(35 * alpha)), width=2)
    d.text((x0 + pad_x - bb[0], y0 + pad_y - bb[1]), clean, font=font, fill=(12, 12, 14, a), language="he")
    if arrow_w:
        ax = x0 + pad_x // 2 + 6
        ay = y0 + bh // 2
        d.rectangle((ax - 5, ay - 20, ax + 5, ay + 2), fill=(12, 12, 14, a))
        d.polygon([(ax, ay + 18), (ax - 14, ay - 2), (ax + 14, ay - 2)], fill=(12, 12, 14, a))
    canvas.alpha_composite(layer)


def text_pill_lines(canvas: Image.Image, lines: list[str], *, y: int, size: int = 58, alpha: float = 1.0) -> None:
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
    gap = 10
    tw = max(widths)
    th = sum(heights) + gap * (len(lines) - 1)
    pad_x, pad_y = 40, 28
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    a = int(255 * clamp01(alpha))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, fill=(255, 255, 255, a))
    d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=24, outline=(0, 0, 0, int(35 * alpha)), width=2)
    cy = y + pad_y
    for ln, ww, hh in zip(lines, widths, heights):
        bb = d.textbbox((0, 0), ln, font=font, language="he")
        tx = x0 + (bw - ww) // 2 - bb[0]
        d.text((tx, cy - bb[1]), ln, font=font, fill=(12, 12, 14, a), language="he")
        cy += hh + gap
    canvas.alpha_composite(layer)


def side_label(canvas: Image.Image, text: str, cx: int, y: int = 70, size: int = 40) -> None:
    font = ImageFont.truetype(FONT_HE, size)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 22, 12
    x0 = cx - (tw + px * 2) // 2
    d.rounded_rectangle((x0, y, x0 + tw + px * 2, y + th + py * 2), radius=16, fill=(255, 255, 255, 245))
    d.rounded_rectangle((x0, y, x0 + tw + px * 2, y + th + py * 2), radius=16, outline=(0, 0, 0, 40), width=2)
    d.text((x0 + px - bb[0], y + py - bb[1]), text, font=font, fill=(12, 12, 14, 255), language="he")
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

    foam = Image.open(ASSETS / "rogaine-foam.jpg").convert("RGB")
    liquid = Image.open(ASSETS / "rogaine-liquid.jpg").convert("RGB")
    logo = Image.open(ASSETS / "minox-logo.png").convert("RGBA")

    for i in range(N):
        t = i / FPS

        if t < 2.0:
            # 0–2: foam full screen, slow zoom
            u = t / 2.0
            zoom = 1.0 + 0.12 * ease(u)
            frame = cover_zoom(foam, zoom, fx=0.5, fy=0.48).convert("RGBA")
            text_pill(frame, "קצף או נוזל?", y=int(H * 0.12), size=78, alpha=ease(clamp01((t - 0.1) / 0.3)))

        elif t < 5.0:
            # 2–5: split screen — full product photos only
            u = (t - 2.0) / 3.0
            zoom = 1.0 + 0.06 * ease(u)
            half = W // 2
            left = cover_half(foam, half, H, zoom=zoom, fx=0.5, fy=0.48)
            right = cover_half(liquid, half, H, zoom=zoom, fx=0.5, fy=0.5)
            frame = Image.new("RGBA", (W, H), (255, 255, 255, 255))
            frame.paste(left, (0, 0))
            frame.paste(right, (half, 0))
            # thin white divider (clean, not gray)
            d = ImageDraw.Draw(frame)
            d.rectangle((half - 3, 0, half + 2, H), fill=(255, 255, 255, 255))
            side_label(frame, "קצף", half // 2)
            side_label(frame, "נוזל", half + half // 2)

        elif t < 7.0:
            # 5–7: both products side by side on pure white — no shadows
            frame = pure_white().convert("RGBA")
            pop = 0.96 + 0.04 * ease(clamp01((t - 5.0) / 0.35))
            left_im = fit_contain(foam, int(460 * pop), int(900 * pop))
            right_im = fit_contain(liquid, int(460 * pop), int(900 * pop))
            frame = paste_center(frame, left_im, int(W * 0.28), int(H * 0.42))
            frame = paste_center(frame, right_im, int(W * 0.72), int(H * 0.42))
            text_pill_lines(
                frame,
                ["אותו חומר פעיל.", "הרגשה אחרת."],
                y=int(H * 0.78),
                size=58,
                alpha=ease(clamp01((t - 5.1) / 0.3)),
            )

        else:
            # 7–8: exact logo centered large + CTA under it
            frame = pure_white().convert("RGBA")
            a = ease(clamp01((t - 7.0) / 0.25))
            mark = fit_contain(logo, 720, 720)
            if a < 0.99:
                r, g, b, al = mark.split()
                al = al.point(lambda v: int(v * a))
                mark = Image.merge("RGBA", (r, g, b, al))
            frame = paste_center(frame, mark, W // 2, int(H * 0.42))
            text_pill(
                frame,
                "השגרה המלאה בביו",
                y=int(H * 0.72),
                size=58,
                alpha=a,
                with_arrow=True,
            )

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.02)
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i in (15, 45, 90, 165, 195, 225):
            out.save(ART / f"ig_foam_vs_liquid_v2_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_ig_foam_vs_liquid_v2.mp4"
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

    cover_path = OUT / "MinoxShop_ig_foam_vs_liquid_v2_COVER.jpg"
    Image.open(FRAMES / "f_0020.jpg").save(cover_path, quality=93)

    exp_mp4 = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v2.mp4"
    exp_cover = EXPORTS / "MinoxShop-ig-foam-vs-liquid-v2-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_ig_foam_vs_liquid_v2.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_ig_foam_vs_liquid_v2_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_ig_foam_vs_liquid_v2.mp4")], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Update download app so phone save works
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
    (EXPORTS / "MinoxShop-ig-foam-vs-liquid-v2-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        """# הורדה — IG foam vs liquid v2 (clean)

**וידאו (הורדה ישירה):**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-v2-clean-75a4/exports/MinoxShop-ig-foam-vs-liquid-v2.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-v2-clean-75a4/exports/MinoxShop-ig-foam-vs-liquid-v2.mp4

**קאבר:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-v2-clean-75a4/exports/MinoxShop-ig-foam-vs-liquid-v2-COVER.jpg
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
