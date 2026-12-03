# Bảng phân công công việc — QuanBao & Thưởng

**Dự án:** IT Job Data Lakehouse (Bronze → Silver → Gold → Web + AI Text-to-SQL)
**Lập ngày:** 03/12/2026
**Căn cứ:** `docs/audit-4-tang-2026-11-24.md`, `docs/ops-hardening-2026-11-26.md`,
`docs/context/CURRENT_STATUS.md`, trạng thái Git tới commit `3588591` (01/12/2026).

> Ngày trong bảng là **mốc đề xuất**, tính từ 04/12/2026. Nếu lịch bảo vệ của trường khác,
> dồn toàn bộ theo cùng tỉ lệ tuần 1 → tuần 3.

---

## 1. Nguyên tắc chia việc

1. **Chia theo thế mạnh, không chia theo số file.** QuanBao giữ phần pipeline/hạ tầng (Python,
   MinIO, Airflow, Postgres, web); Thưởng giữ phần phân tích, Power BI, nội dung báo cáo và trình bày.
2. **Khối lượng cân bằng:** mỗi người **32 giờ** trong 3 tuần, chưa tính 2 buổi review chung.
3. **Không có việc của người này làm chặn người kia.** Mọi việc đều có thể bắt đầu ngay từ 04/12.
4. **Một việc chỉ có một người chịu trách nhiệm chính.** Các việc cần cả hai ghi rõ ở cột "Phối hợp".
5. **Nghiệm thu bằng bằng chứng**, không bằng lời: số đo trên hệ thống đang chạy, test suite, hoặc file
   đã build lại.

---

## 2. Bảng phân công chi tiết

| Mã | Công việc | Chịu trách nhiệm | Phối hợp | Thời lượng | Hạn | Kết quả phải nộp |
|---|---|---|---|---|---|---|
| **A1** | Chốt quyết định cohort hiển thị 14 ngày (giữ 4.526 tin + ghi chú, hay chỉ tính 3.533 tin trong 14 ngày), sau đó cập nhật lại toàn bộ số liệu dashboard, báo cáo, slide theo phương án đã chọn | QuanBao | Thưởng (duyệt cách diễn giải số) | 8h | 10/12 | Quyết định bằng văn bản trong `docs/context/DECISIONS.md` + số liệu mới trên `/api/dashboard` |
| **A2** | Đóng vòng đời tin: bù lượt chạy full-source reconciliation để 993 tin cũ không còn bị tính là tin đang mở; bật `CLOSED/EXPIRED` thật | QuanBao | — | 10h | 17/12 | `entity_status` có CLOSED/EXPIRED; số tin >14 ngày giảm về 0 hoặc có lý do ghi lại |
| **A3** | Xử lý 2 nguồn đứng dữ liệu: devwork (object mới nhất 14/11) và giám sát vieclam24h sweep; xác nhận cảnh báo freshness 07:30 vẫn bắn đúng | QuanBao | — | 6h | 15/12 | devwork có object mới; log sweep + 1 tin cảnh báo thật |
| **A4** | Chạy lại audit 4 tầng lần 2 và regression toàn bộ test suite sau các thay đổi A1–A3 | QuanBao | — | 5h | 19/12 | `docs/audit-4-tang-<ngày>.md` mới + test suite xanh, ghi số test |
| **A5** | Vá 2 điểm UI còn treo: ghi chú lý do biểu đồ nền tảng chỉ phủ 79%, rà lại 3 dropdown lọc không còn giá trị thô | QuanBao | Thưởng (nghiệm thu bằng mắt) | 3h | 12/12 | Ảnh chụp màn hình trước/sau + commit |
| **B1** | Dựng Power BI dashboard nối Gold PostgreSQL qua SSH tunnel (role `gold_reader`, chỉ SELECT): 4 trang Tổng quan / Nhu cầu kỹ năng / Lương / Chất lượng | Thưởng | QuanBao (cấp tunnel + xác nhận quyền) | 10h | 17/12 | File `.pbix` + ảnh 4 trang + ghi chú kết nối trong `docs/powerbi-gold-connection.md` |
| **B2** | Kiểm chứng số liệu báo cáo so với Gold: đối chiếu từng con số trong Chương 3.10 và Chương 4 với truy vấn trực tiếp | Thưởng | QuanBao (chạy truy vấn đối chứng) | 5h | 14/12 | Bảng đối chiếu "số trong báo cáo — số đo được — lệch" |
| **B3** | Cập nhật bản Word `docs/BAO_CAO.docx` theo số liệu mới, sinh lại PDF, rà danh mục hình/bảng và số trang | Thưởng | — | 6h | 19/12 | `.docx` + `.pdf` build lại, mục lục và danh mục khớp |
| **B4** | Viết slide bảo vệ và kịch bản nói 15 phút, chia thời gian theo 4 chương | Thưởng | QuanBao (duyệt phần kỹ thuật) | 6h | 20/12 | `docs/BAO_CAO-slides.pptx` + kịch bản có mốc thời gian |
| **B5** | Tập dựng demo và phương án dự phòng: bản chạy offline (ảnh/quay màn hình) cho web, AI assistant và Power BI, phòng khi mạng hội trường hỏng | Thưởng | QuanBao (đảm bảo hệ thống sống trong buổi tập) | 5h | 21/12 | Thư mục `docs/demo-offline/` + 1 buổi tập dựng 30 phút |

