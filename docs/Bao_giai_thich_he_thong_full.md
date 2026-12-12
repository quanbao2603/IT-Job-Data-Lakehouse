# Giải thích hệ thống — dành cho Nguyễn Quân Bảo (23110181)

> **Mục đích tài liệu:** đọc xong hiểu *toàn bộ* hệ thống đang vận hành thế nào — không chỉ phần mình làm, mà cả phần Thưởng làm, và chỗ hai người chạm nhau. Viết để trả lời được câu hỏi của hội đồng mà không cần mở máy.
>
> **Số liệu trong tài liệu này đo trực tiếp từ hệ thống đang chạy ngày 12/12/2026**, không phải số ước lượng hay số chép lại từ báo cáo cũ. Chỗ nào chưa đo được thì ghi rõ là chưa đo.

---

## 0. Đọc nhanh trong 3 phút

Hệ thống là một **nhà máy dữ liệu** gồm 5 chặng. Mỗi chặng có một câu hỏi riêng:

| Chặng | Câu hỏi chặng đó trả lời | Sản phẩm để lại |
|---|---|---|
| **Nguồn** | Thị trường đang nói gì? | 9 trang web tuyển dụng IT |
| **Bronze** | Lúc 2 giờ sáng hôm đó, trang web *thật sự* trả về cái gì? | Tệp JSONL.gz + manifest + checksum |
| **Silver** | Trong đám thô đó, cái nào là **cùng một tin**? Cái nào đã sạch? | Parquet + sổ entity (SCD Type 2) |
| **Gold** | Trả lời câu hỏi nghiệp vụ bằng SQL trong bao lâu? | 13 bảng + 11 view PostgreSQL |
| **Web / AI** | Người không biết SQL hỏi được không? | 7 màn hình + trợ lý tiếng Việt |

Câu thần chú của kiến trúc Medallion: **mỗi tầng chỉ tin tầng dưới, và tầng dưới không bao giờ bị sửa**. Bronze là bằng chứng; Silver là sự thật đã làm sạch; Gold là sự thật đã trả lời được câu hỏi.

---

## 1. Hệ thống này là gì, phục vụ ai

**Đề tài:** xây dựng lakehouse thu thập, chuẩn hoá và phân tích thị trường lao động IT Việt Nam.

**Bài toán thật:** thông tin tuyển dụng IT nằm rải trên 9 sàn, mỗi sàn một kiểu: sàn ghi lương bằng chữ ("Thoả thuận", "18-32 triệu", "Up to 2000 USD"), sàn ghi cấp bậc trong tiêu đề, sàn không có trường công ty, sàn ghim tin trả phí lên đầu trang. Không ai trả lời được câu "kỹ năng nào đang lên giá" bằng tay, vì phải mở 9 trang, đọc vài nghìn tin, rồi tự cộng.

**Hệ thống trả lời 5 nhóm câu hỏi:**

1. Thị trường có bao nhiêu tin, mức lương trung vị bao nhiêu?
2. Kỹ năng nào được hỏi nhiều nhất, kỹ năng nào đi cặp với nhau?
3. Công ty nào đang tuyển nhiều, tuyển cho vị trí gì?
4. Xu hướng theo tuần/tháng đang tăng hay giảm?
5. Dữ liệu này có đáng tin không — cập nhật lúc nào, thiếu gì?

**Người dùng:** sinh viên IT chọn hướng học, người tìm việc so sánh lương, giảng viên nhìn xu hướng ngành. Họ **không** biết SQL, và đó là lý do có trợ lý AI.

---

## 2. Một tin tuyển dụng đi từ nguồn đến màn hình

Đây là sơ đồ phải thuộc. Kể được sơ đồ này là kể được cả đồ án.

```
  [1] 9 SÀN TUYỂN DỤNG
      ITviec · TopCV · TopDev · VietnamWorks · CareerViet
      Vieclam24h · Upzi · VietnamDevs · Devwork
                  │  HTTP + cookie, chờ 15–19 giây mỗi tin
                  ▼
  [2] BaseCrawler  (src/crawlers/base_crawler.py)
      · kiểm watermark: đã cào tin này chưa?
      · bọc MetadataEnvelope: nguồn, giờ cào, run_id, mã tin gốc
      · ghi lô 20 tin  → bị chặn giữa đường vẫn giữ phần đã cào
                  │
                  ▼
  [3] BRONZE  (MinIO: s3://bronze/<nguồn>/ingest_year=/month=/day=/)
      · JSONL.gz — nguyên văn những gì sàn trả về
      · manifest trong SQLite: object_key, số bản ghi, SHA-256
      · BẤT BIẾN: không sửa, không xoá, không ghi đè
                  │
                  ▼
  [4] SILVER  (src/etl/ → MinIO: s3://silver/)
      · canonicalize: lương → số, địa điểm → tỉnh, chức danh → chuẩn
      · entity resolver: 3 tin "Java Dev" ở 3 sàn = 1 entity?
      · SCD Type 2: entity đổi lương thì ghi phiên bản mới, giữ lịch sử
      · quality gate: quan sát nào không qua thì vào review queue
                  │
                  ▼
  [5] GOLD  (PostgreSQL schema `gold`)
      · 13 bảng (5 chiều + 7 fact + job_detail) và 11 view
      · 33 quy tắc kiểm tra chất lượng, chặn nếu sai
      · release controller: build bản mới → kiểm → chuyển con trỏ nguyên tử
                  │
        ┌─────────┴─────────┐
        ▼                   ▼
  [6] WEB :8010        [7] TRỢ LÝ AI :8021
      16 endpoint            5 bước: hiểu câu hỏi → SQL
      7 màn hình             → kiểm an toàn → chạy → diễn giải
      đọc bằng gold_reader   cùng quyền read-only
```

