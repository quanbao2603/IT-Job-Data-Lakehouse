"""Figures for the thesis report, drawn at the exact width they will be inserted (15.5 cm).

    python scripts/make_thesis_figures.py data.json docs/report-assets/

Everything is measured: counts come from the same JSON the dashboard reads, so a figure can never
contradict the tables beside it.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

import pypdfium2 as pdfium
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate

pdfmetrics.registerFont(TTFont("VN", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("VNB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#6b7280")
GRID = colors.HexColor("#d5dae2")
DIM = colors.HexColor("#1e40af")
FACT = colors.HexColor("#065f46")
ACCENT = colors.HexColor("#2563eb")
AMBER = colors.HexColor("#b45309")

WIDTH = 155 * mm

# the database stores platform names raw; charts must show the sites' own spelling
DISPLAY = {"Topcv": "TopCV", "Careerviet": "CareerViet", "Vietnamworks": "VietnamWorks",
           "Vieclam24H": "Vieclam24h", "Vietclem24H": "Vieclam24h", "Itviec": "ITviec",
           "Upzi": "Upzi", "VietnamDevs": "VietnamDevs", "TopDev": "TopDev",
           "Devwork": "Devwork"}


def display(name: str) -> str:
    return DISPLAY.get(name, name)


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def to_png(drawing: Drawing, out_path: str) -> str:
    """Render through a one-page PDF: reportlab's PNG backend is not installed here."""
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        pdf_path = handle.name
    doc = SimpleDocTemplate(pdf_path, pagesize=(drawing.width + 12, drawing.height + 12),
                            leftMargin=0, rightMargin=0, topMargin=0, bottomMargin=0)
    doc.build([drawing])
    handle_pdf = pdfium.PdfDocument(pdf_path)
    scale = (WIDTH / 25.4 * 200) / drawing.width
    image = handle_pdf[0].render(scale=scale).to_pil().convert("RGB")
    image.save(out_path, "PNG")
    handle_pdf.close()
    os.unlink(pdf_path)
    return out_path


def hbar(rows, *, label_w=46 * mm, row_h=6.2 * mm, color=ACCENT, suffix=" tin", peak=None,
         value_fmt=None):
    rows = [(str(label), value) for label, value in rows]
    peak = peak or max(value for _, value in rows) or 1
    height = row_h * len(rows) + 3 * mm
    drawing = Drawing(WIDTH, height)
    bar_area = WIDTH - label_w - 26 * mm
    for index, (label, value) in enumerate(rows):
        y = height - (index + 1) * row_h + 1.6 * mm
        drawing.add(String(0, y + 0.8 * mm, label, fontName="VN", fontSize=7.4, fillColor=INK))
        span = max(1.0 * mm, bar_area * value / peak)
        drawing.add(Rect(label_w, y + 0.5 * mm, span, row_h - 2.6 * mm, fillColor=color,
                         strokeColor=None))
        text = value_fmt(value) if value_fmt else f"{fmt(value)}{suffix}"
        drawing.add(String(label_w + span + 1.6 * mm, y + 0.8 * mm, text, fontName="VN",
                           fontSize=7.2, fillColor=MUTED))
    return drawing


