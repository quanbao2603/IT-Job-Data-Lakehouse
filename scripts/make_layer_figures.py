"""Diagrams for each lakehouse layer, drawn at the width the report inserts them (15.5 cm).

    python scripts/make_layer_figures.py docs/report-assets/

One figure per tier (Bronze, Silver, Gold, Web) in the same visual language so they read as a series,
plus the nightly DAG, a lineage trace of a single job posting, and the operations timetable.
"""
from __future__ import annotations

import os
import sys
import tempfile

import pypdfium2 as pdfium
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import ImageOps
from reportlab.platypus import SimpleDocTemplate

pdfmetrics.registerFont(TTFont("VN", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("VNB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))

INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#6b7280")
GRID = colors.HexColor("#cbd5e1")
SOFT = colors.HexColor("#f1f5f9")
WHITE = colors.white

WIDTH = 155 * mm


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def wrap(text: str, limit: int) -> list[str]:
    """Break text into lines of at most `limit` characters, balanced across lines.

    A greedy wrap leaves one- and two-word last lines ("cấp bậc", "lúc") that look like mistakes in a
    diagram. This first counts how many lines are needed, then spreads the words evenly.
    """
    words = text.split()
    if not words:
        return []
    lines_needed = 1
    while True:
        width = -(-sum(len(w) + 1 for w in words) // lines_needed) + 1
        if width <= limit:
            break
        lines_needed += 1
    width = min(limit, width)
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + (1 if current else 0) <= width:
            current = f"{current} {word}".strip()
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    # a short trailing line means the split was uneven; move a word down
    while len(lines) > 1 and len(lines[-1]) < width * 0.35 and len(lines[-2]) > 0:
        tail = lines[-2].split(" ")
        if len(tail) < 2:
            break
        moved = tail[-1]
        if len(moved) + 1 + len(lines[-1]) > width:
            break
        lines[-2] = " ".join(tail[:-1])
        lines[-1] = f"{moved} {lines[-1]}"
    return lines


def render(drawing: Drawing, out_path: str, dpi: int = 200) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        pdf_path = handle.name
    doc = SimpleDocTemplate(pdf_path, pagesize=(drawing.width + 14, drawing.height + 14),
                            leftMargin=0, rightMargin=0, topMargin=0, bottomMargin=0)
    doc.build([drawing])
    handle_pdf = pdfium.PdfDocument(pdf_path)
    image = handle_pdf[0].render(scale=(WIDTH / 25.4 * dpi) / drawing.width).to_pil().convert("RGB")
    # trim the transparent margin so the picture sits flush with the text column
    bbox = image.convert("L").point(lambda v: 255 if v < 250 else 0).getbbox()
    if bbox:
        image = image.crop(bbox)
    image = ImageOps.expand(image, border=8, fill="white")
    image.save(out_path, "PNG")
    handle_pdf.close()
    os.unlink(pdf_path)
    return out_path


def box(d: Drawing, x, y, w, h, title, lines, *, accent, shade, title_size=7.0, body_size=6.2,
        width_chars=26):
    d.add(Rect(x, y, w, h, fillColor=shade, strokeColor=accent, strokeWidth=0.7))
    d.add(Rect(x, y + h - 1.0, w, 1.0, fillColor=accent, strokeColor=None))
    d.add(String(x + 2.0 * mm, y + h - 5.2 * mm, title, fontName="VNB", fontSize=title_size,
                 fillColor=accent))
    cursor = y + h - 9.0 * mm
    for item in lines:
        for piece in wrap(item, width_chars):
            d.add(String(x + 2.0 * mm, cursor, piece, fontName="VN", fontSize=body_size,
                         fillColor=INK))
            cursor -= 3.3 * mm


def arrow(d: Drawing, x1, y1, x2, y2, color=GRID):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=0.9))
    size = 2.2 * mm
    if abs(x2 - x1) > abs(y2 - y1):
        direction = 1 if x2 > x1 else -1
        points = (x2, y2, x2 - direction * size, y2 + size * 0.55, x2 - direction * size,
                  y2 - size * 0.55)
    else:
        direction = 1 if y2 > y1 else -1
        points = (x2, y2, x2 - size * 0.55, y2 - direction * size, x2 + size * 0.55,
                  y2 - direction * size)
    d.add(Polygon(list(points), fillColor=color, strokeColor=color))


def caption(d: Drawing, text: str, y=2 * mm, color=MUTED, size=5.8):
    d.add(String(0, y, text, fontName="VN", fontSize=size, fillColor=color))


def pipeline(title: str, stages, *, accent, shade, foot: str):
    """Numbered stages left to right — one figure per layer, same language across all four.

    The box height is derived from the longest stage after wrapping, so a stage with six lines cannot
    spill over the bottom border the way a fixed 26 mm box let it.
    """
    gap = 5.2 * mm
    count = len(stages)
    width = (WIDTH - gap * (count - 1)) / count
    line_h = 3.1 * mm
    head_h = 8.4 * mm
    pad = 3.4 * mm

    wrapped = []
    longest = 1
    for name, lines in stages:
        pieces = []
        for item in lines:
            pieces.extend(wrap(item, 25))
        wrapped.append((name, pieces))
        longest = max(longest, len(pieces))

    box_h = head_h + longest * line_h + pad
    height = 20 * mm + box_h + 14 * mm

    d = Drawing(WIDTH, height)
    d.add(String(0, height - 4.6 * mm, title, fontName="VNB", fontSize=8.2, fillColor=INK))
    top = height - 20 * mm
    for index, (name, pieces) in enumerate(wrapped, 1):
        x = (index - 1) * (width + gap)
        y = top - box_h
        d.add(Rect(x, y, width, box_h, fillColor=shade, strokeColor=accent, strokeWidth=0.7))
        d.add(Rect(x, y + box_h - 0.9, width, 0.9, fillColor=accent, strokeColor=None))
        d.add(String(x + 1.8 * mm, y + box_h - 4.6 * mm, f"{index}", fontName="VNB",
                     fontSize=7.4, fillColor=accent))
        d.add(String(x + 5.6 * mm, y + box_h - 4.6 * mm, name, fontName="VNB", fontSize=6.9,
                     fillColor=INK))
        cursor = y + box_h - head_h
        for piece in pieces:
            d.add(String(x + 1.8 * mm, cursor, piece, fontName="VN", fontSize=5.9,
                         fillColor=MUTED))
            cursor -= line_h
        if index < count:
            arrow(d, x + width + 0.6 * mm, y + box_h / 2, x + width + gap - 0.9 * mm,
                  y + box_h / 2, color=accent)
    caption(d, foot)
    return d


def layer_bronze():
    return pipeline(
        "Tầng Bronze — lưu bản gốc và bản đã phân vùng",
        [
            ("Thu thập", ["9 module riêng, mỗi nguồn một nhịp",
                          "TopCV 15–19 giây/tin, có cookie riêng",
                          "Lỗi thì thử lại, quá số lần thì dừng nguồn đó"]),
            ("Giữ phản hồi gốc", ["Lưu nguyên bytes trả về (.gz)",
                                  "Kèm mã HTTP, thời điểm, độ dài",
                                  "Nguồn đổi cấu trúc thì cào lại từ đây"]),
            ("Phân vùng", ["Thư mục theo nguồn và ngày",
                           "Khoá phân vùng: ingest năm/tháng/ngày",
                           "Mỗi tệp một lượt chạy, tên có mã run"]),
            ("Tự kiểm tra", ["sha256 tính trên tệp .gz",
                             "Đọc lại 3 object ngẫu nhiên mỗi đêm",
                             "106 object · 0,46 GB · 3.321 bản ghi"]),
        ],
        accent=colors.HexColor("#92400e"), shade=colors.HexColor("#fffbeb"),
        foot="Bất biến: không sửa tệp đã ghi, chỉ thêm tệp mới — nên mọi kết quả phía sau truy được về đúng lượt cào.",
    )


def layer_silver():
    return pipeline(
        "Tầng Silver — chuẩn hoá, gộp thực thể và cách ly",
        [
            ("Đọc Bronze", ["Chỉ đọc tệp chưa xử lý",
                            "Ghi nhận tệp đã đọc vào state store",
                            "Chạy lại không nhân đôi dữ liệu"]),
            ("Chuẩn hoá", ["Ép kiểu ngày, số, khoảng lương",
                           "Bỏ khoảng trắng thừa, thống nhất chữ",
                           "Ánh xạ cột của từng nguồn về một lược đồ"]),
            ("Gộp thực thể", ["So khớp theo tiêu đề, công ty, mô tả",
                              "Quyết định đã duyệt được đọc lại trước",
                              "Ghi liên kết nguồn cho từng tin"]),
            ("Cách ly", ["Bản ghi không đạt bị tách riêng",
                         "Giữ lý do để xem lại, không xoá",
                         "1,09% tổng bản ghi"]),
            ("Release", ["Mỗi lần dựng ra một bản bất biến",
                         "Có manifest và số dòng từng bảng",
                         "11 release đang lưu"]),
        ],
        accent=colors.HexColor("#1d4ed8"), shade=colors.HexColor("#eff6ff"),
        foot="Gộp tin là chỗ dễ sai nhất: một lần gộp nhầm làm mất một tin, một lần tách nhầm làm phồng quy mô thị trường.",
    )


def layer_gold():
    return pipeline(
        "Tầng Gold — mô hình hình sao và kiểm tra trước khi phát hành",
        [
            ("Chọn release", ["Chỉ nhận release Silver đã kiểm",
                              "Ghi lại release nguồn trong manifest",
                              "Dựng lại được bất kỳ lúc nào"]),
            ("Dựng chiều", ["5 bảng chiều, khoá thay thế",
                            "dim_job giữ lịch sử theo phiên bản",
                            "dim_company chuẩn hoá tên doanh nghiệp"]),
            ("Dựng fact", ["8 bảng fact theo ngày",
                           "Snapshot, kỹ năng, nền tảng, sự kiện",
                           "Tổng hợp thị trường và cặp kỹ năng"]),
            ("33 kiểm tra", ["28 mức chặn, 5 mức cảnh báo",
                             "Trùng khoá, fact mồ côi, khoá ngoại",
                             "Không đạt thì không phát hành"]),
            ("Phát hành", ["Release mới thay bản đang chạy",
                           "11 view sẵn cho web và trợ lý",
                           "Không đạt thì bản cũ tiếp tục phục vụ"]),
        ],
        accent=colors.HexColor("#047857"), shade=colors.HexColor("#ecfdf5"),
        foot="Toàn bộ 33 kiểm tra đạt trên release đang phục vụ — 5.029 tin, 2.367 doanh nghiệp, lệch Silver bằng 0.",
    )


def layer_web():
    return pipeline(
        "Tầng Web — từ cơ sở dữ liệu đến màn hình",
        [
            ("Giao diện", ["React, một trang, 7 màn hình",
                           "Lọc theo nguồn, địa điểm, cấp bậc",
                           "Chọn nhiều kỹ năng cùng lúc"]),
            ("API", ["FastAPI đọc qua gold_reader",
                     "Chỉ quyền SELECT, không ghi",
                     "Chặn truy vấn quá 15 giây"]),
            ("Truy vấn", ["Tổng hợp sẵn theo ngày",
                          "Phân trang và giới hạn số dòng",
                          "5–440 ms mỗi endpoint"]),
            ("Trợ lý AI", ["Câu hỏi tiếng Việt sang SQL",
                           "Chỉ SELECT, chỉ bảng đã khai báo",
                           "Tối đa 200 dòng, 8 giây"]),
        ],
        accent=colors.HexColor("#6d28d9"), shade=colors.HexColor("#f5f3ff"),
        foot="Mọi câu trả lời kèm ngày snapshot và release nguồn, để người đọc biết con số thuộc bản dữ liệu nào.",
    )


def dag_figure():
    height = 54 * mm
    d = Drawing(WIDTH, height)
    d.add(String(0, height - 4.6 * mm, "Một đêm chạy: phụ thuộc giữa các bước",
                 fontName="VNB", fontSize=8.2, fillColor=INK))
    lanes = [("01:00", "Cào 9 nguồn", 9), ("02:30", "Kiểm Bronze", 1),
             ("02:50", "Dựng Silver", 1), ("03:20", "Kiểm Silver", 1),
             ("03:40", "Dựng Gold", 1), ("04:10", "33 kiểm tra", 1),
             ("04:30", "Phát hành", 1)]
    gap = 4.4 * mm
    width = (WIDTH - gap * (len(lanes) - 1)) / len(lanes)
    y = height - 34 * mm
    for index, (time, name, tasks) in enumerate(lanes):
        x = index * (width + gap)
        shade = SOFT if tasks == 1 else colors.HexColor("#fef3c7")
        accent = MUTED if tasks == 1 else colors.HexColor("#b45309")
        d.add(Rect(x, y, width, 18 * mm, fillColor=shade, strokeColor=accent, strokeWidth=0.7))
        d.add(String(x + 1.6 * mm, y + 14.4 * mm, time, fontName="VNB", fontSize=6.0,
                     fillColor=accent))
        for offset, piece in enumerate(wrap(name, 14)):
            d.add(String(x + 1.6 * mm, y + 10.2 * mm - offset * 3.0 * mm, piece,
                         fontName="VN", fontSize=6.4, fillColor=INK))
        if tasks > 1:
            d.add(String(x + 1.6 * mm, y + 4.0 * mm, f"{tasks} nhánh song song",
                         fontName="VN", fontSize=5.8, fillColor=accent))
        if index < len(lanes) - 1:
            arrow(d, x + width + 0.5 * mm, y + 9 * mm, x + width + gap - 0.8 * mm, y + 9 * mm)
    # failure path
    y_fail = y - 7 * mm
    d.add(Line(4 * (width + gap) + width / 2, y, 4 * (width + gap) + width / 2, y_fail,
               strokeColor=colors.HexColor("#b91c1c"), strokeWidth=0.8, strokeDashArray=[1.6, 1.4]))
    d.add(String(4 * (width + gap) + width / 2 + 2.4 * mm, y_fail - 1.0 * mm,
                 "kiểm tra không đạt → giữ bản đang chạy, báo lỗi", fontName="VN", fontSize=5.9,
                 fillColor=colors.HexColor("#b91c1c")))
    caption(d, "Một nguồn lỗi không chặn cả đêm: audit trả PARTIAL, DAG ghi SUCCESS_WITH_FAILURES và phát cảnh báo.")
    return d


def lineage_figure():
    height = 52 * mm
    d = Drawing(WIDTH, height)
    d.add(String(0, height - 4.6 * mm, "Một tin tuyển dụng đi từ nguồn đến màn hình",
                 fontName="VNB", fontSize=8.2, fillColor=INK))
    stages = [
        ("Nguồn", "topcv", "Mã tin 1823764", colors.HexColor("#92400e")),
        ("Bronze", "resolved_job", "jsonl.gz + sha256", colors.HexColor("#a16207")),
        ("Silver", "source_observ.", "13787 liên kết", colors.HexColor("#1d4ed8")),
        ("Gold", "dim_job + fact", "unified_job_id", colors.HexColor("#047857")),
        ("View", "v_job_snapshot", "dòng hiển thị", colors.HexColor("#0f766e")),
        ("Web", "/api/jobs", "một thẻ trên màn hình", colors.HexColor("#6d28d9")),
    ]
    gap = 3.0 * mm
    width = (WIDTH - gap * (len(stages) - 1)) / len(stages)
    y = height - 40 * mm
    for index, (tier, table, note, color) in enumerate(stages):
        x = index * (width + gap)
        d.add(Rect(x, y, width, 24 * mm, fillColor=colors.HexColor("#f8fafc"), strokeColor=color,
                   strokeWidth=0.7))
        d.add(Rect(x, y + 24 * mm - 0.8, width, 0.8, fillColor=color, strokeColor=None))
        d.add(String(x + 1.5 * mm, y + 19.6 * mm, tier, fontName="VNB", fontSize=6.6,
                     fillColor=color))
        for offset, piece in enumerate(wrap(table, 17)):
            d.add(String(x + 1.5 * mm, y + 15.4 * mm - offset * 3.0 * mm, piece, fontName="VN",
                         fontSize=5.7, fillColor=INK))
        for offset, piece in enumerate(wrap(note, 19)):
            d.add(String(x + 1.5 * mm, y + 7.6 * mm - offset * 2.9 * mm, piece, fontName="VN",
                         fontSize=5.5, fillColor=MUTED))
        if index < len(stages) - 1:
            arrow(d, x + width + 0.4 * mm, y + 12 * mm, x + width + gap - 0.6 * mm, y + 12 * mm,
                  color=color)
    caption(d, "Cùng một tin giữ nguyên định danh qua các tầng: đối chiếu được con số trên màn hình với bản ghi gốc.")
    return d


def ops_figure():
    """A timetable, not a timeline: five entries on a 24-hour axis collide, a table never does."""
    rows = [
        ("01:00", "Kiểm đêm trước", "DAG có chạy đủ các bước không, thiếu thì báo", colors.HexColor("#b45309")),
        ("01:30", "Cào 9 nguồn", "Mỗi nguồn một nhánh, chạy song song", colors.HexColor("#92400e")),
        ("03:00", "Sao lưu", "Chủ nhật: state store và bản Gold đang chạy", colors.HexColor("#1d4ed8")),
        ("04:00", "Audit bốn tầng", "Bronze, Silver, Gold, Web — tự sửa khi sửa được", colors.HexColor("#047857")),
        ("07:30", "Kiểm độ tươi", "Nguồn nào ngừng trả tin thì cảnh báo", colors.HexColor("#b45309")),
    ]
    row_h = 7.4 * mm
    height = 16 * mm + row_h * len(rows) + 12 * mm
    d = Drawing(WIDTH, height)
    d.add(String(0, height - 4.6 * mm, "Lịch tự động kiểm tra và tự chữa",
                 fontName="VNB", fontSize=8.2, fillColor=INK))
    top = height - 10 * mm
    for index, (time, name, note, color) in enumerate(rows):
        y = top - (index + 1) * row_h
        if index % 2 == 1:
            d.add(Rect(0, y, WIDTH, row_h, fillColor=colors.HexColor("#f8fafc"), strokeColor=None))
        d.add(Rect(0, y, 0.5 * mm, row_h, fillColor=color, strokeColor=None))
        d.add(String(3.0 * mm, y + 2.4 * mm, time, fontName="VNB", fontSize=7.0, fillColor=color))
        d.add(String(20 * mm, y + 2.4 * mm, name, fontName="VNB", fontSize=6.8, fillColor=INK))
        d.add(String(52 * mm, y + 2.4 * mm, note, fontName="VN", fontSize=6.3, fillColor=MUTED))
    caption(d, "Audit 04:00 im lặng khi mọi thứ ổn; chỉ nhắn khi đã tự sửa hoặc không sửa được — để cảnh báo còn đáng tin.")
    return d


def main() -> None:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "docs/report-assets"
    os.makedirs(out_dir, exist_ok=True)
    jobs = [
        (layer_bronze(), "fig-bronze.png"),
        (layer_silver(), "fig-silver.png"),
        (layer_gold(), "fig-gold.png"),
        (layer_web(), "fig-web.png"),
        (dag_figure(), "fig-dag.png"),
        (lineage_figure(), "fig-lineage.png"),
        (ops_figure(), "fig-ops.png"),
    ]
    for drawing, name in jobs:
        path = render(drawing, f"{out_dir}/{name}")
        print(path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
