#!/usr/bin/env python3
"""MINOX SHOP is calling — 3 spin frames (boxes perspective-warped only).

Frame 1 = exact source. Frames 2/3 = same UI plate, boxes yawed ±8° via
perspective warp (no redraw, no text regeneration).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reels" / "minox-calling-spin"
ASSETS = OUT / "assets"
FRAMES = OUT / "frames"
EXPORTS = ROOT / "exports"
SOCIAL = ROOT / "public" / "social"
ART = Path("/opt/cursor/artifacts")

SRC = ASSETS / "minox-calling-source.jpg"

# Tuned on the uploaded 1152×2048 calling still
LEFT_BB = (212, 569, 592, 1179)  # x0,y0,x1,y1 exclusive-ish
RIGHT_BB = (606, 570, 908, 1203)


def expand_bb(bb: tuple[int, int, int, int], pad: int, w: int, h: int) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = bb
    return (max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad))


def box_cutout(im: Image.Image, bb: tuple[int, int, int, int]) -> Image.Image:
    """Cut product box against blue call-screen background — keep packaging pixels."""
    x0, y0, x1, y1 = bb
    # Pad crop so rembg/chroma see full box, then re-crop
    pad = 8
    w, h = im.size
    cx0, cy0, cx1, cy1 = expand_bb(bb, pad, w, h)
    crop = im.crop((cx0, cy0, cx1, cy1)).convert("RGBA")
    arr = np.asarray(crop).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    # Strict blue call-screen bg (avoid eating white/silver pack panels)
    is_bg = (b > r + 35) & (b > g + 12) & (b > 85) & (r < 110) & ((b - np.maximum(r, g)) > 28)
    # Soft glow blobs around boxes
    is_bg |= (b > 100) & (r < 70) & (g < 95) & (b > r + 45) & ((arr.max(2) - arr.min(2)) < 55)
    alpha = np.where(is_bg, 0.0, 255.0)
    a = Image.fromarray(alpha.astype(np.uint8), "L")
    # Fill tiny holes inside pack, then gentle edge
    a = a.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    a = a.filter(ImageFilter.GaussianBlur(0.45))
    arr[..., 3] = np.asarray(a)
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    bb2 = out.getbbox()
    if bb2:
        out = out.crop(bb2)
    return out


def make_plate(im: Image.Image, bbs: list[tuple[int, int, int, int]]) -> Image.Image:
    """Remove boxes from source via OpenCV inpaint → static UI plate."""
    bgr = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    for bb in bbs:
        x0, y0, x1, y1 = expand_bb(bb, 6, w, h)
        mask[y0:y1, x0:x1] = 255
    # Dilate slightly so glow/shadow around boxes is cleared
    mask = cv2.dilate(mask, np.ones((7, 7), np.uint8), iterations=2)
    filled = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(filled, cv2.COLOR_BGR2RGB))


def yaw_perspective(rgba: Image.Image, degrees: float) -> Image.Image:
    """Mild 3D yaw via perspective warp. Positive = turn right (right edge closer)."""
    if abs(degrees) < 0.01:
        return rgba
    arr = np.asarray(rgba)
    h, w = arr.shape[:2]
    t = math.radians(degrees)
    # Gentle 8° yaw — keep packaging text sharp (small foreshorten + taper)
    foreshort = abs(math.cos(t))
    # Blend toward 1 so warp stays subtle/readable at 8°
    foreshort = 0.55 + 0.45 * foreshort
    new_w = max(8, int(round(w * foreshort)))
    taper = max(2, int(round(h * abs(math.sin(t)) * 0.28)))  # ~3–4% at 8°

    src = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    if degrees < 0:
        # Turn left — left edge closer (taller), right edge farther
        dst = np.float32(
            [
                [0, -taper * 0.1],
                [new_w - 1, taper],
                [new_w - 1, h - 1 - taper],
                [0, h - 1 + taper * 0.1],
            ]
        )
    else:
        # Turn right — right edge closer
        dst = np.float32(
            [
                [0, taper],
                [new_w - 1, -taper * 0.1],
                [new_w - 1, h - 1 + taper * 0.1],
                [0, h - 1 - taper],
            ]
        )

    # Expand canvas so negative coords fit
    pts = dst.reshape(-1, 2)
    min_x, min_y = pts.min(0)
    max_x, max_y = pts.max(0)
    off_x = max(0, int(math.ceil(-min_x)))
    off_y = max(0, int(math.ceil(-min_y)))
    dst2 = dst.copy()
    dst2[:, 0] += off_x
    dst2[:, 1] += off_y
    out_w = int(math.ceil(max_x + off_x)) + 1
    out_h = int(math.ceil(max_y + off_y)) + 1

    M = cv2.getPerspectiveTransform(src, dst2)
    warped = cv2.warpPerspective(
        arr,
        M,
        (out_w, out_h),
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )
    out = Image.fromarray(warped, "RGBA")
    bb = out.getbbox()
    return out.crop(bb) if bb else out


def soft_shadow(box: Image.Image, blur: float = 10.0, opacity: float = 0.35) -> Image.Image:
    a = box.split()[-1]
    sh = Image.new("RGBA", box.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda p: int(p * opacity)))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def paste_box(scene: Image.Image, box: Image.Image, center_xy: tuple[int, int], shadow: bool = True) -> None:
    cx, cy = center_xy
    x = int(cx - box.width / 2)
    y = int(cy - box.height / 2)
    if shadow:
        sh = soft_shadow(box)
        scene.alpha_composite(sh, (x + 4, y + 8))
        sh2 = soft_shadow(box, blur=16.0, opacity=0.18)
        scene.alpha_composite(sh2, (x + 2, y + 4))
    scene.alpha_composite(box, (x, y))


def compose_frame(
    plate: Image.Image,
    left: Image.Image,
    right: Image.Image,
    left_center: tuple[int, int],
    right_center: tuple[int, int],
    yaw_deg: float,
) -> Image.Image:
    scene = plate.convert("RGBA")
    L = yaw_perspective(left, yaw_deg)
    R = yaw_perspective(right, yaw_deg)
    paste_box(scene, L, left_center, shadow=abs(yaw_deg) > 0.01)
    paste_box(scene, R, right_center, shadow=abs(yaw_deg) > 0.01)
    return scene.convert("RGB")


def main() -> None:
    for p in (ASSETS, FRAMES, EXPORTS, SOCIAL, ART):
        p.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        raise SystemExit(f"Missing {SRC}")

    src = Image.open(SRC).convert("RGB")
    w, h = src.size

    left_bb = LEFT_BB
    right_bb = RIGHT_BB
    left = box_cutout(src, left_bb)
    right = box_cutout(src, right_bb)
    left.save(ASSETS / "box-mens-cutout.png")
    right.save(ASSETS / "box-womens-cutout.png")

    plate = make_plate(src, [left_bb, right_bb])
    plate.save(ASSETS / "calling-plate-no-boxes.jpg", quality=95, progressive=False)

    # Centers of original boxes (anchor for all frames)
    left_center = ((left_bb[0] + left_bb[2]) // 2, (left_bb[1] + left_bb[3]) // 2)
    right_center = ((right_bb[0] + right_bb[2]) // 2, (right_bb[1] + right_bb[3]) // 2)

    # Frame 1 — EXACT source (UI + boxes untouched)
    f1 = src.copy()
    # Frame 2 — both yawed 8° left
    f2 = compose_frame(plate, left, right, left_center, right_center, yaw_deg=-8.0)
    # Frame 3 — both yawed 8° right
    f3 = compose_frame(plate, left, right, left_center, right_center, yaw_deg=8.0)

    outs = [
        (f1, "frame1_front.jpg", "MinoxShop_calling_spin_01_front.jpg"),
        (f2, "frame2_yaw_left.jpg", "MinoxShop_calling_spin_02_left.jpg"),
        (f3, "frame3_yaw_right.jpg", "MinoxShop_calling_spin_03_right.jpg"),
    ]
    for img, frame_name, export_name in outs:
        for dest in (
            FRAMES / frame_name,
            OUT / export_name,
            EXPORTS / export_name,
            ART / export_name,
            ART / f"DOWNLOAD_{export_name}",
        ):
            img.save(dest, "JPEG", quality=95, optimize=True, progressive=False)
            print("wrote", dest)

    # Also a contact strip for QA
    strip_h = 640
    thumbs = []
    for img, _, _ in outs:
        t = img.copy()
        t.thumbnail((360, strip_h))
        thumbs.append(t)
    strip = Image.new("RGB", (sum(t.width for t in thumbs) + 16, max(t.height for t in thumbs) + 8), (10, 20, 50))
    x = 8
    for t in thumbs:
        strip.paste(t, (x, 4))
        x += t.width + 4
    strip.save(ART / "qa_calling_spin_strip.jpg", quality=92, progressive=False)

    (OUT / "meta.json").write_text(
        json.dumps(
            {
                "source": "user_minox_calling_image",
                "method": "cutout_perspective_yaw_only",
                "frame1": "exact_source",
                "yaw_degrees": [-8, 8],
                "ui": "unchanged_plate",
                "box_text": "warped_pixels_only_no_redraw",
            },
            indent=2,
        )
        + "\n"
    )
    (OUT / "DOWNLOAD.md").write_text(
        "# Download\n\n"
        "1. `MinoxShop_calling_spin_01_front.jpg` — exact source\n"
        "2. `MinoxShop_calling_spin_02_left.jpg` — boxes yaw −8°\n"
        "3. `MinoxShop_calling_spin_03_right.jpg` — boxes yaw +8°\n"
    )
    (ASSETS / "SOURCE.md").write_text(
        "# Source\n\nUser-uploaded MINOX SHOP is calling still. "
        "UI locked. Boxes cut out and perspective-warped only — no packaging redraw.\n"
    )
    print("done", src.size)


if __name__ == "__main__":
    main()
