#!/usr/bin/env python3
"""Deterministic text overlay for corrected labels (PIL).

Usage:
  draw_text.py --image INPUT.png --texts specs.json --output OUTPUT.png

specs.json is a list of text specs:
  [{"text": "MMPs", "x": 120, "y": 40, "size": 18, "color": "#000000",
    "font": "/usr/share/fonts/.../Arial.ttf", "anchor": "mm",
    "background": "#FFFFFF", "box": [x0, y0, x1, y1]}]

- If "background" is given, the bounding box (or a padded box around the text)
  is filled with that color first (to erase the old label).
- "font" may be omitted to use Pillow's default bitmap font (Latin only);
  for CJK text a TrueType CJK font path is required, otherwise the line is
  skipped and reported.
Exit: 0 ok, 1 partial (some texts skipped), 2 usage/input error.
"""
import argparse
import json
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception as e:  # noqa: BLE001
    print("Pillow is required: %s" % e, file=sys.stderr)
    sys.exit(2)

CJK_FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def load_font(family, size):
    """Return (font, is_truetype). Falls back to Pillow's built-in bitmap font
    for Latin text; CJK text needs a TrueType CJK font."""
    if family and os.path.exists(family):
        try:
            return ImageFont.truetype(family, size), True
        except Exception:  # noqa: BLE001
            pass
    for c in CJK_FONT_CANDIDATES:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size), True
            except Exception:  # noqa: BLE001
                continue
    try:
        return ImageFont.load_default(), False
    except Exception:  # noqa: BLE001
        return None, False


def has_cjk(text):
    return any('\u4e00' <= ch <= '\u9fff' for ch in text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--texts", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    if not os.path.exists(args.image):
        print("image missing: %s" % args.image, file=sys.stderr)
        return 2
    with open(args.texts, "r", encoding="utf-8-sig") as f:
        specs = json.load(f)
    if not isinstance(specs, list):
        print("texts must be a JSON list", file=sys.stderr)
        return 2

    img = Image.open(args.image).convert("RGB")
    draw = ImageDraw.Draw(img)
    skipped = []

    for i, s in enumerate(specs):
        text = s.get("text", "")
        if not text:
            continue
        size = int(s.get("size", 14))
        color = s.get("color", "#000000")
        font, is_truetype = load_font(s.get("font"), size)
        if font is None or (has_cjk(text) and not is_truetype):
            skipped.append({"index": i, "text": text, "reason": "no usable font"})
            continue
        # erase old label if a background/box is provided
        box = s.get("box")
        bg = s.get("background")
        if bg and box and len(box) == 4:
            draw.rectangle([int(box[0]), int(box[1]), int(box[2]), int(box[3])],
                           fill=bg)
        elif bg:
            # estimate bbox and pad
            try:
                bb = draw.textbbox((0, 0), text, font=font)
                pad = int(size * 0.5)
                x, y = int(s.get("x", 0)), int(s.get("y", 0))
                draw.rectangle([x - pad, y - pad,
                                x + (bb[2] - bb[0]) + pad,
                                y + (bb[3] - bb[1]) + pad], fill=bg)
            except Exception:  # noqa: BLE001
                pass
        draw.text((int(s.get("x", 0)), int(s.get("y", 0))), text,
                  font=font, fill=color, anchor=s.get("anchor", "la"))

    img.save(args.output)
    print(json.dumps({"output": args.output, "skipped": skipped},
                     ensure_ascii=False, indent=2))
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