### Việc chung (bắt buộc cả hai)

| Mã | Công việc | Chủ trì | Thời lượng | Hạn |
|---|---|---|---|---|
| **C1** | Review chéo giữa kỳ: Thưởng đọc kết quả A1–A3, QuanBao đọc B2–B3 | Cả hai | 2h | 15/12 |
| **C2** | Tổng duyệt trước bảo vệ: chạy thử toàn bộ demo trên máy trình chiếu | Cả hai | 2h | 22/12 |

---

## 3. Cân đối khối lượng

| Người | Việc | Giờ | Tỉ lệ |
|---|---|---|---|
| QuanBao | A1–A5 | 32h | 50% |
| Thưởng | B1–B5 | 32h | 50% |
| Cả hai | C1–C2 | 4h | — |

---

## 4. Tiến độ theo tuần

| Tuần | QuanBao | Thưởng | Mốc kiểm tra |
|---|---|---|---|
| **Tuần 1** (04–10/12) | A1 (bắt đầu), A3 | B2, B1 (bắt đầu) | 10/12: chốt phương án cohort |
| **Tuần 2** (11–17/12) | A1 (xong), A2, A5 | B1 (xong), C1 | 15/12: review chéo; 17/12: A2 + B1 xong |
| **Tuần 3** (18–22/12) | A4 | B3, B4, B5, C2 | 19/12: audit lần 2; 22/12: tổng duyệt |

---

## 5. Điều kiện nghiệm thu từng việc

- **A1** — Quyết định ghi trong `DECISIONS.md`; dashboard và báo cáo dùng cùng một con số.
- **A2** — Truy vấn đếm tin có `last_seen_at` cũ hơn 14 ngày mà `entity_status` vẫn mở phải trả về 0.
- **A3** — Có object Bronze mới của devwork trong ngày chạy; 1 tin cảnh báo freshness thật đã gửi.
- **A4** — Test suite xanh, ghi rõ "Ran N tests / OK (skipped=K)"; audit mới thay thế audit 24/11.
- **A5** — Ảnh chụp màn hình không còn chuỗi `UNKNOWN` và có ghi chú lý do thiếu dữ liệu nền tảng.
- **B1** — Mở được `.pbix`, kéo đúng 4 trang, số khớp với truy vấn Gold.
- **B2** — Mọi dòng lệch phải bằng 0, hoặc có giải thích ngay trong bảng.
- **B3** — PDF build lại từ Word, mục lục và danh mục không lệch trang.
- **B4** — Kịch bản có mốc thời gian, tổng không quá 15 phút khi đọc thử.
- **B5** — Rút mạng vẫn demo được toàn bộ 3 phần.

---

## 6. Rủi ro và cách chặn

| Rủi ro | Ảnh hưởng | Cách chặn |
|---|---|---|
| Quyết định cohort (A1) kéo dài | Chặn B2, B3 vì số liệu còn đổi | Chốt cứng 10/12; nếu chưa chốt thì giữ nguyên phương án hiện tại và ghi chú |
| Một nguồn lại bị chặn (403) sát ngày bảo vệ | Số liệu tụt, demo xấu | B5 dùng ảnh/quay màn hình, không phụ thuộc mạng |
| Power BI không nối được Postgres trên máy trình chiếu | Mất phần B1 khi demo | B5 chuẩn bị sẵn ảnh 4 trang + file `.pbix` mở sẵn |
| Sửa A2 làm đổi số tin trên dashboard | Báo cáo và slide lệch | A2 xong trước 17/12, B3 build sau đó |
