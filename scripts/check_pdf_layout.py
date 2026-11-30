"""Cheap layout check for a rendered PDF: text past the right margin, and pages that are nearly empty."""
import sys

import pdfplumber

path = sys.argv[1]
RIGHT_LIMIT_PT = (210 - 25) * 72 / 25.4  # A4 width minus the 25 mm right margin
LEFT_LIMIT_PT = 25 * 72 / 25.4

with pdfplumber.open(path) as pdf:
    print(f"pages: {len(pdf.pages)}")
    for number, page in enumerate(pdf.pages, 1):
        words = page.extract_words()
        overflow = [w for w in words if w["x1"] > RIGHT_LIMIT_PT + 2 or w["x0"] < LEFT_LIMIT_PT - 2]
        text = page.extract_text() or ""
        note = ""
        if len(text) < 300:
            note += f"  [gần trống: {len(text)} ký tự]"
        if overflow:
            sample = ", ".join(sorted({w["text"] for w in overflow})[:4])
            note += f"  [tràn lề: {len(overflow)} từ: {sample}]"
        print(f"  p{number:>2} {len(text):>5} ký tự{note}")
