#!/usr/bin/env python3
"""MinoxShop — foam patience reel v2.

Story:
  foam on hands → massage into scalp → month 1–2 no change → don't quit
  → month 3+ fills → CTA on the apply shot (not a static product hero)
~15s · 1080×1920
"""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 15.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-foam-patience-v2"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
WHITE = (252, 250, 245)
GOLD = (255, 210, 88)
AMBER = (255, 176, 64)
NAVY = (10, 20, 38)
RED = (255, 96, 96)

# Beats
HANDS_END = 2.2
APPLY_END = 4.4
M1_END = 6.0
M2_END = 7.6
HOLD_END = 9.2
FILL_END = 12.0
# 12→15 apply CTA

RLM = "\u200f"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def measure(text: str, fnt: ImageFont.ImageFont) -> tuple[int, int, tuple]:
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def cover_window(im: Image.Image, *, zoom: float, focus_x: float, focus_y: float) -> Image.Image:
    zoom = max(1.0, zoom)
    scale = max(W / im.width, H / im.height) * zoom
    nw, nh = max(W + 2, int(im.width * scale)), max(H + 2, int(im.height * scale))
    r = im.resize((nw, nh), Image.Resampling.LANCZOS)
    max_x, max_y = nw - W, nh - H
    x = int(max(0, min(max_x, max_x * focus_x)))
    y = int(max(0, min(max_y, max_y * focus_y)))
    return r.crop((x, y, x + W, y + H))


def live_cam(im, t, t0, t1, *, z0, z1, fx0, fx1, fy0, fy1) -> Image.Image:
    span = max(0.001, t1 - t0)
    local = max(0.0, t - t0)
    u = ease_in_out(max(0.0, min(1.0, local / span)))
    breath = 0.012 * math.sin(local * 1.6)
    zoom = z0 + (z1 - z0) * u + breath
    fx = fx0 + (fx1 - fx0) * u + 0.014 * math.sin(local * 1.15)
    fy = fy0 + (fy1 - fy0) * u + 0.01 * math.cos(local * 1.05)
    return cover_window(im, zoom=max(1.05, zoom), focus_x=max(0.05, min(0.95, fx)), focus_y=max(0.05, min(0.95, fy)))


def grade(im: Image.Image, contrast=1.2, bright=0.9, color=1.0) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=2))


def wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i in range(150):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(120 * strength * (1 - i / 150))))
    for i in range(260):
        d.line([(0, H - 260 + i), (W, H - 260 + i)], fill=(0, 0, 0, int(150 * strength * (i / 260))))
    return Image.alpha_composite(base, ov).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.4) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 6 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def punch_white(im: Image.Image, thresh: int = 235) -> Image.Image:
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).copy()
    h, w = arr.shape[:2]
    rgb = arr[:, :, :3].astype(np.int16)
    is_white = (rgb.min(axis=2) >= thresh) & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 18)
    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for y, x in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1), (0, w // 2), (h - 1, w // 2)):
        if is_white[y, x]:
            q.append((y, x))
            visited[y, x] = True
    while q:
        y, x = q.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_white[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    mask = Image.fromarray((visited.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(5))
    mask = mask.filter(ImageFilter.GaussianBlur(1.4))
    m = np.asarray(mask).astype(np.float32) / 255.0
    arr[:, :, 3] = (arr[:, :, 3].astype(np.float32) * (1.0 - m)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def prep_plates(before_raw: Image.Image, after_raw: Image.Image) -> tuple[Image.Image, Image.Image]:
    before = before_raw.convert("RGB").filter(ImageFilter.GaussianBlur(0.4))
    after = after_raw.convert("RGB").filter(ImageFilter.GaussianBlur(0.4))
    before = before.filter(ImageFilter.UnsharpMask(radius=1.5, percent=145, threshold=2))
    after = after.filter(ImageFilter.UnsharpMask(radius=1.5, percent=160, threshold=2))
    before = ImageEnhance.Contrast(before).enhance(1.12)
    before = ImageEnhance.Brightness(before).enhance(0.96)
    after = ImageEnhance.Contrast(after).enhance(1.22)
    after = ImageEnhance.Color(after).enhance(1.06)
    after = ImageEnhance.Brightness(after).enhance(0.94)
    return before, after


def build_scalp_foam(before: Image.Image, foam_tex: Image.Image) -> Image.Image:
    """Male crown with real foam texture massaged into thinning area."""
    base = cover_window(before, zoom=1.28, focus_x=0.5, focus_y=0.34).convert("RGBA")
    ft = foam_tex.convert("RGBA")
    fw = int(W * 0.78)
    fh = max(1, int(fw * ft.height / max(1, ft.width)))
    f = ft.resize((fw, fh), Image.Resampling.LANCZOS)
    a = np.asarray(f.split()[-1]).astype(np.float32)
    yy, xx = np.mgrid[0:fh, 0:fw]
    cy, cx = fh * 0.5, fw * 0.5
    r = np.sqrt(((xx - cx) / (fw * 0.48)) ** 2 + ((yy - cy) / (fh * 0.48)) ** 2)
    fall = np.clip(1.1 - r, 0, 1) ** 1.4
    a = (a * fall * 0.92).astype(np.uint8)
    f.putalpha(Image.fromarray(a, "L").filter(ImageFilter.GaussianBlur(2)))
    out = base.copy()
    out.alpha_composite(f, ((W - fw) // 2, int(H * 0.28)))
    f2 = f.resize((int(fw * 0.7), int(fh * 0.7)))
    a2 = f2.split()[-1].point(lambda p: int(p * 0.55))
    f2.putalpha(a2)
    out.alpha_composite(f2, (int(W * 0.28), int(H * 0.36)))
    return out.convert("RGB")


def ba_blend(before: Image.Image, after: Image.Image, progress: float, t: float) -> Image.Image:
    zoom = 1.12 + 0.04 * progress + 0.01 * math.sin(t * 1.4)
    b = cover_window(before, zoom=zoom, focus_x=0.5, focus_y=0.4).convert("RGBA")
    a = cover_window(after, zoom=zoom * 0.995, focus_x=0.5, focus_y=0.4).convert("RGBA")
    px = int(progress * W)
    feather = 42
    xs = np.arange(W, dtype=np.float32)
    mask_1d = np.clip((px + feather - xs) / (2.0 * feather), 0.0, 1.0)
    mask = Image.fromarray(np.tile(mask_1d * 255, (H, 1)).astype(np.uint8), "L")
    plane = b.copy()
    plane.paste(a, (0, 0), mask)
    if progress > 0.05:
        d = ImageDraw.Draw(plane)
        hx = max(3, min(W - 3, px))
        d.line([(hx, 140), (hx, H - 160)], fill=(255, 255, 255, 230), width=4)
        kr = 34
        cy = int(H * 0.45)
        d.ellipse([hx - kr, cy - kr, hx + kr, cy + kr], fill=(255, 255, 255, 255), outline=(*GOLD, 255), width=4)
    return wash(plane.convert("RGB"), 0.9)


def beat_op(t: float, t0: float, t1: float, fade: float = 0.35) -> float:
    if t < t0 or t >= t1:
        return 0.0
    return min(ease_out(min(1.0, (t - t0) / fade)), ease_out(min(1.0, (t1 - t) / (fade * 0.85))))


def draw_lines(canvas, y, lines, *, size, fill, opacity, backdrop=False, scale=1.0):
    if opacity < 0.05:
        return
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_gap = 12
    line_h = max(th for _, th, _ in sizes) + line_gap
    block_w = max((w for w, _, _ in sizes), default=0)
    block_h = line_h * len(lines)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if backdrop:
        pad_x, pad_y = 28, 16
        d.rounded_rectangle(
            ((W - block_w) // 2 - pad_x, y - pad_y, (W + block_w) // 2 + pad_x, y + block_h - line_gap + pad_y),
            18,
            fill=(0, 0, 0, int(165 * opacity)),
        )
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, int(170 * opacity)))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    if abs(scale - 1.0) > 0.02:
        sw, sh = int(W * scale), int(H * scale)
        scaled = layer.resize((sw, sh), Image.Resampling.BILINEAR)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.paste(scaled, ((W - sw) // 2, (H - sh) // 2), scaled)
        layer = base
    canvas.paste(layer, (0, 0), layer)


def month_chip(canvas, label: str, y: int, opacity: float, hot: bool = False):
    if opacity < 0.05:
        return
    fnt = font(44)
    tw, th, bb = measure(label, fnt)
    pad_x, pad_y = 26, 14
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x0 = (W - bw) // 2
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bg = (*GOLD, int(240 * opacity)) if hot else (0, 0, 0, int(180 * opacity))
    fg = (16, 12, 4, int(255 * opacity)) if hot else (*WHITE, int(255 * opacity))
    d.rounded_rectangle([x0, y, x0 + bw, y + bh], 20, fill=bg)
    d.text((x0 + pad_x - bb[0], y + pad_y - bb[1]), label, font=fnt, fill=fg)
    canvas.paste(layer, (0, 0), layer)


def apply_logo(canvas, logo, opacity=0.9):
    if opacity < 0.05:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((84, 84), Image.Resampling.LANCZOS)
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * opacity)))
    base.alpha_composite(mark, ((W - mark.size[0]) // 2, 36))
    return base.convert("RGB")


def crossfade(a, b, u):
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a.convert("RGB"), b.convert("RGB"), u)


def single_can(cans_rgba: Image.Image) -> Image.Image:
    w, h = cans_rgba.size
    return cans_rgba.crop((0, 0, int(w * 0.28), h))


def badge_can(canvas, can: Image.Image, opacity: float, t: float):
    """Small floating can — product whisper, not the hero."""
    if opacity < 0.05:
        return
    c = can.copy()
    c.thumbnail((220, 340), Image.Resampling.LANCZOS)
    bob = int(8 * math.sin(t * 2.1))
    ox = W - 250
    oy = 160 + bob
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = c.split()[-1].point(lambda p: int(p * opacity * 0.95))
    c.putalpha(a)
    layer.alpha_composite(c, (ox, oy))
    canvas.paste(layer, (0, 0), layer)


def frame_at(i, before, after, hands_plate, scalp_foam, logo, can1):
    t = i / FPS
    xfade = 0.32

    p_hands = live_cam(hands_plate, t, 0, HANDS_END + 0.4, z0=1.08, z1=1.18, fx0=0.5, fx1=0.48, fy0=0.45, fy1=0.42)
    p_hands = grade(p_hands, 1.18, 0.96, 1.05)
    p_hands = wash(p_hands, 0.7)

    # foam being worked into male scalp — the beat user asked for
    pulse = 0.01 * math.sin(t * 3.0)
    p_apply = live_cam(
        scalp_foam,
        t,
        HANDS_END - 0.2,
        APPLY_END + 0.4,
        z0=1.1 + pulse,
        z1=1.22,
        fx0=0.5,
        fx1=0.48,
        fy0=0.36,
        fy1=0.32,
    )
    p_apply = grade(p_apply, 1.16, 0.9, 0.96)
    p_apply = wash(p_apply, 0.85)

    p_m1 = live_cam(before, t, APPLY_END - 0.2, M1_END + 0.3, z0=1.18, z1=1.28, fx0=0.5, fx1=0.52, fy0=0.4, fy1=0.36)
    p_m1 = grade(wash(p_m1, 0.95), 1.2, 0.86, 0.94)
    p_m2 = live_cam(before, t, M1_END - 0.2, M2_END + 0.3, z0=1.22, z1=1.32, fx0=0.48, fx1=0.5, fy0=0.38, fy1=0.34)
    p_m2 = grade(wash(p_m2, 1.0), 1.22, 0.84, 0.92)

    p_hold = live_cam(before, t, M2_END - 0.1, HOLD_END + 0.2, z0=1.25, z1=1.3, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.36)
    p_hold = grade(wash(p_hold, 1.05), 1.18, 0.82, 0.9)

    if t < HOLD_END:
        fill_u = 0.0
    else:
        fill_u = ease_in_out(min(1.0, (t - HOLD_END) / max(0.001, FILL_END - HOLD_END - 0.3)))
    p_fill = grade(ba_blend(before, after, fill_u, t), 1.15, 0.92, 1.02)

    # CTA stays on the apply-to-scalp visual
    p_cta = live_cam(scalp_foam, t, FILL_END - 0.2, DUR + 0.2, z0=1.14, z1=1.2, fx0=0.5, fx1=0.5, fy0=0.34, fy1=0.32)
    p_cta = grade(wash(p_cta, 0.95), 1.14, 0.9, 0.98)

    if t < HANDS_END:
        u = ease_in_out((t - (HANDS_END - xfade)) / xfade) if t > HANDS_END - xfade else 0.0
        canvas = crossfade(p_hands, p_apply, u)
    elif t < APPLY_END:
        canvas = p_apply
    elif t < M1_END:
        u = ease_in_out((t - APPLY_END) / xfade) if t < APPLY_END + xfade else 1.0
        canvas = crossfade(p_apply, p_m1, u)
    elif t < M2_END:
        u = ease_in_out((t - M1_END) / xfade) if t < M1_END + xfade else 1.0
        canvas = crossfade(p_m1, p_m2, u)
    elif t < HOLD_END:
        u = ease_in_out((t - M2_END) / xfade) if t < M2_END + xfade else 1.0
        canvas = crossfade(p_m2, p_hold, u)
    elif t < FILL_END:
        if t < HOLD_END + xfade:
            canvas = crossfade(p_hold, p_fill, ease_in_out((t - HOLD_END) / xfade))
        else:
            canvas = p_fill
    else:
        if t < FILL_END + xfade:
            canvas = crossfade(p_fill, p_cta, ease_in_out((t - FILL_END) / xfade))
        else:
            canvas = p_cta

    canvas = soft_grain(canvas, i, 0.38)

    # —— copy ——
    if t < HANDS_END:
        o = beat_op(t, 0.12, HANDS_END - 0.08, 0.28)
        draw_lines(canvas, int(H * 0.18), ["שמים קצף על היד…"], size=48, fill=WHITE, opacity=o, backdrop=True)
    elif t < APPLY_END:
        o = beat_op(t, HANDS_END, APPLY_END - 0.08, 0.28)
        draw_lines(canvas, int(H * 0.18), ["מססים על הראש"], size=50, fill=WHITE, opacity=o, backdrop=True)
        draw_lines(
            canvas,
            int(H * 0.72),
            ["ואז מחכים"],
            size=40,
            fill=GOLD,
            opacity=beat_op(t, HANDS_END + 0.7, APPLY_END - 0.08, 0.3),
            backdrop=True,
        )
    elif t < M1_END:
        o = beat_op(t, APPLY_END, M1_END - 0.08, 0.28)
        month_chip(canvas, "חודש 1", int(H * 0.22), o)
        draw_lines(
            canvas,
            int(H * 0.68),
            ["עדיין לא רואים שיפור"],
            size=42,
            fill=AMBER,
            opacity=beat_op(t, APPLY_END + 0.35, M1_END - 0.08, 0.3),
            backdrop=True,
        )
    elif t < M2_END:
        o = beat_op(t, M1_END, M2_END - 0.08, 0.28)
        month_chip(canvas, "חודש 2", int(H * 0.22), o)
        draw_lines(
            canvas,
            int(H * 0.66),
            [RLM + "עדיין כלום?"],
            size=48,
            fill=RED,
            opacity=beat_op(t, M1_END + 0.3, M2_END - 0.08, 0.3),
            backdrop=True,
        )
    elif t < HOLD_END:
        o = beat_op(t, M2_END, HOLD_END - 0.1, 0.3)
        sc = 0.94 + 0.06 * ease_out(min(1.0, (t - M2_END) / 0.3))
        draw_lines(
            canvas,
            int(H * 0.30),
            ["בדיוק כאן", "לא מתייאשים"],
            size=52,
            fill=WHITE,
            opacity=o,
            backdrop=True,
            scale=sc,
        )
        draw_lines(
            canvas,
            int(H * 0.58),
            ["לחכות לחודש 3 ומעלה"],
            size=38,
            fill=GOLD,
            opacity=beat_op(t, M2_END + 0.55, HOLD_END - 0.1, 0.3),
            backdrop=True,
        )
    elif t < FILL_END:
        o = beat_op(t, HOLD_END + 0.1, FILL_END - 0.15, 0.3)
        month_chip(canvas, "חודש 3+", int(H * 0.18), o, hot=True)
        draw_lines(
            canvas,
            int(H * 0.70),
            ["הופ — השיער מתמלא"],
            size=46,
            fill=GOLD,
            opacity=beat_op(t, HOLD_END + 0.8, FILL_END - 0.1, 0.35),
            backdrop=True,
        )
    else:
        o1 = beat_op(t, FILL_END, DUR, 0.3)
        o2 = beat_op(t, FILL_END + 0.35, DUR, 0.3)
        draw_lines(canvas, int(H * 0.14), ["₪400"], size=88, fill=GOLD, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.26), ["Member's Mark · קצף"], size=34, fill=WHITE, opacity=o2, backdrop=True)
        badge_can(canvas, can1, o2, t)
        if o2 > 0.1:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            txt = "להזמנה עכשיו"
            fnt = font(38)
            tw, th, bb = measure(txt, fnt)
            pw, ph = tw + 70, th + 30
            x0, y0 = (W - pw) // 2, int(H * 0.80)
            d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], ph // 2, fill=(*GOLD, int(245 * o2)))
            d.text((x0 + 35 - bb[0], y0 + 15 - bb[1]), txt, font=fnt, fill=(16, 12, 4, int(255 * o2)))
            canvas.paste(layer, (0, 0), layer)

    if t >= FILL_END - 0.2:
        canvas = apply_logo(canvas, logo, opacity=min(0.92, max(0.0, (t - (FILL_END - 0.2)) / 0.5) * 0.92))
    return canvas


def make_cover(scalp_foam: Image.Image):
    im = cover_window(scalp_foam, zoom=1.15, focus_x=0.5, focus_y=0.34)
    im = grade(im, 1.18, 0.9, 0.98)
    im = wash(im, 0.9)
    draw_lines(im, int(H * 0.16), ["מססים קצף…"], size=48, fill=WHITE, opacity=1.0, backdrop=True)
    draw_lines(im, int(H * 0.72), ["חודש 3+ — השיער מתמלא"], size=40, fill=GOLD, opacity=1.0, backdrop=True)
    return soft_grain(im, 5, 0.3)


def encode(frames_dir: Path, out_mp4: Path) -> None:
    wav = frames_dir.parent / "silence.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * DUR) * 2)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f_%04d.jpg"),
            "-i", str(wav),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
            "-c:a", "aac", "-b:a", "96k",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stage() -> dict:
    ASSETS.mkdir(parents=True, exist_ok=True)
    before, after = prep_plates(
        Image.open(ASSETS / "ba-before.jpg"),
        Image.open(ASSETS / "ba-after.jpg"),
    )
    cans = punch_white(Image.open(ASSETS / "members-mark-foam-4cans.jpg").convert("RGB"))
    cans.save(ASSETS / "members-mark-foam-4cans_cut.png")
    foam_tex = Image.open(ASSETS / "foam_texture_cut.png").convert("RGBA")
    scalp_foam = build_scalp_foam(before, foam_tex)
    scalp_foam.save(ASSETS / "scalp_foam_plate.jpg", quality=94)
    hands = Image.open(ASSETS / "foam_on_hands.jpg").convert("RGB")
    return {
        "before": before,
        "after": after,
        "hands": hands,
        "scalp_foam": scalp_foam,
        "can1": single_can(cans),
        "logo": Image.open(ASSETS / "main-logo.png").convert("RGBA"),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    a = stage()
    print(f"foam patience v2 · {N}f @{FPS}", flush=True)
    for i in range(N):
        fr = frame_at(i, a["before"], a["after"], a["hands"], a["scalp_foam"], a["logo"], a["can1"])
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=93, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)
        if i in (0, 40, 80, 120, 160, 220, 280, 360, 420):
            fr.save(QA / f"qa_{i:04d}.jpg", quality=92)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"patience_v2_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_foam_patience_v2_15s.mp4"
    cover = OUT / "MinoxShop_foam_patience_v2_COVER.jpg"
    encode(FRAMES, mp4)
    compact = OUT / "video_1.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(compact),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    make_cover(a["scalp_foam"]).save(cover, quality=95, optimize=True)
    shutil.copy2(compact, mp4)
    shutil.copy2(compact, SOCIAL / "minox-foam-patience-v2.mp4")
    shutil.copy2(cover, SOCIAL / "minox-foam-patience-v2-cover.jpg")
    shutil.copy2(compact, ART / "DOWNLOAD_MinoxShop_foam_patience_v2_15s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_foam_patience_v2_COVER.jpg")
    print("Wrote", compact, "size", compact.stat().st_size)
    print("Wrote", cover)


if __name__ == "__main__":
    main()
