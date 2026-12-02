#!/usr/bin/env python3
"""MinoxShop — האמת על מינוקס · פרק 1 (calm premium story cut).

~15s · 1080×1920 · Hebrew RTL · living plates, gentle motion.
Hook: progressive crown thinning — hair dies slowly if you wait.
Clean copy, soft camera, pleasant storytelling — not a slide deck.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 15.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "minox-truth-v1" / "assets"
OUT = ROOT / "reels" / "minox-truth-v1" / "out"
ART = Path("/opt/cursor/artifacts")

# Arimo covers Hebrew + Latin digits/punctuation (Noto Hebrew lacks 0-9/%/|)
FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_FALLBACK = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"

WHITE = (252, 250, 245)
OFF = (230, 228, 220)
AMBER = (255, 168, 64)
RED = (255, 88, 88)
GOLD = (255, 210, 88)

S1 = 3.2
S2 = 6.7
S3 = 10.2
S4 = 12.2  # final ~2.8s punch

# Stable RTL percent: LRI…PDI keeps 80% as an LTR island (no %80 / inverted dash).
PCT80 = "\u206880%\u2069"  # LRI + 80% + PDI
RLM = "\u200f"
MAQAF = "\u05be"  # Hebrew ־
L80 = f"ל{PCT80}"  # ל80% (poll/teaser)
L80_MAQAF = f"ל{MAQAF}{PCT80}"  # ל־80% (cliff line)


def rtl_end(text: str) -> str:
    """Keep trailing Western punctuation on the RTL end (left), not flipped to the start."""
    if not text:
        return text
    if text[-1] in ".:!?":
        return text[:-1] + RLM + text[-1]
    return text


# Clean story copy — cliff without "בפרק 2" prefix at ~10.5s
CLIFF = f"הטעות שגורמת {L80_MAQAF} להפסיק"
EP2_END = [
    f"בפרק 2 נחשוף את הטעות של {PCT80}",
]


def _font_path(serif: bool = False) -> str:
    p = FONT_SERIF if serif else FONT_B
    return p if Path(p).exists() else FONT_FALLBACK


def font(size: int, *, serif: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(_font_path(serif), size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def pop(t: float) -> float:
    """Soft scale-in for type — calm story, no rubber-band overshoot."""
    t = max(0.0, min(1.0, t))
    return 0.94 + 0.06 * ease_out(t)


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1]


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def ken_burns(
    im: Image.Image,
    t: float,
    t0: float,
    t1: float,
    *,
    z0: float,
    z1: float,
    fx0: float,
    fx1: float,
    fy0: float,
    fy1: float,
) -> Image.Image:
    """Legacy linear push — prefer live_cam for non-slideshow motion."""
    span = max(0.001, t1 - t0)
    u = ease_in_out(max(0.0, min(1.0, (t - t0) / span)))
    return cover_window(
        im,
        zoom=z0 + (z1 - z0) * u,
        focus_x=fx0 + (fx1 - fx0) * u,
        focus_y=fy0 + (fy1 - fy0) * u,
    )


def live_cam(
    im: Image.Image,
    t: float,
    t0: float,
    t1: float,
    *,
    z0: float,
    z1: float,
    fx0: float,
    fx1: float,
    fy0: float,
    fy1: float,
    buzz: float = 0.0,
    drift: float = 1.0,
) -> Image.Image:
    """Gentle living camera — slow breath/drift for a calm story feel."""
    span = max(0.001, t1 - t0)
    local = max(0.0, t - t0)
    u = ease_in_out(max(0.0, min(1.0, local / span)))
    # soft breath only — no jittery high-frequency pulses
    breath = 0.010 * math.sin(local * 1.6) + 0.005 * math.sin(local * 3.1 + 0.7)
    zoom = z0 + (z1 - z0) * u + breath * drift
    fx = (
        fx0 + (fx1 - fx0) * u
        + 0.018 * drift * math.sin(local * 1.15 + 0.4)
        + 0.008 * drift * math.sin(local * 2.4 + 1.1)
    )
    fy = (
        fy0 + (fy1 - fy0) * u
        + 0.014 * drift * math.cos(local * 1.05 + 0.2)
        + 0.006 * drift * math.cos(local * 2.7 + 0.9)
    )
    # clipper "buzz" stays slow and tiny — pleasant, not seizure
    if buzz > 0.01:
        fx += 0.004 * buzz * math.sin(local * 11.0)
        fy += 0.003 * buzz * math.cos(local * 9.5)
        zoom += 0.002 * buzz * abs(math.sin(local * 8.0))
    fx = max(0.05, min(0.95, fx))
    fy = max(0.05, min(0.95, fy))
    return cover_window(im, zoom=max(1.05, zoom), focus_x=fx, focus_y=fy)


def apply_shake(im: Image.Image, amount: float, t: float) -> Image.Image:
    """Very soft sway — story pacing, not a phone-in-a-blender."""
    if amount < 0.02:
        return im
    dx = int(amount * 4 * math.sin(t * 9.5))
    dy = int(amount * 3 * math.cos(t * 7.8))
    base = Image.new("RGB", (W, H), (12, 10, 10))
    base.paste(im, (dx, dy))
    return base


def light_sweep(im: Image.Image, t: float, strength: float = 0.12) -> Image.Image:
    """Subtle moving light — calm premium feel."""
    if strength <= 0.02:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = int((0.22 + 0.56 * ((math.sin(t * 0.55) + 1) * 0.5)) * W)
    for i, a in enumerate((10, 6, 3)):
        pad = 110 + i * 80
        d.ellipse(
            (cx - pad, -140, cx + pad, H + 140),
            fill=(255, 236, 210, int(a * strength * 4)),
        )
    layer = layer.filter(ImageFilter.GaussianBlur(70))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


class VideoLoop:
    """Sample a short looping mp4 as a living background plate (JPEG sequence on disk)."""

    def __init__(self, path: Path):
        self.path = path
        self.dir = OUT / f"_vl_{self.path.stem}"
        self.n = 0
        self._load()

    def _load(self) -> None:
        if self.dir.exists():
            shutil.rmtree(self.dir)
        self.dir.mkdir(parents=True)
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-i", str(self.path),
                "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                "-q:v", "3",
                str(self.dir / "f_%05d.jpg"),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.n = len(list(self.dir.glob("f_*.jpg")))
        if self.n < 1:
            raise RuntimeError(f"no frames from {self.path}")

    def at(self, t: float) -> Image.Image:
        idx = int(t * FPS) % self.n
        return Image.open(self.dir / f"f_{idx + 1:05d}.jpg").convert("RGB")

    def cleanup(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)


def build_live_plate(still: Path, out_mp4: Path, seconds: float = 4.0, mode: str = "drift") -> Path:
    """Bake a short looping 'video plate' from a still — video-inside-video source."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    # Organic zoompan expressions (not a straight zoom)
    if mode == "buzz":
        # Soft clipper energy — slow sway, not vibration
        z = "1.12+0.04*sin(on/28)+0.015*sin(on/14)"
        x = "iw/2-(iw/zoom/2)+22*sin(on/24)+8*sin(on/12)"
        y = "ih/2-(ih/zoom/2)+16*cos(on/26)+6*cos(on/13)"
    elif mode == "orbit":
        z = "1.06+0.035*sin(on/32)"
        x = "iw/2-(iw/zoom/2)+28*sin(on/30)"
        y = "ih/2-(ih/zoom/2)+18*cos(on/34)"
    else:  # drift
        z = "1.14+0.06*sin(on/36)+0.02*sin(on/18)"
        x = "iw/2-(iw/zoom/2)+26*sin(on/28)+10*sin(on/14)"
        y = "ih/2-(ih/zoom/2)+18*cos(on/30)+8*cos(on/15)"
    vf = (
        f"scale=2400:-1,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={W}x{H}:fps={FPS},"
        f"unsharp=5:5:0.6:5:5:0.0"
    )
    subprocess.check_call(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(still),
            "-vf", vf,
            "-t", f"{seconds:.2f}",
            "-pix_fmt", "yuv420p",
            "-an",
            str(out_mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_mp4


def grade(im: Image.Image, contrast: float = 1.2, bright: float = 0.86, color: float = 0.98) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright)


def cinematic_wash(bg: Image.Image, strength: float = 1.0) -> Image.Image:
    """Heavy film wash: top/bottom crush + center readable pocket."""
    base = bg.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for y in range(H):
        # letterbox crush
        edge = min(y / (H * 0.18), (H - 1 - y) / (H * 0.22), 1.0)
        a = int((210 - 145 * edge) * strength)
        # mid pocket slightly lighter for type
        mid = abs(y / H - 0.48)
        a = int(a + 35 * max(0.0, mid - 0.12) ** 1.2 * strength)
        d.line((0, y, W, y), fill=(0, 0, 0, min(230, a)))
    # soft side vignette
    side = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(side)
    for x in range(W):
        e = min(x / (W * 0.14), (W - 1 - x) / (W * 0.14), 1.0)
        a = int(70 * (1 - e) * strength)
        if a:
            sd.line((x, 0, x, H), fill=(0, 0, 0, a))
    out = Image.alpha_composite(base, wash)
    out = Image.alpha_composite(out, side)
    return out.convert("RGB")


def soft_grain(canvas: Image.Image, i: int, amount: float = 1.1) -> Image.Image:
    rng = np.random.default_rng(i * 17 + 3)
    arr = np.array(canvas).astype(np.float32)
    noise = rng.standard_normal(arr.shape[:2]) * amount
    arr[..., :3] = np.clip(arr[..., :3] + noise[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def _crown_mask(h: int, w: int, *, rx: float, ry: float, power: float = 1.2) -> np.ndarray:
    yy, xx = np.ogrid[0:h, 0:w]
    cx, cy = w * 0.50, h * 0.34
    dist = ((xx - cx) / max(1.0, rx)) ** 2 + ((yy - cy) / max(1.0, ry)) ** 2
    mask = np.clip(1.0 - dist, 0.0, 1.0) ** power
    return np.clip(mask * 1.2, 0.0, 1.0)[..., None]


def make_fuller_scalp(scalp: Image.Image) -> Image.Image:
    """Month-1 — denser real crop only. No black paint, no circular stain."""
    crop = cover_window(scalp, zoom=2.05, focus_x=0.76, focus_y=0.68)
    # Even grade — never crush into a black blob
    return grade(crop, contrast=1.12, bright=0.88, color=1.02)


def make_mid_scalp(scalp: Image.Image) -> Image.Image:
    """Month-6 — move into the thinning crown."""
    crop = cover_window(scalp, zoom=1.55, focus_x=0.50, focus_y=0.32)
    return grade(crop, contrast=1.18, bright=0.94, color=0.98)


def make_barer_scalp(scalp: Image.Image) -> Image.Image:
    """Year — wide bald crown, natural skin lift (no fog disc)."""
    crop = cover_window(scalp, zoom=1.42, focus_x=0.50, focus_y=0.20)
    crop = grade(crop, contrast=1.26, bright=1.06, color=0.96)
    arr = np.asarray(crop).astype(np.float32)
    h, w = arr.shape[:2]
    mask = _crown_mask(h, w, rx=w * 0.42, ry=h * 0.34, power=1.0)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    bright = (lum > 115) & (mask[..., 0] > 0.25)
    skin = arr[bright].mean(axis=0) if bright.any() else np.array([200.0, 168.0, 142.0], dtype=np.float32)
    hair_bits = np.clip((145.0 - lum) / 100.0, 0.0, 1.0)[..., None] * mask
    wiped = arr * (1.0 - hair_bits * 0.55) + skin * (hair_bits * 0.55)
    wiped = wiped + mask * 12.0
    return Image.fromarray(np.clip(wiped, 0, 255).astype(np.uint8), "RGB")


def die_slow(
    im: Image.Image,
    progress: float,
    *,
    fuller: Image.Image | None = None,
    mid: Image.Image | None = None,
    barer: Image.Image | None = None,
) -> Image.Image:
    """Three hard stages (חודש 1 → 6 → שנה) — jumps people instantly recognize."""
    u = max(0.0, min(1.0, progress))
    src_a = fuller if fuller is not None else make_fuller_scalp(im)
    src_m = mid if mid is not None else make_mid_scalp(im)
    src_b = barer if barer is not None else make_barer_scalp(im)
    # Hold each stage; short dissolve only at the jump
    if u < 0.30:
        return src_a.copy()
    if u < 0.38:
        return Image.blend(src_a, src_m, ease_in_out((u - 0.30) / 0.08))
    if u < 0.64:
        return src_m.copy()
    if u < 0.72:
        return Image.blend(src_m, src_b, ease_in_out((u - 0.64) / 0.08))
    return src_b.copy()


def draw_lines(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int,
    fill,
    opacity: float,
    scale: float = 1.0,
    line_gap: int = 10,
    align: str = "center",  # center | leftish | rightish
    serif: bool = False,
    tracking_boost: bool = False,
    backdrop: bool = False,
) -> None:
    if opacity <= 0.02:
        return
    fnt = font(max(18, int(size * scale)), serif=serif)
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = (sizes[0][1] if sizes else size) + line_gap
    block_h = line_h * len(lines)
    block_w = max((w for w, _ in sizes), default=0) + 8

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if backdrop:
        # Soft plate so yellow/gold lines stay readable on light scalp
        pad_x, pad_y = 26, 14
        d.rounded_rectangle(
            (
                (W - block_w) // 2 - pad_x,
                y - pad_y,
                (W + block_w) // 2 + pad_x,
                y + block_h - line_gap + pad_y,
            ),
            radius=18,
            fill=(0, 0, 0, int(150 * opacity)),
        )
    for i, ln in enumerate(lines):
        tw, th = sizes[i]
        if align == "leftish":
            x = int(W * 0.10)
        elif align == "rightish":
            x = int(W * 0.90 - tw)
        else:
            x = (W - tw) // 2
        yy = y + i * line_h
        # deep multi-pass shadow (readable without boxes)
        for dx, dy, a in (
            (0, 6, int((190 if backdrop else 150) * opacity)),
            (0, 4, int((220 if backdrop else 190) * opacity)),
            (2, 7, int((110 if backdrop else 80) * opacity)),
            (-2, 5, int((100 if backdrop else 70) * opacity)),
        ):
            d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, a))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
        if tracking_boost and i == 0:
            # thin underline accent under first punch line
            uy = yy + th + 10
            pad = 18
            d.rounded_rectangle(
                (x + tw // 2 - 28, uy, x + tw // 2 + 28, uy + 4),
                radius=2,
                fill=(*AMBER, int(200 * opacity)),
            )

    # optional kinetic scale around block center
    if abs(scale - 1.0) > 0.02:
        cx, cy = W // 2, y + block_h // 2
        # crop around text block and scale
        pad = 40
        box = (
            max(0, (W - block_w) // 2 - pad),
            max(0, y - pad),
            min(W, (W + block_w) // 2 + pad),
            min(H, y + block_h + pad),
        )
        # simpler: scale whole layer from center
        sw, sh = int(W * scale), int(H * scale)
        scaled = layer.resize((sw, sh), Image.Resampling.BILINEAR)
        ox = (W - sw) // 2
        oy = int((H - sh) // 2 - (scale - 1.0) * (cy - H / 2) * 0.15)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.paste(scaled, (ox, oy), scaled)
        layer = base

    canvas.paste(layer, (0, 0), layer)


def series_mark(canvas: Image.Image, opacity: float = 1.0) -> None:
    """Thin editorial eyebrow — not a yellow template pill."""
    if opacity < 0.05:
        return
    fnt = font(22)
    text = "האמת על מינוקס  ·  פרק 1"
    tw, th = measure(text, fnt)
    x = (W - tw) // 2
    y = 96
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # soft dark plate behind tiny eyebrow only
    d.rounded_rectangle(
        (x - 18, y - 10, x + tw + 18, y + th + 10),
        radius=14,
        fill=(0, 0, 0, int(110 * opacity)),
    )
    d.text((x, y), text, font=fnt, fill=(*OFF, int(230 * opacity)))
    # gold hairline under
    d.rectangle(
        (x + tw // 2 - 22, y + th + 8, x + tw // 2 + 22, y + th + 10),
        fill=(*GOLD, int(200 * opacity)),
    )
    canvas.paste(layer, (0, 0), layer)


def logo_mark(canvas: Image.Image, logo: Image.Image, opacity: float = 0.38) -> Image.Image:
    if opacity <= 0.02:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((78, 78), Image.Resampling.LANCZOS)
    if mark.mode != "RGBA":
        mark = mark.convert("RGBA")
    a = mark.split()[-1].point(lambda p: int(p * opacity))
    mark.putalpha(a)
    base.paste(mark, (W - 112, H - 148), mark)
    return base.convert("RGB")


def beat_op(t: float, t0: float, t1: float, fade: float = 0.42) -> float:
    if t < t0 or t >= t1:
        return 0.0
    return min(ease_out(min(1.0, (t - t0) / fade)), ease_out(min(1.0, (t1 - t) / (fade * 0.9))))


def plate(im, t, t0, t1, **kb) -> Image.Image:
    g = kb.pop("grade", {})
    wash = kb.pop("wash", 1.0)
    buzz = kb.pop("buzz", 0.0)
    drift = kb.pop("drift", 1.0)
    sweep = kb.pop("sweep", 0.18)
    video: VideoLoop | None = kb.pop("video", None)
    if video is not None:
        # Plate already has living motion — only add clipper buzz shake if needed
        bg = video.at(t)
        if buzz > 0.05:
            bg = apply_shake(bg, min(0.35, buzz * 0.25), t)
    else:
        bg = live_cam(im, t, t0, t1, buzz=buzz, drift=drift, **kb)
    bg = grade(bg, **g)
    bg = bg.filter(ImageFilter.UnsharpMask(radius=1.15, percent=120, threshold=2))
    bg = light_sweep(bg, t, strength=sweep)
    return cinematic_wash(bg, wash)


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a, b, u)


def flash_red(canvas: Image.Image, amount: float) -> Image.Image:
    if amount <= 0.02:
        return canvas
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rectangle((0, 0, W, H), outline=(255, 70, 50, int(55 * amount)), width=16)
    ov = ov.filter(ImageFilter.GaussianBlur(14))
    edge = Image.new("RGBA", (W, H), (40, 0, 0, int(28 * amount)))
    out = Image.alpha_composite(canvas.convert("RGBA"), edge)
    out = Image.alpha_composite(out, ov)
    return out.convert("RGB")


def frame_at(
    i,
    scalp,
    foam,
    clipper,
    product,
    logo,
    loops: dict | None = None,
    fuller: Image.Image | None = None,
    mid: Image.Image | None = None,
    barer: Image.Image | None = None,
) -> Image.Image:
    t = i / FPS
    loops = loops or {}
    # Soft story dissolves — pleasant, not whip-cut
    xfade = 0.38
    cut = 0.28

    # Hard familiar pull: חודש 1 → חודש 6 → אחרי שנה
    die_u = min(1.0, t / max(0.001, S1 - 0.2))
    morph = die_slow(scalp, die_u, fuller=fuller, mid=mid, barer=barer)
    # Tiny living breath on the morph so it doesn't feel frozen
    breath = 1.0 + 0.012 * math.sin(t * 1.5)
    p1 = cover_window(morph, zoom=breath, focus_x=0.50, focus_y=0.32 + 0.01 * math.sin(t * 1.1))
    p1 = cinematic_wash(p1, 0.62)
    p1 = light_sweep(p1, t, strength=0.04)
    # Men's follicle close-up (not women's salon wash) — matches "זקיקים חיים"
    p2 = plate(
        foam, t, S1 - xfade, S2 + cut,
        z0=1.58, z1=1.82, fx0=0.48, fx1=0.54, fy0=0.34, fy1=0.28,
        grade={"contrast": 1.30, "bright": 0.80, "color": 0.96}, wash=0.94,
        drift=0.88, sweep=0.15, video=loops.get("foam"),
    )
    p3 = plate(
        clipper, t, S2, S3 + xfade,
        z0=1.16, z1=1.40, fx0=0.52, fx1=0.44, fy0=0.38, fy1=0.28,
        grade={"contrast": 1.32, "bright": 0.74, "color": 0.96}, wash=1.02,
        buzz=0.28, drift=0.65, sweep=0.08, video=loops.get("clipper"),
    )
    p4 = plate(
        product, t, S3 - xfade, S4 + xfade,
        z0=1.06, z1=1.22, fx0=0.50, fx1=0.46, fy0=0.48, fy1=0.40,
        grade={"contrast": 1.30, "bright": 0.78, "color": 1.05}, wash=1.05,
        drift=0.72, sweep=0.16, video=loops.get("product"),
    )
    p5 = plate(
        scalp, t, S4 - xfade, DUR + 0.1,
        z0=1.44, z1=1.60, fx0=0.44, fx1=0.54, fy0=0.30, fy1=0.34,
        grade={"contrast": 1.32, "bright": 0.84, "color": 0.98}, wash=0.96,
        drift=0.70, sweep=0.09, video=loops.get("scalp"),
    )

    if t < S1:
        u = ease_in_out((t - (S1 - xfade)) / xfade) if t > S1 - xfade else 0.0
        canvas = crossfade(p1, p2, u)
    elif t < S2:
        canvas = p2
    elif t < S3:
        u = ease_in_out((t - S2) / cut) if t < S2 + cut else 1.0
        canvas = crossfade(p2, p3, u)
        pulse = beat_op(t, S2, S3, 0.55)
        canvas = flash_red(canvas, pulse * 0.35)
        canvas = apply_shake(canvas, 0.12 + 0.08 * pulse, t)
    elif t < S4:
        if t < S3 + xfade:
            canvas = crossfade(p3, p4, ease_in_out((t - S3) / xfade))
        elif t > S4 - xfade:
            canvas = crossfade(p4, p5, ease_in_out((t - (S4 - xfade)) / xfade))
        else:
            canvas = p4
    else:
        canvas = p5

    canvas = soft_grain(canvas, i, amount=0.65)
    series_mark(canvas, opacity=0.92 if t > 0.12 else ease_out(t / 0.12))

    # —— kinetic story type ——
    if t < S1:
        # Visual denser→bald first; familiar month beat; then fear line
        o1 = beat_op(t, 0.18, S1, 0.24)
        o2 = beat_op(t, 0.32, S1, 0.24)
        o3 = beat_op(t, 1.35, S1, 0.28)
        sc = pop(min(1.0, max(0.0, (t - 0.25) / 0.38)))
        # Match hard visual stages exactly
        if die_u < 0.34:
            month = "חודש 1"
        elif die_u < 0.68:
            month = "חודש 6"
        else:
            month = "אחרי שנה"
        draw_lines(
            canvas, int(H * 0.34),
            ["השיער מת לאט לאט"],
            size=52, fill=WHITE, opacity=o1, scale=sc, line_gap=12, align="center",
        )
        draw_lines(
            canvas, int(H * 0.46),
            [month],
            size=40, fill=GOLD, opacity=o2, scale=1.0, line_gap=10, align="center",
            backdrop=True,
        )
        draw_lines(
            canvas, int(H * 0.58),
            ["ככה זה נראה כשמחכים"],
            size=40, fill=AMBER, opacity=o3, scale=1.0, line_gap=10, align="center",
            backdrop=True,
        )
    elif t < S2:
        # Fade out before the cut — no abrupt sub-second drop
        o1 = beat_op(t, S1 + 0.05, S2 - 0.15, 0.52)
        o2 = beat_op(t, S1 + 0.75, S2 - 0.15, 0.48)
        sc = pop(min(1.0, (t - S1) / 0.4))
        draw_lines(
            canvas, int(H * 0.34),
            ["מינוקסידיל מעיר רק", "זקיקים שעוד חיים"],
            size=50, fill=WHITE, opacity=o1, scale=sc, line_gap=14, align="center",
        )
        draw_lines(
            canvas, int(H * 0.58),
            ["זקיק מת", "כבר לא מגיב"],
            size=44, fill=OFF, opacity=o2, line_gap=12, align="center",
        )
    elif t < S3:
        o1 = beat_op(t, S2 + 0.05, S3 - 0.15, 0.52)
        o2 = beat_op(t, S2 + 0.75, S3 - 0.15, 0.48)
        sc = pop(min(1.0, (t - S2) / 0.4))
        draw_lines(
            canvas, int(H * 0.34),
            [rtl_end("ברגע שהזקיק מת סופית,")],
            size=42, fill=RED, opacity=o1, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.44),
            [rtl_end("אין דרך חזרה.")],
            size=58, fill=WHITE, opacity=o1, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.60),
            ["כל חודש של דחייה", "סוגר עוד דלת"],
            size=44, fill=AMBER, opacity=o2, line_gap=12, align="center",
            backdrop=True,
        )
    elif t < S4:
        o1 = beat_op(t, S3 + 0.06, S4 - 0.12, 0.5)
        o2 = beat_op(t, S3 + 0.65, S4 - 0.12, 0.48)
        sc = pop(min(1.0, (t - S3) / 0.4))
        draw_lines(
            canvas, int(H * 0.36),
            [CLIFF],
            size=36, fill=GOLD, opacity=o1, scale=sc, line_gap=10, serif=True, align="center",
            backdrop=True,
        )
        draw_lines(
            canvas, int(H * 0.50),
            ["דווקא רגע לפני", "שהתוצאות מתחילות"],
            size=46, fill=WHITE, opacity=o2, line_gap=12, align="center",
        )
        # Soft brand whisper only on product beat — no URL clutter
        draw_lines(
            canvas, int(H * 0.72),
            ["MinoxShop"],
            size=28, fill=GOLD, opacity=o2 * 0.85, line_gap=8, align="center",
            backdrop=True,
        )
    else:
        # Final: ask+poll first, then Ep.2 alone — max 2 blocks at once
        o_ask = beat_op(t, S4, S4 + 1.85, 0.42)
        o_poll = beat_op(t, S4 + 0.22, S4 + 1.85, 0.42)
        o_ep2 = beat_op(t, S4 + 1.75, DUR, 0.4)
        sc = pop(min(1.0, (t - S4) / 0.32))
        draw_lines(
            canvas, int(H * 0.32),
            [rtl_end("איפה זה תופס אותך?")],
            size=50, fill=WHITE, opacity=o_ask, scale=sc, line_gap=10, align="center",
        )
        draw_lines(
            canvas, int(H * 0.44),
            ["1 מפרצים", "2 זקן", "3 נשירה"],
            size=38, fill=GOLD, opacity=o_poll, line_gap=12, align="center",
            backdrop=True,
        )
        draw_lines(
            canvas, int(H * 0.58),
            EP2_END,
            size=36, fill=AMBER, opacity=o_ep2, line_gap=12, align="center",
            backdrop=True,
        )

    # Logo only mid-end — hide in final ~3s (poll/CTA)
    if S3 <= t < S4:
        canvas = logo_mark(canvas, logo, opacity=min(0.36, (t - S3) / 0.8 * 0.36))

    return canvas


def make_audio(path: Path) -> None:
    """Cinematic low tension bed — swells, no metronome."""
    sr = 44100
    n = int(DUR * sr)
    rng = np.random.default_rng(211)
    t = np.arange(n) / sr

    pad = (
        0.011 * np.sin(2 * np.pi * (40 + 0.5 * np.sin(2 * np.pi * 0.035 * t)) * t)
        + 0.008 * np.sin(2 * np.pi * (58 + 0.4 * np.sin(2 * np.pi * 0.05 * t + 1.0)) * t + 0.5)
        + 0.0055 * np.sin(2 * np.pi * 82 * t + 1.3)
        + 0.004 * np.sin(2 * np.pi * 116 * t + 0.7)
        + 0.0028 * np.sin(2 * np.pi * 164 * t + 1.9)
        + 0.0016 * np.sin(2 * np.pi * 246 * t + 0.2)
    )
    # distant fifth/harmony for “music” feel
    harm = 0.003 * np.sin(2 * np.pi * 98 * t + 0.4) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t))
    air = np.convolve(rng.standard_normal(n), np.ones(2400) / 2400, mode="same") * 0.0022
    swell = (
        0.58
        + 0.26 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.04 * t - 0.4))
        + 0.16 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.085 * t + 1.1))
    )
    bed = (pad + harm + air) * swell

    def rise(at: float, amp: float = 0.03, length_s: float = 0.75) -> None:
        i0 = int(at * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = np.sin(np.pi * tt / length_s) ** 1.5
        tone = np.sin(2 * np.pi * (160 + 40 * tt / length_s) * tt)
        bed[i0 : i0 + length] += amp * tone * env

    def impact(at: float) -> None:
        i0 = int(at * sr)
        length = min(int(0.55 * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        sub = np.sin(2 * np.pi * 46 * tt) * np.exp(-3.5 * tt)
        airy = np.sin(2 * np.pi * 720 * tt) * np.exp(-14 * tt) * 0.22
        bed[i0 : i0 + length] += 0.055 * (sub + airy)

    def tension_build(at: float, amp: float = 0.04, length_s: float = 1.35) -> None:
        """Rising tension into warning / Ep.2 — still soft, not a thud."""
        i0 = int(max(0.0, at) * sr)
        length = min(int(length_s * sr), n - i0)
        if length <= 0:
            return
        tt = np.arange(length) / sr
        env = (tt / length_s) ** 1.35
        tone = (
            np.sin(2 * np.pi * (120 + 90 * tt / length_s) * tt)
            + 0.45 * np.sin(2 * np.pi * (180 + 70 * tt / length_s) * tt + 0.4)
        )
        bed[i0 : i0 + length] += amp * tone * env

    rise(0.2, 0.025, 0.9)
    rise(S1, 0.028, 0.7)
    # Build into urgency warning, then impact
    tension_build(S2 - 1.2, amp=0.038, length_s=1.25)
    rise(S2, 0.030, 0.7)
    impact(S2 + 0.1)
    rise(S3, 0.027, 0.7)
    # Build into Ep.2 teaser / final punch
    tension_build(S4 - 1.1, amp=0.042, length_s=1.3)
    rise(S4, 0.030, 0.7)
    impact(S4 + 0.08)

    peak = np.max(np.abs(bed)) + 1e-9
    bed = bed / peak * 0.48
    fi, fo = int(0.22 * sr), int(0.6 * sr)
    bed[:fi] *= np.linspace(0, 1, fi)
    bed[-fo:] *= np.linspace(1, 0, fo)

    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(x * 25500)) for x in np.clip(bed, -1, 1)))