**Điểm phải nhấn khi bảo vệ:** dữ liệu **không** đi tắt. Web không đọc Bronze, AI không đọc Silver. Chỉ Gold được phục vụ, và chỉ qua tài khoản `gold_reader` chỉ có quyền `SELECT`.

---

## 3. Năm tầng, mỗi tầng một trách nhiệm

| Tầng | Nhận vào | Làm gì | Trả ra | Nếu tầng này hỏng |
|---|---|---|---|---|
| Bronze | HTML/JSON thô + cookie | Bọc envelope, nén, băm, ghi manifest | Object JSONL.gz | Mất dữ liệu đêm đó; không tái tạo được vì web đã đổi |
| Silver | Object Bronze | Chuẩn hoá, gộp entity, SCD2 | Parquet + sổ entity | Gold không có gì để nạp |
| Gold | Silver release | Dựng star schema, 33 DQ | Release + con trỏ active | Web không đọc được, hoặc đọc dữ liệu sai |
| Web | Gold release | Truy vấn, phân trang, lọc | JSON cho React | Người dùng thấy trang trắng |
| AI | Câu hỏi tiếng Việt | Sinh SQL, kiểm, chạy | Câu trả lời + bảng | Trả lời sai — nguy hiểm hơn im lặng |

**Vì sao không gộp tầng cho nhanh?** Vì mỗi tầng hỏng theo kiểu khác nhau và cần sửa theo kiểu khác nhau:

- Sàn đổi HTML → chỉ sửa crawler, Silver/Gold không đụng.
- Gộp entity sai → sửa resolver, chạy lại Silver từ Bronze, **không phải cào lại** (đây là giá trị lớn nhất của Bronze bất biến).
- Một quy tắc DQ sai → sửa Gold, phát hành release mới, không đụng dữ liệu thô.

Đây chính là câu trả lời cho "tại sao phải làm 3 tầng chứ không phải 1".

---

## 4. Tầng nguồn — 9 sàn và cái khó của từng sàn

| Sàn | Khó ở đâu | Cách xử lý trong hệ thống |
|---|---|---|
| **ITviec** | HTML phân trang, có trang chi tiết riêng | Crawler riêng, cửa sổ quét 2 trang cho incremental |
| **TopCV** | Cloudflare chặn sau ~14 trang chi tiết; cookie hết hạn nhanh | Chờ **15–19 giây/tin**, phát hiện 403 → mở circuit breaker 900 giây, ghi lô để giữ phần đã cào |
| **TopDev** | Danh sách trả về JSON nhúng trong HTML | Bóc JSON, không parse DOM |
| **VietnamWorks** | Nhiều tin không ghi lương | Để `NULL`, không suy diễn |
| **CareerViet** | Chức danh hay dính cấp bậc | `classify_job_level` tách "Senior Java" → level + title |
| **Vieclam24h** | WAF chặn theo IP, phải quét dần nhiều lượt | `vieclam24h_sweep.py` chia 18 trang × 6 lượt, cách nhau 120 giây |
| **Upzi** | Trang đầu có tin "tài trợ" không theo thứ tự thời gian | Test riêng `test_upzi_curated_first_page` |
| **VietnamDevs** | Tin đăng lại nhiều, trùng nội dung | Dựa vào mã tin gốc + resolver |
| **Devwork** | **Ghim tin trả phí lên đầu**, nên trang 1 toàn tin cũ; **không có entity công ty** | Incremental phải quét hết cửa sổ rồi mới kết luận "không có tin mới"; công ty để `UNKNOWN` |

**Con số thật (12/12/2026):** 9 crawler, Bronze có **305 object / 27.582 bản ghi / 28,6 MB**.

---

## 5. Bronze — bằng chứng không sửa được

### 5.1 Một bản ghi Bronze chứa gì

Không lưu "tin tuyển dụng". Lưu **sự kiện quan sát**: "nguồn X, lúc Y, run Z, trả về đúng khối dữ liệu này".

```
MetadataEnvelope
├── source          : "topcv"
├── run_id          : "topcv_incremental_20261212_020000_ab12"
├── observed_at     : "2026-12-12T02:00:03Z"
├── source_job_id   : mã tin bên sàn (dùng để chống trùng)
└── raw_payload     : nguyên văn JSON/HTML đã bóc
```

Vì sao phải có envelope: cùng một tin được cào 5 đêm liền là **5 sự kiện**, không phải 1 tin bị ghi đè. Nhờ vậy mới biết "tin này còn sống hay đã biến mất" — đó là nguồn của mọi phân tích độ tươi.

### 5.2 Ghi nguyên tử

`src/storage/atomic_writer.py` ghi ra tệp tạm, tính SHA-256 của **tệp .gz**, đẩy lên MinIO, rồi mới ghi manifest vào SQLite. Sai ở bước nào thì không có manifest, tức là Silver không thấy object — nghĩa là **không có bản ghi nửa vời**.

Manifest (`ingestion_objects`) gồm: `object_key`, `records_count`, `file_size_bytes`, `checksum_sha256`, `run_id`, `committed_at`.

### 5.3 Ba trạng thái phải phân biệt

