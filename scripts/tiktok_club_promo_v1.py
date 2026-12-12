#!/usr/bin/env python3
"""TikTok club promo v1 — MinoxShop customer club, 12s, 1080x1920.

Shot 1 (0-4s): gold membership card rotate + "מועדון לקוחות חדש"
Shot 2 (4-8s): Kirkland + Rogaine + card, zoom + "צוברים נקודות = מקבלים הנחות"
Shot 3 (8-12s): gold CTA button + "הצטרפו למועדון" + minox-shop.co.il/club
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 12.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "tiktok-club-promo-v1"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

NAVY = (10, 25, 49)
GOLD = (212, 175, 55)
WHITE = (255, 252, 248)

FONT_HE_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_HE_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"
FONT_LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fnt(size: int, *, bold: bool = True, he: bool = True) -> ImageFont.FreeTypeFont:
    if he:
        return ImageFont.truetype(FONT_HE_B if bold else FONT_HE_R, size)
    return ImageFont.truetype(FONT_LAT, size)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def navy_bg(sparkle: float = 0.0, seed: int = 0) -> Image.Image:
    """Dark navy vertical background with optional soft gold sparkles."""
    arr = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    # subtle vertical gradient
    g = 0.85 + 0.25 * (yy / H)
    arr[:, :, 0] = NAVY[0] * g
    arr[:, :, 1] = NAVY[1] * g
    arr[:, :, 2] = NAVY[2] * g
    # soft center glow
    cx, cy = W * 0.5, H * 0.42
    r = np.sqrt(((xx - cx) / (W * 0.55)) ** 2 + ((yy - cy) / (H * 0.45)) ** 2)
    glow = np.clip(1.0 - r, 0, 1) ** 2
    arr[:, :, 0] += glow * 18
    arr[:, :, 1] += glow * 14
    arr[:, :, 2] += glow * 6
    if sparkle > 0.01:
        rng = np.random.default_rng(seed)
        n = int(70 * sparkle)
        for _ in range(n):
            x = int(rng.integers(40, W - 40))
            y = int(rng.integers(80, H - 200))
            rad = int(rng.integers(1, 3))
            bright = float(rng.uniform(0.35, 1.0)) * sparkle
            y0, y1 = max(0, y - rad), min(H, y + rad + 1)
            x0, x1 = max(0, x - rad), min(W, x + rad + 1)
            arr[y0:y1, x0:x1, 0] = np.clip(arr[y0:y1, x0:x1, 0] + 160 * bright, 0, 255)
            arr[y0:y1, x0:x1, 1] = np.clip(arr[y0:y1, x0:x1, 1] + 130 * bright, 0, 255)
            arr[y0:y1, x0:x1, 2] = np.clip(arr[y0:y1, x0:x1, 2] + 40 * bright, 0, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> None:
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    composed = Image.alpha_composite(base.convert("RGBA"), layer)
    base.paste(composed.convert(base.mode))


def rotate_card(card: Image.Image, angle: float, perspective: float) -> Image.Image:
    """Slight Y-rotation feel via horizontal squash + rotate."""
    squash = max(0.35, abs(math.cos(math.radians(perspective))))
    nw = max(8, int(card.width * squash))
    squashed = card.resize((nw, card.height), Image.Resampling.LANCZOS)
    return squashed.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)


def draw_he(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int,
    fill=GOLD,
    stroke: int = 0,
    stroke_fill=(0, 0, 0),
    alpha: float = 1.0,
    pop: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    font = fnt(max(22, int(size * pop)), bold=True, he=True)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (W - tw) // 2 - bb[0]
    yy = y - bb[1]
    a = int(255 * clamp01(alpha))
    col = (*fill, a) if len(fill) == 3 else fill
    if stroke:
        d.text((x, yy), text, font=font, fill=col, stroke_width=stroke, stroke_fill=(*stroke_fill, a), language="he")
    else:
        d.text((x, yy), text, font=font, fill=col, language="he")
    canvas.alpha_composite(layer)


def draw_ltr(
    canvas: Image.Image,
    text: str,
    *,
    y: int,
    size: int,
    fill=WHITE,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    font = fnt(size, bold=True, he=False)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    x = (W - tw) // 2 - bb[0]
    a = int(255 * clamp01(alpha))
    d.text((x, y - bb[1]), text, font=font, fill=(*fill, a))
    canvas.alpha_composite(layer)


def gold_button(text: str, scale: float = 1.0) -> Image.Image:
    font = fnt(int(52 * scale), bold=True, he=True)
    tmp = Image.new("RGBA", (10, 10))
    d0 = ImageDraw.Draw(tmp)
    bb = d0.textbbox((0, 0), text, font=font, language="he")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = int(56 * scale), int(28 * scale)
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    btn = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(btn)
    # solid premium gold pill — no translucent overlays
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=int(bh * 0.45), fill=(212, 175, 55, 255))
    d.rounded_rectangle((2, 2, bw - 3, bh - 3), radius=int(bh * 0.42), outline=(235, 210, 120, 255), width=2)
    d.text((pad_x - bb[0], pad_y - bb[1]), text, font=font, fill=(18, 16, 12, 255), language="he")
    return btn


def cutout_white_bg(im: Image.Image, thresh: float = 215.0) -> Image.Image:
    im = im.convert("RGBA")
    arr = np.asarray(im).astype(np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    alpha = np.clip((thresh - luma) / 28.0, 0, 1)
    alpha = (np.maximum(alpha, (luma < thresh - 10).astype(np.float32)) * 255).astype(np.uint8)
    out = Image.fromarray(np.dstack([arr[:, :, :3].astype(np.uint8), alpha]), "RGBA")
    return out


def build_product_plate() -> Image.Image:
    """Compose Kirkland boxes + Rogaine foam + gold card on navy table."""
    plate = Image.new("RGBA", (W, H), (*NAVY, 255))
    arr = np.asarray(plate).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    table = ((yy > H * 0.48) & (yy < H * 0.82)).astype(np.float32)
    soft = np.clip(1.0 - ((yy - H * 0.64) / (H * 0.20)) ** 2, 0, 1) * table
    arr[:, :, 0] = arr[:, :, 0] * (1 - soft * 0.15) + 22 * soft
    arr[:, :, 1] = arr[:, :, 1] * (1 - soft * 0.12) + 30 * soft
    arr[:, :, 2] = arr[:, :, 2] * (1 - soft * 0.08) + 48 * soft
    # soft sparkles on table
    rng = np.random.default_rng(7)
    for _ in range(40):
        x = int(rng.integers(80, W - 80))
        y = int(rng.integers(int(H * 0.52), int(H * 0.78)))
        arr[y : y + 2, x : x + 2, 0] = np.clip(arr[y : y + 2, x : x + 2, 0] + 90, 0, 255)
        arr[y : y + 2, x : x + 2, 1] = np.clip(arr[y : y + 2, x : x + 2, 1] + 70, 0, 255)
    plate = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    kirk = Image.open(ASSETS / "kirkland-double.png").convert("RGBA")
    # Women's Rogaine box+cans (requested foam brand)
    foam_path = ASSETS / "rogaine-hero.png"
    if foam_path.exists():
        foam = Image.open(foam_path).convert("RGBA")
    elif (ASSETS / "rogaine-box-cut.png").exists():
        foam = Image.open(ASSETS / "rogaine-box-cut.png").convert("RGBA")
    else:
        foam = cutout_white_bg(Image.open(ASSETS / "rogaine-box.png"))

    card = Image.open(ASSETS / "gold-club-card.jpg").convert("RGBA")
    cw, ch = card.size
    card = card.crop((int(cw * 0.10), int(ch * 0.20), int(cw * 0.90), int(ch * 0.80)))

    kirk_f = fit_contain(kirk, 500, 400)
    foam_f = fit_contain(foam, 460, 500)
    card_f = fit_contain(card, 500, 310)

    def shadow_under(im: Image.Image, cx: int, cy: int, blur: int = 18) -> None:
        a = im.split()[-1].filter(ImageFilter.GaussianBlur(blur))
        a = ImageEnhance.Brightness(a).enhance(0.40)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(a)
        paste_center(plate, sh, cx + 6, cy + 16)

    shadow_under(kirk_f, 330, 940)
    shadow_under(foam_f, 760, 920)
    shadow_under(card_f, 540, 1260, blur=14)

    paste_center(plate, kirk_f, 330, 920)
    paste_center(plate, foam_f, 760, 900)
    paste_center(plate, card_f, 540, 1240)
    return plate.convert("RGB")


def trendy_audio(path: Path, seconds: float) -> None:
    """Upbeat no-vocal bed: kick + bass + pluck, medium volume."""
    rate = 44100
    n = int(rate * seconds)
    t = np.arange(n, dtype=np.float32) / rate
    rng = np.random.default_rng(42)

    # 128 BPM-ish
    bpm = 128.0
    beat = 60.0 / bpm
    kick = np.zeros(n, np.float32)
    snare = np.zeros(n, np.float32)
    hat = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat)):
        s = int(bt * rate)
        if s >= n:
            break
        env_len = int(0.12 * rate)
        e = np.linspace(1, 0, env_len, dtype=np.float32) ** 2
        ee = min(env_len, n - s)
        if i % 2 == 0:
            # kick
            tt = np.arange(ee, dtype=np.float32) / rate
            kick[s : s + ee] += e[:ee] * np.sin(2 * math.pi * (85 * np.exp(-18 * tt)) * tt) * 0.55
        else:
            # snare-ish noise
            noise = rng.normal(0, 1, ee).astype(np.float32)
            snare[s : s + ee] += e[:ee] * noise * 0.18
        # hats every half beat
        for h in (0.0, beat * 0.5):
            hs = int((bt + h) * rate)
            if hs >= n:
                continue
            he = min(int(0.04 * rate), n - hs)
            hat[hs : hs + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.5) * rng.normal(0, 1, he).astype(np.float32) * 0.07

    # bass line
    notes = [55.0, 55.0, 73.4, 82.4, 55.0, 65.4, 73.4, 82.4]
    bass = np.zeros(n, np.float32)
    step = beat
    for i, bt in enumerate(np.arange(0, seconds, step)):
        freq = notes[i % len(notes)]
        s = int(bt * rate)
        ee = min(int(step * 0.9 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.linspace(1, 0.2, ee, dtype=np.float32)
        bass[s : s + ee] += env * np.sin(2 * math.pi * freq * tt) * 0.22

    # bright pluck melody
    m_notes = [220.0, 261.6, 293.7, 329.6, 293.7, 261.6, 246.9, 220.0]
    lead = np.zeros(n, np.float32)
    for i, bt in enumerate(np.arange(0, seconds, beat * 0.5)):
        freq = m_notes[i % len(m_notes)]
        s = int(bt * rate)
        ee = min(int(0.18 * rate), n - s)
        if ee <= 0:
            continue
        tt = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-10 * tt).astype(np.float32)
        lead[s : s + ee] += env * (np.sin(2 * math.pi * freq * tt) + 0.3 * np.sin(2 * math.pi * freq * 2 * tt)) * 0.09

    sig = kick + snare + hat + bass + lead
    # soft limiter
    sig = np.tanh(sig * 1.3).astype(np.float32) * 0.72
    # fade edges
    fade = int(0.08 * rate)
    sig[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    pcm = (np.clip(sig, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)

    card_full = Image.open(ASSETS / "gold-club-card.jpg").convert("RGBA")
    # isolate card area a bit tighter for rotation hero
    cw, ch = card_full.size
    card_hero = card_full.crop((int(cw * 0.05), int(ch * 0.12), int(cw * 0.95), int(ch * 0.88)))
    # Tree mark from gold card (brand tree), clean circular crop
    tree_path = ASSETS / "tree-logo-mark.jpg"
    if tree_path.exists():
        logo = Image.open(tree_path).convert("RGBA")
        mark = fit_contain(logo, 210, 210)
        # circular mask on the mark itself (no stacked badge/rectangle)
        side = max(mark.width, mark.height)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        paste_center(canvas, mark, side // 2, side // 2)
        mask = Image.new("L", (side, side), 0)
        ImageDraw.Draw(mask).ellipse((4, 4, side - 5, side - 5), fill=255)
        canvas.putalpha(mask)
        # thin gold ring
        ring = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse((2, 2, side - 3, side - 3), outline=(212, 175, 55, 220), width=4)
        logo_s = Image.alpha_composite(canvas, ring)
    else:
        logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")
        logo_s = fit_contain(logo, 220, 200)

    product_plate = build_product_plate()
    product_plate.save(OUT / "out" / "product_plate.jpg", quality=92)

    btn_base = gold_button("הצטרפו למועדון", scale=1.08)

    for i in range(N):
        t = i / FPS
        frame = Image.new("RGBA", (W, H), (*NAVY, 255))

        if t < 4.0:
            # Shot 1 — rotating card + sparkles
            u = t / 4.0
            spark = 0.55 + 0.35 * math.sin(t * 3.2)
            bg = navy_bg(sparkle=spark, seed=i // 2).convert("RGBA")
            frame = bg
            # card motion: gentle swing + float
            ang = math.sin(t * 1.4) * 7.0
            persp = math.sin(t * 1.15) * 28.0
            card_r = rotate_card(fit_contain(card_hero, 920, 620), ang, persp)
            # soft glow behind card
            glow = Image.new("RGBA", (card_r.width + 80, card_r.height + 80), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gd.ellipse((0, 0, glow.width - 1, glow.height - 1), fill=(212, 175, 55, 40))
            glow = glow.filter(ImageFilter.GaussianBlur(28))
            cy = int(H * 0.40 + math.sin(t * 1.6) * 12)
            paste_center(frame, glow, W // 2, cy)
            paste_center(frame, card_r, W // 2, cy)
            # text pop
            pop = 0.92 + 0.08 * ease(clamp01((t - 0.25) / 0.45))
            alpha = ease(clamp01((t - 0.15) / 0.35))
            draw_he(frame, "מועדון לקוחות חדש", y=int(H * 0.72), size=78, fill=GOLD, stroke=2, stroke_fill=(8, 12, 22), alpha=alpha, pop=pop)

        elif t < 8.0:
            # Shot 2 — products + zoom
            u = (t - 4.0) / 4.0
            zoom = 1.0 + 0.08 * ease(u)
            # crop-zoom product plate
            pw, ph = product_plate.size
            nw, nh = int(W / zoom), int(H / zoom)
            x0 = (pw - nw) // 2
            y0 = int((ph - nh) * (0.35 + 0.1 * u))
            crop = product_plate.crop((x0, y0, x0 + nw, y0 + nh)).resize((W, H), Image.Resampling.LANCZOS)
            frame = crop.convert("RGBA")
            # darken top/bottom for text
            veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            vd = ImageDraw.Draw(veil)
            vd.rectangle((0, int(H * 0.58), W, H), fill=(10, 25, 49, 150))
            frame = Image.alpha_composite(frame, veil)
            alpha = ease(clamp01((t - 4.15) / 0.35))
            draw_he(
                frame,
                "צוברים נקודות = מקבלים הנחות",
                y=int(H * 0.78),
                size=58,
                fill=WHITE,
                stroke=3,
                stroke_fill=(8, 12, 22),
                alpha=alpha,
                pop=1.0,
            )

        else:
            # Shot 3 — CTA button pop + logo
            u = (t - 8.0) / 4.0
            bg = navy_bg(sparkle=0.35 + 0.2 * math.sin(t * 4.0), seed=100 + i // 3).convert("RGBA")
            frame = bg
            # button bounce-in
            if u < 0.35:
                sc = 0.55 + 0.55 * ease(u / 0.35)
                a = ease(u / 0.25)
            else:
                sc = 1.0 + 0.03 * math.sin((u - 0.35) * 8)
                a = 1.0
            bw = max(8, int(btn_base.width * sc))
            bh = max(8, int(btn_base.height * sc))
            btn = btn_base.resize((bw, bh), Image.Resampling.LANCZOS)
            # glow under button
            glow = Image.new("RGBA", (bw + 100, bh + 80), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse((0, 0, glow.width - 1, glow.height - 1), fill=(212, 175, 55, int(55 * a)))
            glow = glow.filter(ImageFilter.GaussianBlur(24))
            paste_center(frame, glow, W // 2, int(H * 0.46))
            # fade button via alpha
            if a < 0.99:
                r, g, b, al = btn.split()
                al = ImageEnhance.Brightness(al).enhance(a)
                btn = Image.merge("RGBA", (r, g, b, al))
            paste_center(frame, btn, W // 2, int(H * 0.46))

            # URL under CTA button; Hebrew lives on the gold button (single clear CTA)
            draw_ltr(frame, "minox-shop.co.il/club", y=int(H * 0.58), size=42, fill=WHITE, alpha=a * 0.95)
            # logo bottom
            paste_center(frame, logo_s, W // 2, int(H * 0.80))

        out = frame.convert("RGB")
        out = ImageEnhance.Contrast(out).enhance(1.04)
        out = ImageEnhance.Color(out).enhance(1.02)
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (15, 75, 150, 270, 330):
            out.save(ART / f"tiktok_club_promo_v1_frame_{i:04d}.jpg", quality=90)

    audio = OUT / "out" / "bed.wav"
    trendy_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_tiktok_club_promo_v1.mp4"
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

    cover = Image.open(FRAMES / "f_0030.jpg")
    cover_path = OUT / "MinoxShop_tiktok_club_promo_v1_COVER.jpg"
    cover.save(cover_path, quality=92)

    # exports + artifacts
    exp_mp4 = EXPORTS / "MinoxShop-tiktok-club-promo-v1.mp4"
    exp_cover = EXPORTS / "MinoxShop-tiktok-club-promo-v1-COVER.jpg"
    subprocess.run(["cp", str(mp4), str(exp_mp4)], check=True)
    subprocess.run(["cp", str(cover_path), str(exp_cover)], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "MinoxShop_tiktok_club_promo_v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(ART / "MinoxShop_tiktok_club_promo_v1_COVER.jpg")], check=True)
    subprocess.run(["cp", str(mp4), str(ART / "DOWNLOAD_tiktok_club_promo_v1.mp4")], check=True)

    compact = OUT / "video_1.mp4"
    subprocess.run(["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(compact)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    caption = """מועדון לקוחות חדש ב־MinoxShop ✨

צוברים נקודות = מקבלים הנחות
הצטרפו למועדון ↓
https://www.minox-shop.co.il/club

#MinoxShop #מועדוןלקוחות #מינוקסידיל #Rogaine #Kirkland
"""
    (OUT / "CAPTION.md").write_text(caption, encoding="utf-8")
    (EXPORTS / "MinoxShop-tiktok-club-promo-v1-CAPTION.txt").write_text(caption, encoding="utf-8")
    (OUT / "DOWNLOAD.md").write_text(
        f"""# הורדה — TikTok club promo v1

**וידאו:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/tiktok-club-promo-v1-75a4/exports/MinoxShop-tiktok-club-promo-v1.mp4

**קאבר:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/tiktok-club-promo-v1-75a4/exports/MinoxShop-tiktok-club-promo-v1-COVER.jpg
""",
        encoding="utf-8",
    )

    print("wrote", mp4, "bytes", mp4.stat().st_size)
    print("cover", cover_path)
    return mp4


if __name__ == "__main__":
    build()
