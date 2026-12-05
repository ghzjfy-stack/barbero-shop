#!/usr/bin/env python3
"""YouTube Shorts — real stock footage edit (Coverr + Commons).

No AI morph. Real motion clips + real baldness photos.
~15.5s · 1080×1920 · 30fps · near-silent bed
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 15.5
N = int(round(FPS * DUR))

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "yt-ugc-stock-real-v1"
RAW = OUT / "assets" / "raw"
VID = RAW / "vid"
WORK = OUT / "out" / "clips"
FRAMES = OUT / "out" / "frames"
ART = Path("/opt/cursor/artifacts")
SOCIAL = ROOT / "public" / "social"

SANS = "/usr/share/fonts/truetype/croscore/Arimo-Bold.ttf"
BONE = (248, 244, 236)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(SANS, size)


def measure(text: str, fnt: ImageFont.FreeTypeFont):
    bb = fnt.getbbox(text)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def text_png(path: Path, lines: list[str], *, size: int = 54, y: int = 220) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(size)
    sizes = [measure(ln, fnt) for ln in lines]
    line_h = max(th for _, th, _ in sizes) + 12
    for i, ln in enumerate(lines):
        tw, th, bb = sizes[i]
        x = (W - tw) // 2 - bb[0]
        yy = y + i * line_h
        d.text((x + 2, yy + 3), ln, font=fnt, fill=(0, 0, 0, 200))
        d.text((x, yy), ln, font=fnt, fill=(*BONE, 255))
    layer.save(path)


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def verticalize(src: Path, dst: Path, *, ss: float, t: float, zoom: float = 1.15, focus_y: float = 0.45) -> None:
    """Crop landscape/any clip to 9:16 with slight zoom + phone grade."""
    # scale to cover 1080x1920 then crop center-biased
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},"
        f"eq=contrast=1.08:saturation=0.92:brightness=0.02,"
        f"unsharp=5:5:0.4:5:5:0.0"
    )
    run(
        [
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(t), "-i", str(src),
            "-vf", vf, "-r", str(FPS), "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(dst),
        ]
    )


def still_kenburns(src: Path, dst: Path, *, t: float, z0: float = 1.12, z1: float = 1.28) -> None:
    """Photo → vertical motion clip (slow push-in)."""
    # Use zoompan for Ken Burns
    # d = frames
    frames = max(1, int(round(t * FPS)))
    # First fit photo into cover then zoompan
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"zoompan=z='{z0}+({z1}-{z0})*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*0.38-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.1:saturation=0.9:brightness=0.03,"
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


def product_plate(dst: Path, *, t: float) -> None:
    men = Image.open(OUT / "assets" / "product_men.png").convert("RGB")
    # warm field
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:] = (24, 18, 14)
    yy, xx = np.mgrid[0:H, 0:W]
    spot = np.clip(1.2 - np.sqrt(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.4) / (H * 0.5)) ** 2), 0, 1)
    arr += np.array((80, 52, 30), np.float32) * spot[..., None] ** 1.15
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # card
    card_w, card_h = 860, 860
    card = Image.new("RGB", (card_w, card_h), (246, 242, 236))
    sw, sh = men.size
    sc = min((card_w - 90) / sw, (card_h - 90) / sh)
    nw, nh = int(sw * sc), int(sh * sc)
    kit = men.resize((nw, nh), Image.Resampling.LANCZOS)
    card.paste(kit, ((card_w - nw) // 2, (card_h - nh) // 2))
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=40, fill=255)
    rgba = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    rgba.paste(card, (0, 0))
    rgba.putalpha(mask)

    canv = base.convert("RGBA")
    ox, oy = (W - card_w) // 2, int(H * 0.26)
    shad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shad).rounded_rectangle([ox + 12, oy + 18, ox + card_w + 12, oy + card_h + 18], radius=40, fill=(0, 0, 0, 100))
    shad = shad.filter(ImageFilter.GaussianBlur(24))
    canv.alpha_composite(shad)
    canv.alpha_composite(rgba, (ox, oy))
    still = canv.convert("RGB")
    still = ImageEnhance.Contrast(still).enhance(1.05)
    tmp = WORK / "product_still.jpg"
    still.save(tmp, quality=94)
    still_kenburns(tmp, dst, t=t, z0=1.0, z1=1.06)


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


def write_audio(path: Path, dur: float) -> None:
    sr = 44100
    n = int(sr * dur)
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    a = 0.015
    for i in range(1, n):
        out[i] = out[i - 1] + a * (noise[i] - out[i - 1])
    out *= 0.012
    pcm = (np.clip(out, -0.3, 0.3) * 32767).astype(np.int16)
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

    # Ensure product asset present
    if not (OUT / "assets" / "product_men.png").exists():
        src = ROOT / "reels" / "yt-foam-weeks-v11" / "assets" / "rogaine-foam-men.png"
        (OUT / "assets").mkdir(parents=True, exist_ok=True)
        subprocess.run(["cp", str(src), str(OUT / "assets" / "product_men.png")], check=True)

    # Text overlays
    t1 = WORK / "txt_see.png"
    t2 = WORK / "txt_shave.png"
    t3 = WORK / "txt_wait.png"
    t4 = WORK / "txt_foam.png"
    t5 = WORK / "txt_cta.png"
    text_png(t1, ["רואה את זה?"], size=58, y=210)
    text_png(t2, ["חשבתי לגלח", "ולגמור עם זה"], size=50, y=230)
    text_png(t3, ["רגע."], size=64, y=240)
    text_png(t4, ["קצף מקורי מארה״ב"], size=46, y=200)
    text_png(t5, ["הקישור בתגובה", "עד הבית"], size=46, y=H - 300)

    # --- Build segments (honest story, no fake after morph) ---
    # 1) Hook: real crown thinning photo (mphl)
    s1 = WORK / "s1_hook.mp4"
    still_kenburns(RAW / "mphl.jpg", s1, t=2.4, z0=1.2, z1=1.45)
    s1t = WORK / "s1t.mp4"
    overlay_text(s1, s1t, t1)

    # 2) Clipper / shave thought — real barber cutting video
    s2 = WORK / "s2_cut.mp4"
    verticalize(VID / "barber-cutting-hair-8748_1080p.mp4", s2, ss=1.0, t=3.0)
    s2t = WORK / "s2t.mp4"
    overlay_text(s2, s2t, t2)

    # 3) Mirror / phone moment — real video
    s3 = WORK / "s3_mirror.mp4"
    phone_vid = VID / "asian-man-using-his-a-smartphone-as-a-mirror-5260_1080p.mp4"
    if phone_vid.exists():
        verticalize(phone_vid, s3, ss=0.5, t=2.4)
    else:
        still_kenburns(RAW / "bathroom_mirror.jpg", s3, t=2.4, z0=1.05, z1=1.15)
    s3t = WORK / "s3t.mp4"
    overlay_text(s3, s3t, t3)

    # 4) Grooming / comb — real motion, then product
    s4a = WORK / "s4a_comb.mp4"
    verticalize(VID / "combing-a-man-s-hair-2623_1080p.mp4", s4a, ss=0.8, t=2.2)
    s4at = WORK / "s4at.mp4"
    overlay_text(s4a, s4at, t4)

    s4b = WORK / "s4b_product.mp4"
    product_plate(s4b, t=3.2)
    s4bt = WORK / "s4bt.mp4"
    overlay_text(s4b, s4bt, t5)

    # Cover hold (first 0.35s) from mphl for YouTube frame pick
    cover_clip = WORK / "s0_cover.mp4"
    still_kenburns(RAW / "mphl.jpg", cover_clip, t=0.40, z0=1.35, z1=1.38)
    cover_t = WORK / "s0t.mp4"
    overlay_text(cover_clip, cover_t, t1)

    body = WORK / "body.mp4"
    concat([cover_t, s1t, s2t, s3t, s4at, s4bt], body)

    # Audio + mux
    audio = WORK / "bed.wav"
    # get duration
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(body)],
        text=True,
    ).strip()
    dur = float(probe)
    write_audio(audio, dur)

    mp4 = OUT / "MinoxShop_yt_ugc_stock_real_v1.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(body), "-i", str(audio),
            "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart",
            str(mp4),
        ]
    )
    compact = OUT / "video_1.mp4"
    run(
        [
            "ffmpeg", "-y", "-i", str(mp4),
            "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
            str(compact),
        ]
    )
    subprocess.run(["cp", str(compact), str(mp4)], check=True)

    # Cover still
    cover = Image.open(RAW / "mphl.jpg").convert("RGB")
    # cover fit
    sw, sh = cover.size
    sc = max(W / sw, H / sh) * 1.35
    cover = cover.resize((int(sw * sc), int(sh * sc)), Image.Resampling.LANCZOS)
    cx, cy = cover.width // 2, int(cover.height * 0.38)
    cover = cover.crop((cx - W // 2, cy - H // 2, cx + W // 2, cy + H // 2))
    cover = ImageEnhance.Contrast(cover).enhance(1.12)
    dlayer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # reuse text
    ov = Image.open(t1).convert("RGBA")
    out = cover.convert("RGBA")
    out.alpha_composite(ov)
    cover_path = OUT / "MinoxShop_yt_ugc_stock_real_v1_COVER.jpg"
    out.convert("RGB").save(cover_path, quality=93)

    for src, name in (
        (mp4, "DOWNLOAD_yt_ugc_stock_real_v1.mp4"),
        (mp4, "MinoxShop_yt_ugc_stock_real_v1.mp4"),
        (cover_path, "DOWNLOAD_yt_ugc_stock_real_v1_COVER.jpg"),
        (cover_path, "MinoxShop_yt_ugc_stock_real_v1_COVER.jpg"),
    ):
        subprocess.run(["cp", str(src), str(ART / name)], check=True)
    subprocess.run(["cp", str(mp4), str(SOCIAL / "yt-ugc-stock-real-v1.mp4")], check=True)
    subprocess.run(["cp", str(cover_path), str(SOCIAL / "yt-ugc-stock-real-v1-cover.jpg")], check=True)

    print(f"done → {mp4} ({mp4.stat().st_size // 1024} KB) dur≈{dur:.1f}s", flush=True)


if __name__ == "__main__":
    main()
