#!/usr/bin/env python3
"""MinoxShop — clipper → foam product reel v1.

~14s · 1080×1920 · clear story:
1) clipper hook  2) רגע  3) foam cans  4) price + CTA
Professional product video — not scrubber, not lecture.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 14.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-clipper-foam-v1"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
QA = OUT / "out" / "qa"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

FONT_B = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/croscore/Arimo-Regular.ttf"

WHITE = (252, 250, 245)
GOLD = (255, 210, 88)
NAVY = (10, 20, 38)
INK = (16, 18, 24)

# Beat map — one idea each
HOOK_END = 3.4
STOP_END = 4.6
PRODUCT_END = 10.2
# 10.2→14 CTA — no salon-wash plate (wrong story for men's foam)

RLM = "\u200f"


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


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
) -> Image.Image:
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


def grade(im: Image.Image, contrast: float = 1.2, bright: float = 0.9, color: float = 1.0) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=2))


def cinematic_wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for i in range(160):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(110 * strength * (1 - i / 160))))
    for i in range(240):
        d.line([(0, H - 240 + i), (W, H - 240 + i)], fill=(0, 0, 0, int(140 * strength * (i / 240))))
    return Image.alpha_composite(base, wash).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.45) -> Image.Image:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 6 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def navy_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.38) / (H * 0.42)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.35)
    arr = arr + np.array((30, 55, 100), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def fit_pack(im: Image.Image, *, zoom: float = 1.0, margin_x: float = 0.06, margin_y: float = 0.22) -> Image.Image:
    """im should already be RGBA cutout (pre-punched once)."""
    bg = navy_field()
    pack = im.convert("RGBA")
    usable_w = int(W * (1 - 2 * margin_x) / zoom)
    usable_h = int(H * (1 - 2 * margin_y) / zoom)
    scale = min(usable_w / pack.width, usable_h / pack.height)
    nw, nh = max(1, int(pack.width * scale)), max(1, int(pack.height * scale))
    r = pack.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (W - nw) // 2
    y = int(H * 0.30) + (usable_h - nh) // 2
    sh = Image.new("RGBA", (nw + 100, 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([10, 15, nw + 80, 65], fill=(0, 0, 0, 160))
    out = bg.convert("RGBA")
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)), (x - 50, y + nh - 24))
    out.alpha_composite(r, (x, y))
    return out.convert("RGB")


def beat_op(t: float, t0: float, t1: float, fade: float = 0.35) -> float:
    if t < t0 or t >= t1:
        return 0.0
    return min(ease_out(min(1.0, (t - t0) / fade)), ease_out(min(1.0, (t1 - t) / (fade * 0.85))))


def draw_lines(
    canvas: Image.Image,
    y: int,
    lines: list[str],
    *,
    size: int,
    fill: tuple,
    opacity: float,
    backdrop: bool = False,
    scale: float = 1.0,
) -> None:
    if opacity < 0.05:
        return
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_gap = 12
    line_h = max(th for _, th, _ in sizes) + line_gap
    block_h = line_h * len(lines)
    block_w = max((w for w, _, _ in sizes), default=0)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if backdrop:
        pad_x, pad_y = 28, 16
        d.rounded_rectangle(
            ((W - block_w) // 2 - pad_x, y - pad_y, (W + block_w) // 2 + pad_x, y + block_h - line_gap + pad_y),
            18,
            fill=(0, 0, 0, int(160 * opacity)),
        )
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        for dx, dy, a in ((0, 5, int(160 * opacity)), (0, 3, int(200 * opacity))):
            d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, a))
        d.text((x, yy), ln, font=fnt, fill=(*fill, int(255 * opacity)))
    if abs(scale - 1.0) > 0.02:
        sw, sh = int(W * scale), int(H * scale)
        scaled = layer.resize((sw, sh), Image.Resampling.BILINEAR)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.paste(scaled, ((W - sw) // 2, (H - sh) // 2), scaled)
        layer = base
    canvas.paste(layer, (0, 0), layer)


def apply_logo(canvas: Image.Image, logo: Image.Image, opacity: float = 0.9) -> Image.Image:
    if opacity < 0.05:
        return canvas
    base = canvas.convert("RGBA")
    mark = logo.copy()
    mark.thumbnail((84, 84), Image.Resampling.LANCZOS)
    mark.putalpha(mark.split()[-1].point(lambda a: int(a * opacity)))
    base.alpha_composite(mark, ((W - mark.size[0]) // 2, 36))
    return base.convert("RGB")


def crossfade(a: Image.Image, b: Image.Image, u: float) -> Image.Image:
    u = max(0.0, min(1.0, u))
    if u <= 0.01:
        return a
    if u >= 0.99:
        return b
    return Image.blend(a.convert("RGB"), b.convert("RGB"), u)


def punch_white(im: Image.Image, thresh: int = 235) -> Image.Image:
    """Flood-remove studio white so cans float on navy without a white card."""
    from collections import deque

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
    # expand a bit to kill fringe
    mask = Image.fromarray((visited.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(5))
    mask = mask.filter(ImageFilter.GaussianBlur(1.4))
    m = np.asarray(mask).astype(np.float32) / 255.0
    arr[:, :, 3] = (arr[:, :, 3].astype(np.float32) * (1.0 - m)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def frame_at(
    i: int,
    hook: Image.Image,
    scalp: Image.Image,
    cans: Image.Image,
    logo: Image.Image,
) -> Image.Image:
    t = i / FPS
    xfade = 0.35

    p_hook = live_cam(hook, t, 0, HOOK_END + 0.4, z0=1.35, z1=1.55, fx0=0.48, fx1=0.52, fy0=0.38, fy1=0.30, buzz=0.55)
    p_hook = grade(p_hook, contrast=1.28, bright=0.82, color=0.95)
    p_hook = cinematic_wash(p_hook, 0.95)

    p_stop = live_cam(scalp, t, HOOK_END - 0.2, STOP_END + 0.3, z0=1.45, z1=1.62, fx0=0.5, fx1=0.48, fy0=0.34, fy1=0.30)
    p_stop = grade(p_stop, contrast=1.25, bright=0.78, color=0.92)
    p_stop = cinematic_wash(p_stop, 1.0)

    pop_u = ease_out(min(1.0, max(0.0, (t - STOP_END) / 0.45)))
    pack_zoom = 0.92 + 0.08 * pop_u + 0.015 * math.sin(max(0, t - STOP_END) * 1.5)
    p_prod = fit_pack(cans, zoom=pack_zoom, margin_x=0.05, margin_y=0.20)
    p_prod = grade(p_prod, contrast=1.15, bright=0.98, color=1.05)
    p_prod = cinematic_wash(p_prod, 0.55)

    p_cta = fit_pack(cans, zoom=1.02, margin_x=0.06, margin_y=0.22)
    p_cta = grade(p_cta, contrast=1.12, bright=0.96, color=1.04)
    p_cta = cinematic_wash(p_cta, 0.75)

    if t < HOOK_END:
        u = ease_in_out((t - (HOOK_END - xfade)) / xfade) if t > HOOK_END - xfade else 0.0
        canvas = crossfade(p_hook, p_stop, u)
    elif t < STOP_END:
        canvas = p_stop
    elif t < PRODUCT_END:
        if t < STOP_END + xfade:
            canvas = crossfade(p_stop, p_prod, ease_in_out((t - STOP_END) / xfade))
        elif t > PRODUCT_END - xfade:
            canvas = crossfade(p_prod, p_cta, ease_in_out((t - (PRODUCT_END - xfade)) / xfade))
        else:
            canvas = p_prod
    else:
        canvas = p_cta

    canvas = soft_grain(canvas, i, 0.4)

    # —— copy: max 2 lines per beat ——
    if t < HOOK_END:
        o = beat_op(t, 0.2, HOOK_END - 0.15, 0.35)
        sc = 0.94 + 0.06 * ease_out(min(1.0, max(0.0, (t - 0.2) / 0.35)))
        draw_lines(
            canvas,
            int(H * 0.28),
            [RLM + "השיער ממשיך להידלדל?"],
            size=48,
            fill=WHITE,
            opacity=o,
            backdrop=True,
            scale=sc,
        )
        draw_lines(
            canvas,
            int(H * 0.40),
            ["לגלח ולגמור עם זה?"],
            size=42,
            fill=GOLD,
            opacity=beat_op(t, 1.1, HOOK_END - 0.15, 0.35),
            backdrop=True,
        )
    elif t < STOP_END:
        o = beat_op(t, HOOK_END + 0.05, STOP_END, 0.25)
        sc = 0.9 + 0.1 * ease_out(min(1.0, (t - HOOK_END) / 0.25))
        draw_lines(canvas, int(H * 0.42), ["רגע."], size=120, fill=WHITE, opacity=o, scale=sc, backdrop=True)
    elif t < PRODUCT_END:
        o1 = beat_op(t, STOP_END + 0.1, PRODUCT_END - 0.2, 0.4)
        o2 = beat_op(t, STOP_END + 0.75, PRODUCT_END - 0.2, 0.4)
        o3 = beat_op(t, STOP_END + 2.2, PRODUCT_END - 0.15, 0.4)
        draw_lines(
            canvas,
            int(H * 0.14),
            ["מינוקסידיל 5% · קצף"],
            size=44,
            fill=WHITE,
            opacity=o1,
            backdrop=True,
        )
        draw_lines(
            canvas,
            int(H * 0.22),
            ["Member's Mark"],
            size=40,
            fill=GOLD,
            opacity=o2,
            backdrop=True,
        )
        draw_lines(
            canvas,
            int(H * 0.78),
            ["קצף נוח · בלי טפטופים"],
            size=36,
            fill=WHITE,
            opacity=o3,
            backdrop=True,
        )
    else:
        o1 = beat_op(t, PRODUCT_END, DUR, 0.35)
        o2 = beat_op(t, PRODUCT_END + 0.4, DUR, 0.35)
        draw_lines(canvas, int(H * 0.12), ["₪400"], size=96, fill=GOLD, opacity=o1, backdrop=True)
        draw_lines(
            canvas,
            int(H * 0.24),
            ["משלוח עד הבית"],
            size=40,
            fill=WHITE,
            opacity=o2,
            backdrop=True,
        )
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

    # logo only on product/CTA — keep hook clean
    if t >= STOP_END:
        canvas = apply_logo(canvas, logo, opacity=min(0.92, (t - STOP_END) / 0.5 * 0.92))

    return canvas


def make_cover(hook: Image.Image) -> Image.Image:
    im = live_cam(hook, 0.8, 0, 1, z0=1.4, z1=1.4, fx0=0.5, fx1=0.5, fy0=0.34, fy1=0.34, buzz=0.2)
    im = grade(im, contrast=1.3, bright=0.8, color=0.95)
    im = cinematic_wash(im, 1.0)
    draw_lines(im, int(H * 0.26), [RLM + "השיער ממשיך להידלדל?"], size=46, fill=WHITE, opacity=1.0, backdrop=True)
    draw_lines(im, int(H * 0.38), ["לגלח ולגמור עם זה?"], size=40, fill=GOLD, opacity=1.0, backdrop=True)
    return soft_grain(im, 3, 0.35)


def encode(frames_dir: Path, out_mp4: Path) -> None:
    wav = frames_dir.parent / "silence.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        n = int(44100 * DUR)
        # soft click-free silence
        w.writeframes(b"\x00\x00" * n * 2)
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


def stage_assets() -> dict[str, Image.Image]:
    ASSETS.mkdir(parents=True, exist_ok=True)
    mapping = {
        "clipper_hand_hook.jpg": ROOT / "reels/members-mark-liquid-v9/assets/clipper_hand_hook.jpg",
        "scalp.jpg": ROOT / "reels/minox-truth-v1/assets/scalp.jpg",
        "main-logo.png": Path("/tmp/minox-mp/main-logo.png"),
        "members-mark-foam-4cans.jpg": Path("/tmp/minox-mp/product-gallery/members-mark-foam-4cans.jpg"),
    }
    # fallbacks
    if not mapping["main-logo.png"].exists():
        mapping["main-logo.png"] = ROOT / "reels/minox-truth-v1/assets/main-logo.png"
    for name, src in mapping.items():
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, ASSETS / name)

    return {
        "hook": Image.open(ASSETS / "clipper_hand_hook.jpg").convert("RGB"),
        "scalp": Image.open(ASSETS / "scalp.jpg").convert("RGB"),
        "cans": punch_white(Image.open(ASSETS / "members-mark-foam-4cans.jpg").convert("RGB")),
        "logo": Image.open(ASSETS / "main-logo.png").convert("RGBA"),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)

    a = stage_assets()
    print(f"clipper→foam v1 · {N}f @{FPS}")
    for i in range(N):
        fr = frame_at(i, a["hook"], a["scalp"], a["cans"], a["logo"])
        fr.save(FRAMES / f"f_{i:04d}.jpg", quality=94, optimize=True)
        if i % 60 == 0:
            print(f"  {i}/{N}", flush=True)
        if i in (0, 30, 90, 120, 180, 240, 300, 380):
            fr.save(QA / f"qa_{i:04d}.jpg", quality=93)
            shutil.copy2(QA / f"qa_{i:04d}.jpg", ART / f"clipfoam_qa_{i:04d}.jpg")

    mp4 = OUT / "MinoxShop_clipper_foam_v1_14s.mp4"
    cover = OUT / "MinoxShop_clipper_foam_v1_COVER.jpg"
    encode(FRAMES, mp4)
    make_cover(a["hook"]).save(cover, quality=95, optimize=True)
    shutil.copy2(mp4, OUT / "video_1.mp4")
    shutil.copy2(mp4, SOCIAL / "minox-clipper-foam-v1.mp4")
    shutil.copy2(cover, SOCIAL / "minox-clipper-foam-v1-cover.jpg")
    shutil.copy2(mp4, ART / "DOWNLOAD_MinoxShop_clipper_foam_v1_14s.mp4")
    shutil.copy2(cover, ART / "DOWNLOAD_MinoxShop_clipper_foam_v1_COVER.jpg")
    print("Wrote", mp4)
    print("Wrote", cover)


if __name__ == "__main__":
    main()
