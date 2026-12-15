#!/usr/bin/env python3
"""Facebook 4:5 still — REAL product pixels + REAL bathroom plate.

No generative redraw of labels/box. Official Rogaine.com single-can + 3-month
box cutouts are composited onto a real iPhone bathroom vanity frame, with a
real hand+can from the same phone footage. Labels stay untouched.
"""

from __future__ import annotations

import json
import shutil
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

OFFICIAL_CAN = ASSETS / "rogaine-foam-can-official.png"
OFFICIAL_BOX = ASSETS / "rogaine-foam-box-3mo-official.png"
HAND_CAN = ASSETS / "hand_hold_real.png"  # real phone hand + can (labels from real footage)
VANITY = ASSETS / "vanity_plate_real.jpg"
SRC_PACK = ASSETS / "rogaine-foam-3mo-official.jpg"

_logo_cands = list(ROOT.glob("reels/**/minox-logo.png"))
LOGO = _logo_cands[0] if _logo_cands else None

W, H = 1080, 1350  # Facebook 4:5


def _ensure_rgba(im: Image.Image) -> Image.Image:
    return im.convert("RGBA") if im.mode != "RGBA" else im


def soft_shadow(alpha: Image.Image, blur: float = 14.0, opacity: float = 0.38) -> Image.Image:
    a = alpha.filter(ImageFilter.GaussianBlur(blur))
    a = ImageEnhance.Brightness(a).enhance(opacity)
    sh = Image.new("RGBA", alpha.size, (20, 14, 10, 0))
    sh.putalpha(a)
    return sh