| Trạng thái | Nghĩa | Hành động |
|---|---|---|
| `SUCCESS` + có bản ghi | Cào được tin mới | Bình thường |
| `SUCCESS` + 0 bản ghi | Sàn không có tin mới **thật** | Không phải lỗi, không báo động |
| `FAILED` | Sàn chặn/đổi HTML/mạng hỏng | Cảnh báo, không giả vờ thành công |

Đây là chỗ dễ tự lừa mình nhất. Devwork từng báo `SUCCESS` **6 đêm liền** với 0 bản ghi, vì trang 1 toàn tin ghim cũ nên crawler tưởng "hết tin mới". Thực ra tin mới nằm ở trang 2.

### 5.4 Bài học đắt nhất của đồ án (nên kể)

Lỗi 1: cào bị chặn ở tin 15 thì **mất cả 14 tin đã cào**, vì hệ thống chỉ ghi một lần sau khi cào xong. Sửa: ghi theo lô 20 tin.

Lỗi 2 (do bản vá lỗi 1 gây ra): mọi lô dùng chung `run_id`, mà tên tệp lại sinh từ `run_id` → **lô sau ghi đè lô trước**. Đêm đó run báo 204 bản ghi, Bronze chỉ còn 44.

Bài học: **phải đối chiếu `records_ingested` với `SUM(records_count)` theo từng nguồn**, không tin chữ `SUCCESS`. Và test phải mô phỏng đúng cách writer sinh tên tệp, nếu không test sẽ pass mà che mất lỗi.

### 5.5 Tự kiểm chứng

```bash
cd /home/womcloud/IT-Job-Data-Lakehouse
lakehouse_env/bin/python -c "
import sqlite3; c=sqlite3.connect('data/state_store.db')
print(c.execute('select count(*), sum(records_count) from ingestion_objects').fetchone())"
```

---

## 6. Silver — nơi dữ liệu bẩn trở thành dữ liệu dùng được

### 6.1 Bốn việc, theo đúng thứ tự

**(1) Chuẩn hoá từng trường** — `src/etl/transformers.py`

| Trường | Ví dụ thô | Kết quả |
|---|---|---|
| Lương | "18-32 triệu", "Up to 2000 USD", "Thoả thuận" | `18000000–32000000`, hoặc `NULL` |
| Địa điểm | "Hà Nội", "HN", "Quận Cầu Giấy, Hà Nội" | `Hà Nội` |
| Cấp bậc | "Senior Java Developer" | `level=Senior`, `title=Java Developer` |
| Kỹ năng | "Java, Spring Boot, MySQL" | `[Java, Spring Boot, MySQL]` |
| Công ty | "CÔNG TY TNHH ABC (ABC JSC)" | `ABC` |
| Chức danh | "  lập trình viên   java  " | `Lập trình viên Java` |

Nguyên tắc: **không bịa**. "Thoả thuận" là `NULL`, không phải 0 đồng. Ghi `0` sẽ kéo trung vị xuống sai.

**(2) Gộp entity** — `src/etl/entity_resolver.py`

Câu hỏi: tin "Java Developer – 20 triệu" trên ITviec và tin "Tuyển Java Dev, 20tr" trên TopCV có phải cùng một việc làm thật không?

Cách chấm điểm: so chức danh đã chuẩn hoá + công ty + mức lương chồng lấn + cấp bậc + địa điểm. Vượt ngưỡng → gộp; dưới ngưỡng → tạo entity mới; **nghi ngờ → đẩy vào review queue cho người quyết**.

Hai quy tắc bắt buộc:
- **Từ chối gộp (REJECT) không được tạo entity mới.** Nếu tạo, mỗi lần chạy lại cohort lại phình thêm — đã từng xảy ra: 4.853 → 4.997 → 5.017 dù không có tin mới.
- **Mỗi entity mới phải bind `source_job_id`.** Nếu không, replay lại sinh entity mới cho cùng một tin.

**(3) SCD Type 2** — `src/etl/entity_lifecycle.py`

Entity không bị ghi đè. Tin tăng lương từ 20 → 25 triệu thì `dim_job` có **hai dòng**: phiên bản cũ `valid_to_release` đóng lại, phiên bản mới `is_current = true`. Nhờ vậy trả lời được "lương vị trí này biến động thế nào", không chỉ "hiện tại bao nhiêu".

Đây là lý do `dim_job` có 24.900 dòng nhưng chỉ **5.709 dòng đang hiệu lực** — 19.191 dòng là lịch sử. Ai hỏi "sao 24.900 mà dashboard báo 5.384" thì đây là câu trả lời: 24.900 là *số phiên bản*, 5.709 là *entity hiện hành*, 5.384 là *tin trong cửa sổ snapshot hôm nay*.

**(4) Cổng chất lượng + review queue** — `quality_gate.py`, `review_queue.py`

Quan sát thiếu trường bắt buộc, entity xung đột, link nghi ngờ → không vào Silver chính thức, mà vào hàng chờ. Có script `triage_review_queue.py` và DAG chạy 06:15 hằng ngày để dọn hàng chờ.

### 6.2 Sản phẩm

Parquet trên MinIO + sổ entity trong SQLite (`entity_registry`, `source_job_registry`, `silver_entity_links`, `silver_observation_registry`, `silver_review_decisions`).

**Con số thật (12/12/2026):** entity 5.384 · link nguồn 18.278 · observation 18.278 · source job 5.899.

---

## 7. Gold — nơi dữ liệu trở thành câu trả lời

### 7.1 Mô hình hình sao

