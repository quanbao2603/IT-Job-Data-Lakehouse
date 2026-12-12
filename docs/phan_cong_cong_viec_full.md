# Bản phân công công việc và kế hoạch thực hiện toàn diện

**Đề tài:** Xây dựng hệ thống IT Job Data Lakehouse phục vụ thu thập, chuẩn hóa và phân tích thị trường lao động Công nghệ thông tin (Bronze → Silver → Gold → Web + Trợ lý AI Text-to-SQL)  
**Nhóm thực hiện:**
- **Nguyễn Quân Bảo** — MSSV: `23110181`
- **Nguyễn Hữu Thưởng** — MSSV: `23110338`

**Phạm vi tài liệu:** Phân công toàn bộ hệ thống từ khảo sát nghiệp vụ, thiết kế kiến trúc, xây dựng đường ống dữ liệu 3 tầng, ứng dụng khai thác, trợ lý AI, kiểm thử, triển khai máy chủ cho đến kiểm chứng và nghiệm thu báo cáo.  
*(Kế hoạch hoàn thiện nước rút 3 tuần trước bảo vệ xem thêm tại `docs/phan-cong-cong-viec-2026-12.md`.)*

---

## 1. Bảng phân công tổng thể toàn hệ thống

| STT | Họ và tên | MSSV | Nội dung công việc | Kết quả bàn giao | Tỷ lệ đóng góp (%) |
|---:|---|---|---|---|---:|
| **A.** | **Công việc cá nhân** | | | | |
| 1 | Nguyễn Quân Bảo | 23110181 | Xây dựng 9 bộ thu thập dữ liệu (ITviec, TopCV, TopDev, VietnamWorks, CareerViet, Vieclam24h, Upzi, VietnamDevs, Devwork) trên lớp `BaseCrawler` dùng chung; xử lý watermark, giới hạn tần suất và phân biệt lỗi nguồn với trường hợp không có tin mới (mục 3.2). | Mã nguồn `src/crawlers`; nhật ký lần chạy và lỗi nguồn | 10 |
| 2 | Nguyễn Quân Bảo | 23110181 | Thiết kế và cài đặt tầng Bronze: ghi JSONL nén kèm manifest và checksum, lưu trạng thái lần chạy trong SQLite (mục 3.3). | `src/storage`; state store 9 bảng | 4 |
| 3 | Nguyễn Quân Bảo | 23110181 | Xây dựng luồng Silver: chuẩn hóa chức danh, mức lương, địa điểm và kỹ năng; khử trùng lặp giữa các nguồn; lưu lịch sử SCD Type 2 và ghi tệp Parquet (mục 2.4, 3.4). | `src/etl`; 9.312 object Silver trên MinIO | 8 |
| 4 | Nguyễn Hữu Thưởng | 23110338 | Thiết kế và nạp tầng Gold: 13 bảng, 11 view; 33 quy tắc kiểm tra chất lượng; cơ chế release và chuyển phiên bản phục vụ (mục 2.5–2.8, 3.5). | DDL và mã nguồn `src/gold`; 33/33 quy tắc đạt | 8 |
| 5 | Nguyễn Quân Bảo | 23110181 | Điều phối các DAG Airflow cho ba tầng dữ liệu (mục 3.6). | `dags/` và lịch chạy | 3 |
| 6 | Nguyễn Hữu Thưởng | 23110338 | Xây dựng web API 16 endpoint và giao diện 7 màn hình nghiệp vụ (mục 3.7). | `apps/gold-web` | 6 |
| 7 | Nguyễn Quân Bảo | 23110181 | Xây dựng trợ lý AI text-to-SQL: công cụ truy vấn, lớp kiểm soát câu lệnh, lưu vết và lọc nội dung kỹ thuật khỏi câu trả lời (mục 3.8). | `src/agent`; bộ kiểm thử agent | 6 |
| 8 | Nguyễn Quân Bảo | 23110181 | Triển khai trên máy chủ: đóng gói bản phát hành, dịch vụ systemd, sao lưu (mục 3.9). | Ba dịch vụ đang chạy; kịch bản sao lưu | 3 |
| 9 | Nguyễn Quân Bảo | 23110181 | Viết bộ kiểm thử tự động cho các tầng dữ liệu và dịch vụ. | 33 tệp kiểm thử trong `tests/` *(xem ghi chú mục 6)* | 2 |
| 10 | Nguyễn Hữu Thưởng | 23110338 | Khảo sát 9 nguồn tuyển dụng, đặc điểm dữ liệu và xác định bài toán nghiệp vụ (mục 1.1–1.2). | Bảng 1.1; nội dung mục 1.1 và 1.2 | 10 |
| 11 | Nguyễn Hữu Thưởng | 23110338 | Xác định yêu cầu chức năng, bộ câu hỏi nghiệp vụ và ma trận quyền truy cập (mục 2.1, 2.9). | Bảng 1.2, Bảng 2.1, Bảng 2.7 *(xem ghi chú mục 6)* | 10 |
| 12 | Nguyễn Hữu Thưởng | 23110338 | Định nghĩa các chỉ số và quy tắc tính cho số tin, lương công bố, kỹ năng và độ tươi dữ liệu (mục 2.7). | Bảng 2.5; Hình 2.7 *(xem ghi chú mục 6)* | 12 |
| 13 | Nguyễn Hữu Thưởng | 23110338 | Kiểm chứng số liệu công bố trong báo cáo với dữ liệu Gold (mục 4.1). | Bảng 4.1 tổng hợp kết quả định lượng *(xem ghi chú mục 6)* | 6 |
| *14* | *[Cần bổ sung / chốt]* | *—* | *[Còn trống trong bảng gốc — đề xuất: Thực nghiệm, đo hiệu năng & đánh giá chất lượng hệ thống (mục 3.10, 4.2–4.3)]* | *Bảng 3.5–3.7; Hình 3.10–3.13* | *6* *(dự kiến)* |
| *15* | *[Cần bổ sung / chốt]* | *—* | *[Còn trống trong bảng gốc — đề xuất: Biên soạn, rà soát hoàn thiện báo cáo Word, slide bảo vệ & chuẩn bị demo]* | *`docs/BAO_CAO.docx`; `docs/BAO_CAO-slides.pptx`* | *6* *(dự kiến)* |
| **B.** | **Công việc chung của nhóm** | | | | |
| 16 | Cả hai thành viên | 23110338, 23110181 | Thống nhất phạm vi đề tài, kiến trúc ba tầng và mô hình dữ liệu Gold (mục 2.2, 2.5, 2.6). | Hình 2.1, Hình 2.5, Hình 2.6 | — |
| 17 | Cả hai thành viên | 23110338, 23110181 | Kiểm thử chấp nhận trên hệ thống đang chạy trước mỗi lần công bố release. | Kết quả kiểm thử và bảng kiểm | — |
| | **Tổng cộng** | | **Hiện đã gán ở STT 1–13: 88% (còn thiếu 12% ở STT 14–15 để đủ 100%)** | | **100** |

