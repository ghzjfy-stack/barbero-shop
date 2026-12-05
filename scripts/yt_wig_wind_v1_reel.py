#!/usr/bin/env python3
"""YouTube Short — wig fails in the wind → minoxidil (v1).

Authentic object story (no stock smiling faces, no user mirror photos):
real hair-system / wig stills (Commons) + real wind chaos (Coverr) + real Rogaine.
~13.8s · 1080×1920 · 30fps · wind bed (builds in chaos, soft after)
"""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-wig-wind"
RAW = OUT / "assets" / "raw"
VID = RAW / "vid"
IMG = RAW / "img"
WORK = OUT / "out" / "clips"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (248, 244, 236)
GOLD = (232, 198, 120)
INK = (10, 8, 8)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS, size)


def measure(text: str, fnt: ImageFont.ImageFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def text_png(
    path: Path,
    lines: list[str],
    *,
    size: int = 56,
    y: int = 220,
    fill: tuple[int, int, int] = BONE,
    stroke: int = 6,
) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = max((th for _, th, _ in sizes), default=size) + 14
    # dark veil behind text block for readability on busy wind footage
    block_h = line_h * len(lines) + 36
    top = y - 18
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    vd.rectangle([0, top, W, top + block_h], fill=(0, 0, 0, 110))
    veil = veil.filter(ImageFilter.GaussianBlur(18))
    layer.alpha_composite(veil)
    d = ImageDraw.Draw(layer)
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        for dx in range(-stroke, stroke + 1):
            for dy in range(-stroke, stroke + 1):
                if dx * dx + dy * dy <= stroke * stroke:
                    d.text((x + dx, yy + dy), ln, font=fnt, fill=(0, 0, 0, 255))
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, 160))
        d.text((x, yy), ln, font=fnt, fill=(*fill, 255))
    layer.save(path)


def _is_hebrew(s: str) -> bool:
    return any("\u0590" <= c <= "\u05FF" for c in s)


def wind_text_png(
    path: Path,
    lines: list[str],
    *,
    size: int = 64,
    amp: float = 22.0,
    phase: float = 0.0,
    fill: tuple[int, int, int] = BONE,
) -> None:
    """CapCut-ish wave: sharp glyphs, per-char Y bob (pre-baked for one beat)."""
    fnt = font(size)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # heavy center veil
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(veil).rectangle([0, int(H * 0.32), W, int(H * 0.62)], fill=(0, 0, 0, 130))
    veil = veil.filter(ImageFilter.GaussianBlur(22))
    layer.alpha_composite(veil)

    line_gap = 18
    # measure lines — reverse Hebrew so LTR glyph packing reads correctly RTL
    packed: list[list[tuple[str, int]]] = []
    widths: list[int] = []
    heights: list[int] = []
    for ln in lines:
        chars = list(reversed(ln)) if _is_hebrew(ln) else list(ln)
        row = []
        for ch in chars:
            adv = max(1, int(round(fnt.getlength(ch))))
            row.append((ch, adv))
        packed.append(row)
        widths.append(sum(a for _, a in row))
        bb = fnt.getbbox(ln or "א")
        heights.append(bb[3] - bb[1] + 8)
    block_h = sum(heights) + line_gap * max(0, len(lines) - 1)
    y0 = (H - block_h) // 2 - 40
    stroke = 7
    gi = 0
    for li, row in enumerate(packed):
        x = (W - widths[li]) // 2
        y = y0 + sum(heights[:li]) + line_gap * li
        for ch, adv in row:
            if ch == " ":
                x += adv
                gi += 1
                continue
            bob = amp * math.sin(phase + gi * 0.55)
            rot = 4.5 * math.sin(phase * 1.2 + gi * 0.4)
            bb = fnt.getbbox(ch)
            pad = stroke + 10
            cw = max(adv, bb[2] - bb[0]) + pad * 2
            ch_h = max(1, bb[3] - bb[1]) + pad * 2
            g = Image.new("RGBA", (cw, ch_h), (0, 0, 0, 0))
            gd = ImageDraw.Draw(g)
            ox, oy = pad - bb[0], pad - bb[1]
            for dx in range(-stroke, stroke + 1):
                for dy in range(-stroke, stroke + 1):
                    if dx * dx + dy * dy <= stroke * stroke:
                        gd.text((ox + dx, oy + dy), ch, font=fnt, fill=(0, 0, 0, 255))
            gd.text((ox, oy), ch, font=fnt, fill=(*fill, 255))
            g = g.rotate(rot, resample=Image.Resampling.BICUBIC, expand=True)
            layer.alpha_composite(g, (int(x - (g.width - adv) / 2), int(y + bob)))
            x += adv
            gi += 1
    layer.save(path)


