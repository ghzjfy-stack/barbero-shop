#!/usr/bin/env python3
"""IG Trial Reel — FOAM VS LIQUID BATTLE (REAL bathroom fix), 7s 1080×1920.

Built from real phone footage (IMG_0232.mov: hand + foam on vanity) + real
Rogaine liquid product photo. No AI bathroom plate, no floating bottles,
no label redraw/sharpen. Comment bait only.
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
UPRIGHT = WORK / "upright_hd"
ART = Path("/opt/cursor/artifacts")
EXPORTS = ROOT / "exports"

SRC_MOV = ASSETS / "IMG_0232.mov"
FOAM_STILL = ASSETS / "rogaine-foam.jpg"
LIQUID_STILL = ASSETS / "rogaine-liquid.jpg"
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


def prepare_logo(width: int = 108) -> Image.Image:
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
    a = a.point(lambda v: int(v * 0.78))
    out.putalpha(a)
    return out


def cutout_product(im: Image.Image) -> Image.Image:
    """Product cutout — rembg only, no label sharpen / redraw."""
    from rembg import remove

    rgba = remove(im.convert("RGBA"))
    if not isinstance(rgba, Image.Image):
        rgba = Image.open(rgba).convert("RGBA")  # type: ignore[arg-type]
    else:
        rgba = rgba.convert("RGBA")
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    a = np.where(a > 35, 255.0, a * 0.15)
    a_img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L")
    a_img = a_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    out = Image.merge("RGBA", (*rgba.convert("RGB").split(), a_img))
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 1), max(0, y0 - 1), min(out.width, x1 + 1), min(out.height, y1 + 1)))
    return out


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    """Contain-fit WITHOUT unsharp — keep real label softness."""
    im = im.convert("RGBA")
    scale = min(tw / im.width, th / im.height)
    nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def paste_center(base: Image.Image, overlay: Image.Image, cx: int, cy: int) -> Image.Image:
    base_rgba = base.convert("RGBA")
    if overlay.mode != "RGBA":
        overlay = overlay.convert("RGBA")
    x = int(cx - overlay.width / 2)
    y = int(cy - overlay.height / 2)
    layer = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return Image.alpha_composite(base_rgba, layer)


def contact_shadow(bottle: Image.Image, *, opacity: float = 0.55) -> Image.Image:
    """Tight oval contact shadow under bottle base — elongated right (light from left)."""
    bw, bh = bottle.size
    sw, sh = max(10, int(bw * 0.95)), max(6, int(bh * 0.085))
    shad = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(shad)
    d.ellipse((0, 0, sw - 1, sh - 1), fill=(0, 0, 0, int(255 * opacity)))
    # stretch right for harsh left daylight
    shad = shad.resize((int(sw * 1.65), sh), Image.Resampling.LANCZOS)
    shad = shad.filter(ImageFilter.GaussianBlur(6))
    return shad


def soften_cutout(rgba: Image.Image, blur: float = 0.9) -> Image.Image:
    """Phone-soft edge + slight body blur so studio cutout matches footage."""
    rgba = rgba.convert("RGBA")
    r, g, b, a = rgba.split()
    rgb = Image.merge("RGB", (r, g, b)).filter(ImageFilter.GaussianBlur(blur))
    a = a.filter(ImageFilter.GaussianBlur(max(0.6, blur * 0.7)))
    out = Image.merge("RGBA", (*rgb.split(), a))
    return out


def foreshorten_topdown(rgba: Image.Image, squash: float = 0.78, tilt: float = -6.0) -> Image.Image:
    """Slight top-down foreshortening so front-on product matches vanity camera."""
    rgba = rgba.convert("RGBA")
    nw, nh = rgba.width, max(1, int(rgba.height * squash))
    rgba = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
    rgba = rgba.rotate(tilt, expand=True, resample=Image.Resampling.BICUBIC)
    return rgba


def make_wood_plate(plates: list[Path]) -> Image.Image:
    """Pure wood counter fill from real vanity — no foam ghost, no sink scale mismatch."""
    im = load_plate(plates, min(12, len(plates) - 1))
    w, h = im.size
    front = im.crop((50, int(h * 0.58), int(w * 0.72), int(h * 0.73)))
    scale = max(W / front.width, H / front.height) * 1.08
    nw, nh = int(front.width * scale), int(front.height * scale)
    big = front.resize((nw, nh), Image.Resampling.LANCZOS)
    x0, y0 = (nw - W) // 2, (nh - H) // 2
    return big.crop((x0, y0, x0 + W, y0 + H))


def grade_bottle_to_wood(rgba: Image.Image) -> Image.Image:
    """Kill studio-bright look — match warm vanity wood light."""
    arr = np.asarray(rgba).astype(np.float32)
    arr[:, :, :3] *= 0.88
    arr[:, :, 0] *= 1.03  # warmer
    arr[:, :, 2] *= 0.95
    # soft left highlight / right falloff on bottle itself (harsh left light)
    xx = np.linspace(1.10, 0.86, arr.shape[1], dtype=np.float32)[None, :, None]
    arr[:, :, :3] *= xx
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def cover_zoom(im: Image.Image, tw: int, th: int, fx: float, fy: float, zoom: float) -> Image.Image:
    im = im.convert("RGB")
    z = max(1.0, zoom)
    scale = max(tw / im.width, th / im.height) * z
    nw, nh = max(tw, int(im.width * scale)), max(th, int(im.height * scale))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int((nw - tw) * clamp01(fx))
    y0 = int((nh - th) * clamp01(fy))
    x0 = max(0, min(nw - tw, x0))
    y0 = max(0, min(nh - th, y0))
    return resized.crop((x0, y0, x0 + tw, y0 + th))


def bake_upright_hd() -> list[Path]:
    """Phone MOV → upright 1080×1920 JPEG plate (real footage only)."""
    UPRIGHT.mkdir(parents=True, exist_ok=True)
    existing = sorted(UPRIGHT.glob("u_*.jpg"))
    if len(existing) >= 200:
        return existing
    for p in UPRIGHT.glob("*.jpg"):
        p.unlink()
    run(
        [
            "ffmpeg",
            "-y",
            "-noautorotate",
            "-i",
            str(SRC_MOV),
            "-vf",
            "transpose=1,scale=1080:1920:flags=lanczos,setsar=1",
            "-q:v",
            "2",
            str(UPRIGHT / "u_%04d.jpg"),
        ]
    )
    return sorted(UPRIGHT.glob("u_*.jpg"))


def load_plate(paths: list[Path], idx: int) -> Image.Image:
    idx = int(np.clip(idx, 0, len(paths) - 1))
    return Image.open(paths[idx]).convert("RGB")


def extract_hand(paths: list[Path], idx: int) -> Image.Image:
    """Rembg hand (+ sleeve) from a real holding frame; strip most of can if present."""
    from rembg import remove

    im = load_plate(paths, idx)
    # crop left/center where hand lives
    hand_crop = im.crop((0, int(H * 0.28), int(W * 0.72), int(H * 0.92)))
    rgba = remove(hand_crop.convert("RGBA"))
    if not isinstance(rgba, Image.Image):
        rgba = Image.open(rgba).convert("RGBA")  # type: ignore[arg-type]
    else:
        rgba = rgba.convert("RGBA")
    # soften edge
    a = rgba.split()[-1].filter(ImageFilter.GaussianBlur(0.8))
    rgba.putalpha(a)
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def grade_phone_harsh(rgb: Image.Image) -> Image.Image:
    """Harsh daylight from left, strong shadow right, iPhone grain — not studio soft."""
    arr = np.asarray(rgb).astype(np.float32)
    h, w = arr.shape[:2]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    # harsh left window + hard falloff to right (one strong shadow direction)
    light = 1.18 - 0.34 * xx + 0.05 * (1 - yy)
    # soft vignette corners like phone lens
    vig = 1.0 - 0.12 * ((xx - 0.5) ** 2 + (yy - 0.45) ** 2) * 4.0
    arr = arr * light[..., None] * vig[..., None]
    arr[:, :, 0] = arr[:, :, 0] * (1.04 - 0.06 * xx)
    arr[:, :, 2] = arr[:, :, 2] * (0.96 + 0.05 * xx)
    arr = np.clip(arr, 0, 255)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    im = ImageEnhance.Contrast(im).enhance(1.18)
    im = ImageEnhance.Color(im).enhance(0.93)
    im = ImageEnhance.Sharpness(im).enhance(0.88)  # softer = more phone, less render
    a = np.asarray(im).astype(np.float32)
    rng = np.random.default_rng(21)
    # iPhone-ish grain (stronger)
    a = a + rng.normal(0, 4.4, a.shape)
    a[:, :, 0] += rng.normal(0, 0.8, a.shape[:2])
    a[:, :, 2] -= rng.normal(0, 0.5, a.shape[:2])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def add_bathroom_imperfections(rgb: Image.Image, t: float) -> Image.Image:
    """Soft water drops + wipe streak + tile stain — subtle, not sparkle filter."""
    im = rgb.convert("RGBA")
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(42)
    # few soft water drops (darker rim, not white sparkles)
    for _ in range(10):
        x = int(rng.integers(100, W - 100))
        y = int(rng.integers(int(H * 0.50), int(H * 0.78)))
        r = int(rng.integers(3, 6))
        d.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=(170, 185, 195, int(rng.integers(40, 75))))
        d.ellipse((x - r + 1, y - r // 2, x - 1, y), fill=(230, 235, 240, 35))
    # one wipe mark streak mid-left (foggy glass)
    for i in range(5):
        x0 = int(W * 0.10 + i * 3)
        y0 = int(H * 0.18 + i * 22)
        d.line([(x0, y0), (x0 + 40, y0 + 100)], fill=(255, 255, 255, 22 - i * 2), width=3)
    # faint tile water stain upper-right
    d.ellipse((int(W * 0.70), int(H * 0.14), int(W * 0.88), int(H * 0.24)), fill=(170, 160, 140, 30))
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
    out = Image.alpha_composite(im, layer)
    return out.convert("RGB")


def bed_battle(path: Path, seconds: float) -> None:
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
            kick[s : s + ee] += e * np.sin(2 * math.pi * (78 * np.exp(-12 * t2)) * t2) * 0.20
        he = min(int(0.018 * rate), n - s)
        hat[s : s + he] += (np.linspace(1, 0, he, dtype=np.float32) ** 1.4) * rng.normal(0, 1, he).astype(
            np.float32
        ) * 0.02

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
        ) * 0.08

    tt = np.arange(n, dtype=np.float32) / rate
    pad = 0.01 * np.sin(2 * math.pi * 196.0 * tt) * (0.5 + 0.5 * np.sin(2 * math.pi * 0.14 * tt))

    boom = np.zeros(n, np.float32)
    for start, amp in ((0.35, 0.35), (0.95, 0.22), (2.05, 0.14), (4.15, 0.28), (6.05, 0.12)):
        s0 = int(start * rate)
        ee = min(int(0.18 * rate), n - s0)
        if ee <= 0:
            continue
        t2 = np.arange(ee, dtype=np.float32) / rate
        env = np.exp(-16 * t2)
        boom[s0 : s0 + ee] += env * np.sin(2 * math.pi * (55 * np.exp(-8 * t2)) * t2) * amp
        boom[s0 : s0 + ee] += env * rng.normal(0, 1, ee).astype(np.float32) * amp * 0.22

    sig = np.tanh((kick + hat + bass + pad + boom) * 1.0).astype(np.float32) * 0.46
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


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for p in FRAMES.glob("*.jpg"):
        p.unlink()

    plates = bake_upright_hd()
    n_src = len(plates)
    logo = prepare_logo(108)

    # Real product cutouts (liquid only needs still; foam comes from footage)
    liquid_cut = cutout_product(Image.open(LIQUID_STILL))
    lb = liquid_cut.getbbox() or (0, 0, liquid_cut.width, liquid_cut.height)
    # drop dropper on left of studio still
    x0 = lb[0] + int((lb[2] - lb[0]) * 0.36)
    liquid_cut = liquid_cut.crop((x0, lb[1], lb[2], lb[3]))
    liquid_cut.save(ASSETS / "liquid_cut.png")

    # Hand from real holding frame — keep left fingers/wrist, strip foam can
    hand_full = extract_hand(plates, min(200, n_src - 1))
    hand_full.save(ASSETS / "hand_cut_full.png")
    # Can sits on right of this cutout; keep left ~48% (hand/wrist only)
    hw0 = max(8, int(hand_full.width * 0.48))
    hand = hand_full.crop((0, 0, hw0, hand_full.height))
    # feather right edge so it doesn't look cut
    ha = np.asarray(hand.split()[-1]).astype(np.float32)
    fade = np.linspace(1, 0.05, min(40, ha.shape[1]), dtype=np.float32)
    ha[:, -len(fade) :] *= fade[None, :]
    hand.putalpha(Image.fromarray(np.clip(ha, 0, 255).astype(np.uint8), "L"))
    hand.save(ASSETS / "hand_cut.png")

    # Plate where foam sits alone on wood (early frames)
    foam_seat_idx = min(12, n_src - 1)
    foam_seat_plate = load_plate(plates, foam_seat_idx)
    wood_plate = make_wood_plate(plates)
    wood_plate.save(ASSETS / "wood_plate.jpg", quality=92)

    # Liquid cutout for hard wood shelf (real labels, no sharpen)
    liquid_prep = liquid_cut.copy()
    lb = liquid_prep.getbbox() or (0, 0, liquid_prep.width, liquid_prep.height)
    liquid_prep = liquid_prep.crop(
        (lb[0] + int((lb[2] - lb[0]) * 0.10), lb[1], lb[2], lb[3])
    )
    liquid_prep = grade_bottle_to_wood(liquid_prep)
    liquid_prep.save(ASSETS / "liquid_prep.png")

    def build_hard_wood_shelf(liq: Image.Image, zoom: float = 1.0) -> Image.Image:
        """Hard wood tabletop edge + bottle base INTO wood. Pixel-verified contact."""
        bg = foam_seat_plate.resize((W, H), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(36))
        bg = ImageEnhance.Brightness(bg).enhance(0.42)

        shelf_y = int(H * 0.57)
        strip = foam_seat_plate.crop((60, 1180, 650, 1380))
        # one continuous plank (stretch, no tile repeats)
        wood = strip.resize((W, H - shelf_y), Image.Resampling.LANCZOS)
        wa = np.asarray(wood).astype(np.float32)
        wa *= np.linspace(1.14, 0.80, W, dtype=np.float32)[None, :, None]
        wa *= np.linspace(1.04, 0.86, wood.height, dtype=np.float32)[:, None, None]
        wood = Image.fromarray(np.clip(wa, 0, 255).astype(np.uint8))

        scene = bg.copy()
        scene.paste(wood, (0, shelf_y))
        # darken wood top edge (contact plane)
        edge = np.asarray(scene.crop((0, shelf_y, W, shelf_y + 22))).astype(np.float32)
        edge *= np.linspace(0.45, 0.92, 22, dtype=np.float32)[:, None, None]
        scene.paste(Image.fromarray(np.clip(edge, 0, 255).astype(np.uint8)), (0, shelf_y))

        # bottle — hard alpha, no rotate (rotate expands = fake float)
        bot = fit_contain(liq, int(W * 0.40 * zoom), int(H * 0.52 * zoom))
        a = np.asarray(bot.split()[-1]).astype(np.float32)
        a = np.where(a > 110, 255.0, a * 0.08)
        bot.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
        aa = np.asarray(bot.split()[-1])
        rows = np.where(aa.max(axis=1) > 140)[0]
        obot = int(rows[-1]) if len(rows) else bot.height - 1
        cx = W // 2
        # opaque bottom sits 16px INTO wood (kill any visible gap)
        cy = (shelf_y + 16) - obot + bot.height // 2

        # AO: hard contact glued to bottle base, soft cast stretches RIGHT (left light)
        ao_w = int(bot.width * 1.4)
        ao = Image.new("L", (ao_w, 70), 255)
        d = ImageDraw.Draw(ao)
        # hard contact strip at TOP of AO (touches bottle base)
        d.ellipse((int(ao_w * 0.08), 0, int(ao_w * 0.40), 24), fill=12)
        d.rectangle((int(ao_w * 0.12), 8, int(ao_w * 0.38), 18), fill=8)
        # soft cast right/down
        d.ellipse((0, 16, ao_w - 1, 68), fill=78)
        ao = ao.filter(ImageFilter.GaussianBlur(2)).resize((int(ao_w * 1.85), 70))
        ax = cx - ao.width // 2 + 48
        ay = shelf_y - 10  # overlap bottle base so shadow can't float away
        patch = scene.crop((ax, ay, ax + ao.width, ay + ao.height))
        pa = np.asarray(patch).astype(np.float32) * (np.asarray(ao).astype(np.float32)[:, :, None] / 255.0)
        scene.paste(Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8)), (ax, ay))

        canvas = scene.convert("RGBA")
        # draw bottle AFTER shadow so base covers AO top (true contact)
        canvas.alpha_composite(bot, (cx - bot.width // 2, cy - bot.height // 2))
        # few water drops on wood
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(layer)
        rng = np.random.default_rng(11)
        for _ in range(11):
            x = int(rng.integers(70, W - 70))
            y = int(rng.integers(shelf_y + 50, min(H - 40, shelf_y + 280)))
            r = int(rng.integers(3, 6))
            dd.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=(155, 170, 180, 68))
        return Image.alpha_composite(canvas, layer).convert("RGB")

    for i in range(N):
        t = i / FPS
        # natural handheld residual (footage already shaky; tiny extra)
        shake_x = 1.2 * math.sin(t * 15.0) + 0.7 * math.sin(t * 21.0 + 0.4)
        shake_y = 1.0 * math.cos(t * 12.5 + 0.2)

        if t < 2.0:
            # REAL hand puts Foam — map onto put-down region of MOV (~frames 45–95)
            u = t / 2.0
            src_i = int(lerp(48, 95, ease_out(u)))
            base = load_plate(plates, src_i)
            # slight crop punch toward bottle
            z = lerp(1.0, 1.08, u)
            base = cover_zoom(base, W, H, 0.35 + shake_x * 0.001, 0.42 + shake_y * 0.001, z)

        elif t < 4.0:
            # Energetic zoom on Foam (real seated / held foam from footage)
            u = (t - 2.0) / 2.0
            src_i = int(lerp(8, 25, u))  # foam sitting on wood
            base = load_plate(plates, src_i)
            z = lerp(1.15, 1.55, ease_out(u))
            base = cover_zoom(base, W, H, 0.22 + 0.05 * u, 0.40, z)

        elif t < 6.0:
            # Liquid team: real hand flash, then bottle seated on hard wood tabletop.
            u = (t - 4.0) / 2.0
            if u < 0.10:
                src_i = int(lerp(90, 110, u / 0.10))
                base = load_plate(plates, src_i)
                base = cover_zoom(base, W, H, 0.30, 0.42, 1.2)
            else:
                z = lerp(1.0, 1.12, ease_out((u - 0.10) / 0.90))
                base = build_hard_wood_shelf(liquid_prep, zoom=z)
                arr = np.asarray(base)
                base = Image.fromarray(
                    np.roll(np.roll(arr, int(round(shake_y * 0.4)), axis=0), int(round(shake_x)), axis=1)
                )

        else:
            # Ask: real foam footage | liquid on hard wood shelf
            u = (t - 6.0) / 1.0
            left = cover_zoom(load_plate(plates, foam_seat_idx), W // 2, H, 0.18, 0.40, lerp(1.25, 1.18, u))
            right_full = build_hard_wood_shelf(liquid_prep, zoom=1.05)
            right = right_full.crop((W // 4, 0, W // 4 + W // 2, H)).resize((W // 2, H), Image.Resampling.LANCZOS)
            base = Image.new("RGB", (W, H))
            base.paste(left, (0, 0))
            base.paste(right, (W // 2, 0))
            d = ImageDraw.Draw(base)
            d.rectangle((W // 2 - 3, 0, W // 2 + 3, H), fill=(26, 58, 42))

        frame = add_bathroom_imperfections(base, t)
        frame = grade_phone_harsh(frame)
        canvas = frame.convert("RGBA")
        txt = overlay_for_time(t)
        pulse = 0.5 + 0.5 * math.sin(t * 9.0) if "👇" in txt else 1.0
        size = 74 if t < 2.0 else (66 if "קבוצת" in txt else 64)
        text_bar_green(canvas, txt, y=30, size=size, pulse=pulse)

        lx = W - logo.width - 22
        ly = H - logo.height - 24
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.paste(logo, (lx, ly), logo)
        canvas = Image.alpha_composite(canvas, layer)
        out = canvas.convert("RGB")
        out.save(FRAMES / f"f_{i:04d}.jpg", quality=92, optimize=True)
        if i in (1, 20, 45, 75, 105, 135, 165, 195, N - 1):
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
    Image.open(FRAMES / "f_0020.jpg").save(cover, quality=92)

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
        """# הורדה — IG Foam VS Liquid BATTLE (real bathroom)

**וידאו:**  
https://raw.githubusercontent.com/ghzjfy-stack/barbero-shop/cursor/ig-foam-vs-liquid-battle-75a4/exports/MinoxShop-ig-foam-vs-liquid-battle.mp4

**CDN:**  
https://cdn.jsdelivr.net/gh/ghzjfy-stack/barbero-shop@cursor/ig-foam-vs-liquid-battle-75a4/exports/MinoxShop-ig-foam-vs-liquid-battle.mp4
""",
        encoding="utf-8",
    )

    print("wrote", mp4, mp4.stat().st_size, "dur", OUT_DUR, "src_frames", n_src)
    return mp4


if __name__ == "__main__":
    build()
