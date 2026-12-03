"""Xuất bảng phân công ra PDF (A4) — cùng nội dung với bản Word và HTML.

    lakehouse_env/bin/python scripts/xuat_bang_phan_cong_pdf.py
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                               Table, TableStyle)

OUT = Path("docs/phan-cong-cong-viec-2026-12.pdf")

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("Serif", str(FONT_DIR / "DejaVuSerif.ttf")))
pdfmetrics.registerFont(TTFont("Serif-Bold", str(FONT_DIR / "DejaVuSerif-Bold.ttf")))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                              italic="Serif", boldItalic="Serif-Bold")

ACCENT = colors.HexColor("#1f4e79")
HEAD_FILL = colors.HexColor("#dbe5f1")
GRID = colors.HexColor("#9bb0c4")
ZEBRA = colors.HexColor("#f6f9fc")

BODY = ParagraphStyle("body", fontName="Serif", fontSize=9, leading=12.6,
                      alignment=TA_JUSTIFY, spaceAfter=3)
CELL = ParagraphStyle("cell", fontName="Serif", fontSize=8, leading=10.4)
CELL_C = ParagraphStyle("cellc", parent=CELL, alignment=TA_CENTER)
CELL_B = ParagraphStyle("cellb", parent=CELL, fontName="Serif-Bold", alignment=TA_CENTER)
TITLE = ParagraphStyle("title", fontName="Serif-Bold", fontSize=15, leading=20,
                       alignment=TA_CENTER, spaceAfter=2)
SUB = ParagraphStyle("sub", fontName="Serif", fontSize=9.5, leading=13,
                     alignment=TA_CENTER, spaceAfter=1)
META = ParagraphStyle("meta", fontName="Serif", fontSize=8, leading=11,
                      alignment=TA_CENTER, textColor=colors.HexColor("#444444"),
                      spaceAfter=8)
H2 = ParagraphStyle("h2", fontName="Serif-Bold", fontSize=10.5, leading=14,
                    textColor=ACCENT, spaceBefore=9, spaceAfter=4)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=11, bulletIndent=3,
                        spaceAfter=2.5)


def P(text: str, style: ParagraphStyle = CELL) -> Paragraph:
    return Paragraph(text, style)


def make_table(header: list[str], rows: list[list[str]], widths_mm: list[float],
               centre_cols: tuple[int, ...] = ()) -> Table:
    data = [[P(h, CELL_B) for h in header]]
    for row in rows:
        data.append([P(c, CELL_C if i in centre_cols else CELL) for i, c in enumerate(row)])
    table = Table(data, colWidths=[w * mm for w in widths_mm], repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_FILL),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for col in centre_cols:
        style.append(("VALIGN", (col, 1), (col, -1), "MIDDLE"))
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
    table.setStyle(TableStyle(style))
    return table


MAIN_HEADERS = ["Mã", "Công việc", "Phụ trách", "Phối hợp", "Giờ", "Hạn", "Kết quả phải nộp"]
MAIN_ROWS = [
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

COMMON_ROWS = [
    ["C1", "Review chéo giữa kỳ: Thưởng đọc kết quả A1–A3, QuanBao đọc B2–B3", "Cả hai", "2", "15/12"],
    ["C2", "Tổng duyệt trước bảo vệ: chạy thử toàn bộ demo trên máy trình chiếu", "Cả hai", "2", "22/12"],
]

HOURS_ROWS = [
    ["QuanBao", "A1 đến A5", "32", "50%"],
    ["Thưởng", "B1 đến B5", "32", "50%"],
    ["Cả hai", "C1 đến C2", "4", "—"],
]

WEEK_ROWS = [
    ["Tuần 1 (04–10/12)", "A1 bắt đầu, A3", "B2, B1 bắt đầu", "10/12: chốt phương án cohort"],
    ["Tuần 2 (11–17/12)", "A1 xong, A2, A5", "B1 xong, C1", "15/12 review chéo; 17/12 A2 và B1 xong"],
    ["Tuần 3 (18–22/12)", "A4", "B3, B4, B5, C2", "19/12 kiểm tra lần hai; 22/12 tổng duyệt"],
]

RISK_ROWS = [
    ["Quyết định cohort kéo dài", "Chặn B2 và B3 vì số liệu còn đổi",
     "Chốt cứng 10/12; nếu chưa chốt thì giữ phương án hiện tại và ghi chú"],
    ["Một nguồn bị chặn 403 sát ngày bảo vệ", "Số liệu tụt, demo xấu",
     "B5 dùng ảnh và quay màn hình, không phụ thuộc mạng"],
    ["Power BI không nối được PostgreSQL trên máy trình chiếu", "Mất phần B1 khi demo",
     "B5 chuẩn bị sẵn ảnh bốn trang và file .pbix mở sẵn"],
    ["Sửa A2 làm đổi số tin trên dashboard", "Báo cáo và slide lệch",
     "A2 xong trước 17/12, B3 build sau đó"],
]

CRITERIA = [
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
]

PRINCIPLES = [
    "Chia theo thế mạnh: QuanBao giữ pipeline và hạ tầng (Python, MinIO, Airflow, PostgreSQL, web); "
    "Thưởng giữ phân tích, Power BI, nội dung báo cáo và trình bày.",
    "Khối lượng cân bằng: mỗi người 32 giờ trong ba tuần, chưa tính hai buổi review chung.",
    "Không việc nào của người này chặn người kia; mọi việc bắt đầu được ngay từ 04/12/2026.",
    "Mỗi việc chỉ có một người chịu trách nhiệm chính; việc cần cả hai ghi rõ ở cột Phối hợp.",
    "Nghiệm thu bằng bằng chứng đo được trên hệ thống, không bằng lời mô tả.",
]


def build() -> None:
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
        title="Bảng phân công công việc — IT Job Data Lakehouse",
        author="QuanBao & Thưởng",
    )
    story: list = [
        Paragraph("BẢNG PHÂN CÔNG CÔNG VIỆC", TITLE),
        Paragraph("Dự án IT Job Data Lakehouse — QuanBao &amp; Thưởng", SUB),
        Paragraph("Lập ngày 03/12/2026 · Căn cứ: kiểm tra bốn tầng 24/11/2026, gói xử lý vận hành "
                  "26/11/2026, mã nguồn tới 01/12/2026", META),
        Paragraph("1. Nguyên tắc chia việc", H2),
    ]
    for text in PRINCIPLES:
        story.append(Paragraph(text, BULLET, bulletText="•"))

    story.append(Paragraph("2. Bảng phân công chi tiết", H2))
    story.append(make_table(MAIN_HEADERS, MAIN_ROWS,
                            [9, 50, 19, 23, 8, 11, 56], centre_cols=(0, 2, 4, 5)))

    story.append(Paragraph("3. Việc chung bắt buộc cả hai", H2))
    story.append(make_table(["Mã", "Công việc", "Chủ trì", "Giờ", "Hạn"], COMMON_ROWS,
                            [9, 128, 20, 8, 12], centre_cols=(0, 2, 3, 4)))

    story.append(KeepTogether([
        Paragraph("4. Cân đối khối lượng", H2),
        make_table(["Người", "Công việc", "Số giờ", "Tỉ lệ"], HOURS_ROWS,
                   [30, 60, 25, 25], centre_cols=(2, 3)),
    ]))

    story.append(KeepTogether([
        Paragraph("5. Tiến độ theo tuần", H2),
        make_table(["Tuần", "QuanBao", "Thưởng", "Mốc kiểm tra"], WEEK_ROWS,
                   [34, 44, 44, 52]),
    ]))

    story.append(Paragraph("6. Điều kiện nghiệm thu", H2))
    for text in CRITERIA:
        story.append(Paragraph(text, BULLET, bulletText="•"))

    story.append(KeepTogether([
        Paragraph("7. Rủi ro và cách chặn", H2),
        make_table(["Rủi ro", "Ảnh hưởng", "Cách chặn"], RISK_ROWS, [52, 50, 72]),
    ]))

    story.append(Spacer(1, 16 * mm))
    sign = Table(
        [[Paragraph("Người lập bảng", CELL_B), Paragraph("Người phối hợp", CELL_B)],
         [Paragraph("<br/><br/><br/>QuanBao", CELL_C), Paragraph("<br/><br/><br/>Thưởng", CELL_C)]],
        colWidths=[87 * mm, 87 * mm],
    )
    sign.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(sign)

    doc.build(story)
    print(f"saved {OUT}")


if __name__ == "__main__":
    build()