**5 bảng chiều:** `dim_job` (SCD2), `dim_company`, `dim_skill`, `dim_platform`, `dim_date`
**7 bảng fact:** `fact_job_daily_snapshot`, `fact_job_skill_daily`, `fact_skill_pair_daily`, `fact_job_platform_daily`, `fact_job_market_daily`, `fact_company_hiring_daily`, `fact_job_change_event`
**Bảng phụ:** `job_detail` (mô tả, yêu cầu, phúc lợi, hạn nộp, URL gốc)
**11 view:** `v_job_snapshot`, `v_job_skill`, `v_job_platform`, `v_company_hiring`, `v_market_daily`, `v_dim_job_current`, `v_skill_pair`, `v_change_event`, `v_job_source_url`, `v_daily_coverage`, `v_active_release`

Vì sao vừa bảng vừa view: bảng giữ **sự thật theo ngày** (append-only, không sửa), view giữ **cách đọc dễ** (lọc release đang phục vụ, gộp sẵn). Web chỉ đọc view để không phải lặp logic lọc.

### 7.2 33 quy tắc chất lượng

Mỗi quy tắc có mã, mức độ (`BLOCK` chặn phát hành / `WARN` chỉ cảnh báo), giá trị kỳ vọng và giá trị thực tế. Ví dụ:

- Tin trong `dim_job` phải có `company_key` (hoặc `UNKNOWN` có kiểm soát)
- Snapshot hôm nay không được giảm quá X% so với hôm qua
- `fact_job_skill_daily` không được trỏ tới `job_key` không tồn tại
- Parquet entity và SQLite registry phải khớp (DQ-24)

**33/33 đạt** trên release đang phục vụ.

### 7.3 Release controller — chuyển bản không gián đoạn

`src/gold/release_controller.py`:

1. Build toàn bộ bảng vào **schema tạm** gắn với `gold_release_id` mới
2. Chạy 33 DQ trên bản mới
3. Có `BLOCK` fail → **không phát hành**, giữ bản cũ đang chạy
4. Đạt hết → cập nhật `gold_control.active_release` (một dòng), thời gian chuyển tính bằng mili giây

Nhờ vậy: nếu bản mới sai, người dùng **không thấy gì cả** — vẫn là bản cũ tốt. Đây là điểm mạnh nên nhấn: "chúng em không bao giờ để dữ liệu lỗi lên màn hình".

### 7.4 Con số Gold thật (12/12/2026)

| Đối tượng | Số lượng |
|---|---|
| Release đang phục vụ | `gold_20261212_silver_release_manual_vsl_sweep_20261211` |
| Snapshot | 2026-12-12, chuyển lúc 05:01 |
| `dim_job` (gồm lịch sử SCD2) | 24.900 dòng / **5.709 đang hiệu lực** |
| `dim_company` | 3.840 |
| `dim_skill` | 132 |
| `dim_platform` | 10 |
| `job_detail` | 107.367 |
| `fact_job_daily_snapshot` | 206.993 dòng / **20 ngày** (19/11 → 12/12) |
| `fact_job_skill_daily` | 413.654 |
| `fact_skill_pair_daily` | 222.636 |
| DQ | **33/33 đạt** |
| Tin trên snapshot mới nhất | **5.384** |
| Công ty trên snapshot mới nhất | 2.506 |
| Trung vị lương | 18.500.000 đ |

---

## 8. Web — 16 endpoint, 7 màn hình

### 8.1 Kiến trúc

```
Trình duyệt (React + TypeScript, 7 màn)
        │  gọi /api/*
        ▼
FastAPI :8010  (apps/gold-web/server)
        │  SQL qua psycopg2, user gold_reader, READ ONLY
        ▼
PostgreSQL schema gold (view là chính)
```

**Web service :8010 — 13 endpoint:** 11 endpoint nghiệp vụ (`/api/dashboard`, `/api/jobs`, `/api/jobs/{id}`, `/api/skills`, `/api/companies`, `/api/companies/{key}/profile`, `/api/trends`, `/api/quality`, `/api/filters`, `/api/health`, `/api/ready`) + 2 endpoint chuyển tiếp trợ lý (`/api/assistant/ask`, `/api/assistant/status`)

**Agent service :8021 — 3 endpoint:** `/ask`, `/health`, `/ready`

**Tổng: 16 endpoint.**

**7 màn hình:** Tổng quan · Tin tuyển dụng · Kỹ năng · Doanh nghiệp · Xu hướng · Trạng thái dữ liệu · Trợ lý AI

### 8.2 Nguyên tắc bảo vệ

- Tài khoản `gold_reader` **chỉ có SELECT**. Web không thể sửa dữ liệu, kể cả khi có lỗi code.
- Mọi phản hồi kèm `snapshot_date` và `gold_release_id` → người dùng luôn biết mình đang xem dữ liệu ngày nào.
- Truy vấn nặng phải pre-aggregate. Bài học: bản đầu dùng `NOT EXISTS` trên view khiến trang Tổng quan quá 4 giây và trả 503; sửa bằng join đã gộp sẵn + `--limit-concurrency 48`.

### 8.3 Vì sao số trên web khác số trong bảng

Dashboard đọc `v_job_snapshot` của **một ngày** (5.384), còn `dim_job` là **toàn bộ lịch sử phiên bản** (24.900). Hai con số đúng cả hai, chỉ trả lời hai câu hỏi khác nhau. Phải nói rõ chỗ này trước khi hội đồng hỏi.