---

## 2. Tổng hợp tỷ lệ đóng góp theo thành viên

| Thành viên | MSSV | Các hạng mục đảm nhận (STT) | Mảng phụ trách chính | Tỷ lệ đã gán (STT 1–13) | Ghi chú cân đối |
|---|---|---|---|---:|---|
| **Nguyễn Quân Bảo** | `23110181` | 1, 2, 3, 5, 7, 8, 9 | Thu thập dữ liệu, Bronze, Silver, Airflow, Trợ lý AI Text-to-SQL, Triển khai VPS, Kiểm thử tự động | **36%** | Nếu bổ sung STT 14–15 (+12%) cho Bảo → **48%** |
| **Nguyễn Hữu Thưởng** | `23110338` | 4, 6, 10, 11, 12, 13 | Khảo sát & nghiệp vụ, Yêu cầu & phân quyền, Định nghĩa chỉ số, Tầng Gold, Ứng dụng Web, Kiểm chứng số liệu | **52%** | Giữ nguyên **52%** (hoặc điều chỉnh lại về 50% / 50%) |
| **Chưa gán (STT 14–15)** | — | 14, 15 | Đang bị khuyết trong bảng gốc (nhảy từ STT 13 sang STT 16) | **12%** | Cần thống nhất gán người phụ trách để tổng tròn **100%** |
| **Cả hai thành viên** | Cả hai | 16, 17 | Thống nhất phạm vi/kiến trúc/mô hình Gold; kiểm thử chấp nhận trước mỗi lần phát hành | — | Phối hợp chung |
| **Tổng cộng** | | **1–17** | | **100%** | |