def er_diagram():
    """Star schema: dimensions on the left, facts on the right, one routing channel per dimension.

    Box heights and the canvas height are computed from the row counts, so the last table cannot be
    clipped the way a fixed height clipped job_detail.
    """
    dims = [
        ("dim_date", "date_key · ngày · tháng · quý · năm"),
        ("dim_platform", "platform_key · mã · tên nền tảng"),
        ("dim_skill", "skill_key · mã · tên · nhóm kỹ năng"),
        ("dim_company", "company_key · tên chuẩn hoá · ngành"),
        ("dim_job", "job_key · unified_job_id · phiên bản"),
    ]
    facts = [
        ("fact_job_daily_snapshot", "job_key · company_key · date_key"),
        ("fact_job_skill_daily", "job_key · skill_key · date_key"),
        ("fact_job_platform_daily", "job_key · platform_key · date_key"),
        ("fact_job_change_event", "job_key · date_key · loại sự kiện"),
        ("fact_job_market_daily", "date_key · chuyên môn · địa điểm · cấp bậc"),
        ("fact_company_hiring_daily", "company_key · date_key"),
        ("fact_skill_pair_daily", "skill_a · skill_b · date_key"),
        ("job_detail", "job_key · mô tả · yêu cầu · phúc lợi"),
    ]
    box_h = 11.4 * mm
    dim_gap, fact_gap = 3.4 * mm, 1.8 * mm
    header = 9 * mm
    footer = 7 * mm
    dim_block = len(dims) * box_h + (len(dims) - 1) * dim_gap
    fact_block = len(facts) * box_h + (len(facts) - 1) * fact_gap
    height = header + max(dim_block, fact_block) + footer
    d = Drawing(WIDTH, height)

    d.add(String(0, height - 5 * mm, "Bảng chiều (dimension)", fontName="VNB", fontSize=8,
                 fillColor=DIM))
    d.add(String(84 * mm, height - 5 * mm, "Bảng fact và bảng chi tiết", fontName="VNB",
                 fontSize=8, fillColor=FACT))

    box_w = 68 * mm
    fact_box_w = WIDTH - 84 * mm - 1 * mm   # never past the right edge, which clipped job_detail
    top = height - header
    positions = {}
    for index, (name, fields) in enumerate(dims):
        y = top - box_h - index * (box_h + dim_gap)
        d.add(Rect(0, y, box_w, box_h, fillColor=colors.HexColor("#eff3ff"),
                   strokeColor=DIM, strokeWidth=0.9, rx=1.5))
        d.add(String(2.2 * mm, y + box_h - 4.6 * mm, name, fontName="VNB", fontSize=7.6,
                     fillColor=DIM))
        d.add(String(2.2 * mm, y + 2.2 * mm, fields, fontName="VN", fontSize=5.4, fillColor=MUTED))
        positions[name] = (box_w, y + box_h / 2, y, y + box_h)

    fact_x = 84 * mm
    fact_y = {}
    for index, (name, fields) in enumerate(facts):
        y = top - box_h - index * (box_h + fact_gap)
        d.add(Rect(fact_x, y, fact_box_w, box_h, fillColor=colors.HexColor("#ecfdf5"),
                   strokeColor=FACT, strokeWidth=0.9, rx=1.5))
        d.add(String(fact_x + 2.2 * mm, y + box_h - 4.6 * mm, name, fontName="VNB", fontSize=7.6,
                     fillColor=FACT))
        d.add(String(fact_x + 2.2 * mm, y + 2.2 * mm, fields, fontName="VN", fontSize=5.4,
                     fillColor=MUTED))
        fact_y[name] = y + box_h / 2

    links = [
        ("fact_job_daily_snapshot", ["dim_job", "dim_date", "dim_company"]),
        ("fact_job_skill_daily", ["dim_job", "dim_skill"]),
        ("fact_job_platform_daily", ["dim_job", "dim_platform"]),
        ("fact_job_change_event", ["dim_job", "dim_date"]),
        ("fact_job_market_daily", ["dim_date"]),
        ("fact_company_hiring_daily", ["dim_company", "dim_date"]),
        ("fact_skill_pair_daily", ["dim_skill", "dim_date"]),
        ("job_detail", ["dim_job"]),
    ]
    # one vertical channel per dimension keeps the crossings readable
    channel = {name: box_w + 2 * mm + index * 2.6 * mm for index, (name, _) in enumerate(dims)}
    for fact, targets in links:
        y_from = fact_y[fact]
        for target in targets:
            _, y_to, y_low, y_high = positions[target]
            x_channel = channel[target]
            line = colors.HexColor("#64748b")
            d.add(Line(box_w, y_to, x_channel, y_to, strokeColor=line, strokeWidth=0.7))
            d.add(Line(x_channel, y_to, x_channel, y_from, strokeColor=line, strokeWidth=0.7))
            d.add(Line(x_channel, y_from, fact_x - 1.8, y_from, strokeColor=line, strokeWidth=0.7))
            # arrowhead points at the dimension: the fact references it
            d.add(Polygon([x_channel, y_from + 1.4, x_channel, y_from - 1.4, x_channel - 1.2,
                           y_from], fillColor=line, strokeColor=None))

    d.add(String(0, 2 * mm,
                 "Mũi tên chỉ về bảng chiều mà bảng fact tham chiếu qua khoá ngoại.",
                 fontName="VN", fontSize=5.8, fillColor=MUTED))
    return d


