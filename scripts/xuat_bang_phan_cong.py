"""Xuất bảng phân công công việc ra Word để in/nộp.

    lakehouse_env/bin/python scripts/xuat_bang_phan_cong.py
"""
from __future__ import annotations

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = "docs/phan-cong-cong-viec-2026-12.docx"

FONT = "Times New Roman"


def set_font(run, size: float = 13, bold: bool = False, italic: bool = False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)


def shade(cell, hex_color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def para(doc, text, size=13, bold=False, italic=False, align=None, space_after=6):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.35
    set_font(p.add_run(text), size=size, bold=bold, italic=italic)
    return p


def heading(doc, text, size=14):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    set_font(p.add_run(text), size=size, bold=True)
    return p


def build_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    hdr = table.rows[0]
    repeat_header(hdr)
    for i, text in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        set_font(p.add_run(text), size=11, bold=True)
        shade(cell, "D9E2F3")

    for row_data in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row_data):
            cell = cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            set_font(p.add_run(text), size=10.5)

    for row in table.rows:
        for i, width in enumerate(widths):
            row.cells[i].width = Cm(width)
    return table


def main():
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2)
    section.right_margin = Cm(2)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(13)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(title.add_run("BẢNG PHÂN CÔNG CÔNG VIỆC"), size=16, bold=True)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(sub.add_run("Dự án IT Job Data Lakehouse — QuanBao & Thưởng"), size=13, italic=True)

    para(doc, "Lập ngày 03/12/2026. Căn cứ: kiểm tra bốn tầng ngày 24/11/2026, gói xử lý vận hành "
              "ngày 26/11/2026, trạng thái mã nguồn tới 01/12/2026.", size=12, italic=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    heading(doc, "1. Nguyên tắc chia việc")
    for text in (
        "Chia theo thế mạnh: QuanBao giữ pipeline và hạ tầng (Python, MinIO, Airflow, PostgreSQL, web); "
        "Thưởng giữ phân tích, Power BI, nội dung báo cáo và trình bày.",
        "Khối lượng cân bằng: mỗi người 32 giờ trong ba tuần, chưa tính hai buổi review chung.",
        "Không việc nào của người này chặn người kia; mọi việc bắt đầu được ngay từ 04/12/2026.",
        "Mỗi việc chỉ có một người chịu trách nhiệm chính; việc cần cả hai ghi rõ ở cột Phối hợp.",
        "Nghiệm thu bằng bằng chứng đo được trên hệ thống, không bằng lời mô tả.",
    ):
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.3
        set_font(p.add_run(text), size=12)

    heading(doc, "2. Bảng phân công chi tiết")
    headers = ["Mã", "Công việc", "Phụ trách", "Phối hợp", "Giờ", "Hạn", "Kết quả phải nộp"]
    widths = [1.0, 5.6, 2.1, 2.0, 0.9, 1.4, 4.0]
    rows = [
        ["A1", "Chốt quyết định cohort 14 ngày, cập nhật toàn bộ số liệu dashboard và báo cáo theo phương án đã chọn",
         "QuanBao", "Thưởng duyệt cách diễn giải", "8", "10/12",
         "Quyết định trong DECISIONS.md; số liệu mới trên /api/dashboard"],
        ["A2", "Đóng vòng đời tin: bù lượt full-source reconciliation để tin cũ không còn tính là đang mở; bật CLOSED/EXPIRED",
         "QuanBao", "—", "10", "17/12",
         "entity_status có CLOSED/EXPIRED; tin quá 14 ngày về 0 hoặc có lý do ghi lại"],
        ["A3", "Xử lý hai nguồn đứng dữ liệu: devwork (mới nhất 14/11) và giám sát vieclam24h; xác nhận cảnh báo freshness 07:30",
         "QuanBao", "—", "6", "15/12",
         "devwork có object mới; log sweep; một tin cảnh báo thật đã gửi"],
        ["A4", "Chạy lại kiểm tra bốn tầng lần hai và regression toàn bộ test suite",
         "QuanBao", "—", "5", "19/12",
         "Báo cáo kiểm tra mới thay bản 24/11; test suite xanh kèm số test"],
        ["A5", "Vá hai điểm giao diện còn treo: ghi chú lý do biểu đồ nền tảng phủ 79%, rà ba dropdown lọc",
         "QuanBao", "Thưởng nghiệm thu bằng mắt", "3", "12/12",
         "Ảnh chụp trước và sau; commit"],
        ["B1", "Dựng Power BI nối Gold PostgreSQL qua SSH tunnel bằng role gold_reader: bốn trang Tổng quan, Kỹ năng, Lương, Chất lượng",
         "Thưởng", "QuanBao cấp tunnel và xác nhận quyền", "10", "17/12",
         "File .pbix; ảnh bốn trang; ghi chú kết nối"],
        ["B2", "Kiểm chứng số liệu báo cáo so với Gold: đối chiếu từng con số ở Chương 3.10 và Chương 4",
         "Thưởng", "QuanBao chạy truy vấn đối chứng", "5", "14/12",
         "Bảng đối chiếu: số trong báo cáo, số đo được, chênh lệch"],
        ["B3", "Cập nhật bản Word theo số liệu mới, sinh lại PDF, rà danh mục hình bảng và số trang",
         "Thưởng", "—", "6", "19/12",
         "File .docx và .pdf build lại; mục lục khớp"],
        ["B4", "Viết slide bảo vệ và kịch bản nói 15 phút theo bốn chương",
         "Thưởng", "QuanBao duyệt phần kỹ thuật", "6", "20/12",
         "BAO_CAO-slides.pptx và kịch bản có mốc thời gian"],
        ["B5", "Tập dựng demo và phương án dự phòng offline cho web, trợ lý AI và Power BI",
         "Thưởng", "QuanBao giữ hệ thống sống trong buổi tập", "5", "21/12",
         "Thư mục demo-offline; một buổi tập 30 phút"],
    ]
    build_table(doc, headers, rows, widths)

    heading(doc, "3. Việc chung bắt buộc cả hai")
    build_table(
        doc,
        ["Mã", "Công việc", "Chủ trì", "Giờ", "Hạn"],
        [
            ["C1", "Review chéo giữa kỳ: Thưởng đọc kết quả A1–A3, QuanBao đọc B2–B3", "Cả hai", "2", "15/12"],
            ["C2", "Tổng duyệt trước bảo vệ: chạy thử toàn bộ demo trên máy trình chiếu", "Cả hai", "2", "22/12"],
        ],
        [1.1, 9.4, 2.4, 1.4, 2.0],
    )

    heading(doc, "4. Cân đối khối lượng")
    build_table(
        doc,
        ["Người", "Công việc", "Số giờ", "Tỉ lệ"],
        [["QuanBao", "A1 đến A5", "32", "50%"],
         ["Thưởng", "B1 đến B5", "32", "50%"],
         ["Cả hai", "C1 đến C2", "4", "—"]],
        [3.0, 6.0, 3.0, 3.0],
    )

    heading(doc, "5. Tiến độ theo tuần")
    build_table(
        doc,
        ["Tuần", "QuanBao", "Thưởng", "Mốc kiểm tra"],
        [
            ["Tuần 1\n04–10/12", "A1 bắt đầu, A3", "B2, B1 bắt đầu", "10/12: chốt phương án cohort"],
            ["Tuần 2\n11–17/12", "A1 xong, A2, A5", "B1 xong, C1", "15/12 review chéo; 17/12 A2 và B1 xong"],
            ["Tuần 3\n18–22/12", "A4", "B3, B4, B5, C2", "19/12 kiểm tra lần hai; 22/12 tổng duyệt"],
        ],
        [2.8, 4.2, 4.0, 5.0],
    )

    heading(doc, "6. Điều kiện nghiệm thu")
    for text in (
        "A1 — Quyết định ghi trong DECISIONS.md; dashboard và báo cáo dùng cùng một con số.",
        "A2 — Truy vấn đếm tin có lần ghi nhận cuối cũ hơn 14 ngày mà trạng thái vẫn mở phải trả về 0.",
        "A3 — Có object Bronze mới của devwork trong ngày chạy; một tin cảnh báo thật đã gửi.",
        "A4 — Test suite xanh, ghi rõ số test chạy và số bỏ qua; báo cáo kiểm tra mới thay bản cũ.",
        "A5 — Ảnh chụp màn hình không còn chuỗi UNKNOWN và có ghi chú lý do thiếu dữ liệu nền tảng.",
        "B1 — Mở được file .pbix, đủ bốn trang, số khớp truy vấn Gold.",
        "B2 — Mọi dòng chênh lệch bằng 0, hoặc có giải thích ngay trong bảng.",
        "B3 — PDF build lại từ Word; mục lục và danh mục không lệch trang.",
        "B4 — Kịch bản có mốc thời gian, đọc thử không quá 15 phút.",
        "B5 — Rút mạng vẫn demo được cả ba phần.",
    ):
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.3
        set_font(p.add_run(text), size=12)

    heading(doc, "7. Rủi ro và cách chặn")
    build_table(
        doc,
        ["Rủi ro", "Ảnh hưởng", "Cách chặn"],
        [
            ["Quyết định cohort kéo dài", "Chặn B2 và B3 vì số liệu còn đổi",
             "Chốt cứng 10/12; nếu chưa chốt thì giữ phương án hiện tại và ghi chú"],
            ["Một nguồn bị chặn 403 sát ngày bảo vệ", "Số liệu tụt, demo xấu",
             "B5 dùng ảnh và quay màn hình, không phụ thuộc mạng"],
            ["Power BI không nối được PostgreSQL trên máy trình chiếu", "Mất phần B1 khi demo",
             "B5 chuẩn bị sẵn ảnh bốn trang và file .pbix mở sẵn"],
            ["Sửa A2 làm đổi số tin trên dashboard", "Báo cáo và slide lệch",
             "A2 xong trước 17/12, B3 build sau đó"],
        ],
        [5.2, 4.4, 6.4],
    )

    doc.add_paragraph()
    sign = doc.add_table(rows=2, cols=2)
    sign.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, label in enumerate(("Người lập bảng", "Người phối hợp")):
        p = sign.rows[0].cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(label), size=12, bold=True)
        p2 = sign.rows[1].cells[i].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p2.add_run("\n\n\n"), size=12)

    doc.save(OUT)
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
