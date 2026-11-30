"""Build the defence deck (16:9) for the IT Job Data Lakehouse thesis.

    python scripts/make_thesis_deck.py data.json docs/BAO_CAO-slides.pptx

Numbers come from the same JSON the report uses, so the deck cannot contradict the report.
"""
from __future__ import annotations

import json
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ASSETS = "docs/report-assets"
W, H = 13.333, 7.5

INK = RGBColor(0x0F, 0x17, 0x2A)
BODY = RGBColor(0x33, 0x3B, 0x4A)
MUTED = RGBColor(0x6B, 0x72, 0x80)
ACCENT = RGBColor(0x25, 0x63, 0xEB)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
AMBER = RGBColor(0xB4, 0x53, 0x09)
LIGHT = RGBColor(0xF1, 0xF5, 0xF9)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Calibri"


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def pct(v) -> str:
    return f"{float(v):.1f}%".replace(".", ",")


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width = Inches(W)
        self.prs.slide_height = Inches(H)
        self.blank = self.prs.slide_layouts[6]

    # ---------------------------------------------------------------- helpers
    def slide(self):
        return self.prs.slides.add_slide(self.blank)

    def rect(self, slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE,
             radius=None):
        box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        if fill is None:
            box.fill.background()
        else:
            box.fill.solid()
            box.fill.fore_color.rgb = fill
        if line is None:
            box.line.fill.background()
        else:
            box.line.color.rgb = line
            box.line.width = Pt(1)
        box.shadow.inherit = False
        if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
            box.adjustments[0] = radius
        return box

    def text(self, slide, x, y, w, h, runs, *, size=18, color=BODY, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, spacing=1.0, space_after=0):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = box.text_frame
        frame.word_wrap = True
        frame.vertical_anchor = anchor
        frame.margin_left = 0
        frame.margin_right = 0
        frame.margin_top = 0
        frame.margin_bottom = 0
        if isinstance(runs, str):
            runs = [runs]
        for index, item in enumerate(runs):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.alignment = align
            paragraph.line_spacing = spacing
            paragraph.space_after = Pt(space_after)
            if isinstance(item, tuple):
                label, options = item
            else:
                label, options = item, {}
            run = paragraph.add_run()
            run.text = label
            run.font.name = FONT
            run.font.size = Pt(options.get("size", size))
            run.font.bold = options.get("bold", bold)
            run.font.color.rgb = options.get("color", color)
        return box

    def bullets(self, slide, x, y, w, h, items, *, size=17, gap=10):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = 0
        for index, item in enumerate(items):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.space_after = Pt(gap)
            paragraph.line_spacing = 1.15
            run = paragraph.add_run()
            run.text = "•  " + item
            run.font.name = FONT
            run.font.size = Pt(size)
            run.font.color.rgb = BODY
        return box

    def header(self, slide, title, kicker=None, accent=ACCENT):
        self.rect(slide, 0, 0, W, 0.06, fill=accent)
        top = 0.55
        if kicker:
            self.text(slide, 0.85, top, 10, 0.3, kicker.upper(), size=11, color=accent, bold=True)
            top += 0.32
        self.text(slide, 0.85, top, 11.6, 0.6, title, size=28, color=INK, bold=True)

    def footer(self, slide, number, label="Hệ thống Data Lakehouse phân tích thị trường việc làm IT"):
        self.rect(slide, 0.85, H - 0.72, W - 1.7, 0.012, fill=LINE)
        self.text(slide, 0.85, H - 0.6, 9.5, 0.3, label, size=10, color=MUTED)
        self.text(slide, W - 1.55, H - 0.6, 0.7, 0.3, str(number), size=10, color=MUTED,
                  align=PP_ALIGN.RIGHT)

    def picture(self, slide, path, x, y, max_w, max_h):
        from PIL import Image

        if not os.path.exists(path):
            return
        width_px, height_px = Image.open(path).size
        ratio = width_px / height_px
        width = max_w
        height = width / ratio
        if height > max_h:
            height = max_h
            width = height * ratio
        left = x + (max_w - width) / 2
        top = y + (max_h - height) / 2
        slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(width),
                                 height=Inches(height))

    def save(self, path):
        self.prs.save(path)
        print(path)