---

## 9. Trợ lý AI — 5 bước và 4 chỗ dễ sai

### 9.1 Luồng

```
Câu hỏi tiếng Việt
   │
   ├─[1] Phân loại: chào hỏi / câu hỏi dữ liệu / ngoài phạm vi
   │        (chào hỏi thì trả lời luôn, KHÔNG gọi model, KHÔNG sinh SQL)
   ├─[2] Sinh SQL từ schema đã mô tả sẵn (src/agent/schema.py)
   ├─[3] Kiểm an toàn (src/agent/guard.py): chỉ SELECT, chặn DDL/DML,
   │        chặn đọc bảng hệ thống, chặn nhiều câu lệnh
   ├─[4] Chạy với quyền read-only + giới hạn thời gian + giới hạn số dòng
   └─[5] Diễn giải kết quả thành tiếng Việt, và sanitize bỏ SQL/lỗi kỹ thuật
```

### 9.2 Bốn chỗ dễ sai (nên kể vì thể hiện chiều sâu)

1. **Trả lời "đang mở" là bịa.** Hệ thống không biết tin nào còn tuyển — chỉ biết tin còn xuất hiện trên sàn trong cửa sổ quan sát. Prompt cấm, và có `sanitize.py` lọc bỏ câu khẳng định sai.
2. **Chào hỏi mà đi sinh SQL** thì chậm và dễ lỗi. Phải có nhánh hội thoại riêng, trả lời tức thì.
3. **Để lộ SQL/lỗi kỹ thuật** làm người dùng mất niềm tin. `sanitize.py` bỏ phần kỹ thuật khỏi câu trả lời, nhưng vẫn giữ trong `trace.py` để tra cứu.
4. **Không có trace thì không sửa được.** Mỗi lượt hỏi lưu lại câu hỏi, SQL, thời gian, số dòng, lỗi — đó là cách duy nhất biết vì sao AI trả lời sai.

### 9.3 Ranh giới trách nhiệm

Agent **không** tự tính số. Nó chỉ hỏi Gold. Nếu Gold sai thì AI sai theo — nên DQ phải chạy trước khi phát hành, không phải sau.

---

## 10. Vận hành — cái gì chạy lúc mấy giờ

### 10.1 Airflow (4 DAG)

| Giờ | DAG | Việc |
|---|---|---|
| 02:00 | `daily_nine_platform_bronze_incremental` | Cào 9 sàn → Bronze → Silver |
| 03:30 | `bronze_compaction_daily` | Gộp tệp Bronze nhỏ (cửa sổ 14 ngày, ngưỡng 2 tệp) |
| 05:00 | `daily_gold_mart_build` | Nạp Gold + 33 DQ + chuyển release |
| 06:15 | `silver_review_queue_daily` | Dọn hàng chờ gộp entity |

**Nguyên tắc quan trọng:** một nguồn lỗi **không** được làm hỏng cả đêm. Audit gate trả `PARTIAL`, DAG kết thúc `SUCCESS_WITH_FAILURES` và phát cảnh báo. Đã có đêm TopCV bị chặn mà 8 nguồn còn lại vẫn vào dữ liệu bình thường.

### 10.2 Cron ngoài Airflow

| Giờ | Việc |
|---|---|
| Mỗi 60 phút | `vieclam24h_cron.sh` — quét dần vì WAF chặn |
| 01:30 | `dag_watchdog_cron.sh` — DAG có chạy không |
| 04:00 | `health_cron.sh` → `scripts/system_health.py` — audit 4 tầng + **tự sửa** |
| 07:30 | `freshness_cron.sh` — dữ liệu có cũ quá không |
| CN 03:00 | `backup_cron.sh` — sao lưu DB + state store |
| CN 04:00 | `silver_retention_cron.sh` — dọn tệp Silver cũ |

### 10.3 Health audit 04:00 tự sửa được gì

- Đọc lại 3 object Bronze, so checksum với manifest
- Đối chiếu số Gold với số Silver (drift phải bằng 0)
- Dọn link chờ duyệt tồn đọng
- Dọn tệp Silver quá hạn

**Nguyên tắc:** im lặng khi mọi thứ ổn, chỉ nhắn khi đã tự sửa hoặc không sửa được. Cảnh báo mà kêu mỗi ngày sẽ bị bỏ qua.

### 10.4 Ba dịch vụ

| Dịch vụ | Cổng | Vai trò |
|---|---|---|
| `it-insight-web` | 8010 (công khai) | Web + API |
| `it-insight-agent` | 8021 (nội bộ) | Trợ lý AI |
| `it-insight-streamlit` | 8020 (nội bộ) | Bảng phụ trợ |

URL công khai: `http://womtech.io.vn:8010/`

---

## 11. Phần của BẢO — chi tiết từng hạng mục

Đây là phần bạn phải kể trôi chảy nhất. Sắp theo tỷ lệ đóng góp.

### 11.1 Thu thập dữ liệu 9 nguồn — 10%

**File:** `src/crawlers/` (10 tệp: `base_crawler.py` + 9 crawler riêng)

**Đã giải quyết:**
- Lớp `BaseCrawler` dùng chung: watermark, rate limit, envelope, ghi lô, khoá chống chạy song song, heartbeat
- Phân biệt `empty` (không có tin mới) với `error` (bị chặn) — hai thứ này từng bị lẫn
- Incremental quét **cửa sổ 2 trang**, không dừng ở thẻ đầu tiên khớp watermark (nếu dừng, tin mới bị bỏ)
- Devwork ghim tin trả phí → phải quét hết cửa sổ mới kết luận
- TopCV: chờ 15–19 giây/tin, circuit breaker 900 giây khi gặp 403

