#!/usr/bin/env python3
"""YouTube Shorts — phone-doc UGC feel (no AI morph, no Canva cards).

Honest stills + hard cuts. Scalp → clipper thought → foam ritual →
camera-roll before/after → quiet product. ~15.2s · 1080×1920 · 30fps
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 15.2
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-ugc-phone-doc-v1"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (248, 244, 236)
WARM = (255, 236, 210)
INK = (18, 14, 12)

# Beats
COVER_END = 0.35
HOOK_END = 2.15
CLIP_END = 4.70
FOAM_END = 7.40
ROLL_END = 11.60
# → DUR product quiet close


def font(size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(SANS, size)
    except OSError:
        return ImageFont.load_default()


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    scale = max(W / sw, H / sh) * zoom
    nw, nh = max(W, int(sw * scale)), max(H, int(sh * scale))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = int(nw * focus_x), int(nh * focus_y)
    x0 = max(0, min(nw - W, cx - W // 2))
    y0 = max(0, min(nh - H, cy - H // 2))
    return im.crop((x0, y0, x0 + W, y0 + H))


def phone_grade(im: Image.Image, *, warm: float = 0.55, contrast: float = 1.08) -> Image.Image:
    """Slightly imperfect phone look — warm, soft, not clinical CGI."""
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(0.92)
    arr = np.asarray(im).astype(np.float32)
    h, w = arr.shape[:2]
    warm_c = np.array([255, 228, 198], np.float32)
    arr = arr * (1 - 0.12 * warm) + warm_c * (0.12 * warm)
    # Soft vignette
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.45) / (h * 0.62)) ** 2)
    arr *= np.clip(1.08 - 0.38 * r, 0.55, 1.0)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.22) -> Image.Image:
    rng = np.random.default_rng(seed)
    h, w = im.size[1], im.size[0]
    noise = rng.normal(0, 8.5 * amount, (h, w, 1)).astype(np.float32)
    arr = np.asarray(im).astype(np.float32) + noise
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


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
    shake: float = 0.06,
) -> Image.Image:
    u = 0.0 if t1 <= t0 else ease_in_out(max(0.0, min(1.0, (t - t0) / (t1 - t0))))
    local = max(0.0, t - t0)
    z = z0 + (z1 - z0) * u
    fx = fx0 + (fx1 - fx0) * u + shake * 0.004 * math.sin(local * 9.5)
    fy = fy0 + (fy1 - fy0) * u + shake * 0.003 * math.cos(local * 7.2)
    return cover_window(im, zoom=z, focus_x=fx, focus_y=fy)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_caption(
    canvas: Image.Image,
    lines: list[str],
    *,
    y: int,
    size: int,
    opacity: float = 1.0,
    fill: tuple = BONE,
) -> None:
    if opacity < 0.05:
        return
    fnt = font(size)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    gap = 10
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = max(th for _, th, _ in sizes) + gap
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        # Soft readable shadow — not yellow scream banner
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, int(190 * opacity)))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    canvas.paste(layer, (0, 0), layer)


def text_op(t: float, t_in: float, t_hold: float, t_out: float) -> float:
    if t < t_in or t >= t_out:
        return 0.0
    a = ease_out(min(1.0, (t - t_in) / 0.22))
    if t > t_hold:
        a = min(a, ease_out(min(1.0, (t_out - t) / 0.22)))
    return a


def camera_roll_plate(photo: Image.Image, *, label: str, t: float, seed: int) -> Image.Image:
    """Photo as if opened from camera roll — inset, not full-bleed CGI morph."""
    bg = Image.new("RGB", (W, H), (12, 11, 10))
    # subtle phone wallpaper noise
    bg = soft_grain(bg, seed, 0.12)
    # photo with margin
    pad = 56
    inner_w, inner_h = W - pad * 2, H - pad * 2 - 120
    ph = cover_window(photo, zoom=1.08, focus_x=0.5, focus_y=0.36)
    ph = ph.resize((inner_w, inner_h), Image.Resampling.LANCZOS)
    ph = phone_grade(ph, warm=0.4, contrast=1.05)
    # soft round feel via slight edge darken
    mask = Image.new("L", (inner_w, inner_h), 255)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, inner_w - 1, inner_h - 1], radius=28, fill=255)
    card = Image.new("RGBA", (inner_w, inner_h), (0, 0, 0, 0))
    card.paste(ph, (0, 0))
    card.putalpha(mask)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [pad + 8, pad + 88, pad + inner_w + 8, pad + 88 + inner_h],
        radius=28,
        fill=(0, 0, 0, 110),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    out = bg.convert("RGBA")
    out.alpha_composite(shadow)
    out.alpha_composite(card, (pad, pad + 80))
    out = out.convert("RGB")
    # tiny date-ish caption
    draw_caption(out, [label], y=pad + 18, size=34, opacity=0.9, fill=(220, 214, 204))
    # micro drift
    drift = int(4 * math.sin(t * 2.1))
    if drift:
        shifted = Image.new("RGB", (W, H), (12, 11, 10))
        shifted.paste(out, (drift, 0))
        out = shifted
    return soft_grain(out, seed, 0.16)


def product_close(men: Image.Image, t: float) -> Image.Image:
    """Warm shelf close — not navy Canva cards."""
    # Warm bathroom/wood field
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (28, 22, 18)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.15 - np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.42) / (H * 0.5)) ** 2), 0, 1)
    arr += np.array((70, 48, 28), np.float32) * spot[..., None] ** 1.2
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    kit = men.convert("RGB")
    # Fit product large, centered
    kw, kh = 820, 820
    k = Image.new("RGB", (kw, kh), (245, 242, 238))
    # contain kit
    sw, sh = kit.size
    sc = min((kw - 80) / sw, (kh - 80) / sh)
    nw, nh = max(1, int(sw * sc)), max(1, int(sh * sc))
    kit_r = kit.resize((nw, nh), Image.Resampling.LANCZOS)
    k.paste(kit_r, ((kw - nw) // 2, (kh - nh) // 2))
    # rounded card
    mask = Image.new("L", (kw, kh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, kw - 1, kh - 1], radius=36, fill=255)
    card = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
    card.paste(k, (0, 0))
    card.putalpha(mask)

    canvas = base.convert("RGBA")
    # breathing scale
    pulse = 1.0 + 0.012 * math.sin(t * 2.4)
    cw, ch = int(kw * pulse), int(kh * pulse)
    card_s = card.resize((cw, ch), Image.Resampling.LANCZOS)
    ox, oy = (W - cw) // 2, int(H * 0.28) - (ch - kh) // 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([ox + 10, oy + 16, ox + cw + 10, oy + ch + 16], radius=36, fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(card_s, (ox, oy))
    return soft_grain(phone_grade(canvas.convert("RGB"), warm=0.7, contrast=1.04), int(t * 30), 0.14)


def make_cover(scalp: Image.Image) -> Image.Image:
    im = phone_grade(cover_window(scalp, zoom=1.55, focus_x=0.5, focus_y=0.42), warm=0.5, contrast=1.12)
    im = soft_grain(im, 3, 0.2)
    draw_caption(im, ["רואה את זה?"], y=210, size=58, opacity=1.0)
    return im


def write_audio(path: Path) -> None:
    """Near-silent room tone — user adds trending sound on YouTube."""
    sr = 44100
    n = int(sr * DUR)
    rng = np.random.default_rng(7)
    # Very quiet brown-ish noise
    noise = rng.normal(0, 1, n).astype(np.float32)
    # simple 1-pole lowpass
    out = np.zeros(n, dtype=np.float32)
    a = 0.02
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.018
    # tiny soft whoosh on cuts
    for beat, amp in ((HOOK_END, 0.04), (CLIP_END, 0.035), (FOAM_END, 0.03), (ROLL_END, 0.03)):
        idx = int(beat * sr)
        span = int(0.08 * sr)
        if idx + span < n:
            env = np.linspace(0, amp, span // 2)
            env = np.concatenate([env, env[::-1]])[:span]
            whoosh = rng.normal(0, 1, span).astype(np.float32)
            for i in range(1, span):
                whoosh[i] = whoosh[i - 1] * 0.85 + whoosh[i] * 0.15
            out[idx : idx + span] += whoosh * env
    out = np.clip(out, -0.4, 0.4)
    pcm = (out * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def encode(frames_dir: Path, audio: Path, mp4: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%05d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            str(mp4),
        ],
        check=True,
        capture_output=True,
    )


def frame_at(
    i: int,
    scalp: Image.Image,
    clipper: Image.Image,
    foam_on: Image.Image,
    before: Image.Image,
    after: Image.Image,
    men: Image.Image,
) -> Image.Image:
    t = i / FPS

    # Cover hold for YouTube frame-pick (baked in)
    if t < COVER_END:
        return make_cover(scalp)

    if t < HOOK_END:
        im = live_cam(scalp, t, COVER_END, HOOK_END, z0=1.35, z1=1.55, fx0=0.5, fx1=0.48, fy0=0.44, fy1=0.40, shake=0.1)
        im = phone_grade(im, warm=0.45, contrast=1.1)
        im = soft_grain(im, i, 0.22)
        op = text_op(t, COVER_END + 0.08, HOOK_END - 0.25, HOOK_END)
        draw_caption(im, ["רואה את זה?"], y=220, size=56, opacity=op)
        return im

    if t < CLIP_END:
        im = live_cam(clipper, t, HOOK_END, CLIP_END, z0=1.12, z1=1.22, fx0=0.52, fx1=0.5, fy0=0.38, fy1=0.34, shake=0.08)
        im = phone_grade(im, warm=0.35, contrast=1.12)
        im = soft_grain(im, i, 0.2)
        # soft cut blend from scalp
        if t < HOOK_END + 0.18:
            u = ease_out((t - HOOK_END) / 0.18)
            prev = phone_grade(cover_window(scalp, zoom=1.55, focus_x=0.48, focus_y=0.40), warm=0.45, contrast=1.1)
            im = Image.blend(prev, im, u)
        op = text_op(t, HOOK_END + 0.12, CLIP_END - 0.35, CLIP_END)
        draw_caption(im, ["חשבתי לגלח", "ולגמור עם זה"], y=240, size=50, opacity=op)
        return im

    if t < FOAM_END:
        im = live_cam(foam_on, t, CLIP_END, FOAM_END, z0=1.15, z1=1.28, fx0=0.5, fx1=0.5, fy0=0.40, fy1=0.36, shake=0.07)
        im = phone_grade(im, warm=0.55, contrast=1.06)
        im = soft_grain(im, i, 0.18)
        if t < CLIP_END + 0.16:
            u = ease_out((t - CLIP_END) / 0.16)
            prev = phone_grade(cover_window(clipper, zoom=1.22, focus_x=0.5, focus_y=0.34), warm=0.35, contrast=1.12)
            im = Image.blend(prev, im, u)
        op = text_op(t, CLIP_END + 0.15, FOAM_END - 0.3, FOAM_END)
        draw_caption(im, ["קצף מקורי מארה״ב"], y=200, size=44, opacity=op)
        return im

    if t < ROLL_END:
        # Camera-roll hard cut — no morph
        local = t - FOAM_END
        show_after = local >= 1.85
        photo = after if show_after else before
        label = "אחרי · מהטלפון" if show_after else "לפני · מהטלפון"
        im = camera_roll_plate(photo, label=label, t=t, seed=i)
        # wipe flash at switch
        if 1.78 < local < 1.95:
            u = ease_in_out((local - 1.78) / 0.17)
            a = camera_roll_plate(after, label="אחרי · מהטלפון", t=t, seed=i + 3)
            im = Image.blend(im, a, u)
        op = text_op(t, FOAM_END + 0.1, ROLL_END - 0.35, ROLL_END)
        draw_caption(im, ["אחרי כמה חודשים"], y=H - 200, size=42, opacity=op * 0.95)
        return im

    # Quiet product close
    im = product_close(men, t)
    if t < ROLL_END + 0.25:
        u = ease_out((t - ROLL_END) / 0.25)
        prev = camera_roll_plate(after, label="אחרי · מהטלפון", t=ROLL_END, seed=900)
        im = Image.blend(prev, im, u)
    op = text_op(t, ROLL_END + 0.2, DUR - 0.45, DUR)
    draw_caption(im, ["הקישור בתגובה", "עד הבית"], y=H - 280, size=44, opacity=op)
    return im


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    scalp = Image.open(ASSETS / "scalp.jpg")
    clipper = Image.open(ASSETS / "clipper_crown.jpg")
    foam_on = Image.open(ASSETS / "foam_on.jpg")
    before = Image.open(ASSETS / "before.jpg")
    after = Image.open(ASSETS / "after.jpg")
    men = Image.open(ASSETS / "rogaine-foam-men.png")

    print(f"yt ugc phone-doc v1 · {N}f @{FPS} · dur={DUR}s", flush=True)
    for i in range(N):
        frame = frame_at(i, scalp, clipper, foam_on, before, after, men)
        frame.save(FRAMES / f"f_{i:05d}.jpg", quality=93, optimize=True)
        if i % 60 == 0:
            print(f"  frame {i}/{N}", flush=True)

    audio = OUT / "out" / "bed.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    write_audio(audio)

    mp4 = OUT / "MinoxShop_yt_ugc_phone_doc_v1.mp4"
    encode(FRAMES, audio, mp4)

    compact = OUT / "video_1.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(compact),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(["cp", str(compact), str(mp4)], check=True)

    cover = make_cover(scalp)
    cover_path = OUT / "MinoxShop_yt_ugc_phone_doc_v1_COVER.jpg"
    cover.save(cover_path, quality=93, optimize=True)

    for src, name in (
        (mp4, "DOWNLOAD_yt_ugc_phone_doc_v1.mp4"),
        (mp4, "MinoxShop_yt_ugc_phone_doc_v1.mp4"),
        (cover_path, "DOWNLOAD_yt_ugc_phone_doc_v1_COVER.jpg"),
        (cover_path, "MinoxShop_yt_ugc_phone_doc_v1_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)

    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-ugc-phone-doc-v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-ugc-phone-doc-v1-cover.jpg")], check=True)

    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB)", flush=True)


if __name__ == "__main__":
    main()