---

## 3. Mô tả chi tiết công việc theo từng thành viên

### A. Công việc cá nhân

#### 1. Sinh viên Nguyễn Quân Bảo (MSSV: 23110181)

Trong hệ thống, Nguyễn Quân Bảo đảm nhận các hạng mục liên quan đến kỹ thuật thu thập dữ liệu, xử lý luồng dữ liệu tầng thấp và trung gian, điều phối hệ thống, xây dựng trợ lý AI cũng như vận hành triển khai thực tế:

1. **Thu thập dữ liệu đa nguồn (STT 1 — đóng góp 10%):** Xây dựng hoàn chỉnh 9 bộ thu thập dữ liệu cho các nền tảng tuyển dụng gồm ITviec, TopCV, TopDev, VietnamWorks, CareerViet, Vieclam24h, Upzi, VietnamDevs và Devwork dựa trên lớp `BaseCrawler` dùng chung. Hạng mục này giải quyết các bài toán kỹ thuật như xử lý watermark, giới hạn tần suất truy vấn (rate limiting) và cơ chế phân biệt giữa lỗi từ phía nguồn với trường hợp không phát sinh tin tuyển dụng mới (trình bày tại mục 3.2). Kết quả bàn giao bao gồm toàn bộ mã nguồn tại `src/crawlers` cùng hệ thống nhật ký các lần chạy và nhật ký ghi nhận lỗi nguồn.
2. **Thiết kế và cài đặt tầng Bronze (STT 2 — đóng góp 4%):** Thực hiện lưu trữ dữ liệu thô dưới định dạng JSONL nén đi kèm tệp manifest và mã kiểm tra toàn vẹn checksum, đồng thời thiết lập cơ chế lưu trữ trạng thái các lần chạy trong cơ sở dữ liệu SQLite (mục 3.3). Kết quả thu được là mã nguồn tại thư mục `src/storage` (`atomic_writer.py`, `metadata_envelope.py`, `compaction_engine.py`, `state_manager.py`, `entity_registry.py`, …) và hệ thống state store gồm 9 bảng quản lý.
3. **Xây dựng luồng xử lý tầng Silver (STT 3 — đóng góp 8%):** Triển khai quy trình làm sạch và chuẩn hóa các trường thông tin quan trọng bao gồm chức danh, mức lương, địa điểm và kỹ năng; thực hiện khử trùng lặp dữ liệu giữa các nguồn khác nhau; áp dụng kỹ thuật lưu lịch sử biến động SCD Type 2 và xuất dữ liệu dưới định dạng tệp Parquet (mục 2.4 và 3.4). Hạng mục này hoàn thiện mã nguồn tại `src/etl` (`bronze_to_silver.py`, `transformers.py`, `entity_resolver.py`, `entity_lifecycle.py`, `quality_gate.py`, `review_queue.py`, `silver_writer.py`) và tạo ra 9.312 object dữ liệu tầng Silver lưu trữ trên MinIO.
4. **Điều phối luồng dữ liệu với Airflow (STT 5 — đóng góp 3%):** Thiết lập và điều phối các DAG trên Apache Airflow nhằm tự động hóa quy trình vận hành xuyên suốt cả ba tầng dữ liệu (mục 3.6), với kết quả là mã nguồn tại thư mục `dags/` (`dag_daily_job_lakehouse_pipeline.py`, `dag_bronze_compaction.py`, `dag_gold_mart_build.py`, `dag_silver_review_queue.py`) cùng cấu hình lịch chạy cụ thể.
5. **Xây dựng trợ lý AI Text-to-SQL (STT 7 — đóng góp 6%):** Phát triển hệ thống trợ lý ảo có khả năng chuyển đổi ngôn ngữ tự nhiên sang truy vấn SQL, bao gồm việc xây dựng công cụ truy vấn, lớp kiểm soát an toàn câu lệnh, cơ chế lưu vết hoạt động và bộ lọc loại bỏ các nội dung kỹ thuật khỏi câu trả lời cuối cùng gửi đến người dùng (mục 3.8). Kết quả đầu ra là mã nguồn tại `src/agent` (`agent.py`, `tools.py`, `guard.py`, `trace.py`, `sanitize.py`, `service.py`, …) đi kèm bộ kiểm thử riêng cho agent.
6. **Triển khai hệ thống trên máy chủ (STT 8 — đóng góp 3%):** Phụ trách đóng gói bản phát hành (releases/current), cấu hình chạy nền thông qua các dịch vụ systemd (web chính, agent và các dịch vụ phụ trợ) và thiết lập quy trình sao lưu dữ liệu (mục 3.9). Kết quả đạt được là ba dịch vụ vận hành ổn định trên máy chủ cùng các kịch bản sao lưu tự động (`scripts/backup_lakehouse.py`, `scripts/backup_cron.sh`, …).
7. **Kiểm thử tự động (STT 9 — đóng góp 2%):** Xây dựng bộ kiểm thử tự động bao phủ các tầng dữ liệu và các dịch vụ trong hệ thống, bàn giao 33 tệp kiểm thử nằm trong thư mục `tests/` *(lưu ý: tính đến thời điểm hiện tại thư mục `tests/` đã mở rộng lên 40 tệp `test_*.py`, xem mục 6)*.

