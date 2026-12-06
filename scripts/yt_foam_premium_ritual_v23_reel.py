#!/usr/bin/env python3
"""YouTube Shorts v23 — PREMIUM FOAM RITUAL (anti-amateur).

Opposite of phone-doc flash: slow cinema, dark grade, beautiful foam melt,
elegant type, soft BA dissolve (NO scrubber UI), clean pack offer.
Human VO. Steal melt-v10 + truth-pro craft.
~28s · 1080×1920 · 30fps · HQ
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 28.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-foam-premium-ritual-v23"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"
EXPORTS = ROOT / "exports"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
# Noto Serif Hebrew has no ASCII '?'; keep Hebrew captions on Arimo.
SERIF = SANS
BONE = (244, 240, 232)
GOLD = (214, 178, 98)
YELLOW = (255, 214, 40)
NAVY = (10, 16, 28)
INK = (12, 10, 8)

# VO-synced premium beats
HOOK_END = 1.55
ALONE_END = 3.60
FOAM_LAND = 5.05   # hold thick dollop through foam VO
MELT_END = 6.90
WEEKS_END = 12.20   # soft BA dissolve (no UI)
FOUR_END = 14.00
HOLD_END = 14.00


def font(size: int, *, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = SERIF if serif and Path(SERIF).exists() else SANS
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.truetype(SANS, size)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def hi_res(im: Image.Image, min_edge: int = 2160) -> Image.Image:
    """Upscale small plates once so gentle zooms stay sharp."""
    im = im.convert("RGB") if im.mode != "RGBA" else im
    sw, sh = im.size
    edge = max(sw, sh)
    if edge >= min_edge:
        return im
    s = min_edge / edge
    return im.resize((int(sw * s), int(sh * s)), Image.Resampling.LANCZOS)


def cover(im: Image.Image, *, zoom: float, fx: float, fy: float) -> Image.Image:
    base = im.convert("RGB")
    sw, sh = base.size
    # Cap zoom so we never request more than ~1.35× beyond cover
    zoom = min(1.35, max(1.02, zoom))
    scale = max(W / sw, H / sh) * zoom
    nw, nh = max(W + 2, int(sw * scale)), max(H + 2, int(sh * scale))
    r = base.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int(max(0, min(nw - W, (nw - W) * fx)))
    y = int(max(0, min(nh - H, (nh - H) * fy)))
    return r.crop((x, y, x + W, y + H))


def live(im, t, t0, t1, *, z0, z1, fx0, fx1, fy0, fy1, shake=0.0) -> Image.Image:
    u = 0.0 if t1 <= t0 else ease_in_out(max(0.0, min(1.0, (t - t0) / (t1 - t0))))
    local = max(0.0, t - t0)
    z = z0 + (z1 - z0) * u + 0.004 * math.sin(local * 1.35)
    fx = fx0 + (fx1 - fx0) * u + 0.004 * shake * math.sin(local * 1.7)
    fy = fy0 + (fy1 - fy0) * u + 0.003 * shake * math.cos(local * 1.5)
    return cover(im, zoom=z, fx=max(0.08, min(0.92, fx)), fy=max(0.08, min(0.92, fy)))


def grade(im: Image.Image, contrast=1.18, bright=0.92, color=0.96) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = ImageEnhance.Color(im).enhance(color)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=130, threshold=2))


def cinematic_wash(im: Image.Image, strength: float = 1.0) -> Image.Image:
    base = im.convert("RGBA")
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(wash)
    for i in range(180):
        d.line([(0, i), (W, i)], fill=(0, 0, 0, int(130 * strength * (1 - i / 180))))
    for i in range(300):
        d.line([(0, H - 300 + i), (W, H - 300 + i)], fill=(0, 0, 0, int(165 * strength * (i / 300))))
    return Image.alpha_composite(base, wash).convert("RGB")


def soft_grain(im: Image.Image, seed: int, amount: float = 0.22) -> Image.Image:
    rng = np.random.default_rng(seed % 9973)
    noise = rng.normal(0, 4.8 * amount, (H, W, 1)).astype(np.float32)
    arr = np.asarray(im.convert("RGB")).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8), "RGB")


def navy_field() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = NAVY
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.36) / (H * 0.42)) ** 2)
    spot = (np.clip(1.05 - r, 0, 1)[..., None] ** 1.35)
    arr = arr + np.array((28, 48, 92), np.float32) * spot
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def light_sweep(im: Image.Image, t: float, strength: float = 0.12) -> Image.Image:
    if strength <= 0.02:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = int((0.2 + 0.6 * ((math.sin(t * 0.7) + 1) * 0.5)) * W)
    for i, a in enumerate((10, 6, 3)):
        pad = 130 + i * 90
        d.ellipse((cx - pad, -160, cx + pad, H + 160), fill=(255, 236, 210, int(a * strength * 4)))
    layer = layer.filter(ImageFilter.GaussianBlur(78))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def metal_glint(im: Image.Image, t: float, amount: float = 0.5) -> Image.Image:
    if amount < 0.05:
        return im
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0 = int(-200 + ((t * 0.45) % 1.0) * (W + 400))
    for i, a in enumerate((80, 48, 24)):
        bw = 36 + i * 26
        pts = [
            (x0 + i * 10, int(H * 0.2)),
            (x0 + bw + i * 10, int(H * 0.2)),
            (x0 + bw - 80 + i * 10, int(H * 0.75)),
            (x0 - 80 + i * 10, int(H * 0.75)),
        ]
        d.polygon(pts, fill=(255, 250, 235, int(a * amount)))
    layer = layer.filter(ImageFilter.GaussianBlur(16))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def foam_layer(foam_tex: Image.Image, underlay: Image.Image, *, melt: float, land: float = 1.0) -> Image.Image:
    melt = max(0.0, min(1.0, melt))
    land = max(0.0, min(1.0, land))
    m = ease_in_out(melt)
    ft = foam_tex.convert("RGBA")
    tw = int(W * (0.46 + 0.14 * m))
    aspect = (ft.height / max(1, ft.width)) * (1.0 - 0.78 * m)
    fh = max(8, int(tw * aspect))
    f = ft.resize((tw, fh), Image.Resampling.LANCZOS)
    if m > 0.08:
        f = f.filter(ImageFilter.GaussianBlur(0.35 + 5.2 * ((m - 0.08) / 0.92) ** 1.15))
    fa = np.asarray(f).astype(np.float32)
    opacity = land * (0.98 * (1.0 - ease_in(m) * 0.55) * (1.0 - ease_in(max(0.0, (m - 0.55) / 0.45)) * 0.92))
    ox = (W - tw) // 2
    oy = int(H * 0.31) + int(62 * m) - int(10 * (1 - land))
    crop = np.asarray(underlay.convert("RGB").crop((ox, oy, ox + tw, oy + fh))).astype(np.float32)
    hair = crop.mean(axis=2)
    if m < 0.18:
        nest = np.ones_like(hair, dtype=np.float32)
    else:
        nest_u = ease_in_out((m - 0.18) / 0.82)
        nest = np.clip((hair - 28) / 105.0, 0.42, 1.0) ** (0.35 + 1.05 * nest_u)
    yy, xx = np.mgrid[0:fh, 0:tw]
    if m < 0.12:
        fall = np.ones((fh, tw), dtype=np.float32)
    else:
        fall = np.clip(
            1.1 - np.sqrt(((xx - tw * 0.5) / (tw * 0.52)) ** 2 + ((yy - fh * 0.55) / (max(1, fh) * 0.6)) ** 2),
            0, 1,
        ) ** (0.85 + 1.15 * m)
    fa[:, :, 3] = np.clip(fa[:, :, 3] * fall * opacity * nest, 0, 255)
    if m > 0.2:
        wet = ease_in_out((m - 0.2) / 0.8)
        wet_c = np.array([205, 212, 220], np.float32)
        fa[:, :, :3] = fa[:, :, :3] * (1 - 0.38 * wet) + wet_c * (0.38 * wet)
    f = Image.fromarray(fa.astype(np.uint8), "RGBA")
    if land < 0.99:
        pop = 0.55 + 0.45 * ease_out(land)
        f = f.resize((max(1, int(f.width * pop)), max(1, int(f.height * pop))), Image.Resampling.LANCZOS)
        ox = (W - f.width) // 2
        oy = int(H * 0.31) + int(62 * m) - int(10 * (1 - land))
    # Soft photographic edge — never hard cutout
    edge = f.split()[-1].filter(ImageFilter.GaussianBlur(2.4 + 4.2 * m))
    f.putalpha(edge)
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shade).ellipse(
        [ox + 20, oy + f.height - 14, ox + f.width - 20, oy + f.height + 8],
        fill=(28, 16, 10, int(36 * (1 - 0.85 * m) * land)),
    )
    shade = shade.filter(ImageFilter.GaussianBlur(20))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(shade)
    canvas.alpha_composite(f, (ox, oy))
    return canvas


def wet_sheen(base: Image.Image, melt: float) -> Image.Image:
    if melt < 0.12:
        return base
    strength = min(1.0, ease_in_out((melt - 0.12) / 0.6)) * 0.78
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = int(W * 0.5), int(H * 0.38)
    for i, a in enumerate((68, 38, 16)):
        rx, ry = 125 + i * 42, 74 + i * 28
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(16, 24, 34, int(a * strength)))
    d.ellipse([cx - 38, cy - 34, cx + 50, cy + 6], fill=(255, 255, 255, int(26 * strength)))
    layer = layer.filter(ImageFilter.GaussianBlur(24))
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def elegant_type(canvas: Image.Image, lines: list[str], *, y: int, size: int, fill=BONE, serif: bool = True, opacity: float = 1.0) -> None:
    """Minimal premium captions — soft legibility veil, no slap boxes."""
    if opacity < 0.03:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size, serif=serif)
    gap = int(size * 0.28)
    # measure block
    widths, heights = [], []
    for ln in lines:
        tw, th, _ = measure(ln, fnt)
        widths.append(tw)
        heights.append(th)
    block_h = sum(heights) + gap * (len(lines) - 1)
    block_w = max(widths) if widths else 0
    # soft dark veil behind type for contrast on hair
    pad_x, pad_y = 48, 28
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    vd.rounded_rectangle(
        [W // 2 - block_w // 2 - pad_x, y - pad_y, W // 2 + block_w // 2 + pad_x, y + block_h + pad_y],
        18,
        fill=(6, 8, 14, int(150 * opacity)),
    )
    veil = veil.filter(ImageFilter.GaussianBlur(10))
    layer = Image.alpha_composite(veil, layer)
    d = ImageDraw.Draw(layer)
    cy = y
    for ln, th in zip(lines, heights):
        tw, _, bb = measure(ln, fnt)
        x = (W - tw) // 2 - bb[0]
        for ox, oy in ((0, 2), (0, 3), (1, 2)):
            d.text((x + ox, cy - bb[1] + oy), ln, font=fnt, fill=(0, 0, 0, int(170 * opacity)), language="he")
        d.text((x, cy - bb[1]), ln, font=fnt, fill=(*fill, int(255 * opacity)), language="he")
        cy += th + gap
    composited = Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")
    canvas.paste(composited)


def text_op(t: float, tin: float, thold: float, tout: float) -> float:
    if t < tin or t > tout:
        return 0.0
    if t < tin + 0.18:
        return ease_out((t - tin) / 0.18)
    if t > thold:
        return max(0.0, 1.0 - ease_out((t - thold) / max(0.001, tout - thold)))
    return 1.0


def knock_white(im: Image.Image, thresh: int = 238) -> Image.Image:
    """Soft-key near-white studio backdrop so packs float on navy."""
    rgba = im.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32)
    rgb = arr[:, :, :3]
    # near-white + low chroma
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    chroma = mx - mn
    whiteness = (mx - 200) / max(1, 255 - 200)
    mask = np.clip(whiteness, 0, 1) * np.clip(1.0 - chroma / 28.0, 0, 1)
    mask = np.where(mx >= thresh, mask, mask * 0.15)
    alpha = arr[:, :, 3] * (1.0 - mask)
    # soften matte edge
    a_img = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.2))
    arr[:, :, 3] = np.asarray(a_img).astype(np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def frame_at(
    i: int,
    scalp: Image.Image,
    before: Image.Image,
    after: Image.Image,
    foam_tex: Image.Image,
    foam_photo: Image.Image,
    ritual: Image.Image | None,
    foam_on: Image.Image | None,
    foam_hands: Image.Image | None,
    men: Image.Image,
    women: Image.Image,
) -> Image.Image:
    t = i / FPS

    # 0) Black elegant open (first ~0.35s of hook)
    if t < 0.35:
        im = Image.new("RGB", (W, H), (6, 8, 14))
        elegant_type(im, ["רואה את הקרקפת"], y=int(H * 0.42), size=56, fill=BONE, serif=False)
        return soft_grain(im, i, 0.12)

    # 1) Scalp cinema — gentle push only
    if t < HOOK_END:
        cam = live(scalp, t, 0.35, HOOK_END, z0=1.08, z1=1.18, fx0=0.5, fx1=0.5, fy0=0.4, fy1=0.36, shake=0.04)
        cam = grade(cinematic_wash(cam, 0.95), 1.22, 0.88, 0.92)
        cam = soft_grain(cam, i, 0.18)
        elegant_type(cam, ["רואה את הקרקפת"], y=150, size=50, fill=BONE, serif=False)
        return cam

    # 2) Alone — darker push
    if t < ALONE_END:
        cam = live(before, t, HOOK_END, ALONE_END, z0=1.1, z1=1.22, fx0=0.5, fx1=0.48, fy0=0.36, fy1=0.32, shake=0.05)
        cam = grade(cinematic_wash(cam, 1.1), 1.28, 0.8, 0.88)
        cam = soft_grain(cam, i, 0.2)
        elegant_type(cam, ["זה לא נעלם לבד"], y=int(H * 0.4), size=52, fill=BONE, serif=False)
        return cam

    # 3) Foam ritual — photographic hands/foam plates (truth-pro winners)
    if t < MELT_END:
        melt = 0.0 if t < FOAM_LAND else ease_in_out((t - FOAM_LAND) / max(0.001, MELT_END - FOAM_LAND))
        mid = ALONE_END + (MELT_END - ALONE_END) * 0.45
        # Hands applying rich foam → foam settled on scalp
        if foam_hands is not None and t < mid:
            plate = live(foam_hands, t, ALONE_END, mid, z0=1.02, z1=1.1, fx0=0.5, fx1=0.5, fy0=0.45, fy1=0.4, shake=0.03)
            plate = grade(cinematic_wash(plate, 0.35), 1.1, 1.0, 1.05)
            if foam_on is not None and t > ALONE_END + 0.55:
                onp = live(foam_on, t, ALONE_END + 0.55, mid, z0=1.04, z1=1.08, fx0=0.5, fx1=0.5, fy0=0.42, fy1=0.4, shake=0.02)
                onp = grade(cinematic_wash(onp, 0.35), 1.1, 1.0, 1.04)
                u = ease_in_out((t - (ALONE_END + 0.55)) / max(0.001, mid - (ALONE_END + 0.55)))
                plate = Image.blend(plate, onp, u * 0.85)
            canvas = plate
        elif foam_on is not None:
            plate = live(foam_on, t, mid if foam_hands else ALONE_END, MELT_END, z0=1.06, z1=1.12, fx0=0.5, fx1=0.5, fy0=0.4, fy1=0.36, shake=0.03)
            plate = grade(cinematic_wash(plate, 0.4), 1.12, 0.98, 1.02)
            # Late melt: soft CGI dissolve into scalp wetness
            if melt > 0.15:
                crown = live(scalp, t, FOAM_LAND, MELT_END, z0=1.08, z1=1.12, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.34, shake=0.02)
                crown = grade(cinematic_wash(crown, 0.45), 1.12, 0.94, 0.98)
                foam = foam_layer(foam_tex, crown, melt=0.35 + 0.55 * melt, land=1.0)
                cgi = Image.alpha_composite(wet_sheen(crown, melt).convert("RGBA"), foam).convert("RGB")
                canvas = Image.blend(plate, cgi, ease_in_out((melt - 0.15) / 0.85) * 0.55)
            else:
                canvas = plate
        elif ritual is not None:
            canvas = live(ritual, t, ALONE_END, MELT_END, z0=1.04, z1=1.1, fx0=0.5, fx1=0.5, fy0=0.4, fy1=0.36, shake=0.03)
            canvas = grade(cinematic_wash(canvas, 0.5), 1.12, 0.95, 1.0)
        else:
            crown = live(scalp, t, ALONE_END, MELT_END, z0=1.08, z1=1.05, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.34, shake=0.03)
            crown = grade(cinematic_wash(crown, 0.5), 1.14, 0.94, 0.98)
            land = 1.0 if t >= FOAM_LAND else ease_out((t - ALONE_END) / max(0.001, FOAM_LAND - ALONE_END))
            foam = foam_layer(foam_tex, crown, melt=melt, land=land)
            canvas = Image.alpha_composite(wet_sheen(crown, melt).convert("RGBA"), foam).convert("RGB")
        canvas = soft_grain(canvas, i, 0.12)
        canvas = light_sweep(canvas, t, 0.1)
        elegant_type(canvas, ["הקצף הלבן על הקרקפת"], y=150, size=44, fill=BONE, serif=False)
        return canvas

    # 4) Soft BA dissolve — NO scrubber, NO week chips
    if t < WEEKS_END:
        local = t - MELT_END
        span = WEEKS_END - MELT_END
        # power curve: linger on before, then fill
        u = ease_in_out(local / span)
        u = u ** 1.35
        b = live(before, t, MELT_END, WEEKS_END, z0=1.05, z1=1.12, fx0=0.5, fx1=0.5, fy0=0.36, fy1=0.34, shake=0.03)
        a = live(after, t, MELT_END, WEEKS_END, z0=1.04, z1=1.1, fx0=0.51, fx1=0.5, fy0=0.35, fy1=0.33, shake=0.03)
        # color-match after → before
        ba = np.asarray(b).astype(np.float32)
        aa = np.asarray(a).astype(np.float32)
        b_mean, a_mean = ba.mean(axis=(0, 1), keepdims=True), aa.mean(axis=(0, 1), keepdims=True)
        b_std, a_std = ba.std(axis=(0, 1), keepdims=True) + 1e-3, aa.std(axis=(0, 1), keepdims=True) + 1e-3
        aa = np.clip((aa - a_mean) / a_std * b_std + b_mean, 0, 255)
        a = Image.fromarray(aa.astype(np.uint8), "RGB")
        cam = Image.blend(b, a, u)
        cam = grade(cinematic_wash(cam, 0.65), 1.14, 0.94, 0.98)
        cam = soft_grain(cam, i, 0.15)
        cam = light_sweep(cam, t, 0.08)
        if local < 2.2:
            elegant_type(cam, ["שבוע אחרי שבוע זה מתמלא"], y=150, size=42, fill=BONE, serif=False,
                         opacity=text_op(t, MELT_END + 0.05, MELT_END + 1.9, MELT_END + 2.3))
        return cam

    # 5) Four months hold
    if t < FOUR_END:
        cam = live(after, t, WEEKS_END, FOUR_END, z0=1.08, z1=1.16, fx0=0.5, fx1=0.5, fy0=0.34, fy1=0.3, shake=0.03)
        cam = grade(cinematic_wash(cam, 0.55), 1.18, 0.96, 1.02)
        cam = soft_grain(cam, i, 0.12)
        elegant_type(cam, ["אחרי ארבעה חודשים"], y=160, size=48, fill=GOLD, serif=False)
        return cam

    # 6) Premium offer — floating products, no cream cards
    local = t - HOLD_END
    bg = navy_field().convert("RGBA")
    pop = ease_out(min(1.0, local / 0.35))
    breath = 1.0 + 0.006 * math.sin(local * 1.2)

    def float_pack(src: Image.Image, label: str, max_w: int) -> Image.Image:
        p = knock_white(src.convert("RGBA"))
        s = max_w / p.width
        p = p.resize((max(1, int(p.width * s * breath)), max(1, int(p.height * s * breath))), Image.Resampling.LANCZOS)
        # soft contact shadow
        plate = Image.new("RGBA", (p.width + 80, p.height + 110), (0, 0, 0, 0))
        shade = Image.new("RGBA", plate.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        sd.ellipse([40, p.height + 20, plate.width - 40, p.height + 70], fill=(0, 0, 0, 90))
        shade = shade.filter(ImageFilter.GaussianBlur(18))
        plate.alpha_composite(shade)
        plate.alpha_composite(p, (40, 10))
        # caption under product
        fnt = font(26, serif=False)
        tw, th, bb = measure(label, fnt)
        ld = ImageDraw.Draw(plate)
        lx = (plate.width - tw) // 2 - bb[0]
        ly = plate.height - th - 8
        ld.text((lx + 1, ly + 2), label, font=fnt, fill=(0, 0, 0, 160), language="he")
        ld.text((lx, ly), label, font=fnt, fill=(*BONE, 255), language="he")
        if pop < 1:
            plate.putalpha(plate.split()[-1].point(lambda a: int(a * pop)))
        return plate

    # Sequential reveal synced to VO: what → women → men
    women_on = ease_out(min(1.0, max(0.0, (t - (HOLD_END + 2.2)) / 0.35)))
    men_on = ease_out(min(1.0, max(0.0, (t - (HOLD_END + 4.7)) / 0.35)))
    # During "what", show both faintly then lock in
    if t < HOLD_END + 2.2:
        women_on = pop * 0.55
        men_on = pop * 0.55
    women_c = float_pack(women, "לנשים · פעם ביום · 4 חודשים", 780)
    men_c = float_pack(men, "לגברים · פעמיים ביום · 3 חודשים", 780)
    if women_on < 1:
        women_c.putalpha(women_c.split()[-1].point(lambda a: int(a * women_on)))
    if men_on < 1:
        men_c.putalpha(men_c.split()[-1].point(lambda a: int(a * men_on)))
    gap = 18
    y0 = 210 + int((1 - pop) * 28)
    # subtle vertical drift while talking
    drift = int(6 * math.sin(local * 0.9))
    bg.alpha_composite(women_c, ((W - women_c.width) // 2, y0 + drift))
    bg.alpha_composite(men_c, ((W - men_c.width) // 2, y0 + women_c.height + gap - drift))
    out = bg.convert("RGB")
    out = metal_glint(out, local * 1.15, 0.42 if t >= HOLD_END + 7.0 else 0.22)
    out = light_sweep(out, t, 0.12)

    what_end = HOLD_END + 2.4
    op = text_op(t, HOLD_END + 0.1, what_end - 0.3, what_end)
    elegant_type(out, ["סט מינוקסידיל 5% בקצף"], y=78, size=40, fill=BONE, serif=False, opacity=op)
    elegant_type(out, ["Rogaine מקורי"], y=128, size=30, fill=GOLD, serif=False, opacity=op * 0.95)

    price_t = HOLD_END + 7.2
    if t >= price_t:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        fnt = font(82, serif=False)
        txt = "₪400"
        tw, th, bb = measure(txt, fnt)
        cx, cy = W // 2, H - 330
        ld.rounded_rectangle([cx - 200, cy - 62, cx + 200, cy + 62], 24, fill=(8, 12, 22, 220))
        ld.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), txt, font=fnt, fill=GOLD, language="he")
        f2 = font(26, serif=False)
        sub = "לסט אחד · גברים או נשים"
        bb2 = ld.textbbox((0, 0), sub, font=f2, language="he")
        tw2 = bb2[2] - bb2[0]
        ld.text(((W - tw2) // 2 - bb2[0], cy + 42 - bb2[1]), sub, font=f2, fill=BONE, language="he")
        out = Image.alpha_composite(out.convert("RGBA"), layer).convert("RGB")

    ship_t = HOLD_END + 8.4
    if t >= ship_t:
        elegant_type(
            out, ["משלוח עד הבית עם שליח"], y=H - 210, size=34, fill=BONE, serif=False,
            opacity=text_op(t, ship_t, DUR - 0.5, DUR - 0.1),
        )

    cta_t = ship_t + 0.5
    if t >= cta_t:
        slam = ease_out(min(1.0, (t - cta_t) / 0.16))
        chip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(chip)
        scale = 0.9 + 0.1 * slam
        cw2, ch2 = int(900 * scale), int(92 * scale)
        cx, cy = W // 2, H - 110
        cd.rounded_rectangle([cx - cw2 // 2, cy - ch2 // 2, cx + cw2 // 2, cy + ch2 // 2], 20, fill=(*YELLOW, 255))
        fnt = font(max(24, int(32 * scale)), serif=False)
        txt = "הקישור בתגובה · כתוב רוצה"
        tw, th, bb = measure(txt, fnt)
        cd.text(((W - tw) // 2 - bb[0], cy - th // 2 - bb[1]), txt, font=fnt, fill=INK, language="he")
        out = Image.alpha_composite(out.convert("RGBA"), chip).convert("RGB")
    return out


def write_audio(path: Path) -> None:
    sr = 44100
    n = int(sr * DUR)
    tt = np.arange(n) / sr
    pad = 0.0032 * np.sin(2 * np.pi * 48 * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.15 * tt))
    audio = pad.astype(np.float32)
    for beat, amp, freq in (
        (0.02, 0.1, 60),
        (HOOK_END, 0.08, 85),
        (ALONE_END, 0.07, 110),
        (MELT_END, 0.06, 180),
        (WEEKS_END, 0.07, 420),
        (HOLD_END + 7.2, 0.1, 88),
    ):
        idx = int(beat * sr)
        span = int(0.05 * sr)
        if idx + span < n:
            click = np.sin(2 * np.pi * freq * np.arange(span) / sr) * np.linspace(amp, 0, span)
            audio[idx : idx + span] += click.astype(np.float32)
    audio = np.clip(audio, -0.65, 0.65)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())


def mix_vo(bed: Path, out: Path) -> None:
    cues = [
        (0.10, "01_hook.mp3", 1.05),
        (HOOK_END + 0.05, "02_alone.mp3", 1.05),
        (ALONE_END + 0.08, "03_foam.mp3", 1.02),
        (MELT_END + 0.12, "04_weeks.mp3", 1.02),
        (WEEKS_END + 0.08, "05_four.mp3", 1.05),
        (HOLD_END + 0.12, "06_what.mp3", 1.05),
        (HOLD_END + 2.45, "07_women.mp3", 1.05),
        (HOLD_END + 4.90, "08_men.mp3", 1.05),
        (HOLD_END + 7.20, "09_price.mp3", 1.12),
        (HOLD_END + 8.40, "10_ship.mp3", 1.05),
    ]
    sr = 44100
    n = int(sr * DUR)
    with wave.open(str(bed), "rb") as wf:
        mix = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
    if len(mix) < n:
        mix = np.pad(mix, (0, n - len(mix)))
    mix = mix[:n]
    vo = ASSETS / "vo"
    for start, name, gain in cues:
        wav = OUT / "out" / f"_{name}.wav"
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", str(vo / name), "-ar", "44100", "-ac", "1", str(wav)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav), "rb") as wf:
            clip = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
        idx = int(start * sr)
        end = min(n, idx + len(clip))
        mix[idx : min(n, end + int(0.06 * sr))] *= 0.16
        mix[idx:end] += clip[: end - idx] * gain
        wav.unlink(missing_ok=True)
    mix = np.clip(mix, -0.95, 0.95)
    with wave.open(str(out), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())


def encode(frames: Path, audio: Path, mp4: Path) -> None:
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames / "f_%05d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(mp4),
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def make_cover(before: Image.Image, after: Image.Image) -> Image.Image:
    left = cover(before, zoom=1.25, fx=0.5, fy=0.36)
    right = cover(after, zoom=1.25, fx=0.5, fy=0.36)
    out = Image.new("RGB", (W, H))
    out.paste(left.crop((0, 0, W // 2, H)), (0, 0))
    out.paste(right.crop((W // 2, 0, W, H)), (W // 2, 0))
    out = grade(cinematic_wash(out, 0.7), 1.15, 0.92, 0.95)
    elegant_type(out, ["רואה את הקרקפת"], y=160, size=50, fill=BONE, serif=False)
    return out


def main() -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    (OUT / "out").mkdir(parents=True, exist_ok=True)
    print(f"yt foam-premium-ritual v23 · {N}f @{FPS} · dur={DUR}s", flush=True)

    scalp = hi_res(Image.open(ASSETS / "scalp.jpg"))
    before = hi_res(Image.open(ASSETS / "scrub_before.jpg"))
    after = hi_res(Image.open(ASSETS / "scrub_after.jpg"))
    foam_tex = Image.open(ASSETS / "foam_dollop.png")
    foam_photo = hi_res(Image.open(ASSETS / "foam_dollop_photo.jpg"), 1600)
    ritual = hi_res(Image.open(ASSETS / "ritual_scalp_foam.jpg")) if (ASSETS / "ritual_scalp_foam.jpg").exists() else None
    foam_on = hi_res(Image.open(ASSETS / "foam_on.jpg")) if (ASSETS / "foam_on.jpg").exists() else None
    # foam_hands is a salon-wash plate — skip to keep thinning-scalp story continuity
    foam_hands = None
    men = Image.open(ASSETS / "product-main.png")
    women = Image.open(ASSETS / "product-main-women.png")

    for i in range(N):
        fr = frame_at(i, scalp, before, after, foam_tex, foam_photo, ritual, foam_on, foam_hands, men, women)
        fr.save(FRAMES / f"f_{i:05d}.jpg", quality=97, optimize=False, subsampling=0)
        if i % 60 == 0:
            print(f"  frame {i}/{N}", flush=True)

    bed = OUT / "out" / "bed.wav"
    mixed = OUT / "out" / "bed_vo.wav"
    write_audio(bed)
    mix_vo(bed, mixed)
    mp4 = OUT / "MinoxShop_yt_foam_premium_ritual_v23.mp4"
    encode(FRAMES, mixed, mp4)
    size = mp4.stat().st_size
    print(f"sizeMB {size/1e6:.1f}", flush=True)
    if size > 95_000_000:
        tmp = OUT / "tmp.mp4"
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", str(mp4), "-c:v", "libx264", "-crf", "18", "-preset", "slow",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        tmp.replace(mp4)

    cover = make_cover(before, after)
    cover_path = OUT / "MinoxShop_yt_foam_premium_ritual_v23_COVER.jpg"
    cover.save(cover_path, quality=97, optimize=True)
    click = OUT / "MinoxShop_yt_foam_premium_ritual_v23_COVER_CLICK.jpg"
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", str(mp4), "-vf", "select=eq(n\\,0)", "-vframes", "1", "-update", "1", str(click)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    SOCIAL.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for src, dst in (
        (mp4, SOCIAL / "yt-foam-premium-ritual-v23.mp4"),
        (cover_path, SOCIAL / "yt-foam-premium-ritual-v23-cover.jpg"),
        (click, SOCIAL / "yt-foam-premium-ritual-v23-cover-click.jpg"),
        (mp4, EXPORTS / "MinoxShop-yt-foam-premium-ritual-v23.mp4"),
        (cover_path, EXPORTS / "MinoxShop-yt-foam-premium-ritual-v23-COVER.jpg"),
    ):
        subprocess.check_call(["cp", "-f", str(src), str(dst)])
    ART.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", str(mp4), "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(ART / "PREVIEW_yt_foam_premium_ritual_v23.mp4")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"done → {mp4} ({mp4.stat().st_size//1024} KB)", flush=True)


if __name__ == "__main__":
    main()
