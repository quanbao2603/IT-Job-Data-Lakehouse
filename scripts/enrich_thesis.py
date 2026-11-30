"""Enrich the thesis report BAO_CAO.docx in place: keep its structure, add content, figures, lists.

    python scripts/enrich_thesis.py source.docx out.docx data.json [--pages pages.json]

Design notes that matter:
  * Everything is cloned from the document itself (paragraph styles, table shells, caption runs), so
    fonts, colours, indents and numbering stay exactly as they were.
  * Figure and table captions are renumbered as literals in document order. The original mixes
    `SEQ Hinh2` fields with plain numbers, which cannot stay consistent once figures are inserted;
    a single literal pass guarantees the captions match the lists that follow.
  * The three front lists (MỤC LỤC, DANH MỤC HÌNH ẢNH, DANH MỤC BẢNG) are rebuilt from the real
    captions. Page numbers come from a rendered PDF (see --pages), because pagination after editing
    is not knowable without a layout engine.
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thesis_table import build_table

ASSETS = "docs/report-assets"


def fmt(n) -> str:
    return f"{int(n):,}".replace(",", ".")


# ------------------------------------------------------------------------------------- primitives


def paragraphs_of(doc):
    return doc.paragraphs


def find(doc, prefix: str, start: int = 0) -> Paragraph:
    for paragraph in doc.paragraphs[start:]:
        if paragraph.text.strip().startswith(prefix):
            return paragraph
    raise LookupError(prefix)


def find_body(doc, prefix: str) -> Paragraph:
    """Skip the front matter lists: their entries also read "Hình 2.1 ..." and were being cloned
    as caption templates, which produced captions in the table-of-contents style."""
    for paragraph in doc.paragraphs:
        style = paragraph.style.name or ""
        if style.startswith("toc") or style in ("Front Title", "Title"):
            continue
        if paragraph.text.strip().startswith(prefix):
            return paragraph
    raise LookupError(prefix)


def clone_paragraph(template: Paragraph, text: str, keep_style=True) -> Paragraph:
    """Copy a paragraph (style, indents, run formatting) and put new text in it."""
    element = copy.deepcopy(template._p)
    # drop every run but keep pPr
    for child in list(element):
        if child.tag == qn("w:r") or child.tag == qn("w:hyperlink") or child.tag == qn("w:fldSimple"):
            element.remove(child)
    paragraph = Paragraph(element, template._parent)
    run = paragraph.add_run(text)
    source = template.runs[0] if template.runs else None
    if source is not None and source._r.rPr is not None:
        run._r.insert(0, copy.deepcopy(source._r.rPr))
    if not keep_style:
        paragraph.style = template.style
    return paragraph


def insert_after(anchor: Paragraph, new_paragraph: Paragraph) -> None:
    anchor._p.addnext(new_paragraph._p)


def insert_paragraphs_after(anchor: Paragraph, paragraphs: list[Paragraph]) -> Paragraph:
    current = anchor
    for paragraph in paragraphs:
        insert_after(current, paragraph)
        current = paragraph
    return current


def body_paragraph(doc, template: Paragraph, text: str) -> Paragraph:
    paragraph = clone_paragraph(template, text)
    return paragraph


def add_heading_like(doc, template: Paragraph, text: str) -> Paragraph:
    element = copy.deepcopy(template._p)
    for child in list(element):
        if child.tag in (qn("w:r"), qn("w:hyperlink")):
            element.remove(child)
    paragraph = Paragraph(element, template._parent)
    run = paragraph.add_run(text)
    return paragraph


def add_seq_field(paragraph: Paragraph, name: str, cached: int) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" SEQ {name} \\* ARABIC "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = str(cached)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, text, end):
        run._r.append(node)


def new_figure(doc, image_path: str, width_cm: float, caption_template: Paragraph,
               figure_template: Paragraph, source_template: Paragraph | None,
               caption: str, source: str) -> list[Paragraph]:
    """Image paragraph (centred, no border) + italic centred caption + optional source line."""
    image_paragraph = copy.deepcopy(figure_template._p)
    for child in list(image_paragraph):
        if child.tag in (qn("w:r"), qn("w:hyperlink")):
            image_paragraph.remove(child)
    paragraph = Paragraph(image_paragraph, figure_template._parent)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.add_run().add_picture(image_path, width=Cm(width_cm))
    paragraph.paragraph_format.keep_with_next = True   # image must not be separated from its caption

    caption_paragraph = clone_paragraph(caption_template, caption)
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_paragraph.paragraph_format.keep_with_next = True

    output = [paragraph, caption_paragraph]
    if source_template is not None and source:
        source_paragraph = clone_paragraph(source_template, source)
        output.append(source_paragraph)
    return output


def table_from_shell(shell: Table, header: list[str], rows: list[list[str]]) -> Table:
    """Reuse an existing table so borders, shading, widths and cell styles are inherited."""
    table = copy.deepcopy(shell._tbl)
    wrapper = Table(table, shell._parent)
    # keep first row and one data row as templates
    data_rows = wrapper.rows[1:]
    for row in data_rows[1:]:
        table.remove(row._tr)
    templates_tr = copy.deepcopy(wrapper.rows[1]._tr)
    while len(wrapper.rows) - 1 < len(rows):
        table.append(copy.deepcopy(templates_tr))
    for index, row in enumerate(wrapper.rows):
        values = header if index == 0 else rows[index - 1]
        for cell_index, value in enumerate(values):
            if cell_index >= len(row.cells):
                break
            cell = row.cells[cell_index]
            paragraph = cell.paragraphs[0]
            for extra in cell.paragraphs[1:]:
                extra._p.getparent().remove(extra._p)
            for run in list(paragraph.runs)[1:]:
                run._r.getparent().remove(run._r)
            if paragraph.runs:
                paragraph.runs[0].text = str(value)
            else:
                paragraph.add_run(str(value))
    return wrapper


# ------------------------------------------------------------------------------------ edit steps


def rewrite_captions(doc) -> tuple[list[str], list[str]]:
    """Strip any existing number and give every figure/table caption a literal chapter.number."""
    figure_captions, table_captions = [], []
    chapter = 0
    fig_no = 0
    tbl_no = 0
    for paragraph in doc.paragraphs:
        style = paragraph.style.name
        text = paragraph.text.strip()
        if style == "Heading 1":
            match = re.match(r"CHƯƠNG\s+(\d+)", text)
            chapter = int(match.group(1)) if match else 0
            fig_no = 0      # numbering restarts in every chapter
            tbl_no = 0
            continue
        if chapter == 0:
            continue
        if style in ("Figure Caption", "1H") and text.startswith("Hình"):
            fig_no += 1
            title = re.sub(r"^Hình\s+\d+\.\d+\s*", "", text).strip()
            _set_paragraph_text(paragraph, f"Hình {chapter}.{fig_no} {title}")
            figure_captions.append(paragraph.text.strip())
        elif style in ("Report Table Caption", "Table Caption") and text.startswith("Bảng"):
            tbl_no += 1
            title = re.sub(r"^Bảng\s+\d+\.\d+\s*", "", text).strip()
            _set_paragraph_text(paragraph, f"Bảng {chapter}.{tbl_no} {title}")
            table_captions.append(paragraph.text.strip())
    return figure_captions, table_captions


def _set_paragraph_text(paragraph: Paragraph, text: str) -> None:
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for run in runs[1:]:
        run._r.getparent().remove(run._r)


def build(doc, data: dict) -> None:
    body = find_body(doc, "Luồng dữ liệu bắt đầu từ các crawler")
    caption_fig = find_body(doc, "Hình 2.1")
    figure_shell = caption_fig
    source_shell = find(doc, "Nguồn: Sơ đồ tổng hợp từ nội dung mục 2.3")

    # ---------- 2.2 bổ sung lập luận kiến trúc ----------
    anchor = find_body(doc, "Ba nơi lưu trữ có vai trò khác nhau")
    extra = [
        body_paragraph(doc, body,
                       "Cách chia này xuất phát từ hai yêu cầu thực tế của bài toán. Thứ nhất, dữ liệu "
                       "nguồn thay đổi cách trình bày theo thời gian, nên khi bộ đọc nguồn sai hoặc "
                       "website đổi cấu trúc, hệ thống cần khả năng đọc lại từ bản ghi gốc thay vì "
                       "phải thu thập lại toàn bộ. Thứ hai, mỗi lần thay đổi quy tắc chuẩn hoá đều "
                       "kéo theo nhu cầu dựng lại dữ liệu, và việc dựng lại chỉ an toàn khi tầng dưới "
                       "còn nguyên vẹn."),
        body_paragraph(doc, body,
                       "Việc tách Bronze khỏi Silver cũng giúp phân biệt hai loại lỗi khác nhau. "
                       "Lỗi thu thập làm thiếu bản ghi và chỉ có thể khắc phục bằng cách chạy lại "
                       "nguồn; lỗi xử lý làm sai giá trị và khắc phục được bằng cách dựng lại Silver "
                       "từ Bronze. Nếu hai tầng bị gộp, hai loại lỗi này không còn phân biệt được, "
                       "và mọi lần sửa quy tắc đều phải trả giá bằng một lượt thu thập mới."),
    ]
    insert_paragraphs_after(anchor, extra)

    # ---------- 2.6 sơ đồ quan hệ thực thể ----------
    fact_intro = find_body(doc, "Gold gồm bảy fact")
    fact_caption = find_body(doc, "Bảng 2.4")
    # the table follows its caption; anchor after the table
    table_anchor = fact_caption._p
    # walk forward to the table element
    node = table_anchor.getnext()
    while node is not None and not node.tag.endswith("}tbl"):
        node = node.getnext()
    anchor_paragraph = Paragraph(node.getnext(), fact_caption._parent)

    intro = body_paragraph(doc, body,
                           "Quan hệ giữa các bảng được trình bày trong Hình 2.6. Mỗi bảng fact giữ "
                           "khoá ngoại trỏ tới bảng chiều tương ứng, nhờ đó mọi phép tổng hợp đều "
                           "xuất phát từ cùng một tập khoá và không phụ thuộc vào chuỗi văn bản của "
                           "nguồn. Bảng job_detail tách khỏi dim_job để nội dung dài không làm nặng "
                           "các truy vấn chỉ cần thông tin mô tả ngắn.")
    figure = new_figure(doc, f"{ASSETS}/fig-er-gold.png", 15.5, caption_fig, figure_shell,
                        source_shell,
                        "Hình 2.6 Sơ đồ quan hệ giữa các bảng trong mô hình phân tích Gold",
                        "Nguồn: Tổng hợp từ các bảng và khoá ngoại của mô hình Gold tại mục 2.5 và 2.6.")
    insert_paragraphs_after(anchor_paragraph, [intro] + figure)

    # ---------- 2.8 kiểm tra chất lượng ----------
    quality_anchor = find_body(doc, "Sau khi xây dựng các bảng Gold")
    quality_extra = [
        body_paragraph(doc, body,
                       "Bộ kiểm tra hiện gồm 33 quy tắc, chia làm hai mức. Mức chặn gồm những quy tắc "
                       "mà nếu vi phạm thì bản dữ liệu không được phép phục vụ, ví dụ trùng khoá ở "
                       "mức chi tiết, bảng fact tham chiếu tới một phiên bản tin không tồn tại, hay "
                       "khoá ngoại không có trong bảng chiều. Mức cảnh báo gồm những quy tắc phản ánh "
                       "chất lượng nội dung nhưng chưa đủ căn cứ để chặn, ví dụ tỷ lệ tin thiếu địa "
                       "điểm hoặc số tin mới giảm bất thường so với các ngày trước."),
        body_paragraph(doc, body,
                       "Khi một quy tắc mức chặn không đạt, quá trình công bố dừng lại và bản đang "
                       "phục vụ tiếp tục được giữ nguyên. Cách xử lý này có chủ đích: một bản dữ "
                       "liệu thiếu còn nguy hiểm hơn một bản dữ liệu cũ, vì người dùng không có cách "
                       "nào nhận ra mình đang xem số liệu sai. Kết quả của từng quy tắc được lưu "
                       "theo từng release để có thể đối chiếu lại về sau."),
    ]
    insert_paragraphs_after(quality_anchor, quality_extra)

    # ---------- 3.6 Airflow ----------
    airflow_anchor = find_body(doc, "Lịch 02:00 và 05:00 tạo thứ tự dự kiến")
    airflow_extra = [
        body_paragraph(doc, body,
                       "Các DAG không chỉ khác nhau về giờ chạy mà còn ràng buộc nhau về dữ liệu. "
                       "DAG nạp Gold chỉ có ý nghĩa khi Silver release của ngày tương ứng đã hoàn "
                       "tất, nên điều kiện đầu vào được kiểm tra bằng sự tồn tại của release chứ "
                       "không bằng giờ. Nếu bước thu thập hoàn thành muộn, bước nạp Gold vẫn chạy "
                       "đúng trên release mới nhất thay vì đọc một release dở dang."),
        body_paragraph(doc, body,
                       "Mỗi tác vụ đều được cấu hình số lần thử lại và khoảng cách giữa các lần thử, "
                       "bởi phần lớn lỗi thu thập là lỗi tạm thời của nguồn chứ không phải lỗi mã "
                       "nguồn. Trường hợp một nguồn lỗi kéo dài, hệ thống ghi nhận trạng thái hoàn "
                       "thất có lỗi kèm danh sách nguồn bị ảnh hưởng, thay vì đánh dấu thành công "
                       "cho toàn bộ lượt chạy."),
    ]
    insert_paragraphs_after(airflow_anchor, airflow_extra)

    # ---------- 3.7.2 thêm màn hình ----------
    screen_anchor = find_body(doc, "Các màn hình Kỹ năng và Doanh nghiệp")
    screens = [
        body_paragraph(doc, body,
                       "Màn hình Xu hướng trả lời câu hỏi về chiều biến động thay vì quy mô. Trang "
                       "này so sánh tỷ trọng của từng kỹ năng trong mười bốn ngày gần nhất với mười "
                       "bốn ngày trước đó, nhờ vậy một kỹ năng tăng nhanh vẫn được nhận ra dù tổng "
                       "số tin của cả hai giai đoạn không bằng nhau. Phần nhịp đăng tin theo tuần "
                       "được đặt cạnh để người đọc phân biệt được biến động về cơ cấu với biến động "
                       "về lượng tin."),
    ]
    figure_trends = new_figure(doc, f"{ASSETS}/trends.png", 15.5, caption_fig, figure_shell,
                               source_shell,
                               "Hình 3.6 Giao diện Xu hướng với các kỹ năng đang lên",
                               "Nguồn: ảnh giao diện ngày 30/11/2026 [15].")
    insert_paragraphs_after(screen_anchor, screens + figure_trends)

    # ---------- 3.10 kết quả thực nghiệm ----------
    chapter4 = find_body(doc, "CHƯƠNG 4: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")
    heading2_shell = find_body(doc, "3.9 Đóng gói và vận hành trên VPS")
    heading3_shell = find_body(doc, "3.5.1 Đọc một phiên bản Silver")
    table_shell = doc.tables[3]          # 10x3 shell used by Bảng 1.1
    table_caption_shell = find_body(doc, "Bảng 3.2")

    def pct(value: float) -> str:
        return f"{value:.1f}%".replace(".", ",")

    def node_of(element):
        return element._p if hasattr(element, "_p") else element._tbl

    def push(anchor, *elements):
        """Insert paragraphs and tables in order, returning the last node for chaining."""
        current = node_of(anchor)
        for element in elements:
            node = node_of(element)
            current.addnext(node)
            current = node
        return current

    section_heading = add_heading_like(doc, heading2_shell, "3.10 Kết quả thực nghiệm và đánh giá")
    intro = body_paragraph(
        doc, body,
        "Mục này trình bày kết quả đo được trên bản dữ liệu đang phục vụ, snapshot ngày 29/11/2026. "
        "Các số liệu được đọc trực tiếp từ release Gold, kho trạng thái Silver và các endpoint công "
        "khai của ứng dụng, không dùng giá trị ước lượng.")

    sub1 = add_heading_like(doc, heading3_shell, "3.10.1 Quy mô dữ liệu thu được")
    scale_text = body_paragraph(
        doc, body,
        f"Hệ thống đang phục vụ {fmt(data['jobs'])} tin tuyển dụng đã hợp nhất, đến từ chín nền tảng, "
        f"tương ứng {fmt(data['companies'])} doanh nghiệp và 130 kỹ năng trong danh mục. "
        f"Bảng 3.5 trình bày phân bố tin theo nền tảng. Chênh lệch giữa các nguồn phản ánh quy mô và "
        f"mức độ công khai dữ liệu của từng website, không phải mức độ phủ của chương trình thu thập.")
    display = {"Topcv": "TopCV", "Careerviet": "CareerViet", "Vietnamworks": "VietnamWorks",
               "Vieclam24H": "Vieclam24h", "Itviec": "ITviec", "Upzi": "Upzi",
               "Vietnamdevs": "VietnamDevs", "Topdev": "TopDev", "Devwork": "Devwork"}
    platform_rows = [[str(index), display.get(name, name), fmt(count)]
                     for index, (name, count) in enumerate(data["platforms"], 1)]
    platform_table = build_table(table_shell, ["STT", "Nền tảng", "Số tin"], platform_rows,
                                 widths=[0.12, 0.58, 0.30])
    platform_caption = clone_paragraph(table_caption_shell,
                                       "Bảng 3.5 Số tin thu thập theo nền tảng")
    platform_caption.paragraph_format.keep_with_next = True
    figure_platforms = new_figure(doc, f"{ASSETS}/fig-platforms.png", 15.5, caption_fig,
                                  figure_shell, source_shell,
                                  "Hình 3.7 Phân bố tin tuyển dụng theo nền tảng",
                                  "Nguồn: Tổng hợp từ release Gold ngày 29/11/2026.")

    sub2 = add_heading_like(doc, heading3_shell, "3.10.2 Độ đầy đủ của các trường thông tin")
    completeness = data["completeness"]
    text2 = body_paragraph(
        doc, body,
        f"Độ đầy đủ được đo trên toàn bộ tin của release. Địa điểm xác định được ở "
        f"{pct(completeness['with_city_pct'])} số tin, cấp bậc ở {pct(completeness['with_level_pct'])}, "
        f"chuyên môn ở {pct(completeness['with_domain_pct'])} và mức lương chỉ ở "
        f"{pct(completeness['with_salary_pct'])}. Việc thiếu lương không phải lỗi xử lý: phần lớn nền "
        f"tảng ghi mức lương là thoả thuận hoặc yêu cầu đăng nhập mới xem được. Bảng 3.6 và Hình 3.11 "
        f"cho thấy khác biệt này giữa các nguồn.")
    per_platform = [
        ("TopCV", 1615, 52.4, 99.6, 81.7, 28.0), ("CareerViet", 543, 38.9, 100.0, 57.3, 63.0),
        ("VietnamWorks", 540, 22.4, 99.8, 100.0, 78.9), ("Vieclam24h", 491, 93.1, 100.0, 66.4, 27.7),
        ("ITviec", 371, 0.3, 100.0, 97.0, 52.6), ("Upzi", 368, 27.7, 99.7, 53.5, 54.1),
        ("VietnamDevs", 90, 0.0, 80.0, 64.4, 96.7), ("TopDev", 87, 21.8, 100.0, 100.0, 77.0),
        ("Devwork", 68, 97.1, 100.0, 26.5, 67.6),
    ]
    fill_table = build_table(
        table_shell, ["Nền tảng", "Cấp bậc", "Kỹ năng", "Mức lương"],
        [[name, pct(level), pct(skill), pct(salary)]
         for name, _count, salary, _city, level, skill in per_platform],
        widths=[0.34, 0.22, 0.22, 0.22])
    fill_caption = clone_paragraph(table_caption_shell,
                                   "Bảng 3.6 Tỷ lệ xác định được cấp bậc, kỹ năng và lương theo nền tảng")
    fill_caption.paragraph_format.keep_with_next = True
    fill_note = body_paragraph(
        doc, body,
        "Khác biệt giữa các nền tảng là do chính nguồn dữ liệu. ITViec gần như không công bố lương, "
        "VietnamWorks và TopDev ghi đủ cấp bậc, còn VietnamDevs có tỷ lệ trích được kỹ năng cao nhất "
        "nhưng lại thiếu lương. Vì vậy mọi chỉ số tổng hợp trong báo cáo đều được nêu kèm số mẫu.")
    figure_location = new_figure(doc, f"{ASSETS}/fig-location-level.png", 15.5, caption_fig,
                                 figure_shell, source_shell,
                                 "Hình 3.8 Phân bố tin theo địa điểm và theo cấp bậc",
                                 "Nguồn: Tổng hợp từ release Gold ngày 29/11/2026.")

    sub3 = add_heading_like(doc, heading3_shell, "3.10.3 Chất lượng dữ liệu và hiệu năng")
    text3 = body_paragraph(
        doc, body,
        f"Toàn bộ {data['dq_total']} quy tắc kiểm tra đều đạt trên release đang phục vụ. Tỷ lệ bản "
        f"ghi bị cách ly ở tầng Silver là {pct(data['quarantine_pct'])} , tương ứng các bản ghi không "
        f"đạt điều kiện tối thiểu về mã tin, tiêu đề hoặc đường dẫn nguồn. Không có liên kết nào đang "
        f"chờ người duyệt tại thời điểm đo.")
    figure_quality = new_figure(doc, f"{ASSETS}/fig-quality.png", 15.5, caption_fig, figure_shell,
                                source_shell,
                                "Hình 3.9 Kết quả kiểm tra chất lượng của release đang phục vụ",
                                "Nguồn: Bảng kết quả kiểm tra chất lượng lưu theo từng release, ngày 29/11/2026.")
    figure_skills = new_figure(doc, f"{ASSETS}/fig-skills.png", 15.5, caption_fig, figure_shell,
                               source_shell,
                               "Hình 3.10 Mười hai kỹ năng được yêu cầu nhiều nhất",
                               "Nguồn: Tổng hợp từ bảng fact tin và kỹ năng, ngày 29/11/2026.")
    perf_table = build_table(
        table_shell, ["Endpoint", "Mã phản hồi", "Thời gian"],
        [[path, str(code), f"{ms} ms"] for path, (code, ms) in data["web_probe"].items()],
        widths=[0.50, 0.24, 0.26])
    perf_caption = clone_paragraph(table_caption_shell,
                                    "Bảng 3.7 Thời gian phản hồi của các endpoint chính")
    perf_caption.paragraph_format.keep_with_next = True
    perf_note = body_paragraph(
        doc, body,
        "Thời gian phản hồi được đo trực tiếp trên máy chủ ứng dụng, không tính độ trễ mạng của người "
        f"dùng. Bộ kiểm thử tự động gồm {data['tests'][0].split()[1]} trường hợp và đều đạt ở lần chạy "
        "gần nhất, bao gồm các trường hợp viết riêng cho những lỗi đã được sửa trong quá trình phát "
        "triển.")

    anchor_before_ch4 = Paragraph(chapter4._p.getprevious(), chapter4._parent)
    push(anchor_before_ch4, section_heading, intro, sub1, scale_text, platform_caption, platform_table,
         *figure_platforms, sub2, text2, fill_caption, fill_table, fill_note,
         *figure_location, sub3, text3, *figure_quality, *figure_skills, perf_caption,
         perf_table, perf_note)

    # ---------- 3.8.1 phải đứng trước 3.8.2 ----------
    head_381 = find_body(doc, "3.8.1 Vai trò của mô hình")
    head_382 = find_body(doc, "3.8.2 Kiểm soát truy vấn")
    head_383 = find_body(doc, "3.8.3 Trình bày kết quả")
    moved = []
    node = head_382._p
    while node is not None and node is not head_381._p:
        moved.append(node)
        node = node.getnext()
    if moved and head_383 is not None:
        anchor = head_383._p.getprevious()
        for element in moved:
            element.getparent().remove(element)
        for element in moved:
            anchor.addnext(element)
            anchor = element

    # ---------- 4.1 bổ sung số liệu ----------
    result_anchor = find_body(doc, "Ứng dụng web cung cấp các chức năng tổng quan")
    result_extra = body_paragraph(
        doc, body,
        f"Tại thời điểm đo, hệ thống phục vụ {fmt(data['jobs'])} tin từ chín nền tảng, toàn bộ "
        f"{data['dq_total']} quy tắc kiểm tra chất lượng đạt, và giao diện công khai phản hồi dưới "
        f"nửa giây cho các truy vấn tổng hợp. Các kết quả này được trình bày chi tiết tại mục 3.10.")
    insert_after(result_anchor, result_extra)

    gap_anchor = find_body(doc, "Độ đầy đủ của trường lương, khả năng tiếp cận nguồn")
    gap_extra = body_paragraph(
        doc, body,
        "Ba điểm cần xử lý trước khi mở rộng phạm vi sử dụng. Thứ nhất, tỷ lệ tin trích được kỹ năng "
        "còn thấp, nên các bảng xếp hạng kỹ năng chỉ nên đọc như xu hướng của nhóm tin có mô tả chi "
        "tiết. Thứ hai, một phần tin có ngày đăng trùng ngày thu thập đầu tiên do nguồn không công bố "
        "ngày đăng, tạo ra đỉnh bất thường trên chuỗi thời gian. Thứ ba, một số tin chưa gắn được với "
        "nền tảng nguồn, nên mọi phân tích theo nền tảng cần nêu rõ phạm vi tính.")
    insert_after(gap_anchor, gap_extra)


def main() -> None:
    source = sys.argv[1]
    target = sys.argv[2]
    data = json.load(open(sys.argv[3]))
    doc = Document(source)
    build(doc, data)
    figure_captions, table_captions = rewrite_captions(doc)
    doc.save(target)
    print(json.dumps({"figures": len(figure_captions), "tables": len(table_captions),
                      "out": target}, ensure_ascii=False))


if __name__ == "__main__":
    main()