def contact_shadow(w: int, h: int, strength: float = 0.45) -> Image.Image:
    """Soft elliptical contact shadow under a standing can."""
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    # ellipse near bottom
    d.ellipse((int(w * 0.08), int(h * 0.78), int(w * 0.92), int(h * 0.98)), fill=(18, 12, 8, int(210 * strength)))
    return sh.filter(ImageFilter.GaussianBlur(max(3, w // 18)))


def make_towel(w: int, h: int) -> Image.Image:
    """Soft white towel plane (fabric folds) — no product, scene only."""
    rng = np.random.default_rng(7)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    folds = 0.55 + 0.18 * np.sin(xx * 9 + yy * 2.2) + 0.10 * np.sin(yy * 14)
    folds = np.clip(folds + rng.normal(0, 0.02, folds.shape).astype(np.float32), 0.35, 0.95)
    base = np.array([248, 246, 242], np.float32)
    shade = np.array([210, 206, 200], np.float32)
    rgb = base * folds[..., None] + shade * (1.0 - folds[..., None])
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # soft alpha edges + slight blur (out of focus behind products)
    a = np.ones((h, w), np.float32) * 230
    a[: int(h * 0.08)] *= np.linspace(0.2, 1, int(h * 0.08))[:, None]
    a[:, : int(w * 0.1)] *= np.linspace(0.15, 1, int(w * 0.1))[None, :]
    a[:, -int(w * 0.1) :] *= np.linspace(1, 0.2, int(w * 0.1))[None, :]
    im.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "L"))
    return im.filter(ImageFilter.GaussianBlur(1.6))


def steam_layer(w: int, h: int) -> Image.Image:
    rng = np.random.default_rng(3)
    noise = rng.normal(0.5, 0.25, (h, w)).astype(np.float32)
    n = Image.fromarray(np.clip(noise * 255, 0, 255).astype(np.uint8), "L").filter(
        ImageFilter.GaussianBlur(28)
    )
    arr = np.asarray(n).astype(np.float32) / 255.0
    yy = np.linspace(1, 0, h)[:, None]
    mask = np.clip(arr * 0.55 * yy, 0, 1)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = 245
    rgba[..., 3] = (mask * 70).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def build_vanity_plate() -> Image.Image:
    """4:5 plate — real phone bathroom (pre-cleaned wood shelf in assets)."""
    vanity = Image.open(VANITY).convert("RGB")
    if vanity.size != (W, H):
        vanity = vanity.resize((W, H), Image.Resampling.LANCZOS)
    # Slight warmth + light grain (iPhone)
    plate = ImageEnhance.Color(vanity).enhance(1.03)
    plate = ImageEnhance.Contrast(plate).enhance(1.02)
    g = np.random.default_rng(11).normal(0, 2.8, (H, W, 1)).astype(np.float32)
    base = np.asarray(plate).astype(np.float32) + g
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


def paste(base: Image.Image, layer: Image.Image, xy: tuple[int, int]) -> None:
    base.alpha_composite(layer, dest=xy)


def compose() -> Image.Image:
    plate = build_vanity_plate().convert("RGBA")

    # No fake towel overlay — real subway tiles from phone plate stay visible.

    can = _ensure_rgba(Image.open(OFFICIAL_CAN))
    box = _ensure_rgba(Image.open(OFFICIAL_BOX))
    held = _ensure_rgba(Image.open(HAND_CAN))

    # Two standing official cans (full Rogaine text) + one real held can + box
    can_h = int(H * 0.46)
    scale = can_h / can.height
    can = can.resize((max(1, int(can.width * scale)), can_h), Image.Resampling.LANCZOS)

    box_h = int(H * 0.48)
    bscale = box_h / box.height
    box = box.resize((max(1, int(box.width * bscale)), box_h), Image.Resampling.LANCZOS)

    # Real hand+can from phone — keep natural tilt; keep smaller so it fits left of box
    held_h = int(H * 0.50)
    hscale = held_h / held.height
    held = held.resize((max(1, int(held.width * hscale)), held_h), Image.Resampling.LANCZOS)

    shelf_y = int(H * 0.78)
    gap = int(W * 0.018)
    left_x = int(W * 0.04)

    can1_xy = (left_x, shelf_y - can.height)
    can2_xy = (left_x + can.width + gap, shelf_y - can.height)
    # Held can clear of box — sit between can2 and box
    held_xy = (
        can2_xy[0] + can.width + gap,
        shelf_y - held.height + int(H * 0.035),
    )
    box_xy = (
        W - box.width - int(W * 0.03),
        shelf_y - box.height + int(H * 0.008),
    )
    # If held overlaps box, nudge held left
    if held_xy[0] + held.width > box_xy[0] - 8:
        held_xy = (max(can2_xy[0] + can.width + 6, box_xy[0] - held.width - 10), held_xy[1])

    # Contact shadows under standing cans + box
    for xy, layer in ((can1_xy, can), (can2_xy, can), (box_xy, box)):
        sh = contact_shadow(layer.width, max(36, layer.height // 9), strength=0.50)
        paste(plate, sh, (xy[0], shelf_y - sh.height // 3))

    ha = held.split()[-1]
    hsh = soft_shadow(ha, blur=16, opacity=0.30)
    paste(plate, hsh, (held_xy[0] + 10, held_xy[1] + 22))

    paste(plate, can, can1_xy)
    paste(plate, can, can2_xy)
    paste(plate, held, held_xy)
    paste(plate, box, box_xy)

    # Very light steam (keep subtle — heavy steam reads as fog/fake)
    steam = steam_layer(W, H)
    sa = steam.split()[-1].point(lambda p: int(p * 0.45))
    steam.putalpha(sa)
    paste(plate, steam, (0, 0))

    # Tiny logo watermark bottom corner (brand site)
    if LOGO and LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        lw = int(W * 0.12)
        logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.Resampling.LANCZOS)
        logo.putalpha(logo.split()[-1].point(lambda p: int(p * 0.45)))
        paste(plate, logo, (W - logo.width - 16, H - logo.height - 14))

    out = plate.convert("RGB")
    out = ImageEnhance.Sharpness(out).enhance(1.04)
    return out


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    SOCIAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)

    missing = [p for p in (OFFICIAL_CAN, OFFICIAL_BOX, HAND_CAN, VANITY) if not p.exists()]
    if missing:
        raise SystemExit(f"Missing assets: {missing}")

    img = compose()
    names = [
        WORK / "feed_4x5.jpg",
        OUT / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        EXPORTS / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        SOCIAL / "fb_rogaine_foam_3mo_real.jpg",
        ART / "MinoxShop_fb_rogaine_foam_3mo_real.jpg",
        ART / "DOWNLOAD_fb_rogaine_foam_3mo_real.jpg",
        ART / "fb_rogaine_foam_3mo_real_4x5.jpg",
        ART / "fb_rogaine_foam_3mo_qa.jpg",
    ]
    for p in names:
        p.parent.mkdir(parents=True, exist_ok=True)
        img.save(p, "JPEG", quality=93, optimize=True, progressive=True)
        print("wrote", p)

    meta = {
        "format": "facebook_4x5",
        "size": [W, H],
        "method": "official_pixels_composite_on_real_iphone_vanity",
        "standing_cans": "2x_official_cdn_full_label",
        "held_can": "real_iphone_hand_and_can_from_IMG_0232",
        "box": "untouched_official_3mo_box_cutout",
        "scene": "real_bathroom_vanity_plate",
        "no_ai_label_redraw": True,
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("done")


if __name__ == "__main__":
    main()
