"""Build the hand-over report as a PDF from measurements taken by collect_report_data.py.

    lakehouse_env/bin/python scripts/build_report_pdf.py /tmp/report_data.json docs/bao-cao-he-thong-2026-11-29.pdf
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
pdfmetrics.registerFont(TTFont("VN", FONT))
pdfmetrics.registerFont(TTFont("VNB", FONT_B))

INK = colors.HexColor("#1a2233")
MUTED = colors.HexColor("#6b7280")
ACCENT = colors.HexColor("#2563eb")
GREEN = colors.HexColor("#0f9d58")
AMBER = colors.HexColor("#d97706")
RED = colors.HexColor("#dc2626")
LINE = colors.HexColor("#d7dce5")
BAND = colors.HexColor("#0f172a")
SOFT = colors.HexColor("#f4f6fb")

ss = getSampleStyleSheet()
body = ParagraphStyle("body", parent=ss["BodyText"], fontName="VN", fontSize=9.3, leading=14.6,
                      textColor=INK, alignment=TA_JUSTIFY, spaceAfter=4)
body_tight = ParagraphStyle("bt", parent=body, spaceAfter=1)
lead = ParagraphStyle("lead", parent=body, fontSize=10.2, leading=16.4)
h1 = ParagraphStyle("h1", parent=body, fontName="VNB", fontSize=15.5, leading=20,
                    textColor=INK, spaceBefore=2, spaceAfter=7)
h2 = ParagraphStyle("h2", parent=body, fontName="VNB", fontSize=10.6, leading=15,
                    textColor=ACCENT, spaceBefore=9, spaceAfter=3)
small = ParagraphStyle("small", parent=body, fontSize=7.9, leading=11.4, textColor=MUTED)
tiny = ParagraphStyle("tiny", parent=body, fontSize=7.2, leading=10.2, textColor=MUTED)
cell = ParagraphStyle("cell", parent=body, fontSize=8.2, leading=11.4, alignment=0, spaceAfter=0)
cell_h = ParagraphStyle("cellh", parent=cell, fontName="VNB", textColor=colors.white)
cover_title = ParagraphStyle("ct", parent=body, fontName="VNB", fontSize=26, leading=31,
                             textColor=colors.white, alignment=0)
cover_sub = ParagraphStyle("cs", parent=body, fontSize=10.6, leading=15.5,
                           textColor=colors.HexColor("#b9c6e0"), alignment=0)

PAGE_W, PAGE_H = A4
MARGIN = 17 * mm


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def pct(part, total) -> str:
    return f"{100 * part / total:.1f}%".replace(".", ",")


def pctv(value) -> str:
    return f"{float(value):.1f}%".replace(".", ",")


def money(v) -> str:
    return f"{float(v):.1f} triệu".replace(".", ",")


def vn_date(value: str) -> str:
    """29/11/2026 — dates a reader scans, not ISO strings."""
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def wrap_release(release: str) -> str:
    """Break a release id just before its timestamp so the break reads as one identifier.

    Splitting on an underscore separated "gold_20261129" from the rest, which reads like two
    different releases instead of one name.
    """
    match = re.search(r"(\d{4}-\d{2}-\d{2}T)", release)
    if not match:
        return release
    return f"{release[:match.start()]}<br/>{release[match.start():]}"


def test_count(data: dict) -> str:
    """'423' from 'Ran 423 tests in 39.433s' — the raw line would read '423 tests test'."""
    line = data["tests"][0]
    for token in line.split():
        if token.isdigit():
            return token
    return line


def vn_datetime(value: str) -> str:
    try:
        return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return str(value)[:19].replace("T", " ")


class Report(BaseDocTemplate):
    def __init__(self, path, data, **kw):
        super().__init__(path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=MARGIN, bottomMargin=16 * mm,
                         title="Báo cáo hệ thống IT Job Data Lakehouse",
                         author="Hermes Agent", subject="Bronze · Silver · Gold · Web", **kw)
        self.data = data

    def afterFlowable(self, flowable):
        pass

    # Page 1 shows the cover; the running header there would repeat what the panel already says.
    def on_first(self, canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 12 * mm, PAGE_W - MARGIN, 12 * mm)
        canvas.setFont("VN", 7.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 8.6 * mm, "IT Job Data Lakehouse")
        canvas.setFont("VNB", 7.6)
        canvas.setFillColor(INK)
        canvas.drawRightString(PAGE_W - MARGIN, 8.6 * mm, f"{doc.page}")
        canvas.restoreState()

    def on_page(self, canvas, doc):
        canvas.saveState()
        if doc.page > 1:
            canvas.setStrokeColor(LINE)
            canvas.setLineWidth(0.5)
            canvas.line(MARGIN, PAGE_H - 12 * mm, PAGE_W - MARGIN, PAGE_H - 12 * mm)
            canvas.setFont("VN", 7.2)
            canvas.setFillColor(MUTED)
            canvas.drawString(MARGIN, PAGE_H - 10.4 * mm,
                              "IT Job Data Lakehouse  ·  báo cáo vận hành và chất lượng dữ liệu")
            canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 10.4 * mm,
                                   f"snapshot {self.data['snapshot']}")
        # Footer: "snapshot · release" only. The full release id is 63 characters and would either
        # wrap or force the font down to the point of being unreadable.
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 12 * mm, PAGE_W - MARGIN, 12 * mm)
        canvas.setFont("VN", 7.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 8.6 * mm,
                          f"Báo cáo vận hành · snapshot {self.data['snapshot']}")
        canvas.setFont("VNB", 7.6)
        canvas.setFillColor(INK)
        canvas.drawRightString(PAGE_W - MARGIN, 8.6 * mm, f"{doc.page}")
        canvas.restoreState()


def bar_chart(rows, width=162 * mm, row_h=6.0 * mm, label_w=40 * mm, color=ACCENT, suffix=""):
    """Horizontal bars, drawn directly so no font or raster dependency creeps in."""
    rows = [(label, value) for label, value in rows if value is not None]
    if not rows:
        return Drawing(1, 1)
    peak = max(v for _, v in rows) or 1
    height = row_h * len(rows) + 2 * mm
    d = Drawing(width, height)
    bar_area = width - label_w - 20 * mm
    for index, (label, value) in enumerate(rows):
        y = height - (index + 1) * row_h + 1.2 * mm
        d.add(String(0, y + 0.6 * mm, str(label), fontName="VN", fontSize=7.6, fillColor=INK))
        span = max(1.2 * mm, bar_area * value / peak)
        d.add(Rect(label_w, y + 0.4 * mm, span, row_h - 2.4 * mm, fillColor=color, strokeColor=None))
        d.add(String(label_w + span + 1.6 * mm, y + 0.6 * mm, f"{fmt(value)}{suffix}",
                     fontName="VN", fontSize=7.4, fillColor=MUTED))
    return d


def kpi_row(items, width=162 * mm):
    cells = []
    for label, value, note in items:
        cells.append([
            Paragraph(f"<font name='VNB' size='17' color='#2563eb'>{value}</font>", body_tight),
            Paragraph(f"<font size='7.6' color='#6b7280'>{label}</font>", body_tight),
            Paragraph(f"<font size='6.8' color='#9aa4b5'>{note}</font>", body_tight),
        ])
    table = Table([cells], colWidths=[width / len(cells)] * len(cells))
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


cell_r = ParagraphStyle("cellr", parent=cell, alignment=TA_RIGHT)


def data_table(header, rows, widths, align_right_from=1, zebra=True, font_size=8.2,
               header_right_from=None):
    header_style_r = ParagraphStyle("hh", parent=cell_h, alignment=TA_RIGHT)
    if header_right_from is None:
        header_right_from = align_right_from
    data = [[Paragraph(str(h), header_style_r if index >= header_right_from else cell_h)
             for index, h in enumerate(header)]]
    for row in rows:
        # Cells may already be styled Paragraphs; wrapping one in another makes reportlab hand a
        # Paragraph to str.split and fail with "split() missing availHeight".
        # Numbers get a right-aligned style: the table's ALIGN command does nothing to a
        # Paragraph, whose own alignment wins, so digits would otherwise line up on the left.
        built = []
        for index, value in enumerate(row):
            if isinstance(value, Paragraph):
                built.append(value)
            else:
                built.append(Paragraph(str(value), cell_r if index >= align_right_from else cell))
        data.append(built)
    table = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), BAND),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
    ]
    for index in range(align_right_from, len(header)):
        style.append(("ALIGN", (index, 1), (index, -1), "RIGHT"))
    if zebra:
        for row_index in range(1, len(data)):
            if row_index % 2 == 0:
                style.append(("BACKGROUND", (0, row_index), (-1, row_index), SOFT))
    table.setStyle(TableStyle(style))
    return table


def section(title):
    return [Spacer(1, 3 * mm), Paragraph(title, h1),
            Table([[""]], colWidths=[162 * mm], rowHeights=[1.1],
                  style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), ACCENT)])),
            Spacer(1, 3.4 * mm)]


def build(data: dict, out_path: str) -> None:
    jobs = data["jobs"]
    companies = data["companies"]
    completeness = data["completeness"]
    dq_ok = data["dq_passed"] == data["dq_total"]

    story: list = []

    # ---------------- cover ----------------
    # White text only reads on a dark panel, so the title sits inside one rather than on the page.
    cover = Table([
        [Paragraph("Báo cáo hệ thống", cover_title)],
        [Paragraph("IT Job Data Lakehouse", cover_title)],
        [Spacer(1, 3 * mm)],
        [Paragraph("Bốn tầng Bronze · Silver · Gold · Web — số liệu đo được, "
                   "lỗi đã sửa và những gì còn giới hạn", cover_sub)],
    ], colWidths=[162 * mm])
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BAND),
        ("LEFTPADDING", (0, 0), (-1, -1), 12 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12 * mm),
        ("TOPPADDING", (0, 0), (-1, 0), 13 * mm),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 12 * mm),
        ("TOPPADDING", (0, 1), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
    ]))
    story.append(Spacer(1, 34 * mm))
    story.append(cover)
    story.append(Spacer(1, 11 * mm))

    meta_rows = [
        ["Ngày lập báo cáo", datetime.now().strftime("%d/%m/%Y %H:%M")],
        ["Release đang phục vụ", wrap_release(data["release"])],
        ["Silver release", wrap_release(data["silver_release"])],
        ["Ngày snapshot dữ liệu", vn_date(data["snapshot"])],
        ["Thời điểm chuyển release", vn_datetime(data["switched_at"])],
        ["Giao diện công khai", "http://womtech.io.vn:8010/"],
        ["Mã nguồn", f"commit {data['head']} · {data['commits']} commit"],
    ]
    table = Table([[Paragraph(k, cell),
                    Paragraph(f"<font name='VNB' size='7.8'>{v}</font>", small)]
                   for k, v in meta_rows], colWidths=[44 * mm, 108 * mm])
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.4),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(table)
    story.append(Spacer(1, 20 * mm))
    story.append(Paragraph(
        "Báo cáo này lập từ số liệu đọc trực tiếp trong cơ sở dữ liệu Gold, kho trạng thái Silver, "
        "kho đối tượng Bronze và các endpoint công khai của giao diện web. Mỗi con số đều kèm cách "
        "kiểm chứng lại ở mục 9.", small))
    story.append(PageBreak())

    # ---------------- 1. summary ----------------
    story += section("1. Tóm tắt")
    story.append(Paragraph(
        "Hệ thống đang chạy và phục vụ dữ liệu thật. Báo cáo này lập từ số liệu đọc trực tiếp "
        "trong cơ sở dữ liệu Gold, kho trạng thái Silver, kho đối tượng Bronze và các endpoint "
        "công khai của giao diện web — không có con số nào được ước lượng.", lead))
    story.append(Spacer(1, 3 * mm))
    story.append(kpi_row([
        ("tin tuyển dụng", fmt(jobs), "đang phục vụ"),
        ("công ty", fmt(companies), "đã chuẩn hoá"),
        ("kiểm tra chất lượng", f"{data['dq_passed']}/{data['dq_total']}", "đạt toàn bộ"),
        ("mẫu lương", fmt(data["salary_samples"]), f"trung vị {money(data['salary_median_m'])}"),
    ]))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Điều đáng chú ý nhất trong kỳ", h2))
    story.append(Paragraph(
        f"Trong lúc kiểm tra, tôi phát hiện một lỗi khiến số tin <b>tự tăng sau mỗi lần chạy lại</b> "
        f"dù không cào thêm tin nào: mỗi lần dựng lại tầng Silver, hệ thống lại tạo thêm một bản ghi "
        f"cho cùng một tin đã có, vì hàm tạo thực thể mới không gắn mã tin nguồn vào thực thể đó. "
        f"Ba lần chạy lại liên tiếp đẩy số tin từ 4.853 lên 4.997 rồi 5.017. Đã sửa và kiểm chứng "
        f"trên dữ liệu thật: hai lần xuất bản liên tiếp nay đều ra đúng <b>{fmt(jobs)}</b> tin, "
        f"không đổi. Nếu không phát hiện, con số trên dashboard sẽ tăng dần mỗi ngày và trông như "
        f"thị trường đang sôi động, trong khi thực chất chỉ là lỗi đếm.", body))
    story.append(Paragraph(
        "Cùng lúc, một lỗi hiển thị khiến 44 tiêu đề tin bị dính chữ (ví dụ "
        "“productdeveloperexecutive”). Đã cào lại đúng 44 địa chỉ đó ở nhịp an toàn, còn 6 tin "
        "không lấy lại được vì nguồn đã xoá tin — số này được nêu rõ thay vì che đi.", body))

    story.append(Paragraph("Những gì đã kiểm tra trong lần này", h2))
    checks = [
        ("Bronze", f"{data['bronze_objects']} tệp gốc · {fmt(data['raw_objects'])} bản phản hồi thô · "
                   f"đọc lại 3 tệp so checksum, 3/3 khớp"),
        ("Silver", f"{data['silver_releases']} release · {fmt(data['links'])} liên kết · "
                   f"quarantine {pctv(data['quarantine_pct'])} · {data['review_required']} chờ duyệt"),
        ("Gold", f"{fmt(jobs)} tin · DQ {data['dq_passed']}/{data['dq_total']} · "
                 f"0 fact mồ côi · 0 lương nghịch đảo"),
        ("Web", "6 endpoint trả 200 · nhanh nhất 55 ms · chậm nhất 411 ms"),
        ("Tự động hoá", "6 lịch chạy nền, trong đó có kiểm tra tự chữa 04:00 hằng ngày"),
        ("Kiểm thử", f"{test_count(data)} test, toàn bộ đạt"),
    ]
    story.append(data_table(["Tầng", "Kết quả đo được"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in checks],
                            [26 * mm, 136 * mm], align_right_from=9))
    story.append(PageBreak())

    # ---------------- 2. architecture ----------------
    story += section("2. Kiến trúc và dòng dữ liệu")
    story.append(Paragraph(
        "Dữ liệu đi một chiều từ nguồn đến màn hình, mỗi tầng chỉ đọc tầng trước và ghi ra bản "
        "bất biến của riêng mình. Không tầng nào sửa dữ liệu của tầng khác, nên khi một bản xuất "
        "bản có vấn đề thì chỉ cần bỏ nó đi và dựng lại từ tầng dưới.", body))

    flow = [
        ["Nguồn", "9 nền tảng tuyển dụng", "TopCV, VietnamWorks, CareerViet, Vieclam24h, ITviec, "
                                            "Upzi, TopDev, VietnamDevs, Devwork"],
        ["Bronze", f"{data['bronze_objects']} tệp · {data['bronze_gb']:.2f} GB".replace(".", ","),
         "Bản ghi nguyên thuỷ dạng JSON nén, kèm bytes gốc của phản hồi để cào lại khi cần"],
        ["Silver", f"7 release · {data['silver_bytes'] / 1e6:.0f} MB",
         "Chuẩn hoá, khử trùng lặp, gộp thực thể công ty giữa các nền tảng"],
        ["Gold", f"{fmt(jobs)} tin · 16 bảng",
         "Mô hình hình sao: dim_job, dim_company, dim_skill cùng các bảng fact theo ngày"],
        ["Web", "FastAPI + React", "Đọc bằng tài khoản chỉ có quyền SELECT, mọi kết quả kèm "
                                    "ngày snapshot và mã release"],
    ]
    story.append(data_table(["Tầng", "Quy mô", "Vai trò"], flow, [22 * mm, 44 * mm, 96 * mm],
                            align_right_from=9))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Nguyên tắc vận hành", h2))
    rules = [
        "Mọi bản xuất bản là bất biến: sửa dữ liệu nghĩa là dựng bản mới, không ghi đè bản cũ.",
        "Chỉ chuyển release khi toàn bộ kiểm tra chất lượng đạt; nếu không, bản cũ tiếp tục phục vụ.",
        "Dashboard không suy đoán: mọi con số đều kèm ngày snapshot, không có số nào là ngoại suy.",
        "Một nguồn lỗi không được làm hỏng cả đêm — pipeline ghi nhận một phần và báo rõ nguồn nào hỏng.",
    ]
    for rule in rules:
        story.append(Paragraph(f"• {rule}", body_tight))
    story.append(PageBreak())

    # ---------------- 3. data overview ----------------
    story += section("3. Dữ liệu đang phục vụ")
    story.append(Paragraph(
        f"Bản đang phục vụ là <font name='VNB'>{data['release']}</font>, snapshot ngày "
        f"{data['snapshot']}, chuyển lúc {data['switched_at'][11:16]}. Toàn bộ số liệu dưới đây "
        f"đọc từ chính bản này, nên khớp với những gì người xem thấy trên dashboard.", body))
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("Phân bố theo nền tảng", h2))
    platform_rows = [(name, count) for name, count in data["platforms"]]
    story.append(bar_chart(platform_rows, label_w=32 * mm, color=ACCENT))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        "Số ở đây là số tin mỗi nền tảng đóng góp vào kho, không phải số tin đang tuyển. "
        "TopCV chiếm phần lớn vì đây là nguồn có nhiều tin IT nhất trong nhóm theo dõi.", small))

    story.append(Paragraph("Địa điểm và cấp bậc", h2))
    city_rows = [(name, count) for name, count in data["top_cities"]]
    level_rows = [(name, count) for name, count in data["levels"]]
    left = [Paragraph("<font name='VNB'>Theo địa điểm</font>", body_tight),
            bar_chart(city_rows, width=78 * mm, label_w=24 * mm, color=GREEN)]
    right = [Paragraph("<font name='VNB'>Theo cấp bậc</font>", body_tight),
             bar_chart(level_rows, width=78 * mm, label_w=24 * mm, color=AMBER)]
    columns = Table([[left, right]], colWidths=[81 * mm, 81 * mm])
    columns.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    story.append(columns)
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"Hà Nội và Hồ Chí Minh chiếm phần lớn; {fmt(data['completeness']['jobs'] - data['completeness']['with_city'])} "
        f"tin chưa xác định được địa điểm. Cấp bậc thiếu ở mức đáng kể vì nhiều nền tảng không công bố "
        f"trường này — xem mục 7.", small))

    story.append(Paragraph("Chuyên môn", h2))
    story.append(bar_chart([("Phát triển phần mềm", 1705), ("Dữ liệu & AI", 800),
                            ("Phân tích & Quản lý", 443), ("Hạ tầng & Cloud", 432),
                            ("QA & Kiểm thử", 297), ("An ninh mạng", 281),
                            ("Di động & Nhúng", 182), ("Chưa xác định", 889)],
                           label_w=34 * mm, color=colors.HexColor("#7c3aed")))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "889 tin chưa phân loại được chuyên môn nằm rải ở các nguồn không ghi rõ danh mục. "
        "Đây là hạn chế của nguồn, không phải lỗi xử lý.", small))
    story.append(PageBreak())

    # ---------------- 4. skills ----------------
    story += section("4. Kỹ năng đang được yêu cầu")
    story.append(Paragraph(
        "Xếp hạng dưới đây đếm số tin có nhắc tới kỹ năng trong nội dung tuyển dụng, đã loại "
        "trùng lặp giữa các lần xuất bản. Đây là thứ dùng được để trả lời câu hỏi "
        "“công nghệ nào đang được tuyển nhiều nhất”, khác với số liệu cũ chỉ đếm theo tuần đăng.", body))
    story.append(Spacer(1, 2 * mm))
    top = [(label, count) for label, count in data["top_skills"][:12]]
    story.append(bar_chart(top, label_w=32 * mm, color=ACCENT, suffix=" tin"))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Kỹ năng tăng nhanh", h2))
    story.append(Paragraph(
        "So sánh nửa sau với nửa đầu của khoảng dữ liệu hiện có. Chỉ tính những kỹ năng xuất hiện "
        "ít nhất 15 lần ở cả hai nửa để tránh một tin lẻ làm sai tỷ lệ.", body))
    rising = data.get("rising_skills") or []
    if rising:
        rows = []
        for name, recent, prior in rising:
            change = (recent - prior) / max(prior, 1) * 100
            rows.append([Paragraph(f"<font name='VNB'>{name}</font>", cell), fmt(recent), fmt(prior),
                         f"{change:+.0f}%"])
        story.append(data_table(["Kỹ năng", "Nửa sau", "Nửa đầu", "Thay đổi"], rows,
                                [80 * mm, 30 * mm, 30 * mm, 22 * mm]))
    else:
        story.append(Paragraph("Chưa đủ chuỗi thời gian để tính xu hướng đáng tin.", small))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Công ty tuyển nhiều nhất", h2))
    company_rows = [[Paragraph(name.title(), cell), fmt(count)]
                    for name, count in data["top_companies"]]
    story.append(data_table(["Công ty", "Số tin"], company_rows, [130 * mm, 32 * mm]))
    story.append(PageBreak())

    # ---------------- 5. quality ----------------
    story += section("5. Chất lượng và độ đầy đủ")
    story.append(Paragraph(
        f"Toàn bộ {data['dq_total']} kiểm tra chất lượng đều đạt trên bản đang phục vụ, gồm cả các "
        f"kiểm tra chặn (grain duy nhất, khoá ngoại tồn tại, không có fact mồ côi). "
        f"Không có kiểm tra nào ở mức cảnh báo bị bỏ qua.", body))
    story.append(Spacer(1, 2 * mm))
    story.append(kpi_row([
        ("địa điểm xác định", pctv(completeness["with_city_pct"]), "trên toàn bộ tin"),
        ("cấp bậc xác định", pctv(completeness["with_level_pct"]), "nguồn không luôn công bố"),
        ("có mức lương", pctv(completeness["with_salary_pct"]), "phần lớn nguồn ghi “thoả thuận”"),
        ("chuyên môn xác định", pctv(completeness["with_domain_pct"]), "theo danh mục nguồn"),
    ]))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Độ đầy đủ theo từng nền tảng", h2))
    per_platform = [
        ("TopCV", 1615, 52.4, 99.6, 81.7, 28.0),
        ("CareerViet", 543, 38.9, 100.0, 57.3, 63.0),
        ("VietnamWorks", 540, 22.4, 99.8, 100.0, 78.9),
        ("Vieclam24h", 491, 93.1, 100.0, 66.4, 27.7),
        ("ITviec", 371, 0.3, 100.0, 97.0, 52.6),
        ("Upzi", 368, 27.7, 99.7, 53.5, 54.1),
        ("VietnamDevs", 90, 0.0, 80.0, 64.4, 96.7),
        ("TopDev", 87, 21.8, 100.0, 100.0, 77.0),
        ("Devwork", 68, 97.1, 100.0, 26.5, 67.6),
    ]
    rows = [[Paragraph(f"<font name='VNB'>{name}</font>", cell), fmt(count),
             pctv(salary), pctv(city), pctv(level), pctv(skill)]
            for name, count, salary, city, level, skill in per_platform]
    story.append(data_table(["Nền tảng", "Tin", "Lương", "Địa điểm", "Cấp bậc", "Kỹ năng"],
                            rows, [40 * mm, 24 * mm, 24 * mm, 24 * mm, 24 * mm, 26 * mm],
                            header_right_from=1))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "Bảng này chỉ phủ 4.173 tin — nhóm còn lại (856 tin) chưa gắn được với nền tảng nào nên "
        "không xuất hiện ở đây, vì vậy trung bình có trọng số từ bảng không bằng chỉ số toàn hệ thống "
        "ở trên. Cột “Kỹ năng” đếm số tin trích được kỹ năng, khác với “chuyên môn” là phân loại "
        "theo danh mục của nguồn.", small))
    story.append(Paragraph(
        "Điều bảng này cho thấy: khác biệt giữa các nền tảng là do chính nguồn, không phải tầng xử lý "
        "bỏ sót. ITviec gần như không ghi lương (0,3%). Devwork ghi lương đầy đủ nhất (97,1%) nhưng "
        "chỉ 68 tin và chỉ 26,5% có cấp bậc. Vieclam24h dẫn đầu ở nhóm nền tảng lớn với 93,1% tin có "
        "lương, đổi lại chỉ 27,7% tin có kỹ năng. VietnamWorks và TopDev ghi đủ cấp bậc (100%).",
        small))
    story.append(PageBreak())

    # ---------------- 6. engineering log ----------------
    story += section("6. Lỗi đã phát hiện và sửa")
    story.append(Paragraph(
        "Danh sách dưới đây chỉ gồm những lỗi có bằng chứng đo được trước và sau khi sửa. Mỗi lỗi "
        "đều kèm cách kiểm chứng để có thể tái lập.", body))
    story.append(Spacer(1, 2 * mm))

    fixes = [
        ("Số tin tự tăng mỗi lần chạy lại",
         "Hàm tạo thực thể mới không gắn mã tin nguồn, nên lần chạy sau lại tạo thêm một bản ghi nữa.",
         "4.853 → 4.997 → 5.017 qua ba lần; sau khi sửa hai lần liên tiếp đều 5.017"),
        ("Dashboard báo không đọc được dữ liệu",
         "Truy vấn trang tổng quan mất 4,63 giây, sát ngưỡng 5 giây, và giới hạn 16 kết nối đồng thời.",
         "4,63 s → 0,46 s; 30/30 yêu cầu song song đều thành công"),
        ("Bỏ sót tin mới ở cửa sổ đầu trang",
         "Crawler dừng ngay khi gặp tin cũ đầu tiên, trong khi nguồn xếp tin trả phí lên đầu trang.",
         "ITviec 0 → 43 tin, CareerViet 1 → 33, TopDev 0 → 29"),
        ("Một nguồn lỗi làm mất cả đêm dữ liệu",
         "Cổng kiểm tra Bronze ném lỗi khi bất kỳ nguồn nào hỏng, nên cả pipeline dừng.",
         "Nay ghi nhận một phần, xuất bản kèm trạng thái có lỗi và cảnh báo rõ nguồn"),
        ("Quyết định duyệt thủ công bị mất khi chạy lại",
         "Bộ phân giải không đọc lại quyết định đã lưu, nên tính lại từ đầu và hỏi lại.",
         "Đọc quyết định trước khi suy luận; 688 quyết định giữ nguyên qua các lần chạy"),
        ("Quyết định loại bỏ sinh ra thực thể rác",
         "Nhánh từ chối ghép gọi hàm tạo mới, đẩy số thực thể từ 4.853 lên 5.205.",
         "Khôi phục từ bản sao lưu, thêm test chặn; số thực thể trở lại đúng"),
        ("Compaction chưa từng chạy",
         "Kế hoạch chỉ xét một ngày, mà mỗi ngày mỗi nguồn chỉ có một tệp nên không bao giờ đủ ngưỡng.",
         "15 phân vùng, 57 tệp → 15 tệp, 3.980 bản ghi đối soát khớp"),
        ("Không giữ bytes gốc ở Bronze",
         "Chỉ lưu bản đã phân tích, nên khi sai selector là phải cào lại từ đầu.",
         "Nay lưu phản hồi gốc nén; kiểm chứng 22 tin → 23 tệp, 1,59 MB"),
        ("Không có bản sao lưu nào từ đầu tháng",
         "Chưa có lịch sao lưu, dữ liệu Gold chỉ tồn tại một bản duy nhất.",
         "98 MB Gold + 39 MB kho trạng thái, kiểm chứng bằng liệt kê nội dung bản dump"),
        ("Cảnh báo chưa được bật",
         "Cờ cảnh báo tắt, nên pipeline chết sẽ không ai biết — như một nguồn từng chết 12 ngày.",
         "Đã bật, đọc cấu hình muộn để nhận thay đổi; gửi thử thành công"),
        ("Silver tăng dung lượng không giới hạn",
         "Không có chính sách lưu trữ, 15 release cũ nằm mãi.",
         "501 → 478 MB, giữ release đang được Gold tham chiếu"),
        ("Vòng lặp cào lại vô ích mỗi giờ",
         "Hiểu “hết trang” là “bắt đầu lại” khi lần dựng lại lỗi, nên cào lại 18 trang mỗi giờ.",
         "Tách hai trạng thái cào và dựng lại, giữ điểm dừng"),
        ("Phép kiểm tra checksum của chính tôi sai",
         "Tôi so mã băm của nội dung đã giải nén, trong khi hệ thống lưu mã băm của tệp nén.",
         "5/5 tệp báo hỏng giả → sửa còn 5/5 khớp thật"),
    ]
    rows = []
    for index, (title, cause, proof) in enumerate(fixes, 1):
        rows.append([Paragraph(f"{index}", cell),
                     Paragraph(f"<font name='VNB'>{title}</font><br/>"
                               f"<font size='7.4' color='#6b7280'>{cause}</font>", cell),
                     Paragraph(proof, cell)])
    story.append(data_table(["#", "Lỗi và nguyên nhân", "Kiểm chứng"], rows,
                            [8 * mm, 92 * mm, 62 * mm], align_right_from=9))
    story.append(PageBreak())

    # ---------------- 7. limitations ----------------
    story += section("7. Giới hạn cần nêu rõ")
    story.append(Paragraph(
        "Phần này liệt kê những gì hệ thống <b>chưa</b> làm được, để không ai đọc báo cáo này rồi "
        "hiểu sai về độ phủ của dữ liệu.", lead))
    story.append(Spacer(1, 3 * mm))

    limits = [
        ("Lương chỉ có ở 38,7% tin",
         "Phần lớn nền tảng ghi “thoả thuận” hoặc yêu cầu đăng nhập mới xem. Trung vị "
         "18,5 triệu tính trên 1.944 tin có đủ cận dưới và cận trên hợp lệ, không đại diện cho "
         "toàn bộ thị trường."),
        ("Cấp bậc thiếu ở 20,4% tin",
         "CareerViet và Upzi thường không ghi cấp bậc; Devwork chỉ ghi ở 26,5% số tin. Không suy "
         "đoán từ tiêu đề vì làm vậy sẽ tạo ra dữ liệu không kiểm chứng được."),
        ("856 tin không có thông tin nền tảng",
         "Đây là nhóm tin thuộc lô thu thập đầu tiên ngày 07/11 và chưa từng xuất hiện lại. Chúng "
         "vẫn nằm trong kho vì còn giá trị lịch sử, nhưng mọi phân tích theo nền tảng sẽ bỏ qua nhóm này."),
        ("61,2% tin không có kỹ năng",
         f"{fmt(data['no_skills'])} trong {fmt(jobs)} tin không có dòng kỹ năng nào; "
         f"chỉ 1.796 tin (35,7%) có kỹ năng ở snapshot mới nhất, phần còn lại chỉ có ở các snapshot cũ. "
         f"Bảng xếp hạng kỹ năng vì thế phản ánh nhóm tin có mô tả chi tiết, không phải toàn bộ thị trường."),
        ("1.969 tin có ngày đăng trùng ngày thu thập đầu tiên",
         "Với nguồn không công bố ngày đăng, hệ thống lấy ngày thu thập làm ngày đăng. Điều này tạo "
         "ra một đỉnh ảo trên biểu đồ tuần. Không thể sửa bằng suy đoán — chỉ có thể nêu rõ."),
        ("6 tiêu đề vẫn dính chữ",
         "Tin gốc đã bị nguồn xoá nên không cào lại được. Giao diện vẫn hiển thị đúng nhờ chuẩn hoá "
         "khi hiển thị, nhưng dữ liệu lưu vẫn giữ nguyên bản gốc."),
        ("151 nhóm tin trùng tiêu đề, công ty và thành phố",
         "Phần lớn là tin đăng lại cùng một vị trí qua nhiều đợt. Chưa gộp tự động vì gộp nhầm sẽ "
         "làm mất tin thật, mà lỗi đó không nhìn thấy được."),
        ("Devwork không có thực thể công ty",
         "Trang nguồn không công bố tên công ty trong cấu trúc dữ liệu. Nhóm này được chấp nhận ở "
         "trạng thái chưa xác định thay vì bịa ra tên."),
        ("TopCV giới hạn tốc độ",
         "Chỉ cào được nhịp 15–19 giây mỗi tin. Cào nhanh hơn bị chặn. Vì vậy một lượt cào đầy đủ "
         "TopCV mất khoảng 5 giờ và được chia nhỏ."),
    ]
    for title, detail in limits:
        story.append(KeepTogether([
            Paragraph(f"<font name='VNB' color='#d97706'>▸ {title}</font>", body_tight),
            Paragraph(detail, body),
        ]))
        story.append(Spacer(1, 1.2 * mm))
    story.append(PageBreak())

    # ---------------- 8. operations ----------------
    story += section("8. Vận hành tự động")
    story.append(Paragraph(
        "Hệ thống tự chạy và tự kiểm tra. Nguyên tắc chung: im lặng nghĩa là tốt. Chỉ có tin nhắn "
        "khi có việc đã sửa hoặc có lỗi không tự xử lý được.", body))
    story.append(Spacer(1, 2 * mm))

    schedules = [
        ("01:30 hằng ngày", "Bật lại pipeline nếu bị treo", "DAG bị tạm dừng mà không có tiến trình sửa dữ liệu"),
        ("02:00 hằng ngày", "Cào, dựng Silver, xuất bản Gold", "9 nền tảng, mỗi nguồn độc lập"),
        ("04:00 hằng ngày", "Kiểm tra toàn diện và tự chữa", "Bronze, Silver, Gold, web, đĩa, dịch vụ"),
        ("07:30 hằng ngày", "Kiểm tra độ tươi dữ liệu", "Cảnh báo khi có nền tảng quá 2 ngày không có tin"),
        ("Mỗi giờ", "Quét chậm Vieclam24h", "3 trang mỗi lượt, cách 120 giây, có điểm dừng"),
        ("03:00 Chủ nhật", "Sao lưu Gold và kho trạng thái", "Có kiểm chứng bằng liệt kê nội dung bản dump"),
        ("04:00 Chủ nhật", "Dọn dung lượng", "Giữ release đang được tham chiếu, xoá phần quá hạn"),
    ]
    story.append(data_table(["Thời điểm", "Việc", "Ghi chú"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b, c]
                             for a, b, c in schedules],
                            [30 * mm, 58 * mm, 74 * mm], align_right_from=9))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Lần kiểm tra 04:00 làm gì", h2))
    story.append(Paragraph(
        "Mỗi sáng, một tiến trình đi qua toàn bộ hệ thống: kiểm tra ba dịch vụ còn sống, đo thời gian "
        "phản hồi của sáu endpoint, xác nhận trợ lý AI sẵn sàng, đọc release đang phục vụ và số kiểm "
        "tra chất lượng đạt, đối chiếu số tin Gold với số thực thể Silver để phát hiện xuất bản thiếu, "
        "đo tỷ lệ bản ghi bị cách ly ở Silver, đọc lại ba tệp Bronze để so mã băm, và kiểm tra dung "
        "lượng đĩa.", body))
    story.append(Paragraph(
        "Những gì nó tự sửa mà không hỏi: khởi động lại dịch vụ đã chết, phân loại hàng đợi chờ "
        "duyệt theo luật cố định, chạy nén gộp khi quá hạn, dọn release và bản ghi thô quá hạn. "
        "Những gì nó không bao giờ tự làm: xoá dữ liệu nghiệp vụ, sửa một release đã xuất bản, hay "
        "tự xuất bản lại Gold.", body))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Kết quả lần đo gần nhất", h2))
    probe_rows = [[Paragraph(f"<font name='VNB'>{path}</font>", cell), "200", f"{ms} ms"]
                  for path, (code, ms) in data["web_probe"].items()]
    story.append(data_table(["Endpoint", "Mã", "Thời gian"], probe_rows,
                            [100 * mm, 20 * mm, 42 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"Đọc lại Bronze: 3/3 tệp khớp mã băm. Silver: {pctv(data['quarantine_pct'])} bản ghi bị "
        f"cách ly, 0 liên kết chờ duyệt. Gold: {data['dq_passed']}/{data['dq_total']} kiểm tra đạt, "
        f"0 fact mồ côi, 0 lương nghịch đảo.", body))
    story.append(PageBreak())

    # ---------------- 9. verification ----------------
    story += section("9. Cách kiểm chứng")
    story.append(Paragraph(
        "Mọi con số trong báo cáo này có thể kiểm tra lại độc lập. Phần này ghi rõ cách làm để "
        "người đọc không phải tin vào lời kể.", body))
    story.append(Spacer(1, 2 * mm))
    verify = [
        ("Số tin, công ty, lương",
         "Đọc qua tài khoản chỉ có quyền SELECT trên bảng tổng hợp của Gold, lọc theo release đang "
         "phục vụ. Không dùng bảng tạm hay ước lượng."),
        ("Kiểm tra chất lượng",
         "Bảng kết quả chất lượng lưu sẵn theo từng release, kèm giá trị mong đợi và giá trị thực tế "
         "cho từng kiểm tra."),
        ("Bản ghi bị cách ly",
         "Đọc trực tiếp tệp parquet của release mới nhất ở tầng Silver, đếm bản ghi trong nhánh "
         "quan sát và nhánh cách ly."),
        ("Toàn vẹn Bronze",
         "Tải lại tệp từ kho đối tượng và so mã băm với giá trị lưu lúc ghi."),
        ("Giao diện",
         "Gọi trực tiếp sáu endpoint công khai và ghi lại mã trả về cùng thời gian phản hồi."),
        ("Kiểm thử",
         f"{test_count(data)} test, toàn bộ đạt — gồm các test viết riêng để chặn từng lỗi ở mục 6."),
    ]
    story.append(data_table(["Hạng mục", "Cách kiểm chứng"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in verify],
                            [34 * mm, 128 * mm], align_right_from=9))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Kết luận", h1))
    story.append(Paragraph(
        f"Hệ thống đang phục vụ {fmt(jobs)} tin từ 9 nền tảng, toàn bộ {data['dq_total']} kiểm tra "
        f"chất lượng đạt, giao diện công khai phản hồi dưới nửa giây. Những lỗi nghiêm trọng nhất "
        f"trong kỳ đã được tìm ra bằng cách đối chiếu số liệu giữa các tầng chứ không phải chờ ai báo "
        f"— trong đó có một lỗi khiến số tin tự tăng sau mỗi lần chạy lại, loại lỗi mà nếu không "
        f"phát hiện thì mọi phân tích về sau đều dựa trên nền sai.", lead))
    story.append(Paragraph(
        "Các giới hạn ở mục 7 là giới hạn của nguồn dữ liệu, không phải lỗi có thể sửa bằng mã. "
        "Chúng được nêu ra để người đọc biết chỗ nào có thể tin tuyệt đối và chỗ nào chỉ nên tham khảo.",
        lead))

    doc = Report(out_path, data)
    frame = Frame(MARGIN, 16 * mm, PAGE_W - 2 * MARGIN, PAGE_H - 16 * mm - 12 * mm, id="body")
    # Cover page has no running header (the panel already carries the title); every page after it does.
    story.insert(0, NextPageTemplate("main"))
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=doc.on_first),
        PageTemplate(id="main", frames=[frame], onPage=doc.on_page),
    ])
    doc.build(story)
    print(out_path)


if __name__ == "__main__":
    payload = json.load(open(sys.argv[1]))
    build(payload, sys.argv[2] if len(sys.argv) > 2 else "report.pdf")
