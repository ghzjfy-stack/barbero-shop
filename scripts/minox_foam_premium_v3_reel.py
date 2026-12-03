#!/usr/bin/env python3
"""MinoxShop — foam premium reel v3.

Direction: cinematic product ad (not patience lecture / not stock hands).
1) Clipper hook  2) רגע  3) foam-on-scalp ritual  4) navy product cinema  5) ₪400 CTA
~15s · 1080×1920 · CRF 17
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
OUT = ROOT / "reels" / "minox-foam-premium-v3"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
WHITE = (252, 250, 245)
GOLD = (255, 210, 88)
NAVY = (10, 20, 38)

HOOK_END = 3.2
STOP_END = 4.4
RITUAL_END = 7.2
PRODUCT_END = 11.4
# 11.4→15 CTA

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


def live_cam(im, t, t0, t1, *, z0, z1, fx0, fx1, fy0, fy1, buzz=0.0) -> Image.Image:
    span = max(0.001, t1 - t0)
    local = max(0.0, t - t0)
    u = ease_in_out(max(0.0, min(1.0, local / span)))
    breath = 0.012 * math.sin(local * 1.7) + 0.006 * math.sin(local * 3.2 + 0.4)
    zoom = z0 + (z1 - z0) * u + breath
    fx = fx0 + (fx1 - fx0) * u + 0.016 * math.sin(local * 1.2 + 0.5)
    fy = fy0 + (fy1 - fy0) * u + 0.012 * math.cos(local * 1.05)
    if buzz > 0.05:
        fx += 0.005 * buzz * math.sin(local * 14)
        fy += 0.004 * buzz * math.cos(local * 12)
        zoom += 0.003 * buzz * abs(math.sin(local * 10))
    return cover_window(im, zoom=max(1.05, zoom), focus_x=max(0.05, min(0.95, fx)), focus_y=max(0.05, min(0.95, fy)))


def grade(im: Image.Image, contrast=1.2, bright=0.9, color=1.0) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=135, threshold=2))


def cinematic_wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for i in range(170):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(115 * strength * (1 - i / 170))))
    for i in range(260):
        d.line([(0, H - 260 + i), (W, H - 260 + i)], fill=(0, 0, 0, int(150 * strength * (i / 260))))
    return Image.alpha_composite(base, wash).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.38) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 5.5 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def navy_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.38) / (H * 0.42)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.35)
    arr = arr + np.array((34, 60, 110), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def light_sweep(im: Image.Image, t: float, strength: float = 0.14) -> Image.Image:
    if strength <= 0.02:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = int((0.18 + 0.64 * ((math.sin(t * 0.7) + 1) * 0.5)) * W)
    for i, a in enumerate((12, 7, 3)):
        pad = 120 + i * 85
        d.ellipse((cx - pad, -160, cx + pad, H + 160), fill=(255, 236, 210, int(a * strength * 4)))
    layer = layer.filter(ImageFilter.GaussianBlur(72))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def metal_glint(im: Image.Image, t: float, amount: float = 0.55) -> Image.Image:
    """Diagonal specular band across product — premium polish."""
    if amount < 0.05:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # band drifts left→right across mid pack
    x0 = int(-200 + ((t * 0.35) % 1.0) * (W + 400))
    for i, a in enumerate((90, 55, 28)):
        w = 38 + i * 28
        pts = [
            (x0 + i * 10, int(H * 0.22)),
            (x0 + w + i * 10, int(H * 0.22)),
            (x0 + w - 80 + i * 10, int(H * 0.72)),
            (x0 - 80 + i * 10, int(H * 0.72)),
        ]
        d.polygon(pts, fill=(255, 250, 235, int(a * amount)))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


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


def fit_pack(im: Image.Image, *, zoom: float = 1.0, margin_x: float = 0.05, margin_y: float = 0.20) -> Image.Image:
    bg = navy_field()
    pack = im.convert("RGBA")
    usable_w = int(W * (1 - 2 * margin_x) / zoom)
    usable_h = int(H * (1 - 2 * margin_y) / zoom)
    scale = min(usable_w / pack.width, usable_h / pack.height)
    nw, nh = max(1, int(pack.width * scale)), max(1, int(pack.height * scale))
    r = pack.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (W - nw) // 2
    y = int(H * 0.30) + (usable_h - nh) // 2
    sh = Image.new("RGBA", (nw + 120, 90), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([12, 18, nw + 90, 72], fill=(0, 0, 0, 175))
    out = bg.convert("RGBA")
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)), (x - 55, y + nh - 28))
    out.alpha_composite(r, (x, y))
    return out.convert("RGB")


def build_scalp_foam(scalp: Image.Image, foam_tex: Image.Image) -> Image.Image:
    base = cover_window(scalp, zoom=1.32, focus_x=0.5, focus_y=0.34).convert("RGBA")
    ft = foam_tex.convert("RGBA")
    fw = int(W * 0.76)
    fh = max(1, int(fw * ft.height / max(1, ft.width)))
    f = ft.resize((fw, fh), Image.Resampling.LANCZOS)
    a = np.asarray(f.split()[-1]).astype(np.float32)
    yy, xx = np.mgrid[0:fh, 0:fw]
    r = np.sqrt(((xx - fw * 0.5) / (fw * 0.48)) ** 2 + ((yy - fh * 0.5) / (fh * 0.48)) ** 2)
    fall = np.clip(1.1 - r, 0, 1) ** 1.35
    a = (a * fall * 0.9).astype(np.uint8)
    f.putalpha(Image.fromarray(a, "L").filter(ImageFilter.GaussianBlur(2)))
    out = base.copy()
    out.alpha_composite(f, ((W - fw) // 2, int(H * 0.28)))
    f2 = f.resize((int(fw * 0.68), int(fh * 0.68)))
    a2 = f2.split()[-1].point(lambda p: int(p * 0.5))
    f2.putalpha(a2)
    out.alpha_composite(f2, (int(W * 0.3), int(H * 0.36)))
    return out.convert("RGB")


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
        pad_x, pad_y = 30, 16
        d.rounded_rectangle(
            ((W - block_w) // 2 - pad_x, y - pad_y, (W + block_w) // 2 + pad_x, y + block_h - line_gap + pad_y),
            18,
            fill=(0, 0, 0, int(168 * opacity)),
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


def apply_logo(canvas, logo, opacity=0.9):
    if opacity < 0.05:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((88, 88), Image.Resampling.LANCZOS)
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * opacity)))
    base.alpha_composite(mark, ((W - mark.size[0]) // 2, 34))
    return base.convert("RGB")


def crossfade(a, b, u):
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a.convert("RGB"), b.convert("RGB"), u)


def frame_at(i, hook, scalp, ritual, cans, logo):
    t = i / FPS
    xfade = 0.34

    p_hook = live_cam(hook, t, 0, HOOK_END + 0.4, z0=1.38, z1=1.58, fx0=0.48, fx1=0.52, fy0=0.38, fy1=0.30, buzz=0.6)
    p_hook = grade(cinematic_wash(p_hook, 0.98), 1.3, 0.8, 0.94)

    p_stop = live_cam(scalp, t, HOOK_END - 0.15, STOP_END + 0.25, z0=1.48, z1=1.64, fx0=0.5, fx1=0.48, fy0=0.34, fy1=0.30)
    p_stop = grade(cinematic_wash(p_stop, 1.05), 1.28, 0.76, 0.9)

    p_ritual = live_cam(ritual, t, STOP_END - 0.1, RITUAL_END + 0.3, z0=1.12, z1=1.24, fx0=0.5, fx1=0.48, fy0=0.36, fy1=0.32)
    p_ritual = grade(cinematic_wash(p_ritual, 0.88), 1.18, 0.9, 0.98)
    p_ritual = light_sweep(p_ritual, t, 0.06)

    pop_u = ease_out(min(1.0, max(0.0, (t - RITUAL_END) / 0.42)))
    pack_zoom = 0.9 + 0.1 * pop_u + 0.012 * math.sin(max(0, t - RITUAL_END) * 1.4)
    p_prod = fit_pack(cans, zoom=pack_zoom)
    p_prod = grade(p_prod, 1.14, 0.98, 1.06)
    p_prod = cinematic_wash(p_prod, 0.5)
    p_prod = light_sweep(p_prod, t, 0.16)
    p_prod = metal_glint(p_prod, t - RITUAL_END, 0.5 * min(1.0, max(0.0, t - RITUAL_END)))

    p_cta = fit_pack(cans, zoom=1.02)
    p_cta = grade(cinematic_wash(p_cta, 0.72), 1.12, 0.96, 1.04)
    p_cta = light_sweep(p_cta, t, 0.1)

    if t < HOOK_END:
        u = ease_in_out((t - (HOOK_END - xfade)) / xfade) if t > HOOK_END - xfade else 0.0
        canvas = crossfade(p_hook, p_stop, u)
    elif t < STOP_END:
        canvas = p_stop
    elif t < RITUAL_END:
        if t < STOP_END + xfade:
            canvas = crossfade(p_stop, p_ritual, ease_in_out((t - STOP_END) / xfade))
        else:
            canvas = p_ritual
    elif t < PRODUCT_END:
        if t < RITUAL_END + xfade:
            canvas = crossfade(p_ritual, p_prod, ease_in_out((t - RITUAL_END) / xfade))
        elif t > PRODUCT_END - xfade:
            canvas = crossfade(p_prod, p_cta, ease_in_out((t - (PRODUCT_END - xfade)) / xfade))
        else:
            canvas = p_prod
    else:
        canvas = p_cta

    canvas = soft_grain(canvas, i, 0.36)

    if t < HOOK_END:
        o = beat_op(t, 0.18, HOOK_END - 0.12, 0.32)
        sc = 0.94 + 0.06 * ease_out(min(1.0, max(0.0, (t - 0.18) / 0.32)))
        draw_lines(canvas, int(H * 0.26), [RLM + "השיער ממשיך להידלדל?"], size=48, fill=WHITE, opacity=o, backdrop=True, scale=sc)
        draw_lines(
            canvas,
            int(H * 0.38),
            ["לגלח ולגמור עם זה?"],
            size=42,
            fill=GOLD,
            opacity=beat_op(t, 1.05, HOOK_END - 0.12, 0.32),
            backdrop=True,
        )
    elif t < STOP_END:
        o = beat_op(t, HOOK_END + 0.04, STOP_END, 0.22)
        sc = 0.88 + 0.12 * ease_out(min(1.0, (t - HOOK_END) / 0.22))
        draw_lines(canvas, int(H * 0.42), ["רגע."], size=128, fill=WHITE, opacity=o, scale=sc, backdrop=True)
    elif t < RITUAL_END:
        o1 = beat_op(t, STOP_END + 0.1, RITUAL_END - 0.12, 0.3)
        o2 = beat_op(t, STOP_END + 0.85, RITUAL_END - 0.12, 0.3)
        draw_lines(canvas, int(H * 0.18), ["קצף על הקרקפת"], size=48, fill=WHITE, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.72), ["פעמיים ביום · בלי טפטופים"], size=36, fill=GOLD, opacity=o2, backdrop=True)
    elif t < PRODUCT_END:
        o1 = beat_op(t, RITUAL_END + 0.12, PRODUCT_END - 0.2, 0.35)
        o2 = beat_op(t, RITUAL_END + 0.7, PRODUCT_END - 0.2, 0.35)
        o3 = beat_op(t, RITUAL_END + 1.8, PRODUCT_END - 0.15, 0.35)
        draw_lines(canvas, int(H * 0.13), ["מינוקסידיל 5% · קצף"], size=44, fill=WHITE, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.21), ["Member's Mark"], size=42, fill=GOLD, opacity=o2, backdrop=True)
        draw_lines(canvas, int(H * 0.78), ["המוצר שאתה רואה כאן"], size=36, fill=WHITE, opacity=o3, backdrop=True)
    else:
        o1 = beat_op(t, PRODUCT_END, DUR, 0.32)
        o2 = beat_op(t, PRODUCT_END + 0.35, DUR, 0.32)
        draw_lines(canvas, int(H * 0.12), ["₪400"], size=96, fill=GOLD, opacity=o1, backdrop=True)
        draw_lines(canvas, int(H * 0.24), ["משלוח עד הבית"], size=40, fill=WHITE, opacity=o2, backdrop=True)
        if o2 > 0.1:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            txt = "להזמנה עכשיו"
            fnt = font(38)
            tw, th, bb = measure(txt, fnt)
            pw, ph = tw + 74, th + 32
            x0, y0 = (W - pw) // 2, int(H * 0.80)
            d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], ph // 2, fill=(*GOLD, int(248 * o2)))
            d.text((x0 + 37 - bb[0], y0 + 16 - bb[1]), txt, font=fnt, fill=(16, 12, 4, int(255 * o2)))
            canvas.paste(layer, (0, 0), layer)

    if t >= STOP_END:
        canvas = apply_logo(canvas, logo, opacity=min(0.92, max(0.0, (t - STOP_END) / 0.45) * 0.92))
    return canvas


def make_cover(hook: Image.Image) -> Image.Image:
    im = live_cam(hook, 0.7, 0, 1, z0=1.42, z1=1.42, fx0=0.5, fx1=0.5, fy0=0.34, fy1=0.34, buzz=0.15)
    im = grade(cinematic_wash(im, 1.0), 1.3, 0.8, 0.94)
    draw_lines(im, int(H * 0.26), [RLM + "השיער ממשיך להידלדל?"], size=46, fill=WHITE, opacity=1.0, backdrop=True)
    draw_lines(im, int(H * 0.38), ["לגלח ולגמור עם זה?"], size=40, fill=GOLD, opacity=1.0, backdrop=True)
    return soft_grain(im, 3, 0.32)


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
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stage() -> dict:
    ASSETS.mkdir(parents=True, exist_ok=True)
    cans = punch_white(Image.open(ASSETS / "members-mark-foam-4cans.jpg").convert("RGB"))
    cans.save(ASSETS / "members-mark-foam-4cans_cut.png")
    scalp = Image.open(ASSETS / "scalp.jpg").convert("RGB")
    foam_tex = Image.open(ASSETS / "foam_texture_cut.png").convert("RGBA")
    ritual = build_scalp_foam(scalp, foam_tex)
    ritual.save(ASSETS / "ritual_scalp_foam.jpg", quality=94)
    return {
        "hook": Image.open(ASSETS / "clipper_hand_hook.jpg").convert("RGB"),
        "scalp": scalp,
        "ritual": ritual,
        "cans": cans,
        "logo": Image.open(ASSETS / "main-logo.png").convert("RGBA"),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    a = stage()
    print(f"foam premium v3 · {N}f @{FPS}", flush=True)
    for i in range(N):
        fr = frame_at(i, a["hook"], a["scalp"], a["ritual"], a["cans"], a["logo"])
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)
        if i in (0, 50, 110, 160, 220, 280, 340, 400):
            fr.save(QA / f"qa_{i:04d}.jpg", quality=93)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"premium_v3_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_foam_premium_v3_15s.mp4"
    cover = OUT / "MinoxShop_foam_premium_v3_COVER.jpg"
    encode(FRAMES, mp4)
    # keep under ~10MB for mobile share while staying sharp
    compact = OUT / "video_1.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(compact),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    make_cover(a["hook"]).save(cover, quality=95, optimize=True)
    shutil.copy2(compact, mp4)
    shutil.copy2(compact, SOCIAL / "minox-foam-premium-v3.mp4")
    shutil.copy2(cover, SOCIAL / "minox-foam-premium-v3-cover.jpg")
    shutil.copy2(compact, ART / "DOWNLOAD_MinoxShop_foam_premium_v3_15s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_foam_premium_v3_COVER.jpg")
    print("Wrote", compact, compact.stat().st_size)
    print("Wrote", cover)


if __name__ == "__main__":
    main()