def verticalize(src: Path, dst: Path, *, ss: float, t: float, grade: str = "wind") -> None:
    if grade == "wind":
        eq = "eq=contrast=1.12:saturation=0.85:brightness=-0.02"
    else:
        eq = "eq=contrast=1.08:saturation=0.92:brightness=0.02"
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},"
        f"{eq},"
        f"unsharp=5:5:0.45:5:5:0.0,"
        f"noise=alls=6:allf=t"
    )
    run(
        [
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(t), "-i", str(src),
            "-vf", vf, "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(dst),
        ]
    )


def still_kenburns(
    src: Path,
    dst: Path,
    *,
    t: float,
    z0: float = 1.08,
    z1: float = 1.22,
    focus_y: float = 0.42,
    shake: bool = False,
) -> None:
    frames = max(1, int(round(t * FPS)))
    # optional micro-shake via zoompan x/y sin — keep mild for authenticity
    if shake:
        zexpr = f"{z0}+({z1}-{z0})*on/{frames}+0.01*sin(on/2.2)"
        xexpr = "iw/2-(iw/zoom/2)+8*sin(on/1.7)"
        yexpr = f"ih*{focus_y}-(ih/zoom/2)+6*cos(on/1.9)"
    else:
        zexpr = f"{z0}+({z1}-{z0})*on/{frames}"
        xexpr = "iw/2-(iw/zoom/2)"
        yexpr = f"ih*{focus_y}-(ih/zoom/2)"
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{zexpr}':x='{xexpr}':y='{yexpr}':d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.1:saturation=0.88:brightness=0.01,"
        f"noise=alls=5:allf=t,"
        f"format=yuv420p"
    )
    run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(src),
            "-vf", vf, "-t", str(t), "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(dst),
        ]
    )