**Câu hỏi có thể bị hỏi:** "Vì sao chậm thế?" → Vì cào nhanh thì bị Cloudflare chặn và mất nhiều hơn được. Chậm mà đủ còn hơn nhanh mà rỗng.

### 11.2 Tầng Bronze — 4%

**File:** `src/storage/` (`atomic_writer.py`, `metadata_envelope.py`, `state_manager.py`, `compaction_engine.py`, `raw_capture.py`, `entity_registry.py`)

**Đã giải quyết:**
- Ghi JSONL.gz + manifest + SHA-256, không có bản ghi nửa vời
- 9 bảng state store: `ingestion_runs`, `ingestion_objects`, `ingestion_state`, `entity_registry`, `source_job_registry`, `silver_entity_links`, `silver_observation_registry`, `silver_review_decisions`, `compaction_audit_logs`
- Compaction: gộp nhiều tệp nhỏ thành ít tệp lớn, có audit log, **không xoá dữ liệu gốc trước khi xác nhận**
- Lưu bản raw bytes trước khi parse (để khi parser sai vẫn còn bằng chứng)

**Câu hỏi có thể bị hỏi:** "Bronze khác backup chỗ nào?" → Backup là bản sao của *kết quả*; Bronze là *bằng chứng của quá trình*. Sửa code parse xong vẫn chạy lại được từ Bronze mà không cần cào lại.

### 11.3 Tầng Silver — 8%

**File:** `src/etl/` (7 tệp)

**Đã giải quyết:**
- `transformers.py`: 30+ hàm chuẩn hoá (lương, địa điểm, cấp bậc, kỹ năng, công ty, chức danh, HTML)
- `entity_resolver.py`: chấm điểm gộp entity, review queue cho ca nghi ngờ
- `entity_lifecycle.py`: SCD Type 2
- `quality_gate.py`: 4 hàm kiểm (observation, entity, link, cổng phát hành)
- `silver_writer.py`: Parquet có partition, dedupe, manifest, verify sau upload

**Ba lỗi đã gặp và sửa (kể được là điểm cộng):**
1. `_create_distinct` không bind `source_job_id` → replay làm cohort phình 4.853 → 5.017
2. REJECT lại tạo entity mới → sinh 298 entity rác, phải khôi phục từ backup
3. Review decision không bền qua replay → resolver đọc lại quyết định trước khi fuzzy

### 11.4 Airflow — 3%

**File:** `dags/` (4 DAG)

**Đã giải quyết:** lịch chạy, thứ tự phụ thuộc, `SUCCESS_WITH_FAILURES` khi một nguồn lỗi, watchdog 01:30 phát hiện DAG không chạy.

### 11.5 Trợ lý AI Text-to-SQL — 6%

**File:** `src/agent/` (`agent.py`, `tools.py`, `guard.py`, `trace.py`, `sanitize.py`, `service.py`, `schema.py`, `prompts.py`, `config.py`)

**Đã giải quyết:** xem mục 9. Điểm mạnh nên nhấn: **guard chặn ở tầng SQL**, không tin vào lời hứa của model; **quyền DB là read-only**, nên kể cả guard sai thì dữ liệu vẫn không bị sửa.

### 11.6 Triển khai VPS — 3%

**Đã giải quyết:** đóng gói release, 3 dịch vụ systemd, backup tuần, health audit tự sửa.

### 11.7 Kiểm thử tự động — 2%

**Thực tế:** **40 tệp `test_*.py`** trong `tests/` + 3 tệp trong `apps/gold-web/tests/` = 43 tệp; **433 test đạt** (6 test bỏ qua có lý do).

Lưu ý: bảng phân công ghi "33 tệp" — **đã lỗi thời**, cần sửa thành 40.

---

## 12. Phần của THƯỞNG — hiểu đủ để không bị hỏi khó

Bạn không làm phần này, nhưng hội đồng có thể hỏi chéo. Nắm 5 ý:

### 12.1 Khảo sát 9 nguồn và bài toán nghiệp vụ — 10%

Xác định 9 sàn, đặc điểm dị thể (lương dạng chữ, cấp bậc nằm trong tiêu đề, có sàn không có công ty), và chốt 5 nhóm câu hỏi nghiệp vụ. Đây là **đầu vào** cho mọi quyết định kỹ thuật phía sau: vì khảo sát thấy lương ghi bằng chữ nên mới phải có `parse_salary`.

### 12.2 Yêu cầu chức năng, câu hỏi nghiệp vụ, phân quyền — 10%

Danh mục yêu cầu + ma trận quyền. Điểm liên quan trực tiếp đến bạn: **ma trận quyền là lý do `gold_reader` chỉ có SELECT**.

### 12.3 Định nghĩa chỉ số — 12%

Đây là phần **khó nhất về mặt học thuật** và là chỗ hội đồng hay hỏi:

- **Số tin tuyển dụng:** đếm theo `snapshot_date`, không cộng dồn lịch sử. Cùng một tin xuất hiện 5 ngày là 1 tin trong 5 snapshot, không phải 5 tin.
- **Lương công bố:** chỉ tính tin **có ghi lương** (38,8% trong snapshot 12/12), loại ngoại lai, lấy **trung vị** chứ không lấy trung bình — vì một tin 200 triệu sẽ kéo trung bình lệch hẳn.
- **Phân bố kỹ năng:** đếm theo `job_key` distinct, không đếm số dòng.
- **Độ tươi:** `last_seen_at` cách hôm nay bao nhiêu ngày.