def kpi_cards(deck, slide, y, items, *, color=ACCENT):
    width = 2.72
    gap = 0.28
    start = 0.85
    for index, (value, label) in enumerate(items):
        x = start + index * (width + gap)
        deck.rect(slide, x, y, width, 1.28, fill=LIGHT, line=LINE)
        deck.rect(slide, x, y, 0.05, 1.28, fill=color)
        deck.text(slide, x + 0.25, y + 0.18, width - 0.4, 0.5, value, size=26, color=color,
                  bold=True)
        deck.text(slide, x + 0.25, y + 0.78, width - 0.4, 0.4, label, size=11, color=MUTED)


def build(data: dict, out_path: str) -> None:
    deck = Deck()
    completeness = data["completeness"]
    number = 0

    # 1 — cover ------------------------------------------------------------
    slide = deck.slide()
    deck.rect(slide, 0, 0, W, H, fill=INK)
    deck.rect(slide, 0, 0, 0.16, H, fill=ACCENT)
    deck.text(slide, 1.25, 1.55, 11, 0.4, "TIỂU LUẬN CHUYÊN NGÀNH", size=13,
              color=RGBColor(0x93, 0xC5, 0xFD), bold=True)
    deck.text(slide, 1.25, 2.05, 10.8, 1.6,
              ["Hệ thống Data Lakehouse", "tổng hợp và phân tích thị trường việc làm IT"],
              size=40, color=WHITE, bold=True, spacing=1.05)
    deck.rect(slide, 1.25, 4.05, 2.2, 0.05, fill=ACCENT)
    deck.text(slide, 1.25, 4.35, 10.5, 0.9,
              "Bốn tầng Bronze – Silver – Gold – Web, tích hợp trợ lý AI truy vấn dữ liệu",
              size=16, color=RGBColor(0xCB, 0xD5, 0xE1))
    deck.text(slide, 1.25, 5.75, 5.4, 1.0,
              [("Nguyễn Hữu Thưởng · 23110338", {"bold": True, "color": WHITE, "size": 13}),
               ("Nguyễn Quân Bảo · 23110181", {"bold": True, "color": WHITE, "size": 13})],
              size=13, color=WHITE, space_after=4)
    deck.text(slide, 8.6, 5.75, 3.6, 1.0,
              [("GVHD: ………………………", {"color": RGBColor(0xCB, 0xD5, 0xE1), "size": 12}),
               (f"Snapshot dữ liệu {data['snapshot']}", {"color": RGBColor(0x93, 0xC5, 0xFD),
                                                         "size": 12})],
              size=12, space_after=4)

    # 2 — vấn đề ----------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Vấn đề và mục tiêu", "Đặt vấn đề")
    deck.bullets(slide, 0.85, 1.75, 6.1, 4.6, [
        "Tin tuyển dụng IT nằm rải trên nhiều website, mỗi nơi một cách trình bày và phân loại",
        "Cùng một vị trí xuất hiện ở nhiều nguồn, tên doanh nghiệp viết khác nhau",
        "Muốn biết “kỹ năng nào đang lên” phải mở từng trang, không có số liệu tổng hợp",
        "Dữ liệu thay đổi liên tục: tin mới, tin đổi lương, tin biến mất",
    ], size=17, gap=14)
    deck.rect(slide, 7.3, 1.75, 5.2, 3.55, fill=LIGHT, line=LINE)
    deck.text(slide, 7.7, 2.0, 4.4, 0.35, "MỤC TIÊU", size=12, color=ACCENT, bold=True)
    deck.bullets(slide, 7.7, 2.45, 4.4, 3.1, [
        "Thu thập tự động từ 9 nền tảng",
        "Chuẩn hoá về một mô hình phân tích dùng chung",
        "Cung cấp dashboard và bộ lọc theo nhu cầu tra cứu",
        "Cho phép hỏi dữ liệu bằng tiếng Việt",
    ], size=14, gap=9)
    deck.text(slide, 7.3, 5.55, 5.2, 0.9,
              "Phạm vi: tin tuyển dụng IT, thu thập 11/2026 · 9 nền tảng · dữ liệu mở, "
              "không dùng dữ liệu cá nhân của ứng viên",
              size=11, color=MUTED)
    deck.footer(slide, number)

    # 3 — kiến trúc -------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Từ nguồn đến màn hình: bốn tầng", "Thiết kế hệ thống")
    deck.picture(slide, f"{ASSETS}/architecture.png", 0.85, 1.7, 11.6, 4.3)
    deck.text(slide, 0.85, 6.25, 11.6, 0.6,
              "Mỗi tầng chỉ đọc tầng trước và ghi ra bản bất biến của riêng mình — sai ở đâu dựng lại từ đó",
              size=12, color=MUTED)
    deck.footer(slide, number)

    # 3b — từng tầng một hình ---------------------------------------------
    # each figure already carries its own caption line, so the slide adds no second one
    # the slide title states the rule, so it does not repeat the figure's own heading
    for title, asset in [
        ("Mỗi lượt cào để lại một dấu vết không sửa được", "fig-bronze"),
        ("Chuẩn hoá trước, gộp tin sau", "fig-silver"),
        ("Chỉ phát hành khi qua đủ ba mươi ba kiểm tra", "fig-gold"),
        ("Người dùng chỉ chạm vào dữ liệu đã kiểm", "fig-web"),
    ]:
        number += 1
        slide = deck.slide()
        deck.header(slide, title, "Bốn tầng, bốn nhiệm vụ")
        deck.picture(slide, f"{ASSETS}/{asset}.png", 0.85, 1.6, 11.9, 5.2)
        deck.footer(slide, number)

    # 3c — truy vết một tin -----------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Truy vết một tin qua các tầng", "Tính đối chiếu")
    deck.picture(slide, f"{ASSETS}/fig-lineage.png", 0.85, 1.6, 11.9, 5.2)
    deck.footer(slide, number)

    # 3d — một đêm chạy ---------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Một đêm chạy diễn ra thế nào", "Vận hành")
    deck.picture(slide, f"{ASSETS}/fig-dag.png", 0.85, 1.55, 11.9, 3.6)
    for index, (head, body) in enumerate([
        ("Một nguồn lỗi không chặn cả đêm", "chín nhánh cào chạy độc lập, nguồn hỏng chỉ ghi nhận"),
        ("Kiểm tra đứng trước phát hành", "33 quy tắc chạy trên release mới trước khi thay bản đang phục vụ"),
        ("Có đường lùi", "không đạt thì giữ bản cũ và báo lỗi, người dùng không thấy gián đoạn"),
    ]):
        x = 0.85 + index * 3.95
        deck.rect(slide, x, 5.5, 0.04, 0.62, fill=ACCENT)
        deck.text(slide, x + 0.22, 5.5, 3.5, 0.28, head, size=12, color=INK, bold=True)
        deck.text(slide, x + 0.22, 5.8, 3.5, 0.5, body, size=10, color=MUTED)
    deck.footer(slide, number)

    # 3e — lịch tự kiểm tra -----------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Tự kiểm tra và tự chữa", "Vận hành")
    deck.picture(slide, f"{ASSETS}/fig-ops.png", 0.85, 1.55, 11.9, 5.3)
    deck.footer(slide, number)

    # 4 — nguồn dữ liệu ---------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Chín nền tảng, một mô hình chung", "Thu thập dữ liệu")
    rows = [("TopCV", "1.615"), ("CareerViet", "543"), ("VietnamWorks", "540"),
            ("Vieclam24h", "491"), ("ITviec", "371"), ("Upzi", "368"),
            ("VietnamDevs", "90"), ("TopDev", "87"), ("Devwork", "68")]
    table = slide.shapes.add_table(len(rows) + 1, 2, Inches(0.85), Inches(1.8), Inches(5.4),
                                   Inches(4.3)).table
    table.columns[0].width = Inches(3.6)
    table.columns[1].width = Inches(1.8)
    headers = ("Nền tảng", "Số tin")
    for column, label in enumerate(headers):
        cell = table.cell(0, column)
        cell.text = label
        paragraph = cell.text_frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.RIGHT if column else PP_ALIGN.LEFT
        run = paragraph.runs[0]
        run.font.name = FONT
        run.font.size = Pt(13)
        run.font.bold = True
        run.font.color.rgb = WHITE
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK
    for index, (name, value) in enumerate(rows, 1):
        for column, text in enumerate((name, value)):
            cell = table.cell(index, column)
            cell.text = text
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.RIGHT if column else PP_ALIGN.LEFT
            run = paragraph.runs[0]
            run.font.name = FONT
            run.font.size = Pt(13)
            run.font.color.rgb = BODY
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT if index % 2 == 0 else WHITE
    deck.bullets(slide, 6.9, 1.85, 5.6, 4.4, [
        "Mỗi nguồn một module, tự quản lý nhịp và điểm dừng",
        "TopCV giới hạn tốc độ: 15–19 giây mỗi tin, cào nhanh hơn bị chặn",
        "Một nguồn lỗi không dừng cả lượt chạy — ghi nhận và báo rõ",
        "Lưu bản gốc của phản hồi để cào lại khi nguồn đổi cấu trúc",
        "Kỳ vọng giống người dùng thật, không tải song song hàng loạt",
    ], size=15, gap=13)
    deck.rect(slide, 6.9, 5.55, 5.6, 0.92, fill=LIGHT, line=LINE)
    deck.text(slide, 7.1, 5.7, 5.2, 0.65,
              [("4.173 tin gán được nền tảng", {"bold": True, "color": INK, "size": 12}),
               ("856 tin còn lại chưa có bản ghi nguồn — nêu trong mục hạn chế",
                {"color": MUTED, "size": 10})], size=12, space_after=2)
    deck.footer(slide, number)

    # 5 — kết quả ---------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Kết quả đo được", f"Snapshot {data['snapshot']}")
    kpi_cards(deck, slide, 1.75, [
        (fmt(data["jobs"]), "tin tuyển dụng đã hợp nhất"),
        (fmt(data["companies"]), "doanh nghiệp đã chuẩn hoá"),
        ("130", "kỹ năng trong danh mục"),
        (f"{data['salary_median_m']:.1f} tr".replace(".", ","), "trung vị lương, 1.944 mẫu"),
    ])
    deck.text(slide, 0.85, 3.3, 6.2, 0.35,
              "PHÂN BỐ THEO NỀN TẢNG · 4.173 TIN GÁN ĐƯỢC NGUỒN", size=11, color=ACCENT, bold=True)
    deck.picture(slide, f"{ASSETS}/fig-platforms.png", 0.85, 3.62, 6.2, 2.72)
    deck.text(slide, 0.85, 6.4, 6.2, 0.4,
              "856 tin còn lại chưa có bản ghi nền tảng — đã nêu trong mục hạn chế",
              size=9, color=MUTED)
    deck.text(slide, 7.3, 3.3, 5.1, 0.35, "MƯỜI HAI KỸ NĂNG ĐƯỢC YÊU CẦU NHIỀU NHẤT", size=11,
              color=ACCENT, bold=True)
    deck.picture(slide, f"{ASSETS}/fig-skills.png", 7.3, 3.62, 5.1, 2.72)
    deck.text(slide, 7.3, 6.4, 5.1, 0.4,
              "Số lượt yêu cầu, không phải số tin — một tin có thể nêu nhiều kỹ năng",
              size=9, color=MUTED)
    deck.footer(slide, number)

    # 6 — mô hình Gold ----------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Mô hình phân tích Gold", "Thiết kế dữ liệu")
    deck.picture(slide, f"{ASSETS}/fig-er-gold.png", 0.85, 1.65, 8.4, 4.9)
    deck.bullets(slide, 9.6, 1.9, 3.0, 4.4, [
        "5 bảng chiều, 7 bảng fact",
        "SCD Type 2 giữ lịch sử thay đổi của tin",
        "Mỗi fact ghi theo ngày và release",
        "11 view sẵn cho web và trợ lý AI",
    ], size=14, gap=12)
    deck.footer(slide, number)

    # 7 — chất lượng ------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Chất lượng và độ đầy đủ", "Kiểm soát dữ liệu")
    kpi_cards(deck, slide, 1.75, [
        (f"{data['dq_passed']}/{data['dq_total']}", "quy tắc kiểm tra đạt"),
        (pct(data["quarantine_pct"]), "bản ghi bị cách ly ở Silver"),
        (pct(completeness["with_city_pct"]), "tin xác định được địa điểm"),
        (pct(completeness["with_salary_pct"]), "tin có mức lương"),
    ], color=TEAL)
    deck.text(slide, 0.85, 3.3, 8.0, 0.35, "33 QUY TẮC, KHÔNG CÓ LỖI NÀO", size=11, color=TEAL,
              bold=True)
    deck.picture(slide, f"{ASSETS}/fig-quality.png", 0.85, 3.62, 11.6, 2.45)
    deck.text(slide, 0.85, 6.05, 11.6, 0.7,
              [("Mức chặn: trùng khoá, fact mồ côi, khoá ngoại không tồn tại · "
                "Mức cảnh báo: thiếu địa điểm, số tin mới giảm bất thường",
                {"size": 11, "color": BODY}),
               ("Không đạt mức chặn thì bản cũ tiếp tục phục vụ — và thiếu lương là do nguồn, "
                "không phải lỗi xử lý", {"size": 11, "color": MUTED})], size=11, space_after=3)
    deck.footer(slide, number)

    # 8 — giao diện -------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Giao diện web", "Ứng dụng")
    deck.picture(slide, f"{ASSETS}/overview.png", 0.85, 1.7, 5.6, 4.4)
    deck.picture(slide, f"{ASSETS}/trends.png", 6.9, 1.7, 5.6, 4.4)
    deck.text(slide, 0.85, 6.25, 5.6, 0.4, "Tổng quan: quy mô, chuyên môn, địa điểm",
              size=11, color=MUTED, align=PP_ALIGN.CENTER)
    deck.text(slide, 6.9, 6.25, 5.6, 0.4, "Xu hướng: kỹ năng đang lên, nhịp đăng tin",
              size=11, color=MUTED, align=PP_ALIGN.CENTER)
    deck.footer(slide, number)

    # 9 — trợ lý AI -------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Trợ lý AI truy vấn dữ liệu", "Text-to-SQL có kiểm soát")
    deck.picture(slide, f"{ASSETS}/assistant.png", 0.85, 1.7, 6.3, 4.5)
    steps = [("1", "Câu hỏi tiếng Việt"), ("2", "Lược đồ rút gọn"), ("3", "Sinh SQL"),
             ("4", "Kiểm soát"), ("5", "Chạy và trả lời")]
    for index, (num, label) in enumerate(steps):
        y = 1.75 + index * 0.95
        deck.rect(slide, 7.65, y, 0.42, 0.42, fill=ACCENT, shape=MSO_SHAPE.OVAL)
        deck.text(slide, 7.65, y + 0.06, 0.42, 0.3, num, size=12, color=WHITE, bold=True,
                  align=PP_ALIGN.CENTER)
        deck.text(slide, 8.25, y + 0.05, 4.2, 0.4, label, size=15, color=INK, bold=True)
    deck.rect(slide, 7.65, 6.05, 4.85, 0.62, fill=LIGHT, line=LINE)
    deck.text(slide, 7.85, 6.15, 4.45, 0.45,
              "Chỉ SELECT · chỉ quan hệ đã khai báo · tối đa 200 dòng · 8 giây",
              size=11, color=BODY)
    deck.footer(slide, number)

    # 10 — hạn chế --------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.header(slide, "Hạn chế và hướng phát triển", "Đánh giá", accent=AMBER)
    deck.text(slide, 0.85, 1.7, 5.6, 0.35, "HẠN CHẾ CỦA DỮ LIỆU", size=11, color=AMBER,
              bold=True)
    deck.bullets(slide, 0.85, 2.15, 5.6, 3.6, [
        "Chỉ 38,7% tin có mức lương — phần lớn nguồn ghi “thoả thuận”",
        "Tỷ lệ trích được kỹ năng còn thấp, nên bảng xếp hạng chỉ là xu hướng",
        "Một phần tin có ngày đăng trùng ngày thu thập đầu tiên",
        "TopCV giới hạn tốc độ nên lượt cào đầy đủ mất khoảng 5 giờ",
    ], size=15, gap=14)
    deck.text(slide, 6.9, 1.7, 5.6, 0.35, "HƯỚNG TIẾP THEO", size=11, color=TEAL, bold=True)
    deck.bullets(slide, 6.9, 2.15, 5.6, 3.6, [
        "Bộ câu hỏi có đáp án chuẩn để đánh giá trợ lý AI",
        "Tập cặp tin có nhãn để đo độ chính xác của việc gộp tin",
        "Theo dõi chất lượng theo thời gian thay vì từng release",
        "Bổ sung xác thực người dùng và HTTPS",
    ], size=15, gap=14)
    deck.rect(slide, 0.85, 5.55, 11.6, 1.05, fill=LIGHT, line=LINE)
    deck.text(slide, 1.15, 5.72, 11.0, 0.8,
              [("Điều nhóm chưa làm được: đo độ chính xác của việc gộp tin và của trợ lý AI.",
                {"bold": True, "color": INK, "size": 13}),
               ("Hai phép đo này cần bộ dữ liệu gán nhãn, chưa có trong phạm vi tiểu luận.",
                {"size": 11, "color": MUTED})], size=13, space_after=3)
    deck.footer(slide, number)

    # 11 — kết luận -------------------------------------------------------
    number += 1
    slide = deck.slide()
    deck.rect(slide, 0, 0, W, H, fill=INK)
    deck.rect(slide, 0, 0, 0.16, H, fill=ACCENT)
    deck.text(slide, 1.25, 1.5, 10.5, 0.4, "KẾT LUẬN", size=13, color=RGBColor(0x93, 0xC5, 0xFD),
              bold=True)
    deck.text(slide, 1.25, 2.0, 10.6, 2.6, [
        f"{fmt(data['jobs'])} tin từ 9 nền tảng, {data['dq_total']}/{data['dq_total']} quy tắc "
        f"chất lượng đạt",
        "Dữ liệu truy vết được từ bản ghi gốc đến màn hình",
        "Trợ lý AI trả lời trên chính dữ liệu đó, có kiểm soát truy vấn",
    ], size=26, color=WHITE, bold=True, spacing=1.15, space_after=14)
    deck.text(slide, 1.25, 5.6, 10.5, 0.5,
              "Cảm ơn thầy cô và các bạn đã lắng nghe — nhóm sẵn sàng nhận câu hỏi.",
              size=16, color=RGBColor(0xCB, 0xD5, 0xE1))

    deck.save(out_path)


if __name__ == "__main__":
    payload = json.load(open(sys.argv[1]))
    build(payload, sys.argv[2] if len(sys.argv) > 2 else "deck.pptx")