---

#### 2. Sinh viên Nguyễn Hữu Thưởng (MSSV: 23110338)

Trong hệ thống, Nguyễn Hữu Thưởng đảm nhận các hạng mục liên quan đến khảo sát nguồn dữ liệu, phân tích nghiệp vụ và yêu cầu hệ thống, thiết kế mô hình phân tích và chỉ số tầng Gold, phát triển ứng dụng web khai thác dữ liệu cũng như kiểm chứng số liệu công bố trong báo cáo:

1. **Khảo sát nguồn tuyển dụng và xác định bài toán nghiệp vụ (STT 10 — đóng góp 10%):** Thực hiện khảo sát chi tiết 9 nền tảng tuyển dụng IT tại Việt Nam, phân tích đặc điểm cấu trúc dữ liệu dị thể giữa các sàn (lương, cấp bậc, địa điểm, kỹ năng, định dạng đăng tin) và xác định bài toán nghiệp vụ cùng nhóm đối tượng sử dụng hệ thống (trình bày tại mục 1.1 và 1.2). Kết quả bàn giao là Bảng 1.1 cùng toàn bộ nội dung phân tích tại mục 1.1 và 1.2.
2. **Xác định yêu cầu chức năng, câu hỏi nghiệp vụ và phân quyền truy cập (STT 11 — đóng góp 10%):** Xây dựng danh mục yêu cầu chức năng của hệ thống, tổng hợp bộ câu hỏi nghiệp vụ cốt lõi cần trả lời và thiết kế ma trận phân quyền truy cập giữa các vai trò (trình bày tại mục 2.1 và 2.9). Kết quả bàn giao gồm Bảng 1.2, Bảng 2.1 và Bảng 2.7 *(cần đối chiếu lại số bảng trong `BAO_CAO.docx`, xem mục 6)*.
3. **Định nghĩa chỉ số và quy tắc tính toán (STT 12 — đóng góp 12%):** Xây dựng hệ thống định nghĩa chỉ số và quy tắc tính toán nhất quán cho các đại lượng trọng tâm gồm số lượng tin tuyển dụng, mức lương công bố (chọn mẫu, lọc ngoại lai và tổng hợp), phân bố kỹ năng và độ tươi dữ liệu (trình bày tại mục 2.7). Kết quả bàn giao bao gồm Bảng 2.5 và Hình 2.7 *(quy trình chọn mẫu và tổng hợp mức lương công bố)*.
4. **Thiết kế và cài đặt luồng nạp tầng Gold (STT 4 — đóng góp 8%):** Thiết kế mô hình dữ liệu phân tích tầng Gold gồm 13 bảng và 11 semantic view; xây dựng bộ 33 quy tắc kiểm tra chất lượng dữ liệu (mức chặn và mức cảnh báo); cài đặt cơ chế quản lý release và chuyển đổi phiên bản phục vụ nguyên tử (trình bày tại mục 2.5–2.8 và 3.5). Kết quả bàn giao gồm tệp DDL (`src/gold/ddl.sql`, `src/gold/semantic_views.sql`), mã nguồn nạp tầng Gold tại `src/gold` (`load_dimensions.py`, `load_dim_job.py`, `load_facts.py`, `load_aggregates.py`, `data_quality.py`, `release_controller.py`, `pipeline.py`) và kết quả đạt 33/33 quy tắc kiểm tra chất lượng trên release đang phục vụ.
5. **Xây dựng ứng dụng Web khai thác dữ liệu (STT 6 — đóng góp 6%):** Phát triển lớp Web API gồm 16 endpoint (13 endpoint web và 3 endpoint chuyển tiếp trợ lý AI) trên FastAPI kết nối tầng Gold và giao diện người dùng React/TypeScript gồm 7 màn hình nghiệp vụ (Tổng quan, Tin tuyển dụng, Kỹ năng, Doanh nghiệp, Xu hướng, Trạng thái dữ liệu và Trợ lý AI — trình bày tại mục 3.7). Kết quả bàn giao là toàn bộ mã nguồn ứng dụng tại `apps/gold-web`.
6. **Kiểm chứng số liệu báo cáo so với tầng Gold (STT 13 — đóng góp 6%):** Thực hiện đối chiếu, kiểm chứng các số liệu định lượng công bố trong báo cáo với kết quả truy vấn trực tiếp trên cơ sở dữ liệu tầng Gold (trình bày tại mục 4.1). Kết quả bàn giao là Bảng 4.1 tổng hợp kết quả định lượng đã đối chiếu *(xem thêm mục 6 về số thứ tự bảng)*.