Nếu bị hỏi "vì sao trung vị mà không trung bình", trả lời: phân bố lương lệch phải rất mạnh, trung bình bị vài tin lương cao kéo lên, trung vị mới đại diện.

### 12.4 Tầng Gold — 8%

13 bảng, 11 view, 33 DQ, release controller. Xem mục 7 — bạn cần hiểu vì đây là **đầu ra** của Silver bạn làm.

Điểm chạm: Silver ghi Parquet + manifest; Gold đọc qua `silver_release_reader.py`. Hợp đồng giữa hai người là **tên trường và kiểu dữ liệu trong Parquet** — đổi một trường là Gold gãy.

### 12.5 Web API + 7 màn hình — 6%

16 endpoint, React/TypeScript. Điểm chạm với bạn: web gọi agent :8021 qua `/api/assistant/ask`; agent dùng cùng `gold_reader`.

### 12.6 Kiểm chứng số liệu báo cáo — 6%

Đối chiếu từng con số công bố với truy vấn trực tiếp Gold. Đây là lý do tài liệu này ghi rõ "đo ngày 12/12/2026, release X" — để kiểm chứng lại được.

---

## 13. Chỗ hai người chạm nhau — 4 hợp đồng

Đây là phần quan trọng nhất nếu hai bạn "chưa hình dung được đang làm gì". Chỉ có **4 điểm chạm**, nhớ 4 điểm này là hiểu cách hai người khớp vào nhau.

| # | Hợp đồng | Bên giao | Bên nhận | Gãy thì sao |
|---|---|---|---|---|
| 1 | **Parquet Silver**: tên trường, kiểu, partition, manifest | Bảo (Silver) | Thưởng (Gold) | Gold nạp lỗi hoặc thiếu cột |
| 2 | **Release Gold**: `gold_release_id`, `active_release`, 33 DQ | Thưởng (Gold) | Bảo (Web/AI vận hành) | Web hiển thị sai ngày hoặc 503 |
| 3 | **Quyền đọc**: `gold_reader` chỉ SELECT, cùng một chuỗi kết nối | Thưởng (thiết kế quyền) | Bảo (agent dùng) | Agent chạy được nhưng không an toàn |
| 4 | **Số liệu báo cáo**: mỗi con số phải truy được về một truy vấn | Thưởng (kiểm chứng) | Bảo (cung cấp truy vấn) | Báo cáo và dashboard lệch nhau trước hội đồng |

**Cách phối hợp hằng ngày:** Bảo lo "dữ liệu vào có sạch không"; Thưởng lo "dữ liệu ra có trả lời đúng câu hỏi không". Gặp nhau ở Parquet (1) và ở con số cuối cùng (4).

---

## 14. Số liệu phải nhớ (bảng bảo vệ)

| Câu hỏi | Trả lời | Kiểm chứng |
|---|---|---|
| Mấy nguồn? | 9 | `ls src/crawlers/*_crawler.py` |
| Mấy tầng? | 4 (Bronze, Silver, Gold, Web) + AI là lớp phục vụ | sơ đồ mục 2 |
| Bronze có gì? | 305 object, 27.582 bản ghi, 28,6 MB | state store |
| Bao nhiêu entity? | 5.384 đang hiệu lực / 5.709 dòng `dim_job` current / 24.900 dòng gồm lịch sử | Gold |
| Snapshot mới nhất? | 2026-12-12, 5.384 tin, 2.506 công ty | `/api/dashboard` |
| Trung vị lương? | 18,5 triệu | `/api/dashboard` |
| Mấy bảng Gold? | 13 bảng + 11 view + 4 bảng điều khiển | `information_schema` |
| Mấy quy tắc DQ? | 33, đạt 33/33 | `gold_control.dq_result` |
| Mấy endpoint? | 16 (13 web + 3 agent) | grep `@app.` |
| Mấy màn hình? | 7 | `App.tsx` |
| Mấy test? | 43 tệp, 433 test đạt | `unittest discover` |
| Lịch chạy? | 02:00 cào · 03:30 gộp · 05:00 Gold · 06:15 review | Airflow |

---

## 15. Giới hạn phải nói thật

Không tô hồng. Mỗi ý dưới đây đều đo được, và nói ra sẽ được đánh giá cao hơn là để hội đồng phát hiện.

| Giới hạn | Số thật | Vì sao |
|---|---|---|
| **Phủ nền tảng thấp** | Chỉ 1.314/5.384 tin có fact nền tảng (24,4%) | Fact nền tảng cần quan sát trong cửa sổ bằng chứng; entity cũ được quan sát lại nhưng không có listing mới |
| **Phủ kỹ năng thấp** | 687/5.384 tin có kỹ năng (12,8%) | Kỹ năng chỉ trích được từ **trang chi tiết** của tin mới cào; entity cũ không cào lại chi tiết |
| **Thiếu lương** | 3.294/5.384 tin không ghi lương (61,2%) | Bản chất dữ liệu nguồn: nhiều sàn ghi "Thoả thuận" |
| **Thiếu địa điểm** | 122 tin (2,3%) | Nguồn không ghi |
| **TopCV bị chặn** | ~14 trang chi tiết mỗi phiên | Cloudflare giới hạn theo IP, không phải lỗi code |
| **Đỉnh ảo ngày đầu** | Nhiều tin có `posted_date` = 07/11 | Ngày cào đầu tiên, mọi tin đều "mới" với hệ thống |
| **DQ-24 là lỗi thiết kế** | So Parquet đã niêm phong với registry còn thay đổi | Release cũ bị báo "lệch" dù dữ liệu không sai; chưa sửa gốc |
| **Số báo cáo cũ hơn số hiện tại** | Báo cáo ghi 5.029 tin (snapshot 29/11) | Dữ liệu vẫn tăng; báo cáo phải ghi kèm ngày snapshot |