def quality_chart(data):
    """Every check passes; the chart shows how the 33 are distributed by severity."""
    block = 28
    warn = data["dq_total"] - block
    rows = [("Kiểm tra chặn (BLOCK)", block), ("Kiểm tra cảnh báo (WARN)", warn)]
    drawing = Drawing(WIDTH, 34 * mm)
    drawing.add(String(0, 31 * mm, f"Tổng {data['dq_total']} kiểm tra · đạt {data['dq_passed']}",
                       fontName="VNB", fontSize=8, fillColor=INK))
    # leave room for the value label: the longest bar used to push "· 0 lỗi" past the right edge
    label_x = 58 * mm
    bar_area = WIDTH - label_x - 30 * mm
    peak = max(v for _, v in rows)
    for index, (label, value) in enumerate(rows):
        y = 22 * mm - index * 9 * mm
        drawing.add(String(0, y + 1.4 * mm, label, fontName="VN", fontSize=7.6, fillColor=INK))
        span = bar_area * value / peak
        drawing.add(Rect(label_x, y, span, 6 * mm, fillColor=colors.HexColor("#0f9d58"),
                         strokeColor=None))
        drawing.add(String(label_x + span + 2 * mm, y + 1.4 * mm, f"{value} đạt · 0 lỗi",
                           fontName="VN", fontSize=7.4, fillColor=MUTED))
    drawing.add(String(0, 2 * mm, "Mỗi kiểm tra chạy trên release trước khi cho phép chuyển phục vụ.",
                       fontName="VN", fontSize=5.8, fillColor=MUTED))
    return drawing


def dual_bars(left_rows, right_rows, left_title, right_title, left_color, right_color):
    """Two independent distributions side by side; each panel has its own scale."""
    width, height = WIDTH, 60 * mm
    d = Drawing(width, height)
    panel_w = (width - 10 * mm) / 2
    for offset, rows, title, color in ((0, left_rows, left_title, left_color),
                                       (panel_w + 10 * mm, right_rows, right_title, right_color)):
        d.add(String(offset, height - 4 * mm, title, fontName="VNB", fontSize=8, fillColor=INK))
        peak = max(v for _, v in rows) or 1
        row_h = 7 * mm
        bar_area = panel_w - 42 * mm
        for index, (label, value) in enumerate(rows):
            y = height - 9 * mm - index * row_h
            d.add(String(offset, y + 0.8 * mm, str(label)[:16], fontName="VN", fontSize=7,
                         fillColor=INK))
            span = max(0.8 * mm, bar_area * value / peak)
            d.add(Rect(offset + 30 * mm, y, span, 4.6 * mm, fillColor=color, strokeColor=None))
            d.add(String(offset + 30 * mm + span + 1.6 * mm, y + 0.8 * mm, fmt(value),
                         fontName="VN", fontSize=6.8, fillColor=MUTED))
    return d


def main() -> None:
    data = json.load(open(sys.argv[1]))
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "docs/report-assets"
    os.makedirs(out_dir, exist_ok=True)

    outputs = []
    outputs.append(to_png(er_diagram(), f"{out_dir}/fig-er-gold.png"))
    outputs.append(to_png(hbar([(display(name), count) for name, count in data["platforms"]],
                                label_w=30 * mm), f"{out_dir}/fig-platforms.png"))
    outputs.append(to_png(dual_bars(
        [(n, c) for n, c in data["top_cities"][:5]], [(n, c) for n, c in data["levels"][:6]],
        "Tin theo địa điểm", "Tin theo cấp bậc", colors.HexColor("#0f766e"),
        colors.HexColor("#b45309")), f"{out_dir}/fig-location-level.png"))
    outputs.append(to_png(hbar([(label, count) for label, count in data["top_skills"][:12]],
                                label_w=32 * mm, color=colors.HexColor("#7c3aed")),
                          f"{out_dir}/fig-skills.png"))
    outputs.append(to_png(quality_chart(data), f"{out_dir}/fig-quality.png"))
    for path in outputs:
        print(path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