def prepare_pretty_wig(dst: Path) -> None:
    """Left panel of Four_part_wig = 'looked perfect' beat."""
    im = Image.open(IMG / "Four_part_wig.jpg").convert("RGB")
    w, h = im.size
    left = im.crop((0, 0, w // 2, h))
    # slight warm grade
    left = ImageEnhance.Contrast(left).enhance(1.08)
    left = ImageEnhance.Color(left).enhance(0.95)
    left.save(dst, quality=94)


def product_plate(dst: Path, *, t: float) -> None:
    """Product on soft plate — keep studio white (no cutout fringe)."""
    kit = Image.open(OUT / "assets" / "product-main.png").convert("RGB")
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (8, 12, 22)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(
        1.15 - np.sqrt(((xx - W * 0.5) / (W * 0.5)) ** 2 + ((yy - H * 0.42) / (H * 0.48)) ** 2),
        0,
        1,
    )
    arr += np.array((36, 48, 78), np.float32) * spot[..., None] ** 1.2
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # soft light plate that matches studio white — hides edges cleanly
    plate_w, plate_h = 920, 900
    plate = Image.new("RGB", (plate_w, plate_h), (246, 244, 240))
    # subtle inner vignette
    parr = np.array(plate, dtype=np.float32)
    py, px = np.mgrid[0:plate_h, 0:plate_w]
    vig = np.clip(
        0.12 * np.sqrt(((px - plate_w / 2) / (plate_w * 0.62)) ** 2 + ((py - plate_h / 2) / (plate_h * 0.62)) ** 2),
        0,
        1,
    )
    parr *= (1.0 - vig * 0.18)[..., None]
    plate = Image.fromarray(np.clip(parr, 0, 255).astype(np.uint8), "RGB")

    sw, sh = kit.size
    sc = min((plate_w - 80) / sw, (plate_h - 80) / sh)
    nw, nh = max(1, int(sw * sc)), max(1, int(sh * sc))
    kit_r = kit.resize((nw, nh), Image.Resampling.LANCZOS)
    plate.paste(kit_r, ((plate_w - nw) // 2, (plate_h - nh) // 2))

    mask = Image.new("L", (plate_w, plate_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, plate_w - 1, plate_h - 1], radius=36, fill=255)
    rgba = Image.new("RGBA", (plate_w, plate_h), (0, 0, 0, 0))
    rgba.paste(plate, (0, 0))
    rgba.putalpha(mask)

    ox, oy = (W - plate_w) // 2, int(H * 0.24)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle(
        [ox + 10, oy + 16, ox + plate_w + 10, oy + plate_h + 16],
        radius=36,
        fill=(0, 0, 0, 110),
    )
    shad = shad.filter(ImageFilter.GaussianBlur(26))
    base.alpha_composite(shad)
    base.alpha_composite(rgba, (ox, oy))
    still = ImageEnhance.Contrast(base.convert("RGB")).enhance(1.05)
    tmp = WORK / "product_still.jpg"
    still.save(tmp, quality=94)
    still_kenburns(tmp, dst, t=t, z0=1.0, z1=1.05, focus_y=0.45)


def overlay_text(src: Path, dst: Path, overlay: Path) -> None:
    run(
        [
            "ffmpeg", "-y", "-i", str(src), "-i", str(overlay),
            "-filter_complex", "[0:v][1:v]overlay=0:0",
            "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(dst),
        ]
    )


def write_audio(path: Path, dur: float, *, wind_start: float, wind_end: float) -> None:
    """Near-silent bed + wind whoosh that peaks in the chaos beat."""
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, n).astype(np.float32)
    # brown-ish noise
    wind = np.zeros(n, dtype=np.float32)
    a = 0.02
    for i in range(1, n):
        wind[i] = wind[i - 1] + a * (noise[i] - wind[i - 1])
    # band emphasis via simple high-shelf fake: mix with differentiated noise
    hiss = np.diff(noise, prepend=noise[0]) * 0.35
    bed = wind * 0.55 + hiss * 0.15

    t = np.arange(n) / sr
    env = np.full(n, 0.010, dtype=np.float32)
    # ramp into wind chaos
    for i, ti in enumerate(t):
        if wind_start <= ti <= wind_end:
            u = (ti - wind_start) / max(0.001, wind_end - wind_start)
            # swell then stay hot
            swell = 0.010 + 0.085 * (math.sin(min(1.0, u * 1.4) * math.pi * 0.5) ** 1.2)
            env[i] = swell
        elif ti > wind_end:
            # soft settle
            fade = min(1.0, (ti - wind_end) / 1.2)
            env[i] = 0.085 * (1 - ease_out(fade)) + 0.008
        elif ti < wind_start:
            # quiet tension
            env[i] = 0.008 + 0.006 * (ti / max(0.001, wind_start))

    # gust pulses during wind window
    gust = np.zeros(n, dtype=np.float32)
    for g0 in (wind_start + 0.35, wind_start + 1.4, wind_start + 2.5, wind_start + 3.4):
        if g0 >= dur:
            continue
        for i, ti in enumerate(t):
            d = ti - g0
            if 0 <= d <= 0.55:
                gust[i] += 0.7 * math.sin(math.pi * d / 0.55) * math.exp(-d * 1.8)

    out = bed * env * (1.0 + gust)
    pcm = (np.clip(out, -0.35, 0.35) * 32767).astype(np.int16)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def concat(clips: list[Path], dst: Path) -> None:
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-r", str(FPS), "-an",
            str(dst),
        ]
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    (OUT / "assets").mkdir(parents=True, exist_ok=True)

    # Product asset
    prod = OUT / "assets" / "product-main.png"
    if not prod.exists():
        src = ROOT / "reels" / "yt-foam-weeks-v11" / "assets" / "product-main.png"
        subprocess.run(["cp", str(src), str(prod)], check=True)

    pretty = WORK / "pretty_wig.jpg"
    prepare_pretty_wig(pretty)

    # --- Text plates ---
    t_hook = WORK / "txt_hook.png"
    t_fake = WORK / "txt_fake.png"
    t_wind1 = WORK / "txt_wind1.png"
    t_wind2 = WORK / "txt_wind2.png"
    t_exposed = WORK / "txt_exposed.png"
    t_done = WORK / "txt_done.png"
    t_prod = WORK / "txt_prod.png"
    t_cta = WORK / "txt_cta.png"

    text_png(t_hook, ["חשבתי שסידרתי את זה"], size=52, y=210)
    text_png(t_fake, ["פאה.", "קיצור דרך."], size=64, y=240, fill=BONE)
    wind_text_png(t_wind1, ["ואז באה הרוח"], size=68, amp=26, phase=0.4, fill=BONE)
    wind_text_png(t_wind2, ["והכל נהרס"], size=72, amp=30, phase=1.8, fill=(255, 210, 210))
    text_png(t_exposed, ["הרוח לא סלחה"], size=56, y=220)
    text_png(t_done, ["די", "נמאס מהפאה"], size=62, y=250, fill=BONE)
    text_png(t_prod, ["קצף מקורי", "השיער שלך"], size=54, y=200, fill=GOLD)
    text_png(t_cta, ["עד הבית · הקישור בתגובה"], size=40, y=H - 280, fill=BONE)

    # --- Segments ---
    # Cover hold (YouTube first-frame) — lace tell, punchy
    s0 = WORK / "s0_cover.mp4"
    still_kenburns(IMG / "Hair_system.jpg", s0, t=0.35, z0=1.35, z1=1.38, focus_y=0.48)
    s0t = WORK / "s0t.mp4"
    overlay_text(s0, s0t, t_hook)

    # 1) Hook lace close-up
    s1 = WORK / "s1_lace.mp4"
    still_kenburns(IMG / "Hair_system.jpg", s1, t=1.55, z0=1.18, z1=1.40, focus_y=0.50)
    s1t = WORK / "s1t.mp4"
    overlay_text(s1, s1t, t_hook)

    # 2) Market of fakes / "looked perfect"
    s2a = WORK / "s2a_market.mp4"
    still_kenburns(IMG / "Wig_collection.jpg", s2a, t=1.15, z0=1.05, z1=1.18, focus_y=0.45)
    s2at = WORK / "s2at.mp4"
    overlay_text(s2a, s2at, t_fake)

    s2b = WORK / "s2b_pretty.mp4"
    still_kenburns(pretty, s2b, t=1.25, z0=1.08, z1=1.20, focus_y=0.40)
    # no extra text — let the "perfect" image breathe after "קיצור דרך"

    # 3) WIND CHAOS — hard cuts (tight)
    w1 = WORK / "w1_leaves.mp4"
    verticalize(VID / "colorful-maple-leaves-rustling-with-the-wind-7581_1080p.mp4", w1, ss=0.4, t=1.05)
    w1t = WORK / "w1t.mp4"
    overlay_text(w1, w1t, t_wind1)

    w2 = WORK / "w2_palm.mp4"
    verticalize(VID / "palm-trees-blowing-in-the-wind-2226_1080p.mp4", w2, ss=0.6, t=0.95)
    w2t = WORK / "w2t.mp4"
    overlay_text(w2, w2t, t_wind1)

    w3 = WORK / "w3_wave.mp4"
    verticalize(VID / "large-ocean-wave-5169_1080p.mp4", w3, ss=1.2, t=1.15)
    w3t = WORK / "w3t.mp4"
    overlay_text(w3, w3t, t_wind2)

    w4 = WORK / "w4_branches.mp4"
    verticalize(
        VID / "branches-of-yellow-maple-leaves-blowing-in-the-wind-3860_1080p.mp4",
        w4,
        ss=0.3,
        t=0.95,
    )
    w4t = WORK / "w4t.mp4"
    overlay_text(w4, w4t, t_wind2)

    # 4) Exposed lace — shame beat
    s4 = WORK / "s4_exposed.mp4"
    still_kenburns(
        IMG / "Hair_system_2.jpg",
        s4,
        t=1.55,
        z0=1.15,
        z1=1.38,
        focus_y=0.42,
        shake=True,
    )
    s4t = WORK / "s4t.mp4"
    overlay_text(s4, s4t, t_exposed)

    # 5) Done / fed up
    s5 = WORK / "s5_done.mp4"
    still_kenburns(IMG / "Wig_1.jpg", s5, t=1.45, z0=1.12, z1=1.28, focus_y=0.38)
    s5t = WORK / "s5t.mp4"
    overlay_text(s5, s5t, t_done)

    # 6) Product + CTA
    s6 = WORK / "s6_product.mp4"
    product_plate(s6, t=2.9)
    # stack product + CTA overlays
    s6a = WORK / "s6a.mp4"
    overlay_text(s6, s6a, t_prod)
    s6t = WORK / "s6t.mp4"
    overlay_text(s6a, s6t, t_cta)

    body = WORK / "body.mp4"
    concat(
        [s0t, s1t, s2at, s2b, w1t, w2t, w3t, w4t, s4t, s5t, s6t],
        body,
    )

    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(body),
        ],
        text=True,
    ).strip()
    dur = float(probe)

    # wind chaos roughly after hook+fake (~0.4+2+1.5+1.6 ≈ 5.5) for ~5.2s
    audio = WORK / "bed.wav"
    # chaos starts after cover+hook+market+pretty ≈ 0.35+1.55+1.15+1.25
    write_audio(audio, dur, wind_start=4.2, wind_end=8.4)

    mp4 = OUT / "MinoxShop_yt_wig_wind_v1.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
            str(mp4),
        ]
    )
    compact = OUT / "video_1.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(compact),
        ]
    )
    subprocess.run(["cp", str(compact), str(mp4)], check=True)

    # Cover still = first hook frame look
    cover = Image.open(IMG / "Hair_system.jpg").convert("RGB")
    sw, sh = cover.size
    sc = max(W / sw, H / sh) * 1.35
    cover = cover.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = cover.width // 2, int(cover.height * 0.50)
    cover = cover.crop((cx - W // 2, cy - H // 2, cx + W // 2, cy + H // 2))
    cover = ImageEnhance.Contrast(cover).enhance(1.12)
    ov = Image.open(t_hook).convert("RGBA")
    out = cover.convert("RGBA")
    out.alpha_composite(ov)
    cover_path = OUT / "MinoxShop_yt_wig_wind_v1_COVER.jpg"
    out.convert("RGB").save(cover_path, quality=93)

    for src, name in (
        (mp4, "DOWNLOAD_yt_wig_wind_v1.mp4"),
        (mp4, "MinoxShop_yt_wig_wind_v1.mp4"),
        (cover_path, "DOWNLOAD_yt_wig_wind_v1_COVER.jpg"),
        (cover_path, "MinoxShop_yt_wig_wind_v1_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-wig-wind-v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-wig-wind-v1-cover.jpg")], check=True)

    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