---

### B. Công việc chung của nhóm

1. **Thống nhất phạm vi đề tài, kiến trúc tổng thể và mô hình dữ liệu Gold (STT 16 — cả hai thành viên):** Cùng thảo luận và chốt phạm vi nghiên cứu, kiến trúc Medallion ba tầng (Bronze → Silver → Gold) kết hợp lớp phục vụ Web & AI, cũng như ranh giới bảng chiều và bảng fact của tầng Gold để đảm bảo tính đồng bộ giữa luồng ETL và lớp khai thác (mục 2.2, 2.5, 2.6). Kết quả bàn giao gồm Hình 2.1, Hình 2.5 và Hình 2.6.
2. **Kiểm thử chấp nhận trên hệ thống đang chạy (STT 17 — cả hai thành viên):** Thực hiện kiểm thử chấp nhận đầu-cuối (end-to-end) trên hệ thống đang vận hành trước mỗi lần công bố phiên bản dữ liệu (release) mới, xác nhận sự nhất quán giữa dữ liệu Gold, giao diện web và câu trả lời của trợ lý AI. Kết quả bàn giao gồm biên bản/kết quả kiểm thử và bảng kiểm nghiệm thu.

---

## 4. Kế hoạch và lộ trình triển khai toàn diện theo giai đoạn

Để đảm bảo hai thành viên làm việc song song ít bị nghẽn chéo, toàn bộ 17 hạng mục được tổ chức thành **5 giai đoạn liên tiếp**:

