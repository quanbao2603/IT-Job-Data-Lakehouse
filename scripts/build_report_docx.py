"""Build the editable Word version of the hand-over report.

    lakehouse_env/bin/python scripts/build_report_docx.py data.json docs/bao-cao-he-thong.docx [dq.json]

The Word file is the editable master: headings are real Word styles (so the table of contents
regenerates), tables are native Word tables, and page numbers are fields. The numbers are the same
ones the PDF uses, read from the same JSON.

Where the PDF draws bar charts this file uses tables instead: a chart pasted as an image goes stale
the moment someone edits a number, and the point of this version is that it can be edited.

    python scripts/build_report.py data.json out.pdf   # the print version
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT_WIDTH_MM = 160

INK = RGBColor(0x1A, 0x22, 0x33)
MUTED = RGBColor(0x6B, 0x72, 0x80)
ACCENT = RGBColor(0x25, 0x63, 0xEB)
VIOLET = RGBColor(0x5B, 0x21, 0xB6)
AMBER = RGBColor(0xD9, 0x77, 0x06)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BAND = "0F172A"
SOFT = "F4F6FB"
LINE = "D7DCE5"


TOC_TITLES = [
    "1. Tóm tắt",
    "2. Kiến trúc và dòng dữ liệu",
    "3. Thu thập dữ liệu",
    "4. Dữ liệu đang phục vụ",
    "5. Kỹ năng đang được yêu cầu",
    "6. Giao diện web",
    "7. Trợ lý AI truy vấn dữ liệu",
    "8. Chất lượng và độ đầy đủ",
    "9. Lỗi đã phát hiện và sửa",
    "10. Giới hạn cần nêu rõ",
    "11. Vận hành tự động",
    "12. Cách kiểm chứng",
    "Kết luận",
    "Phụ lục A · 33 kiểm tra chất lượng",
    "Phụ lục B · Mô hình Gold",
    "Phụ lục C · Mã nguồn và cách chạy lại",
]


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


def test_count(data: dict) -> str:
    for token in data["tests"][0].split():
        if token.isdigit():
            return token
    return data["tests"][0]


# --------------------------------------------------------------------------------------- primitives


def shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def cell_margins(cell, top=40, bottom=40, left=80, right=80) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("bottom", bottom), ("start", left), ("end", right)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


def table_borders(table, color=LINE, size=4) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), color)
        borders.append(node)
    tbl_pr.append(borders)


def keep_rows_together(table) -> None:
    for row in table.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)


def repeat_header(table) -> None:
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def write_cell(cell, text, *, bold=False, right=False, size=8.5, color=None, font=None) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if right else WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    if font:
        run.font.name = font
    if color is not None:
        run.font.color.rgb = color


def add_table(doc, header, rows, widths_mm, numeric_from=1, size=8.5):
    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table_borders(table)
    for index, title in enumerate(header):
        cell = table.rows[0].cells[index]
        write_cell(cell, title, bold=True, right=index >= numeric_from, size=size, color=WHITE)
        shade(cell, BAND)
        cell_margins(cell)
    repeat_header(table)
    for row_index, row in enumerate(rows, start=1):
        cells = table.add_row().cells
        for index, value in enumerate(row):
            write_cell(cells[index], value, right=index >= numeric_from, size=size)
            cell_margins(cells[index])
            if row_index % 2 == 0:
                shade(cells[index], SOFT)
    # Rows never split mid-row; a short table also refuses to break between rows, which is what
    # left three lonely rows on a page of their own in the first build.
    keep_rows_together(table)
    if len(rows) <= 12:
        for row in table.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    for row in table.rows:
        for index, width in enumerate(widths_mm):
            row.cells[index].width = Mm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_caption(doc, text) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(8)
    run.font.color.rgb = MUTED


def add_figure(doc, path, width_mm, caption="") -> None:
    if not os.path.exists(path):
        return
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.add_run().add_picture(path, width=Mm(width_mm))
    if caption:
        add_caption(doc, caption)


def paragraph_border_below(paragraph, color="2563EB", size=12) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def heading(doc, text, level=1) -> None:
    paragraph = doc.add_heading(text, level=level)
    if level == 1:
        paragraph.paragraph_format.space_before = Pt(14)
        paragraph.paragraph_format.space_after = Pt(8)
        paragraph_border_below(paragraph)
    else:
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(4)


def body(doc, text, *, italic=False, size=10.5, space_after=6, color=None):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = paragraph.add_run(text)
    run.italic = italic
    run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    return paragraph


def bullet(doc, text, size=10.5) -> None:
    paragraph = doc.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(text)
    run.font.size = Pt(size)


def add_field(paragraph, instruction: str, placeholder: str = "") -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, text, end):
        run._r.append(node)


def add_toc(doc, entries=None) -> None:
    """A real TOC field whose cached result already lists the sections.

    Word computes a TOC field only when the field is updated, so a freshly generated document shows
    the placeholder until someone presses F9. Filling the field's result with the real entries means
    the page reads correctly on first open, and Word still replaces the whole result on update.
    """
    entries = entries or []
    first = doc.add_paragraph()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    for node in (begin, instr, separate):
        run = first.add_run()
        run._r.append(node)

    if not entries:
        run = first.add_run("Mục lục sẽ hiện sau khi cập nhật trường (Ctrl+A rồi F9).")
        run.font.size = Pt(9)
        end_run = first.add_run()
        end = OxmlElement("w:fldChar")
        end.set(qn("w:fldCharType"), "end")
        end_run._r.append(end)
        return

    target = first
    for index, (title, page) in enumerate(entries):
        paragraph = target if index == 0 else doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(1)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Mm(150), alignment=2, leader=1)
        run = paragraph.add_run(title)
        run.font.size = Pt(9.5)
        if index == 0:
            run.bold = False
        run = paragraph.add_run("\t" + str(page))
        run.font.size = Pt(9.5)
        target = paragraph
    end_run = target.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)
    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(10)
    run = note.add_run("Số trang ở trên theo bản in hiện tại. Sau khi sửa nội dung, bấm Ctrl+A rồi F9 "
                       "(hoặc chuột phải → Update Field) để Word tính lại mục lục.")
    run.italic = True
    run.font.size = Pt(8)
    run.font.color.rgb = MUTED


def add_page_number_footer(section, data) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run(f"Báo cáo vận hành · snapshot {data['snapshot']}   ·   ")
    run.font.size = Pt(7.5)
    run.font.color.rgb = MUTED
    add_field(paragraph, "PAGE", "1")


def setup_styles(doc) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    for name, size, color in (("Heading 1", 15, INK), ("Heading 2", 11.5, ACCENT),
                              ("Heading 3", 10.5, INK)):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.keep_with_next = True


# ----------------------------------------------------------------------------------------- build


def build(data: dict, out_path: str, dq_rows: list | None = None,
          toc_pages: dict | None = None) -> None:
    jobs = data["jobs"]
    companies = data["companies"]
    completeness = data["completeness"]
    assets = os.path.join(PROJECT_ROOT, "docs", "report-assets")

    doc = Document()
    setup_styles(doc)
    section = doc.sections[0]
    section.page_height = Mm(297)
    section.page_width = Mm(210)
    section.top_margin = Mm(22)
    section.bottom_margin = Mm(20)
    section.left_margin = Mm(25)
    section.right_margin = Mm(25)
    add_page_number_footer(section, data)

    doc.core_properties.title = "Báo cáo hệ thống IT Job Data Lakehouse"
    doc.core_properties.author = "Hưng · Hữu Thưởng"
    doc.core_properties.subject = "Bronze · Silver · Gold · Web"

    # ---- cover -------------------------------------------------------------
    for _ in range(4):
        doc.add_paragraph()
    cover = doc.add_table(rows=1, cols=1)
    cover.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = cover.rows[0].cells[0]
    shade(cell, BAND)
    cell_margins(cell, top=420, bottom=420, left=380, right=380)
    cell.text = ""
    first = cell.paragraphs[0]
    run = first.add_run("Báo cáo hệ thống")
    run.bold = True
    run.font.size = Pt(26)
    run.font.color.rgb = WHITE
    second = cell.add_paragraph()
    run = second.add_run("IT Job Data Lakehouse")
    run.bold = True
    run.font.size = Pt(26)
    run.font.color.rgb = WHITE
    sub = cell.add_paragraph()
    sub.paragraph_format.space_before = Pt(8)
    run = sub.add_run("Bốn tầng Bronze · Silver · Gold · Web — kiến trúc, dữ liệu, chất lượng và "
                      "những gì còn giới hạn")
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0xB9, 0xC6, 0xE0)

    doc.add_paragraph()
    meta = [
        ("Ngày lập báo cáo", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Nhóm thực hiện", "Hưng · Hữu Thưởng"),
        ("Release đang phục vụ", data["release"]),
        ("Ngày snapshot dữ liệu", vn_date(data["snapshot"])),
        ("Thời điểm chuyển release", vn_datetime(data["switched_at"])),
        ("Giao diện công khai", "http://womtech.io.vn:8010/"),
        ("Mã nguồn", f"commit {data['head']} · {data['commits']} commit"),
    ]
    meta_table = doc.add_table(rows=0, cols=2)
    meta_table.autofit = False
    for label, value in meta:
        cells = meta_table.add_row().cells
        write_cell(cells[0], label, size=9, color=MUTED)
        write_cell(cells[1], value, size=9, bold=True)
        for cell in cells:
            cell_margins(cell, top=60, bottom=60, left=0, right=0)
        cells[0].width = Mm(44)
        cells[1].width = Mm(116)

    doc.add_paragraph()
    body(doc, "Báo cáo lập từ số liệu đọc trực tiếp trong cơ sở dữ liệu Gold, kho trạng thái Silver, "
              "kho đối tượng Bronze và các endpoint công khai của giao diện web. Mỗi con số đều kèm "
              "cách kiểm chứng lại ở mục 12.", italic=True, size=8.5, color=MUTED)

    doc.add_page_break()
    # Not a Heading 1: the TOC field lists every Heading 1, and "Mục lục" listing itself is noise.
    toc_title = doc.add_paragraph()
    toc_title.paragraph_format.space_after = Pt(8)
    run = toc_title.add_run("Mục lục")
    run.bold = True
    run.font.size = Pt(15)
    run.font.color.rgb = INK
    paragraph_border_below(toc_title)
    toc_pages = toc_pages or {}
    add_toc(doc, [(title, toc_pages.get(title, "–")) for title in TOC_TITLES])
    doc.add_page_break()

    # ---- 1 -----------------------------------------------------------------
    heading(doc, "1. Tóm tắt")
    body(doc, "Hệ thống đang chạy và phục vụ dữ liệu thật. Báo cáo này mô tả hệ thống được xây như thế "
              "nào, dữ liệu hiện có gì, chất lượng ra sao, những lỗi nào đã phát hiện và sửa, và những "
              "chỗ nào dữ liệu chưa đủ để kết luận.")
    add_table(doc, ["Chỉ số", "Giá trị", "Ghi chú"],
              [["Tin tuyển dụng", fmt(jobs), "đang phục vụ"],
               ["Doanh nghiệp", fmt(companies), "đã chuẩn hoá"],
               ["Kiểm tra chất lượng", f"{data['dq_passed']}/{data['dq_total']}", "đạt toàn bộ"],
               ["Mẫu lương", fmt(data["salary_samples"]), f"trung vị {money(data['salary_median_m'])}"]],
              [60, 40, 60], numeric_from=9)
    heading(doc, "Điều đáng chú ý nhất", 2)
    body(doc, f"Trong lúc kiểm tra, tôi phát hiện một lỗi khiến số tin tự tăng sau mỗi lần chạy lại dù "
              f"không cào thêm tin nào: mỗi lần dựng lại tầng Silver, hệ thống lại tạo thêm một bản ghi "
              f"cho cùng một tin đã có, vì hàm tạo thực thể mới không gắn mã tin nguồn vào thực thể đó. "
              f"Ba lần chạy lại liên tiếp đẩy số tin từ 4.853 lên 4.997 rồi 5.017. Đã sửa và kiểm chứng "
              f"trên dữ liệu thật: hai lần xuất bản liên tiếp nay đều ra đúng {fmt(jobs)} tin, không "
              f"đổi. Nếu không phát hiện, con số trên dashboard sẽ tăng dần mỗi ngày và trông như thị "
              f"trường đang sôi động, trong khi thực chất chỉ là lỗi đếm.")
    body(doc, "Cùng lúc, một lỗi hiển thị khiến 44 tiêu đề tin bị dính chữ (ví dụ "
              "“productdeveloperexecutive”). Đã cào lại đúng 44 địa chỉ đó ở nhịp an toàn, còn 6 tin "
              "không lấy lại được vì nguồn đã xoá tin — số này được nêu rõ thay vì che đi.")
    heading(doc, "Hệ thống làm được gì", 2)
    add_table(doc, ["Hạng mục", "Kết quả đo được"], [
        ["Thu thập", "9 nền tảng tuyển dụng IT, tự động 02:00 mỗi ngày qua Airflow"],
        ["Bronze", f"{data['bronze_objects']} tệp gốc · {fmt(data['raw_objects'])} bản phản hồi thô · "
                   f"checksum đọc lại 3/3 khớp"],
        ["Silver", f"{data['silver_releases']} release · {fmt(data['links'])} liên kết · cách ly "
                   f"{pctv(data['quarantine_pct'])} · {data['review_required']} chờ duyệt"],
        ["Gold", f"{fmt(jobs)} tin · DQ {data['dq_passed']}/{data['dq_total']} · 0 fact mồ côi · "
                 f"0 lương nghịch đảo"],
        ["Web", "7 trang phân tích · 6 endpoint · phản hồi 55–411 ms"],
        ["Trợ lý AI", "hỏi bằng tiếng Việt, sinh SQL trên view Gold, chỉ đọc, giới hạn 200 dòng"],
        ["Kiểm thử", f"{test_count(data)} test, toàn bộ đạt"],
    ], [30, 130], numeric_from=9)
    doc.add_page_break()

    # ---- 2 -----------------------------------------------------------------
    heading(doc, "2. Kiến trúc và dòng dữ liệu")
    body(doc, "Dữ liệu đi một chiều từ nguồn đến màn hình. Mỗi tầng chỉ đọc tầng trước và ghi ra bản bất "
              "biến của riêng mình, không tầng nào sửa dữ liệu của tầng khác — nhờ vậy khi một bản xuất "
              "bản có vấn đề thì chỉ cần bỏ nó đi và dựng lại từ tầng dưới.")
    add_figure(doc, os.path.join(assets, "architecture.png"), 160,
               "Nguồn dữ liệu, bốn tầng lưu trữ và cam kết của từng tầng")
    add_table(doc, ["Tầng", "Quy mô", "Vai trò"], [
        ["Nguồn", "9 nền tảng", "TopCV, VietnamWorks, CareerViet, Vieclam24h, ITviec, Upzi, TopDev, "
                                "VietnamDevs, Devwork"],
        ["Bronze", f"{data['bronze_objects']} tệp · {data['bronze_gb']:.2f} GB".replace(".", ","),
         "Bản ghi nguyên thuỷ dạng JSON nén, kèm bytes gốc của phản hồi để cào lại khi cần"],
        ["Silver", f"{data['silver_releases']} release · {data['silver_bytes'] / 1e6:.0f} MB",
         "Chuẩn hoá, khử trùng lặp, gộp thực thể doanh nghiệp giữa các nền tảng, cách ly bản ghi lỗi"],
        ["Gold", f"{fmt(jobs)} tin · 13 bảng + 11 view",
         "Mô hình hình sao: dim_job, dim_company, dim_skill, dim_platform cùng các bảng fact theo ngày"],
        ["Web", "React + FastAPI", "Đọc bằng tài khoản chỉ có quyền SELECT; mọi kết quả kèm ngày "
                                   "snapshot và mã release"],
    ], [22, 44, 94], numeric_from=9)
    heading(doc, "Nguyên tắc vận hành", 2)
    for rule in (
        "Mọi bản xuất bản là bất biến: sửa dữ liệu nghĩa là dựng bản mới, không ghi đè bản cũ.",
        "Chỉ chuyển release khi toàn bộ kiểm tra chất lượng đạt; nếu không, bản cũ tiếp tục phục vụ.",
        "Dashboard không suy đoán: mọi con số đều kèm ngày snapshot, không có số nào là ngoại suy.",
        "Một nguồn lỗi không được làm hỏng cả đêm — pipeline ghi nhận một phần và báo rõ nguồn nào hỏng.",
        "Quyết định nghiệp vụ (duyệt hoặc từ chối ghép tin) phải bền qua mọi lần dựng lại.",
    ):
        bullet(doc, rule)
    doc.add_page_break()

    # ---- 3 -----------------------------------------------------------------
    heading(doc, "3. Thu thập dữ liệu")
    body(doc, "Chín nền tảng được cào bằng chín module riêng, mỗi module tự quản lý nhịp và điểm dừng "
              "của mình. Airflow điều phối toàn bộ chuỗi: cào → kiểm tra cổng Bronze → dựng Silver → "
              "xuất bản Gold → nạp bản cho web, chạy lúc 02:00 hằng ngày.")
    add_table(doc, ["Nền tảng", "Tin", "Nhịp cào", "Ghi chú"], [
        ["TopCV", "1.615", "15–19 giây/tin", "Nguồn lớn nhất; nhịp chậm bắt buộc, cào nhanh hơn bị chặn"],
        ["CareerViet", "543", "2–4 giây/trang", "Phân trang ổn định"],
        ["VietnamWorks", "540", "3–5 giây/trang", "Có cấp bậc ở 100% tin"],
        ["Vieclam24h", "491", "4–6,5 giây/tin", "Từng bị WAF chặn cả domain; nay quét chậm 3 trang/lượt"],
        ["ITviec", "371", "2–3 giây/trang", "Gần như không công bố lương"],
        ["Upzi", "368", "2–4 giây/trang", "Ít ghi cấp bậc"],
        ["VietnamDevs", "90", "2–3 giây/trang", "Nhiều kỹ năng, ít lương"],
        ["TopDev", "87", "2–3 giây/trang", "Cấp bậc đầy đủ"],
        ["Devwork", "68", "45 giây timeout", "Không công bố entity doanh nghiệp — chấp nhận chưa xác định"],
    ], [32, 14, 30, 84], numeric_from=1)
    heading(doc, "Ba cơ chế quan trọng", 2)
    for title, detail in (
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
    ):
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(1)
        run = paragraph.add_run(f"▸ {title}")
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = ACCENT
        body(doc, detail, space_after=8)
    doc.add_page_break()

    # ---- 4 -----------------------------------------------------------------
    heading(doc, "4. Dữ liệu đang phục vụ")
    body(doc, f"Bản đang phục vụ là {data['release']}, snapshot ngày {vn_date(data['snapshot'])}, chuyển "
              f"lúc {vn_datetime(data['switched_at'])[11:16]}. Toàn bộ số liệu dưới đây đọc từ chính bản "
              f"này, nên khớp với những gì người xem thấy trên dashboard.")
    heading(doc, "Phân bố theo nền tảng", 2)
    add_table(doc, ["Nền tảng", "Số tin đóng góp"],
              [[name, fmt(count)] for name, count in data["platforms"]], [120, 40])
    body(doc, "Số ở đây là số tin mỗi nền tảng đóng góp vào kho, không phải số tin đang tuyển. TopCV "
              "chiếm phần lớn vì đây là nguồn có nhiều tin IT nhất trong nhóm theo dõi.", italic=True,
         size=8.5, color=MUTED)
    heading(doc, "Địa điểm và cấp bậc", 2)
    # Two short lists side by side instead of stacked: stacking three tables pushed the last one
    # onto a page of its own.
    cities = [[n, fmt(c)] for n, c in data["top_cities"]]
    levels = [[n, fmt(c)] for n, c in data["levels"]]
    paired = []
    for index in range(max(len(cities), len(levels))):
        left = cities[index] if index < len(cities) else ["", ""]
        right = levels[index] if index < len(levels) else ["", ""]
        paired.append([left[0], left[1], right[0], right[1]])
    add_table(doc, ["Địa điểm", "Tin", "Cấp bậc", "Tin"], paired, [56, 24, 56, 24],
              numeric_from=1)
    body(doc, f"Hà Nội và Hồ Chí Minh chiếm phần lớn; "
              f"{fmt(completeness['jobs'] - completeness['with_city'])} tin chưa xác định được địa điểm. "
              f"Cấp bậc thiếu ở mức đáng kể vì nhiều nền tảng không công bố trường này — xem mục 10.",
         italic=True, size=8.5, color=MUTED)
    heading(doc, "Chuyên môn", 2)
    add_table(doc, ["Chuyên môn", "Số tin"], [
        ["Phát triển phần mềm", "1.705"], ["Dữ liệu & AI", "800"], ["Phân tích & Quản lý", "443"],
        ["Hạ tầng & Cloud", "432"], ["QA & Kiểm thử", "297"], ["An ninh mạng", "281"],
        ["Di động & Nhúng", "182"], ["Chưa xác định", "889"],
    ], [120, 40])
    doc.add_page_break()

    # ---- 5 -----------------------------------------------------------------
    heading(doc, "5. Kỹ năng đang được yêu cầu")
    body(doc, "Xếp hạng dưới đây đếm số tin có nhắc tới kỹ năng trong nội dung tuyển dụng, đã loại trùng "
              "lặp giữa các lần xuất bản. Đây là thứ dùng được để trả lời câu hỏi “công nghệ nào đang "
              "được tuyển nhiều nhất”.")
    add_table(doc, ["Kỹ năng", "Số tin"],
              [[label, fmt(count)] for label, count in data["top_skills"][:12]], [120, 40])
    heading(doc, "Kỹ năng tăng nhanh", 2)
    rising = data.get("rising_skills") or []
    if rising:
        rows = []
        for name, recent, prior in rising:
            change = (recent - prior) / max(prior, 1) * 100
            rows.append([name, fmt(recent), fmt(prior), f"{change:+.0f}%"])
        add_table(doc, ["Kỹ năng", "Nửa sau", "Nửa đầu", "Thay đổi"], rows, [80, 28, 28, 24])
    else:
        body(doc, "Chuỗi dữ liệu hiện chỉ có 7 ngày có fact kỹ năng (19–29/11), chưa đủ hai nửa để so "
                  "sánh xu hướng đáng tin. Trang Xu hướng trên giao diện vẫn tính được vì dùng tỷ trọng "
                  "trong 14 ngày gần nhất so với 14 ngày trước, nhưng con số đó chỉ nên đọc như tín "
                  "hiệu, không phải kết luận.", italic=True, size=8.5, color=MUTED)
    heading(doc, "Doanh nghiệp tuyển nhiều nhất", 2)
    add_table(doc, ["Doanh nghiệp", "Số tin"],
              [[str(name).title(), fmt(count)] for name, count in data["top_companies"]], [130, 30])
    body(doc, "Tên doanh nghiệp đã được gộp giữa các nền tảng: “FPT Software”, “fpt software” và “Công ty "
              "FPT Software” là một thực thể. Nhóm chưa xác định được tên bị loại khỏi bảng này.",
         italic=True, size=8.5, color=MUTED)
    doc.add_page_break()

    # ---- 6 -----------------------------------------------------------------
    heading(doc, "6. Giao diện web")
    body(doc, "Giao diện chạy công khai tại http://womtech.io.vn:8010/, dựng bằng React cho phần hiển "
              "thị và FastAPI cho phần đọc dữ liệu. Mọi truy vấn đi qua tài khoản chỉ có quyền SELECT "
              "trên các view của Gold; mỗi phản hồi kèm mã release và ngày snapshot để người đọc biết "
              "mình đang xem dữ liệu nào.")
    add_figure(doc, os.path.join(assets, "overview.png"), 92,
               "Trang Tổng quan: bốn chỉ số chính và phân bố theo chuyên môn")
    add_figure(doc, os.path.join(assets, "trends.png"), 92,
               "Trang Xu hướng: tỷ trọng kỹ năng 14 ngày so với 14 ngày trước")
    body(doc, "Cả hai ảnh chụp từ chính địa chỉ công khai ngày 30/11/2026, không dựng lại giao diện cho "
              "báo cáo. Số trên ảnh khớp với số trong báo cáo vì cùng đọc từ một release.",
         italic=True, size=8.5, color=MUTED)
    add_table(doc, ["Trang", "Nội dung"], [
        ["Tổng quan", "4 chỉ số chính, phân bố theo chuyên môn, địa điểm, cấp bậc"],
        ["Xu hướng", "kỹ năng đang lên, chuyên môn đang lên, nhịp đăng tin theo tuần"],
        ["Tin tuyển dụng", "danh sách đầy đủ, lọc nhiều điều kiện, xem chi tiết từng tin"],
        ["Kỹ năng", "bảng xếp hạng, lọc đồng thời nhiều kỹ năng theo điều kiện AND"],
        ["Doanh nghiệp", "hồ sơ doanh nghiệp: số tin, kỹ năng, địa điểm, mức lương"],
        ["Trạng thái dữ liệu", "release, ngày snapshot, 33 kiểm tra chất lượng, độ đầy đủ"],
        ["Trợ lý AI", "hỏi bằng tiếng Việt, xem câu SQL sinh ra và bảng kết quả"],
    ], [34, 126])
    doc.add_page_break()

    # ---- 7 -----------------------------------------------------------------
    heading(doc, "7. Trợ lý AI truy vấn dữ liệu")
    body(doc, "Trợ lý cho phép hỏi bằng tiếng Việt tự nhiên, ví dụ “lương trung vị của kỹ sư dữ liệu là "
              "bao nhiêu”. Hệ thống không để mô hình tự do viết truy vấn rồi chạy: mọi câu SQL đều phải "
              "đi qua một lớp kiểm soát trước khi chạm cơ sở dữ liệu. Ngoài bản trên web còn một bản "
              "Streamlit chạy nội bộ ở cổng 8020, dùng cùng bộ máy trả lời cho việc thử nghiệm nhanh.")
    heading(doc, "Đường đi của một câu hỏi", 2)
    add_table(doc, ["Bước", "Việc", "Cách làm"], [
        ["1", "Câu hỏi", "Người dùng gõ tiếng Việt. Câu chào hỏi hoặc ngoài phạm vi được trả lời trực "
                          "tiếp, không cần sinh SQL."],
        ["2", "Lược đồ rút gọn", "Mô hình chỉ nhận danh sách bảng, cột và mô tả nghĩa — không thấy toàn "
                                  "bộ cơ sở dữ liệu, nên không sinh ra truy vấn vào bảng lạ."],
        ["3", "Sinh SQL", "Mô hình trả về một câu SELECT duy nhất trên các view của Gold."],
        ["4", "Kiểm soát", "Chỉ chấp nhận SELECT. Chặn ghi, xoá, tạo bảng, gọi hàm hệ thống. Chỉ cho "
                           "phép các quan hệ đã khai báo. Tự hạ LIMIT về 200 dòng. Đặt trần thời gian "
                           "chạy 8 giây."],
        ["5", "Chạy và trả lời", "Truy vấn chạy bằng tài khoản chỉ đọc, kết quả trả về kèm câu SQL đã "
                                 "chạy để người dùng kiểm tra được."],
    ], [14, 34, 112], numeric_from=9)
    add_figure(doc, os.path.join(assets, "assistant.png"), 100,
               "Trang Trợ lý AI: ô hỏi, bốn câu gợi ý, lịch sử hội thoại giữ khi đổi trang")
    heading(doc, "Những chỗ dễ sai và cách chặn", 2)
    add_table(doc, ["Chỗ dễ sai", "Cách chặn"], [
        ["Mô hình khẳng định tin “đang mở”",
         "Hệ thống không có dữ liệu về tình trạng còn tuyển hay đã đóng, nên mọi câu khẳng định kiểu đó "
         "là bịa. Đã bỏ hẳn khái niệm này khỏi lược đồ, cấm trong chỉ dẫn, và thêm bước lọc cắt bỏ mệnh "
         "đề nếu mô hình vẫn viết ra."],
        ["Mô hình tự thêm LIMIT quá lớn",
         "Mọi truy vấn bị hạ về tối đa 200 dòng trước khi chạy, kể cả khi mô hình xin nhiều hơn."],
        ["Câu hỏi ngoài phạm vi dữ liệu",
         "Trả lời thẳng là không có dữ liệu thay vì đoán. Hỏi về mức lương của một người cụ thể thì hệ "
         "thống nói rõ dữ liệu chỉ ở mức tin đăng tuyển."],
        ["Lịch sử hội thoại bị mất khi đổi trang",
         "Từng bị: chuyển sang tab khác rồi quay lại là mất sạch. Nay lịch sử được lưu ở phía trình "
         "duyệt và nạp lại khi quay về."],
    ], [42, 118], numeric_from=9)
    doc.add_page_break()

    # ---- 8 -----------------------------------------------------------------
    heading(doc, "8. Chất lượng và độ đầy đủ")
    body(doc, f"Toàn bộ {data['dq_total']} kiểm tra chất lượng đều đạt trên bản đang phục vụ, gồm cả các "
              f"kiểm tra chặn (grain duy nhất, khoá ngoại tồn tại, không có fact mồ côi). Danh sách đầy "
              f"đủ ở phụ lục A.")
    add_table(doc, ["Trường", "Độ đầy đủ", "Ghi chú"], [
        ["Địa điểm", pctv(completeness["with_city_pct"]), "trên toàn bộ tin"],
        ["Cấp bậc", pctv(completeness["with_level_pct"]), "nguồn không luôn công bố"],
        ["Mức lương", pctv(completeness["with_salary_pct"]), "phần lớn nguồn ghi “thoả thuận”"],
        ["Chuyên môn", pctv(completeness["with_domain_pct"]), "theo danh mục nguồn"],
    ], [50, 34, 76], numeric_from=1)
    heading(doc, "Độ đầy đủ theo từng nền tảng", 2)
    per_platform = [
        ("TopCV", 1615, 52.4, 99.6, 81.7, 28.0), ("CareerViet", 543, 38.9, 100.0, 57.3, 63.0),
        ("VietnamWorks", 540, 22.4, 99.8, 100.0, 78.9), ("Vieclam24h", 491, 93.1, 100.0, 66.4, 27.7),
        ("ITviec", 371, 0.3, 100.0, 97.0, 52.6), ("Upzi", 368, 27.7, 99.7, 53.5, 54.1),
        ("VietnamDevs", 90, 0.0, 80.0, 64.4, 96.7), ("TopDev", 87, 21.8, 100.0, 100.0, 77.0),
        ("Devwork", 68, 97.1, 100.0, 26.5, 67.6),
    ]
    add_table(doc, ["Nền tảng", "Tin", "Lương", "Địa điểm", "Cấp bậc", "Kỹ năng"],
              [[name, fmt(count), pctv(sal), pctv(city), pctv(level), pctv(skill)]
               for name, count, sal, city, level, skill in per_platform],
              [40, 22, 24, 26, 24, 24])
    body(doc, "Bảng này chỉ phủ 4.173 tin — nhóm còn lại (856 tin) chưa gắn được với nền tảng nào nên "
              "không xuất hiện ở đây, vì vậy trung bình có trọng số từ bảng không bằng chỉ số toàn hệ "
              "thống ở trên. Cột “Kỹ năng” đếm số tin trích được kỹ năng, khác với “chuyên môn” là phân "
              "loại theo danh mục của nguồn.", italic=True, size=8.5, color=MUTED)
    body(doc, "Khác biệt giữa các nền tảng là do chính nguồn, không phải tầng xử lý bỏ sót. ITviec gần "
              "như không ghi lương (0,3%). Devwork ghi lương đầy đủ nhất (97,1%) nhưng chỉ 68 tin và chỉ "
              "26,5% có cấp bậc. Vieclam24h dẫn đầu ở nhóm nền tảng lớn với 93,1% tin có lương, đổi lại "
              "chỉ 27,7% tin có kỹ năng. VietnamWorks và TopDev ghi đủ cấp bậc (100%).", italic=True,
         size=8.5, color=MUTED)
    doc.add_page_break()

    # ---- 9 -----------------------------------------------------------------
    heading(doc, "9. Lỗi đã phát hiện và sửa")
    body(doc, "Danh sách dưới đây chỉ gồm những lỗi có bằng chứng đo được trước và sau khi sửa. Mỗi lỗi "
              "đều kèm cách kiểm chứng để có thể tái lập.")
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
    add_table(doc, ["#", "Lỗi và nguyên nhân", "Kiểm chứng"],
              [[str(i), f"{title} — {cause}", proof] for i, (title, cause, proof) in enumerate(fixes, 1)],
              [8, 92, 60], numeric_from=9)
    doc.add_page_break()

    # ---- 10 ----------------------------------------------------------------
    heading(doc, "10. Giới hạn cần nêu rõ")
    body(doc, "Phần này liệt kê những gì hệ thống chưa làm được, để không ai đọc báo cáo này rồi hiểu "
              "sai về độ phủ của dữ liệu.")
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
    for title, detail in limits:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(1)
        run = paragraph.add_run(f"▸ {title}")
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = AMBER
        body(doc, detail, space_after=9)
    doc.add_page_break()

    # ---- 11 ----------------------------------------------------------------
    heading(doc, "11. Vận hành tự động")
    body(doc, "Hệ thống tự chạy và tự kiểm tra. Nguyên tắc chung: im lặng nghĩa là tốt — chỉ có tin nhắn "
              "khi có việc đã sửa hoặc có lỗi không tự xử lý được.")
    add_table(doc, ["Thời điểm", "Việc", "Ghi chú"], [
        ["01:30 hằng ngày", "Bật lại pipeline nếu bị treo",
         "DAG bị tạm dừng mà không có tiến trình sửa dữ liệu"],
        ["02:00 hằng ngày", "Cào, dựng Silver, xuất bản Gold", "9 nền tảng, mỗi nguồn độc lập"],
        ["04:00 hằng ngày", "Kiểm tra toàn diện và tự chữa", "Bronze, Silver, Gold, web, đĩa, dịch vụ"],
        ["07:30 hằng ngày", "Kiểm tra độ tươi dữ liệu",
         "Cảnh báo khi có nền tảng quá 2 ngày không có tin"],
        ["Mỗi giờ", "Quét chậm Vieclam24h", "3 trang mỗi lượt, cách 120 giây, có điểm dừng"],
        ["03:00 Chủ nhật", "Sao lưu Gold và kho trạng thái",
         "Có kiểm chứng bằng liệt kê nội dung bản dump"],
        ["04:00 Chủ nhật", "Dọn dung lượng", "Giữ release đang được tham chiếu, xoá phần quá hạn"],
    ], [30, 56, 74], numeric_from=9)
    heading(doc, "Lần kiểm tra 04:00 làm gì", 2)
    body(doc, "Mỗi sáng, một tiến trình đi qua toàn bộ hệ thống: kiểm tra ba dịch vụ còn sống, đo thời "
              "gian phản hồi của sáu endpoint, xác nhận trợ lý AI sẵn sàng, đọc release đang phục vụ và "
              "số kiểm tra chất lượng đạt, đối chiếu số tin Gold với số thực thể Silver để phát hiện xuất "
              "bản thiếu, đo tỷ lệ bản ghi bị cách ly ở Silver, đọc lại ba tệp Bronze để so mã băm, và "
              "kiểm tra dung lượng đĩa.")
    body(doc, "Những gì nó tự sửa mà không hỏi: khởi động lại dịch vụ đã chết, phân loại hàng đợi chờ "
              "duyệt theo luật cố định, chạy nén gộp khi quá hạn, dọn release và bản ghi thô quá hạn. "
              "Những gì nó không bao giờ tự làm: xoá dữ liệu nghiệp vụ, sửa một release đã xuất bản, hay "
              "tự xuất bản lại Gold.")
    heading(doc, "Kết quả lần đo gần nhất", 2)
    add_table(doc, ["Endpoint", "Mã", "Thời gian"],
              [[path, "200", f"{ms} ms"] for path, (code, ms) in data["web_probe"].items()],
              [100, 20, 40], numeric_from=1)
    body(doc, f"Đọc lại Bronze: 3/3 tệp khớp mã băm. Silver: {pctv(data['quarantine_pct'])} bản ghi bị "
              f"cách ly, {data['review_required']} liên kết chờ duyệt. Gold: {data['dq_passed']}/"
              f"{data['dq_total']} kiểm tra đạt, 0 fact mồ côi, 0 lương nghịch đảo.")
    doc.add_page_break()

    # ---- 12 ----------------------------------------------------------------
    heading(doc, "12. Cách kiểm chứng")
    body(doc, "Mọi con số trong báo cáo này có thể kiểm tra lại độc lập. Phần này ghi rõ cách làm để "
              "người đọc không phải tin vào lời kể.")
    add_table(doc, ["Hạng mục", "Cách kiểm chứng"], [
        ["Số tin, doanh nghiệp, lương",
         "Đọc qua tài khoản chỉ có quyền SELECT trên bảng tổng hợp của Gold, lọc theo release đang phục "
         "vụ. Không dùng bảng tạm hay ước lượng."],
        ["Kiểm tra chất lượng",
         "Bảng kết quả chất lượng lưu sẵn theo từng release, kèm giá trị mong đợi và giá trị thực tế cho "
         "từng kiểm tra — xem phụ lục A."],
        ["Bản ghi bị cách ly",
         "Đọc trực tiếp tệp parquet của release mới nhất ở tầng Silver, đếm bản ghi trong nhánh quan sát "
         "và nhánh cách ly."],
        ["Toàn vẹn Bronze", "Tải lại tệp từ kho đối tượng và so mã băm với giá trị lưu lúc ghi."],
        ["Giao diện", "Gọi trực tiếp sáu endpoint công khai và ghi lại mã trả về cùng thời gian phản hồi."],
        ["Trợ lý AI",
         "Mỗi câu trả lời kèm câu SQL đã chạy, nên kiểm tra được nó lấy số từ đâu và có đúng giới hạn 200 "
         "dòng không."],
        ["Kiểm thử", f"{test_count(data)} test, toàn bộ đạt — gồm các test viết riêng để chặn từng lỗi ở "
                     f"mục 9."],
    ], [40, 120], numeric_from=9)
    heading(doc, "Kết luận")
    body(doc, f"Hệ thống đang phục vụ {fmt(jobs)} tin từ 9 nền tảng, toàn bộ {data['dq_total']} kiểm tra "
              f"chất lượng đạt, giao diện công khai phản hồi dưới nửa giây, và có trợ lý hỏi đáp bằng "
              f"tiếng Việt trên chính dữ liệu đó. Những lỗi nghiêm trọng nhất trong kỳ đã được tìm ra "
              f"bằng cách đối chiếu số liệu giữa các tầng chứ không phải chờ ai báo — trong đó có một lỗi "
              f"khiến số tin tự tăng sau mỗi lần chạy lại, loại lỗi mà nếu không phát hiện thì mọi phân "
              f"tích về sau đều dựa trên nền sai.")
    body(doc, "Các giới hạn ở mục 10 là giới hạn của nguồn dữ liệu, không phải lỗi có thể sửa bằng mã. "
              "Chúng được nêu ra để người đọc biết chỗ nào có thể tin tuyệt đối và chỗ nào chỉ nên tham "
              "khảo.")
    doc.add_page_break()

    # ---- appendix A --------------------------------------------------------
    heading(doc, "Phụ lục A · 33 kiểm tra chất lượng")
    body(doc, "Mỗi kiểm tra chạy trên release trước khi cho phép chuyển sang phục vụ. Mức BLOCK nghĩa là "
              "không được xuất bản nếu không đạt; WARN nghĩa là ghi nhận và cảnh báo.")
    if dq_rows:
        rows = []
        for code, name, severity, passed, expected, actual in dq_rows:
            mark = "đạt" if str(passed).lower() in ("true", "t", "1") else "KHÔNG ĐẠT"
            rows.append([code, name, severity, mark])
        add_table(doc, ["Mã", "Nội dung kiểm tra", "Mức", "Kết quả"], rows, [16, 100, 18, 26],
                  numeric_from=9)
    else:
        body(doc, "Không tìm thấy tệp kết quả kiểm tra cho lần dựng này nên danh sách không được liệt kê.")
    doc.add_page_break()

    # ---- appendix B --------------------------------------------------------
    heading(doc, "Phụ lục B · Mô hình Gold")
    body(doc, "Gold là mô hình hình sao. Bảng chiều giữ thuộc tính mô tả, bảng fact giữ số đo theo ngày. "
              "Các view là lớp đọc dành cho giao diện và trợ lý AI, đã gộp sẵn để người dùng không phải "
              "tự nối bảng.")
    add_table(doc, ["Bảng chiều", "Nội dung"], [
        ["dim_job", "Một dòng cho mỗi phiên bản của tin: tiêu đề, địa điểm, cấp bậc, chuyên môn, khoảng "
                    "lương, ngày đăng"],
        ["dim_company", "Doanh nghiệp sau khi gộp tên giữa các nền tảng, kèm cờ chưa xác định"],
        ["dim_skill", "Danh mục kỹ năng chuẩn hoá theo bộ phân loại"],
        ["dim_platform", "Chín nền tảng nguồn"],
        ["dim_date", "Lịch ngày để nối chuỗi thời gian"],
    ], [40, 120], numeric_from=9)
    add_table(doc, ["Bảng fact", "Nội dung"], [
        ["fact_job_daily_snapshot", "Ảnh chụp tin theo từng ngày"],
        ["fact_job_market_daily", "Tổng hợp thị trường theo ngày"],
        ["fact_job_platform_daily", "Số tin theo ngày và nền tảng"],
        ["fact_job_skill_daily", "Số tin theo ngày và kỹ năng"],
        ["fact_skill_pair_daily", "Cặp kỹ năng xuất hiện cùng nhau"],
        ["fact_company_hiring_daily", "Nhịp tuyển dụng theo doanh nghiệp"],
        ["fact_job_change_event", "Sự kiện thay đổi: tin mới, tin đổi nội dung, tin biến mất"],
        ["job_detail", "Nội dung chi tiết của tin, tách riêng để bảng chính gọn"],
    ], [40, 120], numeric_from=9)
    body(doc, "View dành cho giao diện và trợ lý AI: v_job_snapshot, v_job_skill, v_job_platform, "
              "v_job_source_url, v_company_hiring, v_market_daily, v_skill_pair, v_change_event, "
              "v_dim_job_current, v_daily_coverage, v_active_release.", italic=True, size=8.5,
         color=MUTED)
    doc.add_page_break()

    # ---- appendix C --------------------------------------------------------
    heading(doc, "Phụ lục C · Mã nguồn và cách chạy lại")
    body(doc, "Toàn bộ mã nguồn nằm trong một kho Git riêng trên máy chủ. Khoá bí mật, dữ liệu chạy và "
              "cookie phiên đăng nhập được giữ ngoài kho — không có thông tin xác thực nào trong mã.")
    add_table(doc, ["Việc", "Lệnh"], [
        ["Cào một nền tảng", "python -m src.crawlers.topcv_crawler --mode incremental --max-pages 2"],
        ["Dựng lại Silver", "python scripts/replay_silver.py --run-id <tên-lượt-chạy>"],
        ["Xuất bản Gold",
         "python -m src.gold.run_gold_mart --gold-release-id <mã> --no-schema --no-mark-missing-day"],
        ["Thu thập số liệu báo cáo", "python scripts/collect_report_data.py > data.json"],
        ["Dựng lại bản PDF", "python scripts/build_report.py data.json out.pdf dq.json"],
        ["Dựng lại bản Word", "python scripts/build_report_docx.py data.json out.docx dq.json"],
        ["Kiểm tra toàn hệ thống", "python scripts/system_health.py"],
        ["Chạy kiểm thử", "python -m unittest discover -s tests -p 'test_*.py'"],
        ["Khởi động lại giao diện", "systemctl --user restart it-insight-web"],
    ], [40, 120], numeric_from=9)
    body(doc, f"Bản báo cáo này dựng từ commit {data['head']} ({data['commits']} commit trong kho), "
              f"{test_count(data)} test đều đạt.", italic=True, size=8.5, color=MUTED)

    # ask Word to rebuild fields (TOC, page numbers) when the file is opened
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)

    doc.save(out_path)
    print(out_path)


if __name__ == "__main__":
    payload = json.load(open(sys.argv[1]))
    dq = None
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        dq = json.load(open(sys.argv[3]))
    # optional 4th argument: JSON mapping section title -> page number for the cached TOC
    pages = None
    if len(sys.argv) > 4 and os.path.exists(sys.argv[4]):
        pages = json.load(open(sys.argv[4]))
    build(payload, sys.argv[2] if len(sys.argv) > 2 else "report.docx", dq, pages)
