"""Check every rendered slide for content that runs off the page.

    python scripts/check_deck_layout.py /tmp/deck/png

The design puts a full-width band along the top and a full-height bar on the left of the cover, so a
naive ink bounding box always reports a hit at the edge. Full-width rows are detected and skipped,
and only the outer edge columns are tested for a full-height bar. All bbox work uses PIL crops, which
run in C — a per-pixel Python loop over 18 slides takes a minute for nothing.
"""
from __future__ import annotations

import glob
import sys

from PIL import Image

MARGIN_FRAC = 0.025   # ~0.33 in on a 13.33 in slide
BAND_FRAC = 0.97      # a row this full is a decorative band
EDGE_COLS = 48        # how far in from each side a full-height bar can start


def ink_box(image: Image.Image):
    return image.point(lambda v: 255 if v < 245 else 0).getbbox()


def main() -> None:
    for path in sorted(glob.glob(f"{sys.argv[1]}/s*.png")):
        image = Image.open(path).convert("L")
        width, height = image.size
        binary = image.point(lambda v: 255 if v < 245 else 0)
        pixels = binary.load()

        # rows that are almost entirely ink are the top band (or a dark cover) — skip them
        first_row = None
        last_row = None
        for y in range(height):
            row_ink = sum(1 for x in range(0, width, 4) if pixels[x, y])
            if row_ink == 0 or row_ink > (width / 4) * BAND_FRAC:
                continue
            if first_row is None:
                first_row = y
            last_row = y
        if first_row is None:
            print(f"{path.rsplit('/', 1)[-1]}: chỉ có nền")
            continue

        body = binary.crop((0, first_row, width, last_row + 1))
        box = body.getbbox()
        left, _, right, _ = box

        # a full-height bar (the cover's left stripe) is decoration, not overflow
        for x in range(0, EDGE_COLS):
            if all(pixels[x, y] for y in range(0, height, 4)):
                left = max(left, x + 1)
        for x in range(width - 1, width - EDGE_COLS, -1):
            if all(pixels[x, y] for y in range(0, height, 4)):
                right = min(right, x - 1)

        issues = []
        if left < width * MARGIN_FRAC:
            issues.append(f"trái {left}px")
        if right > width * (1 - MARGIN_FRAC):
            issues.append(f"phải {width - right}px")
        if first_row < height * MARGIN_FRAC:
            issues.append(f"trên {first_row}px")
        if last_row > height * (1 - MARGIN_FRAC):
            issues.append(f"dưới {height - last_row}px")
        name = path.rsplit("/", 1)[-1]
        print(f"{name}: {'sát mép -> ' + ', '.join(issues) if issues else 'trong lề'}")


if __name__ == "__main__":
    main()