**Cách nói trước hội đồng:** "Những chỗ thiếu này là bản chất dữ liệu nguồn, không phải lỗi xử lý. Chúng em ghi rõ tỷ lệ để người đọc biết con số nào đáng tin ở mức nào."

---

## 16. Tự kiểm chứng trong 2 phút

```bash
cd /home/womcloud/IT-Job-Data-Lakehouse

# 1. Dịch vụ còn sống?
curl -s http://127.0.0.1:8010/api/health
curl -s http://127.0.0.1:8010/api/ready

# 2. Dữ liệu đang phục vụ là bản nào?
curl -s http://127.0.0.1:8010/api/quality | head -c 400

# 3. Số trên dashboard
curl -s http://127.0.0.1:8010/api/dashboard | head -c 400

# 4. Bronze có bao nhiêu
lakehouse_env/bin/python -c "
import sqlite3; c=sqlite3.connect('data/state_store.db')
print('object, bản ghi:', c.execute('select count(*), sum(records_count) from ingestion_objects').fetchone())"

# 5. Đêm qua cào được gì
lakehouse_env/bin/python -c "
import sqlite3; c=sqlite3.connect('data/state_store.db')
for r in c.execute(\"select source_name,status,records_ingested from ingestion_runs where started_at>='2026-12-11T19:00' order by 1\"): print(r)"

# 6. DAG có chạy không
~/airflow_env/bin/airflow dags list-runs -d daily_nine_platform_bronze_incremental | head -3

# 7. Test còn xanh không
lakehouse_env/bin/python -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
```

---

## 17. Câu hỏi hội đồng có thể hỏi — và cách trả lời

**"Vì sao cần Bronze, không cào thẳng vào Gold?"**
Vì khi code chuẩn hoá sai (và nó đã sai nhiều lần), ta chạy lại từ Bronze mà không phải cào lại 9 sàn. Bronze là bằng chứng không sửa được — nếu không có nó, mỗi lần sửa bug phải chờ một đêm cào lại, và dữ liệu cũ đã biến mất khỏi sàn.

**"Làm sao biết hai tin ở hai sàn là cùng một việc?"**
Chấm điểm theo chức danh chuẩn hoá, công ty, mức lương chồng lấn, cấp bậc, địa điểm. Vượt ngưỡng thì gộp; nghi ngờ thì đẩy vào hàng chờ cho người quyết, không tự đoán.

**"Nếu AI sinh SQL sai thì sao?"**
Ba lớp: guard chặn câu lệnh không phải SELECT và chặn bảng hệ thống; tài khoản DB chỉ có quyền đọc nên không sửa được gì; kết quả được sanitize và lưu trace để tra lại.

**"Vì sao dashboard 5.384 tin mà `dim_job` 24.900?"**
`dim_job` lưu lịch sử SCD2, mỗi lần entity đổi giá trị là một phiên bản. 24.900 là số phiên bản, 5.709 là entity đang hiệu lực, 5.384 là tin trong cửa sổ snapshot hôm nay.

**"Số liệu này đo lúc nào?"**
Snapshot 2026-12-12, release `gold_20261212_silver_release_manual_vsl_sweep_20261211`, 33/33 DQ đạt. Mỗi endpoint đều trả kèm hai thông tin này.

**"Phần khó nhất của đồ án là gì?"**
Không phải cào dữ liệu, mà là **giữ cho dữ liệu không âm thầm sai**. Ba lỗi từng làm sai âm thầm: cohort phình khi replay mà vẫn báo SUCCESS; ghi lô đè nhau làm mất 160 tin; Devwork báo SUCCESS 6 đêm với 0 tin. Cả ba đều không có exception nào. Vì vậy mới phải có đối chiếu chéo và 33 quy tắc DQ.

---

## 18. Việc cần chốt trước khi in báo cáo

Từ file phân công, có 4 điểm lệch với thực tế — nên sửa để không bị hỏi:

1. **STT 14–15 đang trống**, tổng mới 88%. Cần điền 12% còn lại hoặc cân lại tỷ lệ.
2. **Số tệp test:** bảng ghi 33, thực tế **40 tệp** trong `tests/` (+3 trong web) → 433 test đạt.
3. **Số object Silver:** bảng ghi 9.312, tài liệu kiểm toán cũ ghi 5.659. Cần đo lại trên MinIO rồi ghi kèm ngày đo. *(Tài liệu này chưa đo được vì tài khoản dùng để liệt kê bucket bị từ chối quyền.)*
4. **Số hiệu bảng** ở STT 11–13 (Bảng 2.5, 2.7, 4.1) chưa có trong danh mục bảng của `BAO_CAO.docx` — cần đồng bộ.

---

*Tài liệu đo trực tiếp từ hệ thống ngày 12/12/2026. Khi số liệu thay đổi, cập nhật mục 14 trước, vì đó là bảng dùng khi bảo vệ.*
