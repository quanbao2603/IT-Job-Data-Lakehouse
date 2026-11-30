"""Rasterise the architecture diagram for the Word build.

reportlab's PNG backends are not installed in this environment (no rlPyCairo), so the drawing is
written to a one-page PDF sized exactly to itself and then rendered with pypdfium2 at print
resolution.

    python scripts/render_diagram.py docs/report-assets/architecture.png
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pypdfium2 as pdfium
from reportlab.platypus import SimpleDocTemplate

import build_report

out_path = sys.argv[1] if len(sys.argv) > 1 else "docs/report-assets/architecture.png"
os.makedirs(os.path.dirname(out_path), exist_ok=True)

diagram = build_report.architecture_diagram()
width, height = diagram.width, diagram.height

with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
    pdf_path = handle.name
# SimpleDocTemplate keeps a 6 pt pad on each side of the frame, so the page has to be 12 pt larger
# than the drawing or the flowable is judged "too large on page".
doc = SimpleDocTemplate(pdf_path, pagesize=(width + 12, height + 12),
                        leftMargin=0, rightMargin=0, topMargin=0, bottomMargin=0)
doc.build([diagram])

pdf = pdfium.PdfDocument(pdf_path)
# pypdfium scales PDF points to pixels directly: 162 mm at 200 dpi is ~1276 px across.
scale = (162 / 25.4 * 200) / width
image = pdf[0].render(scale=scale).to_pil().convert("RGB")
image.save(out_path, "PNG")
pdf.close()
os.unlink(pdf_path)
print(out_path, image.size, os.path.getsize(out_path), "bytes")