def make_cover_still(
    scalp: Image.Image,
    fuller: Image.Image | None = None,
    mid: Image.Image | None = None,
    barer: Image.Image | None = None,
) -> Image.Image:
    """TikTok cover — curiosity + fear, readable in the middle safe zone."""
    # Hard late-stage crown so the problem hits before the tap
    canvas = die_slow(scalp, 1.0, fuller=fuller, mid=mid, barer=barer)
    canvas = cinematic_wash(canvas, 0.72)
    # Brand as series signal (not only a tiny eyebrow)
    draw_lines(
        canvas, int(H * 0.22),
        ["האמת על מינוקס"],
        size=46, fill=WHITE, opacity=1.0, line_gap=10, align="center",
        backdrop=True,
    )
    draw_lines(
        canvas, int(H * 0.30),
        ["פרק 1"],
        size=34, fill=GOLD, opacity=1.0, line_gap=8, align="center",
        backdrop=True,
    )
    # Scroll-stop hook
    draw_lines(
        canvas, int(H * 0.44),
        ["השיער מת לאט לאט"],
        size=58, fill=WHITE, opacity=1.0, line_gap=12, align="center",
    )
    draw_lines(
        canvas, int(H * 0.56),
        ["ככה זה נראה כשמחכים"],
        size=40, fill=AMBER, opacity=1.0, line_gap=10, align="center",
        backdrop=True,
    )
    # Open loop — reason to tap in
    draw_lines(
        canvas, int(H * 0.68),
        ["רוב האנשים מפספסים את זה"],
        size=34, fill=GOLD, opacity=1.0, line_gap=10, align="center",
        backdrop=True,
    )
    return canvas


