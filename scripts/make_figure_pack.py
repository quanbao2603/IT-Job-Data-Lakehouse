"""Package every figure with a caption and a suggested place in the report.

    python scripts/make_figure_pack.py docs/report-assets docs/hinh-bao-cao

Produces one folder of numbered PNGs plus an index .docx where each picture sits above its caption,
so a figure can be copied straight into the thesis without retyping anything.
"""
from __future__ import annotations

import os
import shutil
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

# (source file, output name, chapter hint, caption, source line)
PACK = [
    ("architecture.png", "01-kien-truc-bon-tang.png", "Chương 2 — mục 2.2",
     "Kiến trúc bốn tầng của hệ thống",
     "Nguồn: nhóm xây dựng"),
    ("fig-bronze.png", "02-bronze-thu-thap.png", "Chương 3 — mục 3.2",
     "Quy trình của tầng Bronze: thu thập, giữ bản gốc, phân vùng và tự kiểm tra",
     "Nguồn: nhóm xây dựng, số liệu đo trên kho dữ liệu ngày 29/11/2026"),
    ("fig-silver.png", "03-silver-chuan-hoa.png", "Chương 3 — mục 3.4",
     "Quy trình của tầng Silver: chuẩn hoá, gộp thực thể, cách ly và phát hành",
     "Nguồn: nhóm xây dựng"),
    ("fig-gold.png", "04-gold-mo-hinh-sao.png", "Chương 3 — mục 3.6",
     "Quy trình của tầng Gold: dựng chiều, dựng fact, kiểm tra và phát hành",
     "Nguồn: nhóm xây dựng"),
    ("fig-web.png", "05-web-ung-dung.png", "Chương 3 — mục 3.8",
     "Đường đi của dữ liệu ở tầng ứng dụng: giao diện, API, truy vấn và trợ lý AI",
     "Nguồn: nhóm xây dựng"),
    ("fig-lineage.png", "06-truy-vet-mot-tin.png", "Chương 3 — mục 3.9",
     "Một tin tuyển dụng đi từ nguồn đến màn hình",
     "Nguồn: nhóm xây dựng"),
    ("fig-dag.png", "07-mot-dem-chay.png", "Chương 3 — mục 3.9",
     "Phụ thuộc giữa các bước trong một đêm chạy",
     "Nguồn: nhóm xây dựng, lịch chạy thực tế của DAG"),
    ("fig-ops.png", "08-lich-tu-kiem-tra.png", "Chương 4 — mục 4.1",
     "Lịch tự động kiểm tra và tự chữa",
     "Nguồn: nhóm xây dựng, cấu hình cron trên máy chủ"),
    ("fig-er-gold.png", "09-so-do-er-gold.png", "Chương 2 — mục 2.6",
     "Sơ đồ quan hệ giữa các bảng trong mô hình Gold",
     "Nguồn: nhóm xây dựng"),
    ("fig-platforms.png", "10-phan-bo-nen-tang.png", "Chương 3 — mục 3.10.1",
     "Số tin thu thập theo nền tảng",
     "Nguồn: truy vấn trên Gold release gold_20261129, snapshot 29/11/2026"),
    ("fig-location-level.png", "11-dia-diem-cap-bac.png", "Chương 3 — mục 3.10.2",
     "Phân bố tin theo địa điểm và theo cấp bậc",
     "Nguồn: truy vấn trên Gold release gold_20261129, snapshot 29/11/2026"),
    ("fig-skills.png", "12-ky-nang.png", "Chương 3 — mục 3.10.3",
     "Mười hai kỹ năng được yêu cầu nhiều nhất",
     "Nguồn: truy vấn trên Gold release gold_20261129, snapshot 29/11/2026"),
    ("fig-quality.png", "13-chat-luong-33-kiem-tra.png", "Chương 3 — mục 3.10.3",
     "Kết quả 33 quy tắc kiểm tra chất lượng",
     "Nguồn: báo cáo kiểm tra của release đang phục vụ"),
    ("overview.png", "14-giao-dien-tong-quan.png", "Chương 3 — mục 3.7",
     "Giao diện trang Tổng quan",
     "Nguồn: ảnh chụp http://womtech.io.vn:8010 ngày 30/11/2026"),
    ("trends.png", "15-giao-dien-xu-huong.png", "Chương 3 — mục 3.7",
     "Giao diện trang Xu hướng",
     "Nguồn: ảnh chụp http://womtech.io.vn:8010 ngày 30/11/2026"),
    ("companies.png", "16-giao-dien-doanh-nghiep.png", "Chương 3 — mục 3.7",
     "Giao diện trang Doanh nghiệp",
     "Nguồn: ảnh chụp http://womtech.io.vn:8010 ngày 30/11/2026"),
    ("assistant.png", "17-tro-ly-ai.png", "Chương 3 — mục 3.8",
     "Giao diện trợ lý AI truy vấn dữ liệu bằng tiếng Việt",
     "Nguồn: ảnh chụp http://womtech.io.vn:8010 ngày 30/11/2026"),
]


def build(source_dir: str, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("BỘ HÌNH MINH HOẠ CHO BÁO CÁO")
    run.bold = True
    run.font.size = Pt(15)

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note_run = note.add_run("Mỗi hình nằm trong một mục riêng kèm chú thích và gợi ý vị trí chèn. "
                            "Có thể copy cả khối hình và chú thích sang báo cáo.")
    note_run.italic = True
    note_run.font.size = Pt(10)
    note_run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    copied = 0
    for index, (source, name, place, caption, credit) in enumerate(PACK):
        path = os.path.join(source_dir, source)
        if not os.path.exists(path):
            print(f"thiếu: {path}")
            continue
        shutil.copyfile(path, os.path.join(out_dir, name))
        copied += 1

        heading = doc.add_paragraph()
        heading.paragraph_format.space_before = Pt(18)
        heading_run = heading.add_run(f"{index + 1}. {caption}")
        heading_run.bold = True
        heading_run.font.size = Pt(12.5)

        where = doc.add_paragraph()
        where_run = where.add_run(f"Gợi ý chèn: {place}")
        where_run.italic = True
        where_run.font.size = Pt(9.5)
        where_run.font.color.rgb = RGBColor(0x1d, 0x4e, 0xd8)

        picture = doc.add_paragraph()
        picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
        picture.add_run().add_picture(path, width=Cm(15.5))

        caption_paragraph = doc.add_paragraph()
        caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption_run = caption_paragraph.add_run(f"Hình {index + 1}. {caption}")
        caption_run.italic = True
        caption_run.font.size = Pt(11)

        credit_paragraph = doc.add_paragraph()
        credit_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        credit_run = credit_paragraph.add_run(credit)
        credit_run.italic = True
        credit_run.font.size = Pt(9.5)
        credit_run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

        if index < len(PACK) - 1:
            doc.add_page_break()

    doc.save(os.path.join(out_dir, "00-muc-luc-hinh.docx"))
    print(f"đã đóng gói {copied}/{len(PACK)} hình vào {out_dir}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "docs/report-assets",
          sys.argv[2] if len(sys.argv) > 2 else "docs/hinh-bao-cao")