| Giai đoạn | Mục tiêu chính | Công việc Nguyễn Quân Bảo | Công việc Nguyễn Hữu Thưởng | Công việc chung | Mốc nghiệm thu giai đoạn |
|---|---|---|---|---|---|
| **GĐ 1: Khởi tạo & Phân tích nghiệp vụ** | Chốt nguồn dữ liệu, bài toán nghiệp vụ, yêu cầu và kiến trúc tổng thể | Nghiên cứu cấu trúc kỹ thuật 9 sàn, cơ chế chống bot/rate limit | **STT 10** (khảo sát 9 nguồn, bài toán nghiệp vụ), **STT 11** (yêu cầu chức năng, câu hỏi nghiệp vụ, phân quyền) | **STT 16** (chốt phạm vi, kiến trúc 3 tầng, mô hình Gold) | Bộ tài liệu Chương 1–2 (Bảng 1.1, 1.2, 2.1; Hình 2.1, 2.5, 2.6) được chốt |
| **GĐ 2: Đường ống dữ liệu Bronze – Silver – Airflow** | Thu thập tự động, lưu trữ bất biến, chuẩn hóa và khử trùng lặp | **STT 1** (9 crawler), **STT 2** (Bronze + SQLite 9 bảng), **STT 3** (Silver ETL + SCD Type 2 + Parquet), **STT 5** (4 DAG Airflow) | **STT 12** (định nghĩa bộ chỉ số, quy tắc lương/kỹ năng/độ tươi để thống nhất đầu vào cho Gold) | Thống nhất hợp đồng dữ liệu (data contract) giữa Silver và Gold | Có dữ liệu Silver chuẩn hóa trên MinIO; Airflow chạy đúng lịch |
| **GĐ 3: Tầng phân tích Gold & Cổng chất lượng** | Xây dựng kho phân tích Star/Constellation và cơ chế công bố an toàn | Hỗ trợ đọc phiên bản Silver release và cấu hình tích hợp DAG nạp Gold | **STT 4** (13 bảng, 11 view Gold, 33 quy tắc kiểm tra chất lượng, cơ chế chuyển release) | Rà soát kết quả 33/33 quy tắc chất lượng trên dữ liệu thật | Release Gold đầu tiên đạt 33/33 quy tắc và phục vụ ổn định trên PostgreSQL |
| **GĐ 4: Lớp khai thác Web, Trợ lý AI & Triển khai** | Cung cấp giao diện trực quan, hỏi đáp ngôn ngữ tự nhiên và vận hành VPS | **STT 7** (Trợ lý AI Text-to-SQL), **STT 8** (đóng gói release, systemd, backup VPS), **STT 9** (bộ kiểm thử tự động `tests/`) | **STT 6** (Web API 16 endpoint + giao diện 7 màn hình `apps/gold-web`) | Tích hợp luồng trình duyệt → Web API → Agent → Gold DB | 3 dịch vụ chạy ổn định trên VPS; test suite xanh; truy vấn web & AI khớp Gold |
| **GĐ 5: Kiểm chứng, Hoàn thiện & Bảo vệ** | Chốt số liệu báo cáo, hoàn thiện tồn đọng cuối kỳ và tổng duyệt bảo vệ | Hỗ trợ truy vấn đối chứng; thực hiện gói hoàn thiện kỹ thuật (`A1–A5` trong `phan-cong-cong-viec-2026-12.md`) | **STT 13** (kiểm chứng số liệu báo cáo với Gold); thực hiện gói báo cáo/BI/slide (`B1–B5` trong `phan-cong-cong-viec-2026-12.md`) | **STT 17** (kiểm thử chấp nhận trước công bố release) + tổng duyệt demo | Số liệu báo cáo khớp 100% Gold; bản Word, PDF, slide và demo offline sẵn sàng |

---

## 5. Ma trận đầu ra và tiêu chí nghiệm thu

