#!/usr/bin/env python3
"""YouTube Shorts v22 — PHONE DOC FLASH (totally new direction).

NO scrubber. NO AI morph. Hard-cut camera-roll documentary:
scalp → foam ritual → photo flashes (before→after) → clear offer.
Human phone VO. Steal from ugc-phone-doc + real-mirror energy.
~29s · 1080×1920 · 30fps · HQ encode
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 29.0
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-foam-doc-flash-v22"
ASSETS = OUT / "assets"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"
EXPORTS = ROOT / "exports"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (248, 244, 236)
GOLD = (232, 198, 120)
YELLOW = (255, 214, 40)
INK = (16, 12, 8)
NAVY = (8, 12, 22)

# Beats synced to human VO
HOOK_END = 1.50
ALONE_END = 3.55
FOAM_END = 5.55
FLASH_END = 16.40   # camera-roll hard cuts (proof without scrubber)
FOUR_END = 18.00
HOLD_END = 18.00    # offer starts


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


def cover(im: Image.Image, *, zoom: float, fx: float, fy: float) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    scale = max(W / sw, H / sh) * zoom
    nw, nh = max(W, int(sw * scale)), max(H, int(sh * scale))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = int(nw * fx), int(nh * fy)
    x0 = max(0, min(nw - W, cx - W // 2))
    y0 = max(0, min(nh - H, cy - H // 2))
    return im.crop((x0, y0, x0 + W, y0 + H))


def phone_grade(im: Image.Image, *, contrast: float = 1.12, warm: float = 0.55) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Color(im).enhance(0.94)
    im = ImageEnhance.Brightness(im).enhance(0.98)
    a = np.asarray(im).astype(np.float32)
    warm_c = np.array([255, 228, 198], np.float32)
    a = a * (1 - 0.10 * warm) + warm_c * (0.10 * warm)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    vig = np.clip(1.15 - np.sqrt(((xx - w / 2) / (w * 0.72)) ** 2 + ((yy - h / 2) / (h * 0.68)) ** 2), 0.55, 1)
    a *= vig[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def grain(im: Image.Image, seed: int, amt: float = 0.16) -> Image.Image:
    rng = np.random.default_rng(seed % 10007)
    a = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 7.5 * amt, (*a.shape[:2], 1))
    return Image.fromarray(np.clip(a + noise, 0, 255).astype(np.uint8), "RGB")


def flash_white(im: Image.Image, strength: float) -> Image.Image:
    if strength <= 0.01:
        return im
    white = Image.new("RGB", im.size, (255, 252, 248))
    return Image.blend(im, white, max(0.0, min(1.0, strength)))


def live(im: Image.Image, t: float, t0: float, t1: float, *, z0: float, z1: float, fx: float, fy: float, shake: float = 0.12) -> Image.Image:
    u = 0.0 if t1 <= t0 else ease_in_out(max(0.0, min(1.0, (t - t0) / (t1 - t0))))
    z = z0 + (z1 - z0) * u
    jx = 0.004 * shake * math.sin(t * 17.3 + t0)
    jy = 0.003 * shake * math.cos(t * 13.1 + t0 * 2)
    return cover(im, zoom=z, fx=fx + jx, fy=fy + jy)


def measure(txt: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(txt)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def slap_text(canvas: Image.Image, lines: list[str], *, y: int, size: int, fill=BONE, box: bool = True) -> None:
    """Phone-doc slap captions — high contrast, optional dark box."""
    fnt = font(size)
    gap = int(size * 0.22)
    widths, heights, bbs = [], [], []
    for ln in lines:
        tw, th, bb = measure(ln, fnt)
        widths.append(tw)
        heights.append(th)
        bbs.append(bb)
    block_w = max(widths) + 48
    block_h = sum(heights) + gap * (len(lines) - 1) + 36
    x0 = (W - block_w) // 2
    y0 = y
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if box:
        d.rounded_rectangle([x0, y0, x0 + block_w, y0 + block_h], 18, fill=(8, 10, 16, 210))
    cy = y0 + 18
    for ln, tw, th, bb in zip(lines, widths, heights, bbs):
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2)):
            d.text(((W - tw) // 2 - bb[0] + ox, cy - bb[1] + oy), ln, font=fnt, fill=(0, 0, 0, 220), language="he")
        d.text(((W - tw) // 2 - bb[0], cy - bb[1]), ln, font=fnt, fill=(*fill, 255), language="he")
        cy += th + gap
    base = canvas.convert("RGBA")
    canvas.paste(Image.alpha_composite(base, layer).convert("RGB"))


def chip(canvas: Image.Image, txt: str, *, x: int, y: int, bg=YELLOW, fg=INK) -> None:
    fnt = font(28)
    tw, th, bb = measure(txt, fnt)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x, y, x + tw + 28, y + th + 16], 14, fill=bg)
    d.text((x + 14 - bb[0], y + 8 - bb[1]), txt, font=fnt, fill=fg, language="he")


def navy() -> Image.Image:
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    for i in range(H):
        a = int(18 * (1 - i / H))
        d.line([(0, i), (W, i)], fill=(NAVY[0] + a, NAVY[1] + a, NAVY[2] + a))
    return im


def pack_card(im: Image.Image, cw: int, ch: int) -> Image.Image:
    card = Image.new("RGBA", (cw, ch), (248, 244, 236, 245))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, cw - 1, ch - 1], 28, outline=(255, 255, 255, 40), width=2)
    p = im.convert("RGBA")
    iw, ih = cw - 80, ch - 80
    pw, ph = p.size
    s = min(iw / pw, ih / ph)
    p = p.resize((max(1, int(pw * s)), max(1, int(ph * s))), Image.Resampling.LANCZOS)
    card.alpha_composite(p, ((cw - p.width) // 2, (ch - p.height) // 2))
    return card


def badge(card: Image.Image, txt: str) -> Image.Image:
    out = card.copy()
    fnt = font(30)
    tw, th, bb = measure(txt, fnt)
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pad_x, pad_y = 18, 10
    x0 = (out.width - tw) // 2 - pad_x
    y0 = out.height - th - pad_y * 2 - 22
    d.rounded_rectangle([x0, y0, x0 + tw + pad_x * 2, y0 + th + pad_y * 2], 16, fill=(*YELLOW, 240))
    d.text((x0 + pad_x - bb[0], y0 + pad_y - bb[1]), txt, font=fnt, fill=INK, language="he")
    return Image.alpha_composite(out, layer)


def text_op(t: float, tin: float, thold: float, tout: float) -> float:
    if t < tin or t > tout:
        return 0.0
    if t < tin + 0.12:
        return ease_out((t - tin) / 0.12)
    if t > thold:
        return 1.0 - ease_out((t - thold) / max(0.001, tout - thold))
    return 1.0


def draw_line(canvas: Image.Image, txt: str, *, y: int, size: int, fill, opacity: float) -> None:
    if opacity < 0.02:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fnt = font(size)
    tw, th, bb = measure(txt, fnt)
    d = ImageDraw.Draw(layer)
    col = (*fill, int(255 * opacity))
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        d.text(((W - tw) // 2 - bb[0] + ox, y - bb[1] + oy), txt, font=fnt, fill=(0, 0, 0, int(180 * opacity)), language="he")
    d.text(((W - tw) // 2 - bb[0], y - bb[1]), txt, font=fnt, fill=col, language="he")
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB"))


# ---------- frame ----------
def frame_at(
    i: int,
    scalp: Image.Image,
    clipper: Image.Image,
    foam_a: Image.Image,
    foam_b: Image.Image,
    foam_c: Image.Image,
    before: Image.Image,
    mid: Image.Image,
    after: Image.Image,
    men: Image.Image,
    women: Image.Image,
    mirrors: list[Image.Image],
) -> Image.Image:
    t = i / FPS

    # 1) HOOK — scalp flashlight
    if t < HOOK_END:
        cam = live(scalp, t, 0, HOOK_END, z0=1.55, z1=1.85, fx=0.5, fy=0.38, shake=0.35)
        cam = phone_grade(cam, contrast=1.2, warm=0.45)
        cam = grain(cam, i, 0.22)
        if t < 0.12:
            cam = flash_white(cam, 0.85 * (1 - t / 0.12))
        slap_text(cam, ["רואה את הקרקפת?"], y=160, size=56, fill=YELLOW)
        return cam

    # 2) ALONE — darker crown / clipper thought
    if t < ALONE_END:
        cam = live(clipper, t, HOOK_END, ALONE_END, z0=1.35, z1=1.55, fx=0.48, fy=0.36, shake=0.28)
        cam = phone_grade(cam, contrast=1.28, warm=0.3)
        cam = ImageEnhance.Brightness(cam).enhance(0.82)
        cam = grain(cam, i, 0.24)
        if abs(t - HOOK_END) < 0.08:
            cam = flash_white(cam, 0.7 * (1 - abs(t - HOOK_END) / 0.08))
        slap_text(cam, ["זה לא נעלם לבד"], y=int(H * 0.42), size=58, fill=BONE)
        return cam

    # 3) FOAM ritual — only real foam macros (no fake hands plate)
    if t < FOAM_END:
        local = t - ALONE_END
        span = FOAM_END - ALONE_END
        u = local / span
        if u < 0.5:
            src, z0, z1 = foam_a, 1.28, 1.14
        else:
            src, z0, z1 = foam_b, 1.22, 1.32
        cam = live(src, t, ALONE_END, FOAM_END, z0=z0, z1=z1, fx=0.5, fy=0.4, shake=0.18)
        cam = phone_grade(cam, contrast=1.1, warm=0.6)
        cam = grain(cam, i, 0.18)
        for cut in (0.0, 0.5):
            ct = ALONE_END + cut * span
            if 0 <= t - ct < 0.07:
                cam = flash_white(cam, 0.55 * (1 - (t - ct) / 0.07))
        slap_text(cam, ["הקצף הלבן על הקרקפת"], y=150, size=48, fill=BONE)
        return cam

    # 4) CAMERA ROLL FLASH — SAME male scalp family only (no mismatched faces)
    if t < FLASH_END:
        # Progressive crops/angles of the SAME before→after plates (photographic)
        plates = [
            (before, "התחלה", "לפני", 1.15, 0.50, 0.38),
            (before, "שבוע 2", "עדיין מוקדם", 1.35, 0.48, 0.34),
            (before, "שבוע 4", "שינוי קטן", 1.55, 0.52, 0.32),
            (after, "שבוע 8", "מתחיל להתמלא", 1.25, 0.50, 0.36),
            (after, "שבוע 12", "כבר רואים", 1.40, 0.48, 0.34),
            (after, "שבוע 16", "אחרי", 1.20, 0.50, 0.36),
            (after, "שבוע 16", "אחרי", 1.32, 0.51, 0.33),
        ]
        local = t - FOAM_END
        dur = FLASH_END - FOAM_END
        cuts = [0.0, 1.2, 2.5, 4.2, 6.0, 7.8, 9.3, dur]
        idx = 0
        for k in range(len(cuts) - 1):
            if local >= cuts[k]:
                idx = min(k, len(plates) - 1)
        t0 = FOAM_END + cuts[idx]
        t1 = FOAM_END + cuts[min(idx + 1, len(cuts) - 1)]
        src, week, status, z0, fx, fy = plates[idx]
        cam = live(src, t, t0, t1, z0=z0, z1=z0 + 0.12, fx=fx, fy=fy, shake=0.2)
        cam = phone_grade(cam, contrast=1.14, warm=0.5)
        cam = grain(cam, i + idx * 17, 0.2)
        if 0 <= t - t0 < 0.08:
            cam = flash_white(cam, 0.75 * (1 - (t - t0) / 0.08))
        if local < 2.0:
            slap_text(cam, ["שבוע אחרי שבוע זה מתמלא"], y=140, size=46, fill=BONE)
        chip(cam, week, x=(W - 220) // 2, y=H - 220, bg=YELLOW, fg=INK)
        if status:
            slap_text(cam, [status], y=H - 320, size=36, fill=GOLD, box=False)
        return cam

    # 5) FOUR MONTHS hold on after
    if t < FOUR_END:
        cam = live(after, t, FLASH_END, FOUR_END, z0=1.22, z1=1.35, fx=0.5, fy=0.34, shake=0.12)
        cam = phone_grade(cam, contrast=1.16, warm=0.55)
        cam = grain(cam, i, 0.16)
        if abs(t - FLASH_END) < 0.1:
            cam = flash_white(cam, 0.5)
        slap_text(cam, ["אחרי ארבעה חודשים"], y=160, size=52, fill=YELLOW)
        return cam

    # 6) OFFER — clean navy (v19 style that worked) + packs
    local = t - HOLD_END
    bg = navy().convert("RGBA")
    pop = ease_out(min(1.0, local / 0.3))
    breath = 1.0 + 0.006 * math.sin(local * 1.4)
    cw, ch = int(860 * breath), int(420 * breath)
    women_c = badge(pack_card(women, cw, ch), "לנשים · פעם ביום · 4 חודשים")
    men_c = badge(pack_card(men, cw, ch), "לגברים · פעמיים ביום · 3 חודשים")
    if pop < 1:
        women_c.putalpha(women_c.split()[-1].point(lambda a: int(a * pop)))
        men_c.putalpha(men_c.split()[-1].point(lambda a: int(a * pop)))
    gap = 16
    y0 = 250 + int((1 - pop) * 30)
    wx = (W - women_c.width) // 2
    mx = (W - men_c.width) // 2
    bg.alpha_composite(women_c, (wx, y0))
    bg.alpha_composite(men_c, (mx, y0 + women_c.height + gap))
    out = bg.convert("RGB")

    what_end = HOLD_END + 2.4
    op = text_op(t, HOLD_END + 0.08, what_end - 0.25, what_end)
    draw_line(out, "סט מינוקסידיל 5% בקצף", y=86, size=42, fill=BONE, opacity=op)
    draw_line(out, "Rogaine מקורי", y=140, size=34, fill=GOLD, opacity=op * 0.95)

    price_t = HOLD_END + 7.35
    if t >= price_t:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        fnt = font(86)
        txt = "₪400"
        tw, th, bb = measure(txt, fnt)
        cx, cy = W // 2, H - 340
        ld.rounded_rectangle([cx - 220, cy - 70, cx + 220, cy + 70], 28, fill=(12, 16, 28, 230))
        ld.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), txt, font=fnt, fill=GOLD, language="he")
        f2 = font(28)
        sub = "לסט אחד · גברים או נשים"
        bb2 = ld.textbbox((0, 0), sub, font=f2, language="he")
        tw2 = bb2[2] - bb2[0]
        ld.text(((W - tw2) // 2 - bb2[0], cy + 48 - bb2[1]), sub, font=f2, fill=BONE, language="he")
        out = Image.alpha_composite(out.convert("RGBA"), layer).convert("RGB")

    ship_t = HOLD_END + 8.55
    if t >= ship_t:
        draw_line(out, "משלוח עד הבית עם שליח", y=H - 220, size=36, fill=BONE, opacity=text_op(t, ship_t, DUR - 0.5, DUR - 0.1))

    cta_t = ship_t + 0.55
    if t >= cta_t:
        chip_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(chip_im)
        slam = ease_out(min(1.0, (t - cta_t) / 0.14))
        scale = 0.88 + 0.12 * slam
        cw2, ch2 = int(920 * scale), int(100 * scale)
        cx, cy = W // 2, H - 115
        cd.rounded_rectangle([cx - cw2 // 2, cy - ch2 // 2, cx + cw2 // 2, cy + ch2 // 2], 22, fill=(*YELLOW, 255))
        fnt = font(max(26, int(34 * scale)))
        txt = "הקישור בתגובה · כתוב רוצה"
        tw, th, bb = measure(txt, fnt)
        cd.text(((W - tw) // 2 - bb[0], cy - th // 2 - bb[1]), txt, font=fnt, fill=INK, language="he")
        out = Image.alpha_composite(out.convert("RGBA"), chip_im).convert("RGB")

    return out


def write_audio(path: Path) -> None:
    sr = 44100
    n = int(sr * DUR)
    tt = np.arange(n) / sr
    pad = 0.0038 * np.sin(2 * np.pi * 52 * tt) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * tt))
    # soft flash ticks under camera-roll (not noise bed)
    audio = pad.astype(np.float32)
    for beat, amp, freq in (
        (0.02, 0.14, 70),
        (HOOK_END, 0.1, 90),
        (ALONE_END, 0.09, 130),
        (FOAM_END, 0.08, 200),
        (FLASH_END, 0.1, 480),
        (HOLD_END + 7.35, 0.12, 88),
    ):
        idx = int(beat * sr)
        span = int(0.045 * sr)
        if idx + span < n:
            click = np.sin(2 * np.pi * freq * np.arange(span) / sr) * np.linspace(amp, 0, span)
            audio[idx : idx + span] += click.astype(np.float32)
    # subtle flash ticks during roll
    for cut in (1.1, 2.3, 4.0, 5.8, 7.6, 9.2):
        beat = FOAM_END + cut
        idx = int(beat * sr)
        span = int(0.025 * sr)
        if idx + span < n:
            tick = np.sin(2 * np.pi * 920 * np.arange(span) / sr) * np.linspace(0.04, 0, span)
            audio[idx : idx + span] += tick.astype(np.float32)
    audio = np.clip(audio, -0.7, 0.7)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())


def mix_vo(bed: Path, out: Path) -> None:
    cues = [
        (0.08, "01_hook.mp3", 1.05),
        (HOOK_END + 0.04, "02_alone.mp3", 1.05),
        (ALONE_END + 0.05, "03_foam.mp3", 1.02),
        (FOAM_END + 0.08, "04_weeks.mp3", 1.02),
        (FLASH_END + 0.06, "05_four.mp3", 1.05),
        (HOLD_END + 0.10, "06_what.mp3", 1.05),
        (HOLD_END + 2.45, "07_women.mp3", 1.05),
        (HOLD_END + 4.95, "08_men.mp3", 1.05),
        (HOLD_END + 7.35, "09_price.mp3", 1.12),
        (HOLD_END + 8.55, "10_ship.mp3", 1.05),
    ]
    # build with ffmpeg amix
    vo_dir = ASSETS / "vo"
    # Convert bed + overlay each VO at start with adelay
    # Simpler: python mix
    sr = 44100
    n = int(sr * DUR)
    with wave.open(str(bed), "rb") as wf:
        mix = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
    if len(mix) < n:
        mix = np.pad(mix, (0, n - len(mix)))
    mix = mix[:n]
    for start, name, gain in cues:
        mp3 = vo_dir / name
        wav = OUT / "out" / f"_{name}.wav"
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", str(wav)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav), "rb") as wf:
            clip = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
        idx = int(start * sr)
        end = min(n, idx + len(clip))
        # duck bed under VO
        duck_end = min(n, end + int(0.08 * sr))
        mix[idx:duck_end] *= 0.18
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
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-i", str(frames / "f_%05d.jpg"),
            "-i", str(audio),
            "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(mp4),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def make_cover(before: Image.Image, after: Image.Image) -> Image.Image:
    left = cover(before, zoom=1.2, fx=0.5, fy=0.36)
    right = cover(after, zoom=1.2, fx=0.5, fy=0.36)
    out = Image.new("RGB", (W, H))
    out.paste(left.crop((0, 0, W // 2, H)), (0, 0))
    out.paste(right.crop((W // 2, 0, W, H)), (W // 2, 0))
    d = ImageDraw.Draw(out)
    d.line([(W // 2, 0), (W // 2, H)], fill=YELLOW, width=6)
    slap_text(out, ["רואה את הקרקפת?"], y=160, size=52, fill=YELLOW)
    return out


def main() -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    (OUT / "out").mkdir(parents=True, exist_ok=True)
    print(f"yt foam-doc-flash v22 · {N}f @{FPS} · dur={DUR}s", flush=True)

    scalp = Image.open(ASSETS / "scalp.jpg")
    clipper = Image.open(ASSETS / "clipper_crown.jpg")
    foam_a = Image.open(ASSETS / "foam_dollop_photo.jpg")
    foam_b = Image.open(ASSETS / "foam_on.jpg")
    foam_c = Image.open(ASSETS / "foam_hands.jpg")
    before = Image.open(ASSETS / "scrub_before.jpg")
    mid = Image.open(ASSETS / "hands_hair.jpg")
    after = Image.open(ASSETS / "scrub_after.jpg")
    men = Image.open(ASSETS / "product-main.png")
    women = Image.open(ASSETS / "product-main-women.png")
    mirrors = []
    for i in range(1, 9):
        p = ASSETS / f"m{i:02d}.jpg"
        if p.exists():
            mirrors.append(Image.open(p))

    for i in range(N):
        fr = frame_at(i, scalp, clipper, foam_a, foam_b, foam_c, before, mid, after, men, women, mirrors)
        fr.save(FRAMES / f"f_{i:05d}.jpg", quality=97, optimize=False, subsampling=0)
        if i % 60 == 0:
            print(f"  frame {i}/{N}", flush=True)

    bed = OUT / "out" / "bed.wav"
    mixed = OUT / "out" / "bed_vo.wav"
    write_audio(bed)
    mix_vo(bed, mixed)
    mp4 = OUT / "MinoxShop_yt_foam_doc_flash_v22.mp4"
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
        print(f"recompressed {mp4.stat().st_size/1e6:.1f}", flush=True)

    cover = make_cover(before, after)
    cover_path = OUT / "MinoxShop_yt_foam_doc_flash_v22_COVER.jpg"
    cover.save(cover_path, quality=97, optimize=True)
    click = OUT / "MinoxShop_yt_foam_doc_flash_v22_COVER_CLICK.jpg"
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", str(mp4), "-vf", "select=eq(n\\,0)", "-vframes", "1", "-update", "1", str(click)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    SOCIAL.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    for src, dst in (
        (mp4, SOCIAL / "yt-foam-doc-flash-v22.mp4"),
        (cover_path, SOCIAL / "yt-foam-doc-flash-v22-cover.jpg"),
        (click, SOCIAL / "yt-foam-doc-flash-v22-cover-click.jpg"),
        (mp4, EXPORTS / "MinoxShop-yt-foam-doc-flash-v22.mp4"),
        (cover_path, EXPORTS / "MinoxShop-yt-foam-doc-flash-v22-COVER.jpg"),
    ):
        subprocess.check_call(["cp", "-f", str(src), str(dst)])

    preview = ART / "PREVIEW_yt_foam_doc_flash_v22.mp4"
    ART.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", str(mp4), "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(preview)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"done → {mp4} ({mp4.stat().st_size//1024} KB)", flush=True)


if __name__ == "__main__":
    main()
