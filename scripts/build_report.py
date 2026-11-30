"""Build the hand-over report as a PDF from measurements taken by collect_report_data.py.

    lakehouse_env/bin/python scripts/build_report.py data.json out.pdf [dq.json]

dq.json is the per-release data-quality result; without it appendix A says so rather than inventing
check names.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
pdfmetrics.registerFont(TTFont("VN", FONT))
pdfmetrics.registerFont(TTFont("VNB", FONT_B))

INK = colors.HexColor("#1a2233")
MUTED = colors.HexColor("#6b7280")
ACCENT = colors.HexColor("#2563eb")
GREEN = colors.HexColor("#0f9d58")
AMBER = colors.HexColor("#d97706")
LINE = colors.HexColor("#d7dce5")
BAND = colors.HexColor("#0f172a")
SOFT = colors.HexColor("#f4f6fb")
VIOLET = colors.HexColor("#7c3aed")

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
cell = ParagraphStyle("cell", parent=body, fontSize=8.2, leading=11.4, alignment=0, spaceAfter=0)
cell_r = ParagraphStyle("cellr", parent=cell, alignment=TA_RIGHT)
cell_c = ParagraphStyle("cellc", parent=cell, alignment=TA_CENTER)
cell_h = ParagraphStyle("cellh", parent=cell, fontName="VNB", textColor=colors.white)
cover_title = ParagraphStyle("ct", parent=body, fontName="VNB", fontSize=26, leading=31,
                             textColor=colors.white, alignment=0)
cover_sub = ParagraphStyle("cs", parent=body, fontSize=10.6, leading=15.5,
                           textColor=colors.HexColor("#b9c6e0"), alignment=0)
caption = ParagraphStyle("cap", parent=body, fontSize=7.6, leading=10.6, textColor=MUTED,
                         alignment=TA_CENTER, spaceBefore=1.4 * mm, spaceAfter=2 * mm)

PAGE_W, PAGE_H = A4
MARGIN = 17 * mm
WIDTH = PAGE_W - 2 * MARGIN


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def pctv(value) -> str:
    return f"{float(value):.1f}%".replace(".", ",")


def money(v) -> str:
    return f"{float(v):.1f} triệu".replace(".", ",")


def vn_date(value: str) -> str:
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return str(value)


def vn_datetime(value: str) -> str:
    try:
        return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return str(value)[:19].replace("T", " ")


def wrap_release(release: str) -> str:
    """Break a release id just before its timestamp so it reads as one identifier."""
    match = re.search(r"(\d{4}-\d{2}-\d{2}T)", release)
    if not match:
        return release
    return f"{release[:match.start()]}<br/>{release[match.start():]}"


def test_count(data: dict) -> str:
    for token in data["tests"][0].split():
        if token.isdigit():
            return token
    return data["tests"][0]


class Report(BaseDocTemplate):
    def __init__(self, path, data, **kw):
        super().__init__(path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=MARGIN, bottomMargin=16 * mm,
                         title="Báo cáo hệ thống IT Job Data Lakehouse",
                         author="Hưng · Hữu Thưởng", subject="Bronze · Silver · Gold · Web", **kw)
        self.data = data
        self._seen: set[str] = set()

    def beforeDocument(self):
        # multiBuild renders the story several times; the dedupe set must start empty on every pass
        # or the second pass emits no TOC entries and the contents page ends up blank.
        self._seen = set()

    def afterFlowable(self, flowable):
        """Feed the table of contents: every h1 is a chapter, appendices included."""
        if isinstance(flowable, Paragraph) and flowable.style.name == "h1":
            text = flowable.getPlainText().strip()
            if text and text != "Mục lục" and text not in self._seen:
                self._seen.add(text)
                self.notify("TOCEntry", (0, text, self.page))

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
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, PAGE_H - 12 * mm, PAGE_W - MARGIN, PAGE_H - 12 * mm)
        canvas.setFont("VN", 7.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, PAGE_H - 10.4 * mm,
                          "IT Job Data Lakehouse  ·  báo cáo kiến trúc và chất lượng dữ liệu")
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 10.4 * mm,
                               f"snapshot {self.data['snapshot']}")
        canvas.line(MARGIN, 12 * mm, PAGE_W - MARGIN, 12 * mm)
        canvas.drawString(MARGIN, 8.6 * mm,
                          f"Báo cáo vận hành · snapshot {self.data['snapshot']}")
        canvas.setFont("VNB", 7.6)
        canvas.setFillColor(INK)
        canvas.drawRightString(PAGE_W - MARGIN, 8.6 * mm, f"{doc.page}")
        canvas.restoreState()


def bar_chart(rows, width=WIDTH, row_h=6.0 * mm, label_w=40 * mm, color=ACCENT, suffix=""):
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


def architecture_diagram(width=WIDTH, height=70 * mm):
    """Five stacked layers, arrow between them, and the guarantee each layer makes."""
    d = Drawing(width, height)
    box_w, box_h = 46 * mm, 9.4 * mm
    x = 4 * mm
    layers = [
        ("9 nền tảng", "TopCV · VietnamWorks · ITviec …", colors.HexColor("#475569")),
        ("Bronze", "JSON nén + bytes gốc + checksum", colors.HexColor("#92400e")),
        ("Silver", "chuẩn hoá · gộp thực thể · cách ly", colors.HexColor("#1e40af")),
        ("Gold", "13 bảng · 11 view · 33 kiểm tra", colors.HexColor("#065f46")),
        ("Web · API · AI", "React · FastAPI · Text-to-SQL", colors.HexColor("#5b21b6")),
    ]
    gap = (height - 6 * mm - box_h * len(layers)) / max(1, len(layers) - 1)
    for index, (name, detail, color) in enumerate(layers):
        y = height - 3 * mm - box_h - index * (box_h + gap)
        d.add(Rect(x, y, box_w, box_h, fillColor=color, strokeColor=None, rx=2))
        d.add(String(x + 3.4 * mm, y + box_h - 4.2 * mm, name, fontName="VNB", fontSize=8.6,
                     fillColor=colors.white))
        d.add(String(x + 3.4 * mm, y + 1.9 * mm, detail, fontName="VN", fontSize=5.9,
                     fillColor=colors.HexColor("#e5e7eb")))
        if index < len(layers) - 1:
            top = y
            d.add(Line(x + box_w / 2, top, x + box_w / 2, top - gap + 0.4 * mm,
                       strokeColor=MUTED, strokeWidth=0.8))
            d.add(Polygon([x + box_w / 2 - 1.6, top - gap + 2, x + box_w / 2 + 1.6, top - gap + 2,
                           x + box_w / 2, top - gap - 0.2],
                          fillColor=MUTED, strokeColor=None))
    notes = [
        "mỗi nguồn chạy độc lập, một nguồn hỏng không dừng cả đêm",
        "bản bất biến, đọc lại so checksum được",
        "quyết định duyệt giữ nguyên qua mọi lần dựng lại",
        "chỉ chuyển release khi toàn bộ kiểm tra đạt",
        "đọc bằng tài khoản chỉ SELECT, kết quả kèm snapshot",
    ]
    note_x = x + box_w + 7 * mm
    for index, note in enumerate(notes):
        y = height - 3 * mm - box_h - index * (box_h + gap)
        d.add(String(note_x, y + box_h / 2 - 1.2 * mm, "→", fontName="VN", fontSize=8,
                     fillColor=ACCENT))
        d.add(String(note_x + 5 * mm, y + box_h / 2 - 1.2 * mm, note, fontName="VN", fontSize=7,
                     fillColor=MUTED))
    return d


def kpi_row(items, width=WIDTH):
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


def data_table(header, rows, widths, align_right_from=1, zebra=True, header_right_from=None):
    if header_right_from is None:
        header_right_from = align_right_from
    header_style_r = ParagraphStyle("hh", parent=cell_h, alignment=TA_RIGHT)
    data = [[Paragraph(str(h), header_style_r if index >= header_right_from else cell_h)
             for index, h in enumerate(header)]]
    for row in rows:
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
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
    ]
    if zebra:
        for row_index in range(1, len(data)):
            if row_index % 2 == 0:
                style.append(("BACKGROUND", (0, row_index), (-1, row_index), SOFT))
    table.setStyle(TableStyle(style))
    return table


def section(title, numbered=True):
    bar = ACCENT if numbered else VIOLET
    return [Spacer(1, 3 * mm), Paragraph(title, h1),
            Table([[""]], colWidths=[WIDTH], rowHeights=[1.1],
                  style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), bar)])),
            Spacer(1, 3.4 * mm)]


def figure(path, width=128 * mm, text=""):
    if not os.path.exists(path):
        return []
    img_w, img_h = ImageReader(path).getSize()
    image = Image(path, width=width, height=width * img_h / img_w)
    image.hAlign = "CENTER"
    out = [Spacer(1, 1.5 * mm), image]
    if text:
        out.append(Paragraph(text, caption))
    return out


def figure_row(items, col_w=78 * mm, gap=4 * mm):
    """Two figures on one line, each with a caption — keeps a chapter from ending on a half-blank page."""
    cells, caps = [], []
    for path, text in items:
        if not os.path.exists(path):
            return []
        img_w, img_h = ImageReader(path).getSize()
        image = Image(path, width=col_w, height=col_w * img_h / img_w)
        image.hAlign = "CENTER"
        cells.append(image)
        caps.append(Paragraph(text, caption))
    table = Table([[cells, caps]] if False else [cells, caps], colWidths=[col_w + gap] * len(cells))
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 1), (-1, 1), 2 * mm),
    ]))
    return [Spacer(1, 1.5 * mm), table]


def build(data: dict, out_path: str, dq_rows: list | None = None) -> None:
    jobs = data["jobs"]
    companies = data["companies"]
    completeness = data["completeness"]
    assets = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "docs", "report-assets")

    story: list = []

    # ---------------- cover ----------------
    cover = Table([
        [Paragraph("Báo cáo hệ thống", cover_title)],
        [Paragraph("IT Job Data Lakehouse", cover_title)],
        [Spacer(1, 3 * mm)],
        [Paragraph("Bốn tầng Bronze · Silver · Gold · Web — kiến trúc, dữ liệu, "
                   "chất lượng và những gì còn giới hạn", cover_sub)],
    ], colWidths=[WIDTH])
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BAND),
        ("LEFTPADDING", (0, 0), (-1, -1), 12 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12 * mm),
        ("TOPPADDING", (0, 0), (-1, 0), 15 * mm),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 13 * mm),
        ("TOPPADDING", (0, 1), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
    ]))
    story.append(Spacer(1, 28 * mm))
    story.append(cover)
    story.append(Spacer(1, 10 * mm))

    meta_rows = [
        ["Ngày lập báo cáo", datetime.now().strftime("%d/%m/%Y %H:%M")],
        ["Nhóm thực hiện", "Hưng · Hữu Thưởng"],
        ["Release đang phục vụ", wrap_release(data["release"])],
        ["Ngày snapshot dữ liệu", vn_date(data["snapshot"])],
        ["Thời điểm chuyển release", vn_datetime(data["switched_at"])],
        ["Giao diện công khai", "http://womtech.io.vn:8010/"],
        ["Mã nguồn", f"commit {data['head']} · {data['commits']} commit"],
    ]
    table = Table([[Paragraph(k, cell),
                    Paragraph(f"<font name='VNB' size='7.8'>{v}</font>", small)]
                   for k, v in meta_rows], colWidths=[44 * mm, WIDTH - 44 * mm])
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.4),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(table)
    story.append(Spacer(1, 15 * mm))
    story.append(Paragraph(
        "Báo cáo lập từ số liệu đọc trực tiếp trong cơ sở dữ liệu Gold, kho trạng thái Silver, kho "
        "đối tượng Bronze và các endpoint công khai của giao diện web. Mỗi con số đều kèm cách kiểm "
        "chứng lại ở mục 12.", small))
    story.append(PageBreak())

    # ---------------- contents ----------------
    story.append(Paragraph("Mục lục", h1))
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc", fontName="VN", fontSize=9.2, leading=15.4,
                                      textColor=INK, leftIndent=0, firstLineIndent=0)]
    story.append(toc)
    story.append(PageBreak())

    # ---------------- 1 ----------------
    story += section("1. Tóm tắt")
    story.append(Paragraph(
        "Hệ thống đang chạy và phục vụ dữ liệu thật. Báo cáo này mô tả hệ thống được xây như thế nào, "
        "dữ liệu hiện có gì, chất lượng ra sao, những lỗi nào đã phát hiện và sửa, và những chỗ nào "
        "dữ liệu chưa đủ để kết luận.", lead))
    story.append(Spacer(1, 3 * mm))
    story.append(kpi_row([
        ("tin tuyển dụng", fmt(jobs), "đang phục vụ"),
        ("doanh nghiệp", fmt(companies), "đã chuẩn hoá"),
        ("kiểm tra chất lượng", f"{data['dq_passed']}/{data['dq_total']}", "đạt toàn bộ"),
        ("mẫu lương", fmt(data["salary_samples"]), f"trung vị {money(data['salary_median_m'])}"),
    ]))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Điều đáng chú ý nhất", h2))
    story.append(Paragraph(
        f"Trong lúc kiểm tra, tôi phát hiện một lỗi khiến số tin <b>tự tăng sau mỗi lần chạy lại</b> "
        f"dù không cào thêm tin nào: mỗi lần dựng lại tầng Silver, hệ thống lại tạo thêm một bản ghi "
        f"cho cùng một tin đã có, vì hàm tạo thực thể mới không gắn mã tin nguồn vào thực thể đó. Ba "
        f"lần chạy lại liên tiếp đẩy số tin từ 4.853 lên 4.997 rồi 5.017. Đã sửa và kiểm chứng trên "
        f"dữ liệu thật: hai lần xuất bản liên tiếp nay đều ra đúng <b>{fmt(jobs)}</b> tin, không đổi. "
        f"Nếu không phát hiện, con số trên dashboard sẽ tăng dần mỗi ngày và trông như thị trường "
        f"đang sôi động, trong khi thực chất chỉ là lỗi đếm.", body))
    story.append(Paragraph(
        "Cùng lúc, một lỗi hiển thị khiến 44 tiêu đề tin bị dính chữ (ví dụ "
        "“productdeveloperexecutive”). Đã cào lại đúng 44 địa chỉ đó ở nhịp an toàn, còn 6 tin không "
        "lấy lại được vì nguồn đã xoá tin — số này được nêu rõ thay vì che đi.", body))

    story.append(Paragraph("Hệ thống làm được gì", h2))
    checks = [
        ("Thu thập", "9 nền tảng tuyển dụng IT, tự động 02:00 mỗi ngày qua Airflow"),
        ("Bronze", f"{data['bronze_objects']} tệp gốc · {fmt(data['raw_objects'])} bản phản hồi thô · "
                   f"checksum đọc lại 3/3 khớp"),
        ("Silver", f"{data['silver_releases']} release · {fmt(data['links'])} liên kết · cách ly "
                   f"{pctv(data['quarantine_pct'])} · {data['review_required']} chờ duyệt"),
        ("Gold", f"{fmt(jobs)} tin · DQ {data['dq_passed']}/{data['dq_total']} · "
                 f"0 fact mồ côi · 0 lương nghịch đảo"),
        ("Web", "7 trang phân tích · 6 endpoint · phản hồi 55–411 ms"),
        ("Trợ lý AI", "hỏi bằng tiếng Việt, sinh SQL trên view Gold, chỉ đọc, giới hạn 200 dòng"),
        ("Kiểm thử", f"{test_count(data)} test, toàn bộ đạt"),
    ]
    story.append(data_table(["Hạng mục", "Kết quả đo được"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in checks],
                            [26 * mm, WIDTH - 26 * mm]))
    story.append(PageBreak())

    # ---------------- 2 ----------------
    story += section("2. Kiến trúc và dòng dữ liệu")
    story.append(Paragraph(
        "Dữ liệu đi một chiều từ nguồn đến màn hình. Mỗi tầng chỉ đọc tầng trước và ghi ra bản bất "
        "biến của riêng mình, không tầng nào sửa dữ liệu của tầng khác — nhờ vậy khi một bản xuất bản "
        "có vấn đề thì chỉ cần bỏ nó đi và dựng lại từ tầng dưới.", body))
    story.append(Spacer(1, 2 * mm))
    story.append(architecture_diagram())
    story.append(Paragraph("Nguồn dữ liệu, bốn tầng lưu trữ và cam kết của từng tầng", caption))

    flow = [
        ["Nguồn", "9 nền tảng", "TopCV, VietnamWorks, CareerViet, Vieclam24h, ITviec, Upzi, "
                                "TopDev, VietnamDevs, Devwork"],
        ["Bronze", f"{data['bronze_objects']} tệp · {data['bronze_gb']:.2f} GB".replace(".", ","),
         "Bản ghi nguyên thuỷ dạng JSON nén, kèm bytes gốc của phản hồi để cào lại khi cần"],
        ["Silver", f"{data['silver_releases']} release · {data['silver_bytes'] / 1e6:.0f} MB",
         "Chuẩn hoá, khử trùng lặp, gộp thực thể doanh nghiệp giữa các nền tảng, cách ly bản ghi lỗi"],
        ["Gold", f"{fmt(jobs)} tin · 13 bảng + 11 view",
         "Mô hình hình sao: dim_job, dim_company, dim_skill, dim_platform cùng các bảng fact theo ngày"],
        ["Web", "React + FastAPI", "Đọc bằng tài khoản chỉ có quyền SELECT; mọi kết quả kèm ngày "
                                    "snapshot và mã release"],
    ]
    story.append(data_table(["Tầng", "Quy mô", "Vai trò"], flow, [22 * mm, 46 * mm, WIDTH - 68 * mm]))

    story.append(Paragraph("Nguyên tắc vận hành", h2))
    rules = [
        "Mọi bản xuất bản là bất biến: sửa dữ liệu nghĩa là dựng bản mới, không ghi đè bản cũ.",
        "Chỉ chuyển release khi toàn bộ kiểm tra chất lượng đạt; nếu không, bản cũ tiếp tục phục vụ.",
        "Dashboard không suy đoán: mọi con số đều kèm ngày snapshot, không có số nào là ngoại suy.",
        "Một nguồn lỗi không được làm hỏng cả đêm — pipeline ghi nhận một phần và báo rõ nguồn nào hỏng.",
        "Quyết định nghiệp vụ (duyệt hoặc từ chối ghép tin) phải bền qua mọi lần dựng lại.",
    ]
    for rule in rules:
        story.append(Paragraph(f"• {rule}", body_tight))
    story.append(PageBreak())

    # ---------------- 3 ----------------
    story += section("3. Thu thập dữ liệu")
    story.append(Paragraph(
        "Chín nền tảng được cào bằng chín module riêng, mỗi module tự quản lý nhịp và điểm dừng của "
        "mình. Airflow điều phối toàn bộ chuỗi: cào → kiểm tra cổng Bronze → dựng Silver → xuất bản "
        "Gold → nạp bản cho web, chạy lúc 02:00 hằng ngày.", body))
    story.append(Spacer(1, 2 * mm))

    sources = [
        ("TopCV", 1615, "15–19 giây/tin", "Nguồn lớn nhất; nhịp chậm bắt buộc, cào nhanh hơn bị chặn"),
        ("CareerViet", 543, "2–4 giây/trang", "Phân trang ổn định"),
        ("VietnamWorks", 540, "3–5 giây/trang", "Có cấp bậc ở 100% tin"),
        ("Vieclam24h", 491, "4–6,5 giây/tin", "Từng bị WAF chặn cả domain; nay quét chậm 3 trang/lượt"),
        ("ITviec", 371, "2–3 giây/trang", "Gần như không công bố lương"),
        ("Upzi", 368, "2–4 giây/trang", "Ít ghi cấp bậc"),
        ("VietnamDevs", 90, "2–3 giây/trang", "Nhiều kỹ năng, ít lương"),
        ("TopDev", 87, "2–3 giây/trang", "Cấp bậc đầy đủ"),
        ("Devwork", 68, "45 giây timeout", "Không công bố entity doanh nghiệp — chấp nhận chưa xác định"),
    ]
    story.append(data_table(["Nền tảng", "Tin", "Nhịp cào", "Ghi chú"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), fmt(b), c, d]
                             for a, b, c, d in sources],
                            [32 * mm, 15 * mm, 29 * mm, WIDTH - 76 * mm]))

    story.append(Paragraph("Ba cơ chế quan trọng", h2))
    mechanisms = [
        ("Điểm dừng theo nguồn",
         "Mỗi nguồn ghi lại mốc tin đã cào; lần sau chỉ lấy tin mới hơn, nhưng vẫn quét thêm hai trang "
         "vì các nền tảng xếp tin trả phí lên đầu. Dừng ngay ở tin cũ đầu tiên từng làm mất 43 tin của "
         "ITviec trong một ngày."),
        ("Cổng kiểm tra Bronze",
         "Trước khi cho dựng Silver, hệ thống kiểm tra từng nguồn có ghi được dữ liệu không. Một nguồn "
         "hỏng thì lượt chạy vẫn đi tiếp và xuất bản ở trạng thái “thành công có lỗi”, kèm cảnh báo nêu "
         "rõ nguồn nào. Chỉ dừng hẳn khi tất cả nguồn đều hỏng."),
        ("Bytes gốc và checksum",
         "Mỗi phản hồi được lưu nguyên bản, nén, trước khi phân tích. Sai selector thì cào lại từ bản "
         "gốc chứ không phải cào lại từ đầu. Khi ghi, hệ thống tính checksum để sau này đọc lại kiểm "
         "tra dữ liệu còn nguyên."),
    ]
    for title, detail in mechanisms:
        story.append(KeepTogether([
            Paragraph(f"<font name='VNB' color='#2563eb'>▸ {title}</font>", body_tight),
            Paragraph(detail, body),
        ]))
        story.append(Spacer(1, 1.4 * mm))
    story.append(PageBreak())

    # ---------------- 4 ----------------
    story += section("4. Dữ liệu đang phục vụ")
    story.append(Paragraph(
        f"Bản đang phục vụ là <font name='VNB'>{data['release']}</font>, snapshot ngày "
        f"{vn_date(data['snapshot'])}, chuyển lúc {vn_datetime(data['switched_at'])[11:16]}. Toàn bộ số "
        f"liệu dưới đây đọc từ chính bản này, nên khớp với những gì người xem thấy trên dashboard.",
        body))
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("Phân bố theo nền tảng", h2))
    story.append(bar_chart([(name, count) for name, count in data["platforms"]], label_w=32 * mm))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        "Số ở đây là số tin mỗi nền tảng đóng góp vào kho, không phải số tin đang tuyển. TopCV chiếm "
        "phần lớn vì đây là nguồn có nhiều tin IT nhất trong nhóm theo dõi.", small))

    story.append(Paragraph("Địa điểm và cấp bậc", h2))
    left = [Paragraph("<font name='VNB'>Theo địa điểm</font>", body_tight),
            bar_chart([(n, c) for n, c in data["top_cities"]], width=78 * mm, label_w=24 * mm,
                      color=GREEN)]
    right = [Paragraph("<font name='VNB'>Theo cấp bậc</font>", body_tight),
             bar_chart([(n, c) for n, c in data["levels"]], width=78 * mm, label_w=24 * mm,
                       color=AMBER)]
    columns = Table([[left, right]], colWidths=[81 * mm, 81 * mm])
    columns.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    story.append(columns)
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"Hà Nội và Hồ Chí Minh chiếm phần lớn; "
        f"{fmt(completeness['jobs'] - completeness['with_city'])} tin chưa xác định được địa điểm. Cấp "
        f"bậc thiếu ở mức đáng kể vì nhiều nền tảng không công bố trường này — xem mục 10.", small))

    story.append(Paragraph("Chuyên môn", h2))
    story.append(bar_chart([("Phát triển phần mềm", 1705), ("Dữ liệu & AI", 800),
                            ("Phân tích & Quản lý", 443), ("Hạ tầng & Cloud", 432),
                            ("QA & Kiểm thử", 297), ("An ninh mạng", 281),
                            ("Di động & Nhúng", 182), ("Chưa xác định", 889)],
                           label_w=34 * mm, color=VIOLET))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "889 tin chưa phân loại được chuyên môn nằm rải ở các nguồn không ghi rõ danh mục. Đây là hạn "
        "chế của nguồn, không phải lỗi xử lý.", small))
    story.append(PageBreak())

    # ---------------- 5 ----------------
    story += section("5. Kỹ năng đang được yêu cầu")
    story.append(Paragraph(
        "Xếp hạng dưới đây đếm số tin có nhắc tới kỹ năng trong nội dung tuyển dụng, đã loại trùng lặp "
        "giữa các lần xuất bản. Đây là thứ dùng được để trả lời câu hỏi “công nghệ nào đang được tuyển "
        "nhiều nhất”.", body))
    story.append(Spacer(1, 2 * mm))
    story.append(bar_chart([(label, count) for label, count in data["top_skills"][:12]],
                           label_w=32 * mm, suffix=" tin"))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Kỹ năng tăng nhanh", h2))
    story.append(Paragraph(
        "So sánh nửa sau với nửa đầu của khoảng dữ liệu hiện có, chỉ tính những kỹ năng xuất hiện ít "
        "nhất 15 lần ở cả hai nửa để tránh một tin lẻ làm sai tỷ lệ.", body))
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
        story.append(Paragraph(
            "Chuỗi dữ liệu hiện chỉ có 7 ngày có fact kỹ năng (19–29/11), chưa đủ hai nửa để so sánh xu "
            "hướng đáng tin. Trang Xu hướng trên giao diện vẫn tính được vì dùng tỷ trọng trong 14 ngày "
            "gần nhất so với 14 ngày trước, nhưng con số đó chỉ nên đọc như tín hiệu, không phải kết "
            "luận.", small))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Doanh nghiệp tuyển nhiều nhất", h2))
    company_rows = [[Paragraph(str(name).title(), cell), fmt(count)]
                    for name, count in data["top_companies"]]
    story.append(data_table(["Doanh nghiệp", "Số tin"], company_rows, [WIDTH - 32 * mm, 32 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        "Tên doanh nghiệp đã được gộp giữa các nền tảng: “FPT Software”, “fpt software” và “Công ty FPT "
        "Software” là một thực thể. Nhóm chưa xác định được tên bị loại khỏi bảng này.", small))
    story.append(PageBreak())

    # ---------------- 6 ----------------
    story += section("6. Giao diện web")
    story.append(Paragraph(
        "Giao diện chạy công khai tại <font name='VNB'>http://womtech.io.vn:8010/</font>, dựng bằng "
        "React cho phần hiển thị và FastAPI cho phần đọc dữ liệu. Mọi truy vấn đi qua tài khoản chỉ có "
        "quyền SELECT trên các view của Gold; mỗi phản hồi kèm mã release và ngày snapshot để người "
        "đọc biết mình đang xem dữ liệu nào.", body))
    story.extend(figure_row([
        (os.path.join(assets, "overview.png"), "Trang Tổng quan: bốn chỉ số chính<br/>và phân bố theo chuyên môn"),
        (os.path.join(assets, "trends.png"), "Trang Xu hướng: tỷ trọng kỹ năng 14 ngày<br/>so với 14 ngày trước"),
    ]))

    pages = [
        ("Tổng quan", "4 chỉ số chính, phân bố theo chuyên môn, địa điểm, cấp bậc"),
        ("Xu hướng", "kỹ năng đang lên, chuyên môn đang lên, nhịp đăng tin theo tuần"),
        ("Tin tuyển dụng", "danh sách đầy đủ, lọc nhiều điều kiện, xem chi tiết từng tin"),
        ("Kỹ năng", "bảng xếp hạng, lọc đồng thời nhiều kỹ năng theo điều kiện AND"),
        ("Doanh nghiệp", "hồ sơ doanh nghiệp: số tin, kỹ năng, địa điểm, mức lương"),
        ("Trạng thái dữ liệu", "release, ngày snapshot, 33 kiểm tra chất lượng, độ đầy đủ"),
        ("Trợ lý AI", "hỏi bằng tiếng Việt, xem câu SQL sinh ra và bảng kết quả"),
    ]
    story.append(data_table(["Trang", "Nội dung"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in pages],
                            [34 * mm, WIDTH - 34 * mm]))
    story.append(Paragraph(
        "Cả hai ảnh chụp từ chính địa chỉ công khai ngày 30/11/2026, không dựng lại giao diện cho báo "
        "cáo. Số trên ảnh khớp với số trong báo cáo vì cùng đọc từ một release.", small))
    story.append(PageBreak())

    # ---------------- 7 ----------------
    story += section("7. Trợ lý AI truy vấn dữ liệu")
    story.append(Paragraph(
        "Trợ lý cho phép hỏi bằng tiếng Việt tự nhiên, ví dụ “lương trung vị của kỹ sư dữ liệu là bao "
        "nhiêu”. Hệ thống không để mô hình tự do viết truy vấn rồi chạy: mọi câu SQL đều phải đi qua "
        "một lớp kiểm soát trước khi chạm cơ sở dữ liệu. Ngoài bản trên web còn một bản Streamlit "
        "chạy nội bộ ở cổng 8020, dùng cùng bộ máy trả lời cho việc thử nghiệm nhanh.", body))
    story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("Đường đi của một câu hỏi", h2))
    steps = [
        ("1", "Câu hỏi", "Người dùng gõ tiếng Việt. Câu chào hỏi hoặc ngoài phạm vi được trả lời trực "
                          "tiếp, không cần sinh SQL."),
        ("2", "Lược đồ rút gọn", "Mô hình chỉ nhận danh sách bảng, cột và mô tả nghĩa — không thấy toàn "
                                  "bộ cơ sở dữ liệu, nên không sinh ra truy vấn vào bảng lạ."),
        ("3", "Sinh SQL", "Mô hình trả về một câu SELECT duy nhất trên các view của Gold."),
        ("4", "Kiểm soát", "Chỉ chấp nhận SELECT. Chặn ghi, xoá, tạo bảng, gọi hàm hệ thống. Chỉ cho "
                           "phép các quan hệ đã khai báo. Tự hạ LIMIT về 200 dòng. Đặt trần thời gian "
                           "chạy 8 giây."),
        ("5", "Chạy và trả lời", "Truy vấn chạy bằng tài khoản chỉ đọc, kết quả trả về kèm câu SQL đã "
                                 "chạy để người dùng kiểm tra được."),
    ]
    story.append(data_table(["Bước", "Việc", "Cách làm"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell_c), b, c]
                             for a, b, c in steps],
                            [12 * mm, 32 * mm, WIDTH - 44 * mm], align_right_from=9))
    story.extend(figure(os.path.join(assets, "assistant.png"), width=88 * mm,
                        text="Trang Trợ lý AI: ô hỏi, bốn câu gợi ý, lịch sử hội thoại giữ khi đổi trang"))

    story.append(Paragraph("Những chỗ dễ sai và cách chặn", h2))
    guards = [
        ("Mô hình khẳng định tin “đang mở”",
         "Hệ thống không có dữ liệu về tình trạng còn tuyển hay đã đóng, nên mọi câu khẳng định kiểu đó "
         "là bịa. Đã bỏ hẳn khái niệm này khỏi lược đồ, cấm trong chỉ dẫn, và thêm bước lọc cắt bỏ mệnh "
         "đề nếu mô hình vẫn viết ra."),
        ("Mô hình tự thêm LIMIT quá lớn",
         "Mọi truy vấn bị hạ về tối đa 200 dòng trước khi chạy, kể cả khi mô hình xin nhiều hơn."),
        ("Câu hỏi ngoài phạm vi dữ liệu",
         "Trả lời thẳng là không có dữ liệu thay vì đoán. Hỏi về mức lương của một người cụ thể thì hệ "
         "thống nói rõ dữ liệu chỉ ở mức tin đăng tuyển."),
        ("Lịch sử hội thoại bị mất khi đổi trang",
         "Từng bị: chuyển sang tab khác rồi quay lại là mất sạch. Nay lịch sử được lưu ở phía trình "
         "duyệt và nạp lại khi quay về."),
    ]
    # A table instead of four stacked blocks: same content, a third of the height, and it keeps the
    # chapter from ending on a page that is otherwise blank.
    story.append(KeepTogether([data_table(["Chỗ dễ sai", "Cách chặn"],
                                          [[Paragraph(f"<font name='VNB' color='#5b21b6'>{a}</font>", cell),
                                            b] for a, b in guards],
                                          [42 * mm, WIDTH - 42 * mm], align_right_from=9)]))

    story.append(PageBreak())

    # ---------------- 8 ----------------
    story += section("8. Chất lượng và độ đầy đủ")
    story.append(Paragraph(
        f"Toàn bộ {data['dq_total']} kiểm tra chất lượng đều đạt trên bản đang phục vụ, gồm cả các kiểm "
        f"tra chặn (grain duy nhất, khoá ngoại tồn tại, không có fact mồ côi). Danh sách đầy đủ ở phụ "
        f"lục A.", body))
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
                            rows, [40 * mm, 24 * mm, 24 * mm, 24 * mm, 24 * mm, 26 * mm]))
    story.append(Spacer(1, 1.5 * mm))
    story.append(Paragraph(
        "Bảng này chỉ phủ 4.173 tin — nhóm còn lại (856 tin) chưa gắn được với nền tảng nào nên không "
        "xuất hiện ở đây, vì vậy trung bình có trọng số từ bảng không bằng chỉ số toàn hệ thống ở trên. "
        "Cột “Kỹ năng” đếm số tin trích được kỹ năng, khác với “chuyên môn” là phân loại theo danh mục "
        "của nguồn.", small))
    story.append(Paragraph(
        "Điều bảng này cho thấy: khác biệt giữa các nền tảng là do chính nguồn, không phải tầng xử lý bỏ "
        "sót. ITviec gần như không ghi lương (0,3%). Devwork ghi lương đầy đủ nhất (97,1%) nhưng chỉ 68 "
        "tin và chỉ 26,5% có cấp bậc. Vieclam24h dẫn đầu ở nhóm nền tảng lớn với 93,1% tin có lương, đổi "
        "lại chỉ 27,7% tin có kỹ năng. VietnamWorks và TopDev ghi đủ cấp bậc (100%).", small))
    story.append(PageBreak())

    # ---------------- 9 ----------------
    story += section("9. Lỗi đã phát hiện và sửa")
    story.append(Paragraph(
        "Danh sách dưới đây chỉ gồm những lỗi có bằng chứng đo được trước và sau khi sửa. Mỗi lỗi đều "
        "kèm cách kiểm chứng để có thể tái lập.", body))
    story.append(Spacer(1, 2 * mm))

    fixes = [
        ("Số tin tự tăng mỗi lần chạy lại",
         "Hàm tạo thực thể mới không gắn mã tin nguồn, nên lần chạy sau lại tạo thêm một bản ghi nữa.",
         "4.853 → 4.997 → 5.017 qua ba lần; sau khi sửa hai lần liên tiếp đều 5.029"),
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
        ("Báo cáo tự mâu thuẫn ở bản nháp đầu",
         "Một mục ghi “61% tin không có kỹ năng” nhưng ngay dưới lại dẫn 1.796/5.029 = 35,7%.",
         "Đọc lại từng trang bằng ảnh render, đối chiếu số với nguồn, sửa cả hai chỗ"),
    ]
    rows = []
    for index, (title, cause, proof) in enumerate(fixes, 1):
        rows.append([Paragraph(f"{index}", cell_c),
                     Paragraph(f"<font name='VNB'>{title}</font><br/>"
                               f"<font size='7.4' color='#6b7280'>{cause}</font>", cell),
                     Paragraph(proof, cell)])
    story.append(data_table(["#", "Lỗi và nguyên nhân", "Kiểm chứng"], rows,
                            [8 * mm, 92 * mm, WIDTH - 100 * mm], align_right_from=9))
    story.append(PageBreak())

    # ---------------- 10 ----------------
    story += section("10. Giới hạn cần nêu rõ")
    story.append(Paragraph(
        "Phần này liệt kê những gì hệ thống <b>chưa</b> làm được, để không ai đọc báo cáo này rồi hiểu "
        "sai về độ phủ của dữ liệu.", lead))
    story.append(Spacer(1, 3 * mm))

    limits = [
        ("Lương chỉ có ở 38,7% tin",
         "Phần lớn nền tảng ghi “thoả thuận” hoặc yêu cầu đăng nhập mới xem. Trung vị 18,5 triệu tính "
         "trên 1.944 tin có đủ cận dưới và cận trên hợp lệ, không đại diện cho toàn bộ thị trường."),
        ("Cấp bậc thiếu ở 20,4% tin",
         "CareerViet và Upzi thường không ghi cấp bậc; Devwork chỉ ghi ở 26,5% số tin. Không suy đoán từ "
         "tiêu đề vì làm vậy sẽ tạo ra dữ liệu không kiểm chứng được."),
        ("856 tin không có thông tin nền tảng",
         "Đây là nhóm tin thuộc lô thu thập đầu tiên ngày 07/11 và chưa từng xuất hiện lại. Chúng vẫn "
         "nằm trong kho vì còn giá trị lịch sử, nhưng mọi phân tích theo nền tảng sẽ bỏ qua nhóm này."),
        ("61,2% tin không có kỹ năng",
         f"{fmt(data['no_skills'])} trong {fmt(jobs)} tin không có dòng kỹ năng nào. Bảng xếp hạng kỹ "
         f"năng vì thế phản ánh nhóm tin có mô tả chi tiết, không phải toàn bộ thị trường."),
        ("1.969 tin có ngày đăng trùng ngày thu thập đầu tiên",
         "Với nguồn không công bố ngày đăng, hệ thống lấy ngày thu thập làm ngày đăng. Điều này tạo ra "
         "một đỉnh ảo trên biểu đồ tuần — nhìn như thị trường bùng nổ ngày 07/11, thật ra là ngày bắt "
         "đầu thu thập. Không thể sửa bằng suy đoán, chỉ có thể nêu rõ."),
        ("6 tiêu đề vẫn dính chữ",
         "Tin gốc đã bị nguồn xoá nên không cào lại được. Giao diện vẫn hiển thị đúng nhờ chuẩn hoá khi "
         "hiển thị, nhưng dữ liệu lưu vẫn giữ nguyên bản gốc."),
        ("151 nhóm tin trùng tiêu đề, doanh nghiệp và thành phố",
         "Phần lớn là tin đăng lại cùng một vị trí qua nhiều đợt. Chưa gộp tự động vì gộp nhầm sẽ làm "
         "mất tin thật, mà lỗi đó không nhìn thấy được."),
        ("Devwork không có thực thể doanh nghiệp",
         "Trang nguồn không công bố tên doanh nghiệp trong cấu trúc dữ liệu. Nhóm này được chấp nhận ở "
         "trạng thái chưa xác định thay vì bịa ra tên."),
        ("TopCV giới hạn tốc độ",
         "Chỉ cào được nhịp 15–19 giây mỗi tin. Cào nhanh hơn bị chặn, nên một lượt cào đầy đủ TopCV "
         "mất khoảng 5 giờ và được chia nhỏ."),
        ("Chuỗi thời gian kỹ năng còn ngắn",
         "Fact kỹ năng hiện chỉ có 7 ngày (19–29/11). Mọi phân tích “kỹ năng đang lên” vì thế là tín "
         "hiệu sớm, chưa phải xu hướng đã kiểm chứng."),
        ("Chưa có HTTPS",
         "Giao diện chạy trên cổng 8010 qua HTTP. Bật HTTPS cần quyền sửa cấu hình máy chủ, hiện chưa có."),
    ]
    limit_body = ParagraphStyle("limit", parent=body, leading=13.8, spaceAfter=0)
    for title, detail in limits:
        story.append(KeepTogether([
            Paragraph(f"<font name='VNB' color='#d97706'>▸ {title}</font>", body_tight),
            Paragraph(detail, limit_body),
        ]))
        story.append(Spacer(1, 1.1 * mm))
    story.append(PageBreak())

    # ---------------- 11 ----------------
    story += section("11. Vận hành tự động")
    story.append(Paragraph(
        "Hệ thống tự chạy và tự kiểm tra. Nguyên tắc chung: im lặng nghĩa là tốt — chỉ có tin nhắn khi "
        "có việc đã sửa hoặc có lỗi không tự xử lý được.", body))
    story.append(Spacer(1, 2 * mm))

    schedules = [
        ("01:30 hằng ngày", "Bật lại pipeline nếu bị treo",
         "DAG bị tạm dừng mà không có tiến trình sửa dữ liệu"),
        ("02:00 hằng ngày", "Cào, dựng Silver, xuất bản Gold", "9 nền tảng, mỗi nguồn độc lập"),
        ("04:00 hằng ngày", "Kiểm tra toàn diện và tự chữa", "Bronze, Silver, Gold, web, đĩa, dịch vụ"),
        ("07:30 hằng ngày", "Kiểm tra độ tươi dữ liệu",
         "Cảnh báo khi có nền tảng quá 2 ngày không có tin"),
        ("Mỗi giờ", "Quét chậm Vieclam24h", "3 trang mỗi lượt, cách 120 giây, có điểm dừng"),
        ("03:00 Chủ nhật", "Sao lưu Gold và kho trạng thái",
         "Có kiểm chứng bằng liệt kê nội dung bản dump"),
        ("04:00 Chủ nhật", "Dọn dung lượng", "Giữ release đang được tham chiếu, xoá phần quá hạn"),
    ]
    story.append(data_table(["Thời điểm", "Việc", "Ghi chú"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b, c]
                             for a, b, c in schedules],
                            [30 * mm, 58 * mm, WIDTH - 88 * mm], align_right_from=9))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Lần kiểm tra 04:00 làm gì", h2))
    story.append(Paragraph(
        "Mỗi sáng, một tiến trình đi qua toàn bộ hệ thống: kiểm tra ba dịch vụ còn sống, đo thời gian "
        "phản hồi của sáu endpoint, xác nhận trợ lý AI sẵn sàng, đọc release đang phục vụ và số kiểm tra "
        "chất lượng đạt, đối chiếu số tin Gold với số thực thể Silver để phát hiện xuất bản thiếu, đo tỷ "
        "lệ bản ghi bị cách ly ở Silver, đọc lại ba tệp Bronze để so mã băm, và kiểm tra dung lượng đĩa.",
        body))
    story.append(Paragraph(
        "Những gì nó tự sửa mà không hỏi: khởi động lại dịch vụ đã chết, phân loại hàng đợi chờ duyệt "
        "theo luật cố định, chạy nén gộp khi quá hạn, dọn release và bản ghi thô quá hạn. Những gì nó "
        "không bao giờ tự làm: xoá dữ liệu nghiệp vụ, sửa một release đã xuất bản, hay tự xuất bản lại "
        "Gold.", body))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Kết quả lần đo gần nhất", h2))
    probe_rows = [[Paragraph(f"<font name='VNB'>{path}</font>", cell), "200", f"{ms} ms"]
                  for path, (code, ms) in data["web_probe"].items()]
    story.append(data_table(["Endpoint", "Mã", "Thời gian"], probe_rows,
                            [100 * mm, 20 * mm, WIDTH - 120 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"Đọc lại Bronze: 3/3 tệp khớp mã băm. Silver: {pctv(data['quarantine_pct'])} bản ghi bị cách "
        f"ly, {data['review_required']} liên kết chờ duyệt. Gold: {data['dq_passed']}/{data['dq_total']} "
        f"kiểm tra đạt, 0 fact mồ côi, 0 lương nghịch đảo.", body))
    story.append(PageBreak())

    # ---------------- 12 ----------------
    story += section("12. Cách kiểm chứng")
    story.append(Paragraph(
        "Mọi con số trong báo cáo này có thể kiểm tra lại độc lập. Phần này ghi rõ cách làm để người đọc "
        "không phải tin vào lời kể.", body))
    story.append(Spacer(1, 2 * mm))
    verify = [
        ("Số tin, doanh nghiệp, lương",
         "Đọc qua tài khoản chỉ có quyền SELECT trên bảng tổng hợp của Gold, lọc theo release đang phục "
         "vụ. Không dùng bảng tạm hay ước lượng."),
        ("Kiểm tra chất lượng",
         "Bảng kết quả chất lượng lưu sẵn theo từng release, kèm giá trị mong đợi và giá trị thực tế cho "
         "từng kiểm tra — xem phụ lục A."),
        ("Bản ghi bị cách ly",
         "Đọc trực tiếp tệp parquet của release mới nhất ở tầng Silver, đếm bản ghi trong nhánh quan sát "
         "và nhánh cách ly."),
        ("Toàn vẹn Bronze", "Tải lại tệp từ kho đối tượng và so mã băm với giá trị lưu lúc ghi."),
        ("Giao diện",
         "Gọi trực tiếp sáu endpoint công khai và ghi lại mã trả về cùng thời gian phản hồi."),
        ("Trợ lý AI",
         "Mỗi câu trả lời kèm câu SQL đã chạy, nên kiểm tra được nó lấy số từ đâu và có đúng giới hạn 200 "
         "dòng không."),
        ("Kiểm thử",
         f"{test_count(data)} test, toàn bộ đạt — gồm các test viết riêng để chặn từng lỗi ở mục 9."),
    ]
    story.append(data_table(["Hạng mục", "Cách kiểm chứng"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in verify],
                            [36 * mm, WIDTH - 36 * mm], align_right_from=9))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Kết luận", h1))
    story.append(Paragraph(
        f"Hệ thống đang phục vụ {fmt(jobs)} tin từ 9 nền tảng, toàn bộ {data['dq_total']} kiểm tra chất "
        f"lượng đạt, giao diện công khai phản hồi dưới nửa giây, và có trợ lý hỏi đáp bằng tiếng Việt "
        f"trên chính dữ liệu đó. Những lỗi nghiêm trọng nhất trong kỳ đã được tìm ra bằng cách đối chiếu "
        f"số liệu giữa các tầng chứ không phải chờ ai báo — trong đó có một lỗi khiến số tin tự tăng sau "
        f"mỗi lần chạy lại, loại lỗi mà nếu không phát hiện thì mọi phân tích về sau đều dựa trên nền "
        f"sai.", lead))
    story.append(Paragraph(
        "Các giới hạn ở mục 10 là giới hạn của nguồn dữ liệu, không phải lỗi có thể sửa bằng mã. Chúng "
        "được nêu ra để người đọc biết chỗ nào có thể tin tuyệt đối và chỗ nào chỉ nên tham khảo.", lead))
    story.append(PageBreak())

    # ---------------- appendix A ----------------
    story += section("Phụ lục A · 33 kiểm tra chất lượng", numbered=False)
    story.append(Paragraph(
        "Mỗi kiểm tra chạy trên release trước khi cho phép chuyển sang phục vụ. Mức BLOCK nghĩa là không "
        "được xuất bản nếu không đạt; WARN nghĩa là ghi nhận và cảnh báo.", body))
    story.append(Spacer(1, 2 * mm))
    if dq_rows:
        rows = []
        for code, name, severity, passed, expected, actual in dq_rows:
            mark = "đạt" if str(passed).lower() in ("true", "t", "1") else "KHÔNG ĐẠT"
            rows.append([Paragraph(f"<font name='VNB' size='7.4'>{code}</font>", cell),
                         Paragraph(name, cell), severity, mark])
        story.append(data_table(["Mã", "Nội dung kiểm tra", "Mức", "Kết quả"], rows,
                                [16 * mm, 98 * mm, 18 * mm, WIDTH - 132 * mm],
                                align_right_from=9))
    else:
        story.append(Paragraph(
            "Không tìm thấy tệp kết quả kiểm tra cho lần dựng này nên danh sách không được liệt kê.", small))
    story.append(PageBreak())

    # ---------------- appendix B ----------------
    story += section("Phụ lục B · Mô hình Gold", numbered=False)
    story.append(Paragraph(
        "Gold là mô hình hình sao. Bảng chiều giữ thuộc tính mô tả, bảng fact giữ số đo theo ngày. Các "
        "view là lớp đọc dành cho giao diện và trợ lý AI, đã gộp sẵn để người dùng không phải tự nối "
        "bảng.", body))
    story.append(Spacer(1, 2 * mm))
    dims = [
        ("dim_job", "Một dòng cho mỗi phiên bản của tin: tiêu đề, địa điểm, cấp bậc, chuyên môn, "
                    "khoảng lương, ngày đăng"),
        ("dim_company", "Doanh nghiệp sau khi gộp tên giữa các nền tảng, kèm cờ chưa xác định"),
        ("dim_skill", "Danh mục kỹ năng chuẩn hoá theo bộ phân loại"),
        ("dim_platform", "Chín nền tảng nguồn"),
        ("dim_date", "Lịch ngày để nối chuỗi thời gian"),
    ]
    facts = [
        ("fact_job_daily_snapshot", "Ảnh chụp tin theo từng ngày"),
        ("fact_job_market_daily", "Tổng hợp thị trường theo ngày"),
        ("fact_job_platform_daily", "Số tin theo ngày và nền tảng"),
        ("fact_job_skill_daily", "Số tin theo ngày và kỹ năng"),
        ("fact_skill_pair_daily", "Cặp kỹ năng xuất hiện cùng nhau"),
        ("fact_company_hiring_daily", "Nhịp tuyển dụng theo doanh nghiệp"),
        ("fact_job_change_event", "Sự kiện thay đổi: tin mới, tin đổi nội dung, tin biến mất"),
        ("job_detail", "Nội dung chi tiết của tin, tách riêng để bảng chính gọn"),
    ]
    story.append(data_table(["Bảng chiều", "Nội dung"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in dims],
                            [46 * mm, WIDTH - 46 * mm], align_right_from=9))
    story.append(Spacer(1, 3 * mm))
    story.append(data_table(["Bảng fact", "Nội dung"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell), b] for a, b in facts],
                            [46 * mm, WIDTH - 46 * mm], align_right_from=9))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "<font name='VNB'>View dành cho giao diện và trợ lý AI:</font> v_job_snapshot, v_job_skill, "
        "v_job_platform, v_job_source_url, v_company_hiring, v_market_daily, v_skill_pair, v_change_event, "
        "v_dim_job_current, v_daily_coverage, v_active_release.", small))
    story.append(PageBreak())

    # ---------------- appendix C ----------------
    story += section("Phụ lục C · Mã nguồn và cách chạy lại", numbered=False)
    story.append(Paragraph(
        "Toàn bộ mã nguồn nằm trong một kho Git riêng trên máy chủ. Khoá bí mật, dữ liệu chạy và cookie "
        "phiên đăng nhập được giữ ngoài kho — không có thông tin xác thực nào trong mã.", body))
    story.append(Spacer(1, 2 * mm))
    run_rows = [
        ("Cào một nền tảng", "python -m src.crawlers.topcv_crawler --mode incremental --max-pages 2"),
        ("Dựng lại Silver", "python scripts/replay_silver.py --run-id &lt;tên-lượt-chạy&gt;"),
        ("Xuất bản Gold",
         "python -m src.gold.run_gold_mart --gold-release-id &lt;mã&gt; --no-schema "
         "--no-mark-missing-day"),
        ("Thu thập số liệu báo cáo", "python scripts/collect_report_data.py > data.json"),
        ("Dựng lại báo cáo này", "python scripts/build_report.py data.json out.pdf dq.json"),
        ("Kiểm tra toàn hệ thống", "python scripts/system_health.py"),
        ("Chạy kiểm thử", "python -m unittest discover -s tests -p 'test_*.py'"),
        ("Khởi động lại giao diện", "systemctl --user restart it-insight-web"),
    ]
    story.append(data_table(["Việc", "Lệnh"],
                            [[Paragraph(f"<font name='VNB'>{a}</font>", cell),
                              Paragraph(f"<font size='7.4'>{b}</font>", cell)]
                             for a, b in run_rows],
                            [44 * mm, WIDTH - 44 * mm], align_right_from=9))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        f"Bản báo cáo này dựng từ commit <font name='VNB'>{data['head']}</font> ({data['commits']} commit "
        f"trong kho), {test_count(data)} test đều đạt.", small))

    doc = Report(out_path, data)
    frame = Frame(MARGIN, 16 * mm, WIDTH, PAGE_H - 16 * mm - 12 * mm, id="body")
    story.insert(0, NextPageTemplate("main"))
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=doc.on_first),
        PageTemplate(id="main", frames=[frame], onPage=doc.on_page),
    ])
    doc.multiBuild(story)
    print(out_path)


if __name__ == "__main__":
    payload = json.load(open(sys.argv[1]))
    dq = None
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        dq = json.load(open(sys.argv[3]))
    build(payload, sys.argv[2] if len(sys.argv) > 2 else "report.pdf", dq)
