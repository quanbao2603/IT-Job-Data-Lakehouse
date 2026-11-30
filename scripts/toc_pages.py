"""Find the printed page of each report section in a rendered PDF, for the Word cached TOC.

    python scripts/toc_pages.py rendered.pdf > pages.json
"""
import json
import sys

import pdfplumber

SECTIONS = [
    "1. Tóm tắt", "2. Kiến trúc và dòng dữ liệu", "3. Thu thập dữ liệu",
    "4. Dữ liệu đang phục vụ", "5. Kỹ năng đang được yêu cầu", "6. Giao diện web",
    "7. Trợ lý AI truy vấn dữ liệu", "8. Chất lượng và độ đầy đủ",
    "9. Lỗi đã phát hiện và sửa", "10. Giới hạn cần nêu rõ", "11. Vận hành tự động",
    "12. Cách kiểm chứng", "Kết luận", "Phụ lục A · 33 kiểm tra chất lượng",
    "Phụ lục B · Mô hình Gold", "Phụ lục C · Mã nguồn và cách chạy lại",
]

found: dict[str, int] = {}
TOC_MARKER = "Số trang ở trên theo bản in hiện tại"
with pdfplumber.open(sys.argv[1]) as pdf:
    for number, page in enumerate(pdf.pages, 1):
        text = (page.extract_text() or "").replace("\n", " ")
        # The contents page lists every title, so it must never be treated as the section itself.
        if TOC_MARKER in text:
            continue
        for title in SECTIONS:
            if title not in found and title in text:
                found[title] = number

missing = [title for title in SECTIONS if title not in found]
print(json.dumps(found, ensure_ascii=False, indent=1), file=sys.stdout)
if missing:
    print("MISSING:", missing, file=sys.stderr)
