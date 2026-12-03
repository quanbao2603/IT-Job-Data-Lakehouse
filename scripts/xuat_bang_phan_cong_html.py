"""Xuất bảng phân công ra HTML để xem/in nhanh trên trình duyệt.

    lakehouse_env/bin/python scripts/xuat_bang_phan_cong_html.py
"""
from __future__ import annotations

from pathlib import Path

OUT = Path("docs/phan-cong-cong-viec-2026-12.html")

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
    ["Tuần 1<br><span class='sub'>04–10/12</span>", "A1 bắt đầu, A3", "B2, B1 bắt đầu", "10/12: chốt phương án cohort"],
    ["Tuần 2<br><span class='sub'>11–17/12</span>", "A1 xong, A2, A5", "B1 xong, C1", "15/12 review chéo; 17/12 A2 và B1 xong"],
    ["Tuần 3<br><span class='sub'>18–22/12</span>", "A4", "B3, B4, B5, C2", "19/12 kiểm tra lần hai; 22/12 tổng duyệt"],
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


def table(headers: list[str], rows: list[list[str]], cls: str = "") -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows
    )
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def main() -> None:
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Bảng phân công công việc — IT Job Data Lakehouse</title>
<style>
  @page {{ size: A4; margin: 15mm 12mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Times New Roman", "Liberation Serif", serif;
    font-size: 13px; line-height: 1.45; color: #111; margin: 0 auto; padding: 18px;
    max-width: 190mm;
  }}
  h1 {{ font-size: 19px; text-align: center; margin: 0 0 2px; letter-spacing: .5px; }}
  .subtitle {{ text-align: center; font-style: italic; font-size: 13px; margin: 0 0 2px; }}
  .meta {{ text-align: center; font-style: italic; font-size: 11.5px; color: #444; margin: 0 0 16px; }}
  h2 {{ font-size: 14px; margin: 18px 0 6px; padding-bottom: 3px; border-bottom: 1.5px solid #1f4e79; color: #1f4e79; }}
  ul {{ margin: 4px 0 10px; padding-left: 20px; }}
  li {{ margin-bottom: 3px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 4px 0 10px; font-size: 11.5px; }}
  th {{ background: #dbe5f1; border: .5pt solid #7f9db9; padding: 4px 5px; text-align: center; font-weight: bold; }}
  td {{ border: .5pt solid #9bb0c4; padding: 4px 5px; vertical-align: top; }}
  tbody tr:nth-child(even) td {{ background: #f6f9fc; }}
  td:nth-child(1) {{ text-align: center; font-weight: bold; white-space: nowrap; }}
  .main td:nth-child(5), .main td:nth-child(6) {{ text-align: center; white-space: nowrap; }}
  .main td:nth-child(3) {{ white-space: nowrap; }}
  .sub {{ font-size: 10.5px; color: #555; }}
  .sign {{ display: flex; justify-content: space-around; margin-top: 28px; text-align: center; font-size: 12.5px; }}
  .sign div {{ width: 45%; }}
  .sign .line {{ margin-top: 56px; border-top: 1px dotted #666; padding-top: 4px; font-size: 11.5px; color: #444; }}
</style>
</head>
<body>
<h1>BẢNG PHÂN CÔNG CÔNG VIỆC</h1>
<p class="subtitle">Dự án IT Job Data Lakehouse — QuanBao &amp; Thưởng</p>
<p class="meta">Lập ngày 03/12/2026 · Căn cứ: kiểm tra bốn tầng 24/11/2026, gói xử lý vận hành 26/11/2026, mã nguồn tới 01/12/2026</p>

<h2>1. Nguyên tắc chia việc</h2>
<ul>{''.join(f'<li>{p}</li>' for p in PRINCIPLES)}</ul>

<h2>2. Bảng phân công chi tiết</h2>
{table(MAIN_HEADERS, MAIN_ROWS, 'main')}

<h2>3. Việc chung bắt buộc cả hai</h2>
{table(["Mã", "Công việc", "Chủ trì", "Giờ", "Hạn"], COMMON_ROWS)}

<h2>4. Cân đối khối lượng</h2>
{table(["Người", "Công việc", "Số giờ", "Tỉ lệ"], HOURS_ROWS)}

<h2>5. Tiến độ theo tuần</h2>
{table(["Tuần", "QuanBao", "Thưởng", "Mốc kiểm tra"], WEEK_ROWS)}

<h2>6. Điều kiện nghiệm thu</h2>
<ul>{''.join(f'<li>{c}</li>' for c in CRITERIA)}</ul>

<h2>7. Rủi ro và cách chặn</h2>
{table(["Rủi ro", "Ảnh hưởng", "Cách chặn"], RISK_ROWS)}

<div class="sign">
  <div>Người lập bảng<div class="line">QuanBao</div></div>
  <div>Người phối hợp<div class="line">Thưởng</div></div>
</div>
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
