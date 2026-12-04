#!/usr/bin/env python3
"""YouTube Shorts world-class v3 — «אל תגלח».

Viral pattern: threat interrupt → satisfying foam melt → product flash → open loop.
NO caption boxes. Giant stroked type. Silent+ASMR sound design.
~13.8s · 1080×1920 · 30fps
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 13.8
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "reels" / "yt-world-class-v3" / "assets"
OUT = ROOT / "reels" / "yt-world-class-v3"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")

FONT = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
WHITE = (255, 255, 255)
BLACK = (10, 10, 10)
CAN_BG = (5, 8, 14)


def fnt(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def grade_photo(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.18)
    im = ImageEnhance.Color(im).enhance(0.82)
    arr = np.array(im).astype(np.float32)
    # cool shadows, warm skin
    arr[..., 2] = np.clip(arr[..., 2] * 1.06, 0, 255)
    arr[..., 0] = np.clip(arr[..., 0] * 1.03, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def cover_crop(im: Image.Image, *, zoom: float, fx: float, fy: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * fx)))
    y = int(max(0, min(max_y, max_y * fy)))
    return grade_photo(r.crop((x, y, x + W, y + H)))


def giant_type(
    canvas: Image.Image,
    lines: list[str],
    *,
    size: int,
    y: int,
    stroke: int = 8,
    fill=WHITE,
    slam: float = 1.0,
) -> None:
    """World-class Shorts type: fat letters, outside stroke, NO caption box."""
    if slam <= 0.02:
        return
    scale = 0.78 + 0.22 * min(1.0, slam)  # overshoot already baked by caller
    fs = max(28, int(size * scale))
    font = fnt(fs)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbs = [
        probe.textbbox((0, 0), ln, font=font, direction="rtl", language="he")
        for ln in lines
    ]
    line_h = max(bb[3] - bb[1] for bb in bbs) + max(4, int(fs * 0.08))
    block_h = line_h * len(lines)
    y0 = y - block_h // 2

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        cy = y0 + i * line_h + line_h // 2
        # outside black stroke via thick stroke_width
        d.text(
            (W // 2, cy),
            ln,
            font=font,
            fill=(*fill, 255),
            anchor="mm",
            direction="rtl",
            language="he",
            stroke_width=max(1, int(stroke * scale)),
            stroke_fill=(*BLACK, 255),
        )
    canvas.alpha_composite(layer)


def slam_progress(t: float, t0: float, win: float = 0.10) -> float:
    if t < t0:
        return 0.0
    if t >= t0 + win:
        return 1.0
    u = (t - t0) / win
    # 135% → 100% with slight overshoot feel via ease
    return ease_out(u)


def fit_contain(im: Image.Image, tw: int, th: int) -> Image.Image:
    s = min(tw / im.width, th / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.Resampling.LANCZOS)


def knock_white(im: Image.Image, thresh: float = 230.0) -> Image.Image:
    arr = np.array(im).astype(np.float32)
    whiteness = np.min(arr[..., :3], axis=2)
    fringe = np.clip((whiteness - thresh) / 22.0, 0, 1)
    arr[..., 3] *= 1.0 - fringe * 0.98
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    a = out.split()[-1].filter(ImageFilter.GaussianBlur(0.6))
    out.putalpha(a)
    return out


def foam_melt_frame(dollop: Image.Image, melt: float, land: float) -> Image.Image:
    """Dollop on pure black: land squash + vertical melt + runoff blur."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    melt = max(0.0, min(1.0, melt))
    land = max(0.0, min(1.0, land))

    base = fit_contain(dollop, 780, 780)
    # land scale
    land_s = 0.40 + 0.68 * ease_out(land)
    if land < 1.0:
        # falling: start higher
        fall_y = int(-200 + 820 * ease_out(land))
    else:
        fall_y = 620

    # squash on impact
    squash = 1.0
    if 0.85 <= land < 1.0:
        u = (land - 0.85) / 0.15
        squash = 0.92 + 0.08 * ease_out(u)

    # melt scaleY
    sy = 1.0 - 0.45 * ease_in(melt)
    nw = max(1, int(base.width * land_s))
    nh = max(1, int(base.height * land_s * squash * sy))
    piece = base.resize((nw, nh), Image.Resampling.LANCZOS)

    # runoff layer
    if melt > 0.05:
        run = piece.copy()
        run = run.filter(ImageFilter.GaussianBlur(int(4 + 20 * melt)))
        ra = np.array(run)
        ra[..., 3] = (ra[..., 3].astype(np.float32) * (0.55 * melt)).astype(np.uint8)
        run = Image.fromarray(ra, "RGBA")
        canvas.alpha_composite(run, ((W - run.width) // 2, fall_y + int(40 + 70 * melt)))

    # hero bubble pops (cloned bright dots)
    if melt > 0.25:
        rng = np.random.default_rng(7)
        pops = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pops)
        for _ in range(int(8 + 20 * melt)):
            r = int(rng.integers(6, 22))
            cx = int(W // 2 + rng.integers(-180, 180))
            cy = int(fall_y + nh * 0.35 + rng.integers(-40, int(80 + 100 * melt)))
            a = int(140 + 80 * (1 - melt))
            pd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, a))
        pops = pops.filter(ImageFilter.GaussianBlur(1.2))
        canvas.alpha_composite(pops)

    # bloom on impact
    if 0.88 <= land <= 1.0:
        bloom = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bloom)
        bd.ellipse((W // 2 - 220, fall_y + nh // 2 - 120, W // 2 + 220, fall_y + nh // 2 + 160), fill=(255, 255, 255, 55))
        bloom = bloom.filter(ImageFilter.GaussianBlur(40))
        canvas.alpha_composite(bloom)

    canvas.alpha_composite(piece, ((W - nw) // 2, fall_y))
    # overall foam opacity softens late
    if melt > 0.7:
        a = np.array(canvas)
        fade = 1.0 - 0.35 * ease_in((melt - 0.7) / 0.3)
        # keep black bg opaque
        mask = a[..., 3] > 0
        rgb = a[..., :3].copy()
        # only fade non-black-ish foam pixels roughly by alpha channel
        a[..., 3] = np.where(mask, (a[..., 3].astype(np.float32) * fade).astype(np.uint8), a[..., 3])
        # restore pure black bg
        a[~mask] = (0, 0, 0, 255)
        canvas = Image.fromarray(a, "RGBA")
    return canvas


def build_audio(path: Path, seconds: float) -> None:
    rate = 44100
    n = int(rate * seconds)
    t = np.arange(n, dtype=np.float32) / rate
    sig = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(3)

    def put(start: float, wave: np.ndarray) -> None:
        i0 = int(start * rate)
        i1 = min(n, i0 + len(wave))
        if i1 > i0:
            sig[i0:i1] += wave[: i1 - i0]

    # clipper buzz 0.00–0.50
    buzz_len = int(0.50 * rate)
    bt = np.arange(buzz_len, dtype=np.float32) / rate
    buzz = 0.22 * np.sin(2 * math.pi * 120 * bt)
    buzz += 0.12 * np.sin(2 * math.pi * 240 * bt)
    buzz += 0.05 * rng.normal(0, 1, buzz_len).astype(np.float32)
    # light crush
    buzz = np.tanh(buzz * 2.2) * 0.55
    put(0.0, buzz)

    # sub thump 0.60
    th = np.arange(int(0.08 * rate), dtype=np.float32) / rate
    put(0.60, np.sin(2 * math.pi * 55 * th) * np.exp(-th * 40) * 0.7)

    # wet puff 2.50
    pf = np.arange(int(0.12 * rate), dtype=np.float32) / rate
    put(2.50, rng.normal(0, 1, len(pf)).astype(np.float32) * np.exp(-pf * 25) * 0.35)

    # impact 2.78
    im = np.arange(int(0.09 * rate), dtype=np.float32) / rate
    put(2.78, np.sin(2 * math.pi * 90 * im) * np.exp(-im * 55) * 0.55)

    # fizz bed 3.40–7.40
    i0 = int(3.40 * rate)
    i1 = int(7.40 * rate)
    fizz = rng.normal(0, 1, i1 - i0).astype(np.float32)
    # crude highpass via diff
    fizz = np.diff(fizz, prepend=fizz[:1]) * 0.08
    env = np.linspace(0.2, 1.0, len(fizz)) * np.linspace(1.0, 0.15, len(fizz))
    sig[i0:i1] += fizz * env

    # loud pops 5.30 and 6.70
    for ts in (5.30, 6.70):
        pop = np.arange(int(0.05 * rate), dtype=np.float32) / rate
        put(ts, np.sin(2 * math.pi * 1400 * pop) * np.exp(-pop * 70) * 0.85)

    # cap click 7.60
    ck = np.arange(int(0.04 * rate), dtype=np.float32) / rate
    put(7.60, np.sin(2 * math.pi * 2100 * ck) * np.exp(-ck * 90) * 0.4)

    # air whip 8.15
    wh = np.arange(int(0.25 * rate), dtype=np.float32) / rate
    put(8.15, rng.normal(0, 1, len(wh)).astype(np.float32) * np.exp(-wh * 12) * 0.12)

    # short buzz return 11.90–12.15
    buzz2_len = int(0.25 * rate)
    bt2 = np.arange(buzz2_len, dtype=np.float32) / rate
    buzz2 = 0.22 * np.sin(2 * math.pi * 120 * bt2) + 0.1 * np.sin(2 * math.pi * 240 * bt2)
    buzz2 = np.tanh(buzz2 * 2.0) * 0.5
    put(11.90, buzz2)

    sig = np.clip(sig, -1, 1)
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    clipper = Image.open(ASSETS / "clipper_crown.jpg").convert("RGB")
    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    dollop = knock_white(Image.open(ASSETS / "foam_dollop.png").convert("RGBA"))
    cans = knock_white(Image.open(ASSETS / "members-mark-foam-4cans_cut.png").convert("RGBA"))
    one_can = cans.crop((0, 0, cans.width // 4 + 40, cans.height))  # rough first can
    # better: use full row but crop for one-can beat later via contain

    can_row = fit_contain(cans, 980, 700)
    can_one = fit_contain(cans.crop((cans.width // 8, 0, cans.width // 8 + cans.width // 3, cans.height)), 520, 720)

    for i in range(N):
        t = i / FPS
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))

        # ——— 0.00–0.60 clipper threat ———
        if t < 0.60:
            u = t / 0.60
            zoom = 1.18 - 0.14 * ease_out(min(1.0, t / 0.10))  # 118%→104% in first 0.10 then hold
            if t >= 0.10:
                zoom = 1.04
            bg = cover_crop(clipper, zoom=zoom, fx=0.55, fy=0.22)
            # micro jitter 0.10–0.50
            if 0.10 <= t < 0.50:
                j = int(1.5 * math.sin(t * 62))
                bg = bg.transform(bg.size, Image.AFFINE, (1, 0, j, 0, 1, -j), resample=Image.Resampling.BILINEAR)
            frame = bg.convert("RGBA")
            slam = slam_progress(t, 0.0, 0.10)
            giant_type(frame, ["אל תגלח"], size=150, y=260, slam=max(0.01, slam))

        elif t < 0.70:
            frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))

        # ——— 0.70–2.50 scalp evidence ———
        elif t < 2.50:
            u = min(1.0, (t - 0.70) / 0.40)
            # travel denser→thinner
            fy = 0.18 + 0.22 * ease_out(u)
            bg = cover_crop(scalp, zoom=1.22, fx=0.48, fy=fy if t < 1.10 else 0.40)
            frame = bg.convert("RGBA")
            if t >= 1.10:
                slam = slam_progress(t, 1.10, 0.10)
                giant_type(frame, ["כבר רואים", "עור"], size=120, y=1450, slam=max(0.01, slam))

        elif t < 2.60:
            frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))

        # ——— 2.60–7.60 foam melt ASMR ———
        elif t < 7.60:
            if t < 2.78:
                land = (t - 2.60) / 0.18
                melt = 0.0
            elif t < 4.20:
                land = 1.0
                melt = 0.0
            else:
                land = 1.0
                melt = ease_in((t - 4.20) / 3.0)
            frame = foam_melt_frame(dollop, melt=melt, land=land)
            if 2.78 <= t < 3.40:
                slam = slam_progress(t, 2.78, 0.10)
                giant_type(frame, ["תראה"], size=240, y=280, stroke=0, slam=max(0.01, slam))
            elif 6.80 <= t < 7.60:
                slam = slam_progress(t, 6.80, 0.10)
                giant_type(frame, ["נמס"], size=280, y=280, stroke=0, slam=max(0.01, slam))

        elif t < 7.70:
            frame = Image.new("RGBA", (W, H), (*CAN_BG, 255))

        # ——— 7.70–9.40 cans ———
        elif t < 9.40:
            frame = Image.new("RGBA", (W, H), (*CAN_BG, 255))
            if t < 8.15:
                im = can_one
                x = (W - im.width) // 2
                y = (H - im.height) // 2 - 40
            else:
                # whip to row
                u = min(1.0, (t - 8.15) / 0.25)
                im = can_row
                x = (W - im.width) // 2 + int((1 - ease_out(u)) * 120)
                y = (H - im.height) // 2 - 20
            # contact shadow
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh)
            sd.ellipse((200, y + im.height - 40, 880, y + im.height + 80), fill=(0, 0, 0, 120))
            sh = sh.filter(ImageFilter.GaussianBlur(26))
            frame = Image.alpha_composite(frame, sh)
            frame.alpha_composite(im, (x, y))
            # shine sweep once
            if 8.40 <= t < 9.10:
                u = (t - 8.40) / 0.70
                shine = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sd = ImageDraw.Draw(shine)
                cx = int(-100 + (W + 200) * u)
                sd.polygon([(cx, 400), (cx + 80, 400), (cx + 180, 1500), (cx + 40, 1500)], fill=(255, 255, 255, 28))
                frame = Image.alpha_composite(frame, shine)
            if t >= 8.40:
                slam = slam_progress(t, 8.40, 0.10)
                giant_type(frame, ["מקורי", "מאמריקה"], size=110, y=1580, slam=max(0.01, slam))

        elif t < 9.50:
            # one frame skin flash
            bg = cover_crop(scalp, zoom=1.35, fx=0.5, fy=0.45)
            frame = bg.convert("RGBA")

        # ——— 9.50–11.60 scalp CTA ———
        elif t < 11.60:
            bg = cover_crop(scalp, zoom=1.32, fx=0.50, fy=0.42)
            frame = bg.convert("RGBA")
            if t >= 9.70:
                slam = slam_progress(t, 9.70, 0.10)
                giant_type(frame, ["במקום", "לגלח"], size=150, y=1280, slam=max(0.01, slam))

        elif t < 11.90:
            frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))

        # ——— 11.90–13.80 loop blade ———
        else:
            bg = cover_crop(clipper, zoom=1.10, fx=0.55, fy=0.22)  # 6% tighter than open
            frame = bg.convert("RGBA")
            slam = slam_progress(t, 12.00, 0.10) if t >= 12.00 else 0.0
            if t >= 12.00:
                giant_type(frame, ["עוד לא"], size=170, y=260, slam=max(0.01, slam))

        rgb = frame.convert("RGB")
        rgb.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i in (3, 40, 90, 160, 250, 320, 380):
            rgb.save(ART / f"yt_wc_v3_frame_{i:04d}.jpg", quality=92)

    audio = OUT / "out" / "bed.wav"
    build_audio(audio, DUR)

    mp4 = OUT / "MinoxShop_yt_world_class_v3.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES / "f_%04d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # thumbnail = ~0.24s frame
    cover = Image.open(FRAMES / f"f_{int(0.24 * FPS):04d}.jpg")
    cover_path = OUT / "MinoxShop_yt_world_class_v3_COVER.jpg"
    cover.save(cover_path, quality=93)
    for src, dst in (
        (mp4, ART / "MinoxShop_yt_world_class_v3.mp4"),
        (cover_path, ART / "MinoxShop_yt_world_class_v3_COVER.jpg"),
        (mp4, ART / "DOWNLOAD_yt_world_class_v3.mp4"),
        (cover_path, ART / "DOWNLOAD_yt_world_class_v3_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(dst)], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4), "-c", "copy", str(OUT / "video_1.mp4")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("wrote", mp4, "bytes", mp4.stat().st_size)
    return mp4


if __name__ == "__main__":
    build()