def render() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    frames = OUT / "frames"
    if frames.exists():
        shutil.rmtree(frames)
    frames.mkdir()

    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    # Mech plate: men's scalp/follicles (replaces mismatched women's wash)
    foam = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    clipper = Image.open(ASSETS / "clipper_crown.jpg").convert("RGB")
    product = Image.open(ASSETS / "foam_gall.jpg").convert("RGB")
    logo = Image.open(ASSETS / "main-logo.png").convert("RGBA")

    # Prefer real dropped-in clips (assets/live_*.mp4); else bake short live plates
    # from stills — true video-inside-video, not a Ken Burns slideshow.
    plates = OUT / "live_plates"
    plates.mkdir(parents=True, exist_ok=True)
    plate_specs = {
        "scalp": (ASSETS / "scalp.jpg", "drift"),
        "foam": (ASSETS / "scalp.jpg", "orbit"),  # follicle living plate
        "clipper": (ASSETS / "clipper_crown.jpg", "buzz"),
        "product": (ASSETS / "foam_gall.jpg", "orbit"),
    }
    loops: dict[str, VideoLoop] = {}
    print("Building live video plates…")
    for key, (still, mode) in plate_specs.items():
        override = ASSETS / f"live_{key}.mp4"
        dest = plates / f"{key}.mp4"
        if override.exists():
            shutil.copy2(override, dest)
            print(f"  using override {override.name}")
        else:
            build_live_plate(still, dest, seconds=3.5, mode=mode)
            print(f"  baked {dest.name} ({mode})")
        loops[key] = VideoLoop(dest)

    # Precompute 3 hard stages — jumps people recognize instantly
    print("Building denser→mid→bald hook plates…")
    fuller = make_fuller_scalp(scalp)
    mid = make_mid_scalp(scalp)
    barer = make_barer_scalp(scalp)

    print(f"Rendering {N} frames…")
    for i in range(N):
        im = frame_at(
            i, scalp, foam, clipper, product, logo,
            loops=loops, fuller=fuller, mid=mid, barer=barer,
        )
        im.save(frames / f"f_{i:05d}.png")
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)

    audio = OUT / "audio.wav"
    make_audio(audio)

    mp4 = OUT / "MinoxShop_truth_v1_18s.mp4"
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(frames / f"f_%05d.png"),
        "-i", str(audio),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        str(mp4),
    ]
    subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cover = make_cover_still(scalp, fuller=fuller, mid=mid, barer=barer)
    cover_path = OUT / "MinoxShop_truth_v1_COVER.jpg"
    cover.save(cover_path, quality=95, optimize=True)

    ART.mkdir(parents=True, exist_ok=True)
    ship = ROOT / "reels" / "minox-truth-v1"
    for src, name in ((mp4, "MinoxShop_truth_v1_18s.mp4"), (cover_path, "MinoxShop_truth_v1_COVER.jpg")):
        shutil.copy2(src, ship / name)
        shutil.copy2(src, ART / f"DOWNLOAD_{name}")
    shutil.copy2(mp4, ship / "video_1.mp4")
    shutil.copy2(mp4, ART / "DOWNLOAD_video_1.mp4")

    cover.save(ART / "truth_v1_wow_cover.jpg", quality=95)
    for label, sec in (("hook", 1.2), ("mech", 5.8), ("fomo", 7.2), ("cliff", 11.0), ("engage", 13.6)):
        frame_at(
            int(sec * FPS), scalp, foam, clipper, product, logo,
            loops=loops, fuller=fuller, mid=mid, barer=barer,
        ).save(ART / f"truth_v1_hook_{label}.jpg", quality=92)

    for vl in loops.values():
        vl.cleanup()
    shutil.rmtree(frames, ignore_errors=True)
    shutil.rmtree(plates, ignore_errors=True)
    print("Wrote", mp4)
    print("Wrote", cover_path)
    return mp4


if __name__ == "__main__":
    render()