| STT | Phụ trách | Đường dẫn / Vị trí trong dự án | Tiêu chí nghiệm thu cụ thể |
|---:|---|---|---|
| 1 | Bảo | `src/crawlers/` | Đủ 9 crawler kế thừa `BaseCrawler`, có log chạy & phân biệt rõ `empty` vs `error` |
| 2 | Bảo | `src/storage/` | Ghi Bronze JSONL.gz + manifest + SHA-256 nguyên tử; SQLite đủ 9 bảng trạng thái |
| 3 | Bảo | `src/etl/` | Pipeline Bronze → Silver chạy thông suốt, áp dụng SCD Type 2, ghi Parquet lên MinIO |
| 4 | Thưởng | `src/gold/` | Khởi tạo đủ 13 bảng + 11 view; 33/33 quy tắc chất lượng đạt; chuyển release không gián đoạn |
| 5 | Bảo | `dags/` | 4 DAG Airflow hợp lệ cú pháp/contract, lên lịch tự động cho Bronze → Silver → Gold |
| 6 | Thưởng | `apps/gold-web/` | Đủ 16 endpoint (13 web + 3 agent) và 7 màn hình nghiệp vụ hiển thị khớp Gold |
| 7 | Bảo | `src/agent/`, `tests/test_agent_*.py` | Chỉ cho phép SQL an toàn (read-only), có trace đầy đủ, không lộ chi tiết kỹ thuật ra UI |
| 8 | Bảo | `apps/gold-web/deploy/`, `scripts/backup_*.py` | 3 dịch vụ systemd chạy ổn định trên VPS, có kịch bản sao lưu định kỳ |
| 9 | Bảo | `tests/` | Bộ kiểm thử tự động chạy pass, bao phủ crawlers, Bronze, Silver, Gold, Airflow, Agent |
| 10 | Thưởng | `docs/BAO_CAO.docx` (Mục 1.1–1.2) | Hoàn thiện Bảng 1.1 và phân tích đặc điểm 9 nguồn, bài toán nghiệp vụ |
| 11 | Thưởng | `docs/BAO_CAO.docx` (Mục 2.1, 2.9) | Đủ yêu cầu chức năng, bộ câu hỏi nghiệp vụ và ma trận phân quyền |
| 12 | Thưởng | `docs/BAO_CAO.docx` (Mục 2.7) | Rõ công thức tính số tin, quy tắc lương công bố (Hình 2.7), kỹ năng, độ tươi dữ liệu |
| 13 | Thưởng | `docs/BAO_CAO.docx` (Mục 4.1) | Mọi số liệu công bố đối chiếu khớp với truy vấn trực tiếp trên Gold release hiện hành |
| 16 | Cả hai | `docs/BAO_CAO.docx` (Mục 2.2, 2.5, 2.6) | Thống nhất Hình 2.1, Hình 2.5, Hình 2.6 giữa thiết kế và mã nguồn thực tế |
| 17 | Cả hai | Hệ thống VPS + `docs/web/acceptance.md` | Có bảng kiểm & bằng chứng kiểm thử chấp nhận trước mỗi lần phát hành release |

---

## 6. Ghi chú cần rà soát trước khi đưa vào `BAO_CAO.docx`

Khi đối chiếu nội dung phân công gốc với mã nguồn và tệp `docs/BAO_CAO.docx` hiện tại, có **4 điểm cần hai thành viên thống nhất chốt lại** để tránh lệch số liệu trước hội đồng:

1. **Khuyết STT 14 và 15 (thiếu 12% để đủ 100%):** Tổng tỷ lệ từ STT 1 đến 13 hiện là **88%** (Bảo `36%` + Thưởng `52%`), sau đó số thứ tự nhảy thẳng từ `13` sang `16`. Cần điền lại đúng 2 dòng STT `14` và `15` (tổng `12%`) hoặc cân đối lại tỷ lệ từng dòng sao cho tổng cộng thực tế bằng đúng **100%**.
2. **Số tệp kiểm thử ở STT 9 (`33` vs `40`):** Thư mục `tests/` hiện đang có **40 tệp** `test_*.py` (chưa tính 3 tệp trong `apps/gold-web/tests/`). Nên cập nhật lại thành `40 tệp kiểm thử` (hoặc ghi rõ thời điểm chụp số liệu) để khớp với mã nguồn nộp kèm.
3. **Số object Silver ở STT 3 (`9.312 object`):** Trong tài liệu kiểm toán `docs/audit-4-tang-2026-11-24.md` ghi nhận bucket `silver` có `5.659 object`. Nếu `9.312` là số đo mới hơn trên MinIO VPS thì cần giữ kèm ngày đo; nếu là số bản ghi thay vì số object thì cần chỉnh lại đơn vị cho chính xác.
4. **Tham chiếu số thứ tự bảng ở STT 11, 12, 13:** Trong `DANH MỤC BẢNG` của `docs/BAO_CAO.docx` hiện chỉ đánh số từ `Bảng 1.1–1.2`, `Bảng 2.1–2.4`, `Bảng 3.1–3.7` (chưa thấy `Bảng 2.5`, `Bảng 2.7`, `Bảng 4.1`). Cần đồng bộ lại số hiệu bảng giữa Bảng phân công và `docs/BAO_CAO.docx` trước khi xuất bản PDF cuối cùng.
