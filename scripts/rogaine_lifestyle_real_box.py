#!/usr/bin/env python3
"""Lifestyle still: scalp + derma roller + REAL Rogaine box cutout.

Packaging pixels are never redrawn — rembg cutout of the user/real product photo only.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from rembg import remove

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "rogaine-lifestyle-real-box"
ASSETS = OUT / "assets"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

LIFE = ASSETS / "lifestyle-scalp-roller-base.jpg"
BOX_SRC = ASSETS / "rogaine-box-real-34.jpg"
BOX_CUT = ASSETS / "rogaine-box-cutout.png"

W, H = 1080, 1350


def ensure_cutout() -> Image.Image:
    if BOX_CUT.exists():
        return Image.open(BOX_CUT).convert("RGBA")
    src = Image.open(BOX_SRC).convert("RGB")
    box = remove(src)
    bb = box.getbbox()
    if bb:
        box = box.crop(bb)
    a = box.split()[-1].filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.35))
    box.putalpha(a)
    bb = box.getbbox()
    if bb:
        box = box.crop(bb)
    box.save(BOX_CUT)
    return box


def compose() -> Image.Image:
    life = Image.open(LIFE).convert("RGB")
    box = ensure_cutout()

    scale = max(W / life.width, H / life.height)
    lw, lh = int(life.width * scale), int(life.height * scale)
    life_r = life.resize((lw, lh), Image.Resampling.LANCZOS)
    x0 = (lw - W) // 2
    y0 = max(0, (lh - H) // 2 - 20)
    scene = life_r.crop((x0, y0, x0 + W, y0 + H)).convert("RGBA")

    target_h = int(H * 0.48)
    scale_b = target_h / box.height
    bw = max(1, int(box.width * scale_b))
    bh = max(1, int(box.height * scale_b))
    box_r = box.resize((bw, bh), Image.Resampling.LANCZOS)

    bx = W - bw - int(W * 0.035)
    by = int(H * 0.28)

    sh = Image.new("RGBA", (bw + 90, 90), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((15, 25, bw + 55, 78), fill=(35, 25, 18, 100))
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    scene.alpha_composite(sh, (bx - 15, by + bh - 42))
    sh2 = sh.filter(ImageFilter.GaussianBlur(16))
    sh2.putalpha(sh2.split()[-1].point(lambda p: int(p * 0.4)))
    scene.alpha_composite(sh2, (bx + 10, by + bh - 30))
    sh3 = Image.new("RGBA", (bw + 30, 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh3).ellipse((4, 8, bw + 20, 34), fill=(25, 18, 12, 80))
    sh3 = sh3.filter(ImageFilter.GaussianBlur(7))
    scene.alpha_composite(sh3, (bx + 2, by + bh - 16))

    ba = np.asarray(box_r).astype(np.float32)
    xx = np.linspace(1.04, 0.96, ba.shape[1], dtype=np.float32)[None, :, None]
    yy = np.linspace(1.02, 0.98, ba.shape[0], dtype=np.float32)[:, None, None]
    ba[..., :3] = np.clip(ba[..., :3] * xx * yy, 0, 255)
    ba[..., 0] = np.clip(ba[..., 0] * 1.01, 0, 255)
    ba[..., 2] = np.clip(ba[..., 2] * 0.99, 0, 255)
    box_r = Image.fromarray(ba.astype(np.uint8), "RGBA")
    scene.alpha_composite(box_r, (bx, by))

    out = scene.convert("RGB")
    out = ImageEnhance.Color(out).enhance(1.02)
    out = ImageEnhance.Contrast(out).enhance(1.02)
    g = np.random.default_rng(11).normal(0, 1.2, (H, W, 1)).astype(np.float32)
    out = Image.fromarray(np.clip(np.asarray(out).astype(np.float32) + g, 0, 255).astype(np.uint8), "RGB")
    return out


def main() -> None:
    for p in (ASSETS, OUT, EXPORTS, SOCIAL, ART):
        p.mkdir(parents=True, exist_ok=True)
    if not LIFE.exists() or not BOX_SRC.exists():
        raise SystemExit(f"Missing assets under {ASSETS}")

    img = compose()
    for p in (
        OUT / "MinoxShop_rogaine_lifestyle_real_box.jpg",
        EXPORTS / "MinoxShop_rogaine_lifestyle_real_box.jpg",
        SOCIAL / "rogaine_lifestyle_real_box.jpg",
        ART / "DOWNLOAD_rogaine_lifestyle_real_box.jpg",
        ART / "rogaine_lifestyle_real_box.jpg",
    ):
        img.save(p, "JPEG", quality=95, optimize=True, progressive=False)
        print("wrote", p)
    print("done", img.size)


if __name__ == "__main__":
    main()
