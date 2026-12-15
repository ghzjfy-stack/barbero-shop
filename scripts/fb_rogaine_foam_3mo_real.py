#!/usr/bin/env python3
"""FB 4:5 — native iPhone bathroom plate + official box only.

Keeps real hand/can/sink/wood from phone footage. Removes toothbrush.
Adds official 3-month box with contact shadow. No pasted fake cans.
No generative label redraw.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "fb-rogaine-foam-3mo-real"
ASSETS = OUT / "assets"
WORK = OUT / "out"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

BOX = ASSETS / "rogaine-foam-box-3mo-official.png"
VANITY = ASSETS / "vanity_plate_real.jpg"
LOGO = ASSETS / "minox-logo.png"
W, H = 1080, 1350


def compose() -> Image.Image:
    plate = Image.open(VANITY).convert("RGB")
    if plate.size != (W, H):
        plate = plate.resize((W, H), Image.Resampling.LANCZOS)
    comp = plate.convert("RGBA")

    box = Image.open(BOX).convert("RGBA")
    bh = int(H * 0.46)
    box = box.resize((max(1, int(box.width * bh / box.height)), bh), Image.Resampling.LANCZOS)
    box.putalpha(box.split()[-1].filter(ImageFilter.GaussianBlur(0.25)))
    bx = W - box.width - int(W * 0.025)
    by = int(H * 0.38)

    bw, bhh = box.size
    bsh = Image.new("RGBA", (bw + 80, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(bsh)
    d.ellipse((10, 35, bw + 50, 105), fill=(45, 50, 58, 170))
    bsh = bsh.filter(ImageFilter.GaussianBlur(15))
    comp.alpha_composite(bsh, (bx - 15, by + bhh - 35))
    bsh2 = bsh.filter(ImageFilter.GaussianBlur(12))
    bsh2.putalpha(bsh2.split()[-1].point(lambda p: int(p * 0.4)))
    comp.alpha_composite(bsh2, (bx + 8, by + bhh - 22))
    comp.alpha_composite(box, (bx, by))

    out = ImageEnhance.Color(comp.convert("RGB")).enhance(1.02)
    g = np.random.default_rng(8).normal(0, 1.4, (H, W, 1)).astype(np.float32)
    out = Image.fromarray(np.clip(np.asarray(out).astype(np.float32) + g, 0, 255).astype(np.uint8), "RGB")

    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        lw = int(W * 0.10)
        logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.Resampling.LANCZOS)
        logo.putalpha(logo.split()[-1].point(lambda p: int(p * 0.30)))
        r = out.convert("RGBA")
        r.alpha_composite(logo, (W - logo.width - 12, H - logo.height - 10))
        out = r.convert("RGB")
    return out


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    img = compose()
    paths = [
        WORK / "feed_4x5.jpg",
        OUT / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        EXPORTS / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        SOCIAL / "fb_rogaine_foam_3mo_real.jpg",
        ART / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        ART / "DOWNLOAD_fb_rogaine_foam_3mo_real.jpg",
        ART / "fb_rogaine_foam_3mo_real_4x5.jpg",
        ART / "fb_rogaine_foam_3mo_qa.jpg",
    ]
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, "JPEG", quality=94, optimize=True, progressive=True)
        print("wrote", p)
    meta = {
        "format": "facebook_4x5",
        "size": [W, H],
        "method": "native_iphone_bathroom_plus_official_box",
        "hand_can": "real_phone_footage_kept_in_plate",
        "box": "official_3mo_untouched",
        "removed": ["toothbrush", "pasted_extra_cans"],
        "no_ai_label_redraw": True,
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
