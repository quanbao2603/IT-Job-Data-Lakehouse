# Giải thích hệ thống — dành cho Nguyễn Hữu Thưởng (23110338)

> **Mục đích tài liệu:** đọc xong hiểu *toàn bộ* hệ thống đang vận hành thế nào — không chỉ phần mình làm, mà cả phần Bảo làm, và chỗ hai người chạm nhau. Viết để trả lời được câu hỏi của hội đồng mà không cần mở máy.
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

**Phần của Thưởng nằm ở đâu trong bức tranh này:** bạn đứng ở *đầu vào* (khảo sát 9 nguồn, xác định bài toán và chỉ số) và ở *đầu ra* (tầng Gold, web, kiểm chứng số liệu). Bảo đứng ở giữa (cào, Bronze, Silver) và ở lớp vận hành (Airflow, AI, triển khai). Gặp nhau ở **Parquet** và ở **con số cuối cùng**.

---

## 1. Hệ thống này là gì, phục vụ ai

**Đề tài:** xây dựng lakehouse thu thập, chuẩn hoá và phân tích thị trường lao động IT Việt Nam.

**Bài toán thật:** thông tin tuyển dụng IT nằm rải trên 9 sàn, mỗi sàn một kiểu: sàn ghi lương bằng chữ ("Thoả thuận", "18-32 triệu", "Up to 2000 USD"), sàn ghi cấp bậc trong tiêu đề, sàn không có trường công ty, sàn ghim tin trả phí lên đầu trang. Không ai trả lời được câu "kỹ năng nào đang lên giá" bằng tay, vì phải mở 9 trang, đọc vài nghìn tin, rồi tự cộng.

**Hệ thống trả lời 5 nhóm câu hỏi** (chính bạn là người định nghĩa 5 nhóm này):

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
  [5] GOLD  (PostgreSQL schema `gold`)   ← phần của bạn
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

**Điểm phải nhấn khi bảo vệ:** dữ liệu **không** đi tắt. Web không đọc Bronze, AI không đọc Silver. Chỉ Gold được phục vụ, và chỉ qua tài khoản `gold_reader` chỉ có quyền `SELECT` — chính ma trận phân quyền bạn thiết kế là lý do điều này thành hiện thực.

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
- Gộp entity sai → sửa resolver, chạy lại Silver từ Bronze, **không phải cào lại**.
- Một quy tắc DQ sai → sửa Gold, phát hành release mới, không đụng dữ liệu thô.

Với vai trò của bạn, ý thứ ba là quan trọng nhất: **bạn có thể sửa mô hình Gold mà không phải chờ cào lại dữ liệu**, vì Silver đã có sẵn bản sạch và Bronze giữ nguyên bản thô.

---

## 4. Tầng nguồn — 9 sàn và cái khó của từng sàn

Phần này là **kết quả khảo sát của bạn** (STT 10), nên phải kể được chi tiết.

| Sàn | Khó ở đâu | Vì sao điều đó quan trọng với Gold |
|---|---|---|
| **ITviec** | HTML phân trang, có trang chi tiết riêng | Có lương + kỹ năng đầy đủ nhất |
| **TopCV** | Cloudflare chặn sau ~14 trang chi tiết | Số tin dao động theo phiên, không đều |
| **TopDev** | Danh sách trả về JSON nhúng trong HTML | Dữ liệu có cấu trúc, ít lỗi |
| **VietnamWorks** | Nhiều tin không ghi lương | Kéo tỷ lệ thiếu lương lên |
| **CareerViet** | Chức danh hay dính cấp bậc ("Senior Java") | Phải tách level khỏi title, nếu không thống kê cấp bậc sai |
| **Vieclam24h** | WAF chặn theo IP, phải quét dần | Số tin về chậm, không theo ngày đăng |
| **Upzi** | Trang đầu có tin "tài trợ" | Dễ đếm trùng nếu không lọc |
| **VietnamDevs** | Tin đăng lại nhiều | Dễ đếm trùng giữa các ngày |
| **Devwork** | Ghim tin trả phí lên đầu; **không có entity công ty** | Công ty phải là `UNKNOWN` — đây là lý do 1 phần tin thiếu công ty |

**Con số thật (12/12/2026):** Bronze có **305 object / 27.582 bản ghi / 28,6 MB**.

---

## 5. Bronze — bằng chứng không sửa được

Bạn không làm tầng này, nhưng cần hiểu vì nó là **nguồn gốc của mọi con số** bạn công bố.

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

Vì sao điều này quan trọng với chỉ số: cùng một tin được cào 5 đêm liền là **5 sự kiện**, không phải 5 tin. Đây chính là nền tảng của định nghĩa "số tin tuyển dụng" mà bạn xây dựng ở mục 2.7.

### 5.2 Ba trạng thái phải phân biệt

| Trạng thái | Nghĩa | Ảnh hưởng đến số liệu |
|---|---|---|
| `SUCCESS` + có bản ghi | Có tin mới | Bình thường |
| `SUCCESS` + 0 bản ghi | Sàn không có tin mới thật | Không phải lỗi — **không** được báo động giả |
| `FAILED` | Sàn chặn/đổi HTML | Số tin hôm đó thiếu, phải ghi vào phần giới hạn |

Đây là lý do khi công bố số liệu phải ghi kèm ngày snapshot: nếu một nguồn hỏng đêm đó, số tin sẽ thấp hơn bình thường.

### 5.3 Bài học đắt nhất của đồ án

Lỗi 1: cào bị chặn ở tin 15 thì **mất cả 14 tin đã cào**, vì chỉ ghi một lần sau khi cào xong.

Lỗi 2 (do bản vá lỗi 1 gây ra): mọi lô dùng chung `run_id`, mà tên tệp sinh từ `run_id` → **lô sau ghi đè lô trước**. Đêm đó báo 204 bản ghi, Bronze chỉ còn 44.

Bài học chung: **`SUCCESS` không có nghĩa là dữ liệu đúng.** Phải đối chiếu chéo. Đây đúng là tinh thần của 33 quy tắc DQ bạn thiết kế cho Gold.

---

## 6. Silver — nơi dữ liệu bẩn trở thành dữ liệu dùng được

Bạn không làm tầng này, nhưng **đầu ra của nó là đầu vào của Gold**. Hiểu 4 việc dưới đây là hiểu vì sao đôi khi Gold thiếu trường.

### 6.1 Bốn việc, theo đúng thứ tự

**(1) Chuẩn hoá từng trường** — `src/etl/transformers.py`

| Trường | Ví dụ thô | Kết quả |
|---|---|---|
| Lương | "18-32 triệu", "Up to 2000 USD", "Thoả thuận" | `18000000–32000000`, hoặc `NULL` |
| Địa điểm | "Hà Nội", "HN", "Quận Cầu Giấy, Hà Nội" | `Hà Nội` |
| Cấp bậc | "Senior Java Developer" | `level=Senior`, `title=Java Developer` |
| Kỹ năng | "Java, Spring Boot, MySQL" | `[Java, Spring Boot, MySQL]` |
| Công ty | "CÔNG TY TNHH ABC (ABC JSC)" | `ABC` |

Nguyên tắc: **không bịa**. "Thoả thuận" là `NULL`, **không phải 0 đồng**. Đây là điểm cực kỳ quan trọng với chỉ số lương của bạn: nếu ai đó đổi `NULL` thành `0`, trung vị lương sẽ sụp ngay. Nếu hội đồng hỏi "vì sao 61% tin không có lương mà trung vị vẫn đúng", câu trả lời là: vì 61% đó là `NULL` bị loại khỏi mẫu, không phải số 0 bị tính vào.

**(2) Gộp entity** — `src/etl/entity_resolver.py`

Câu hỏi: tin "Java Developer – 20 triệu" trên ITviec và tin "Tuyển Java Dev, 20tr" trên TopCV có phải cùng một việc làm thật không?

Chấm điểm theo chức danh chuẩn hoá + công ty + mức lương chồng lấn + cấp bậc + địa điểm. Vượt ngưỡng → gộp; nghi ngờ → hàng chờ cho người quyết.

**Ảnh hưởng trực tiếp đến số liệu của bạn:** nếu gộp sai, một tin thành hai → số tin tăng ảo. Nếu gộp nhầm, hai tin thành một → số tin giảm ảo. Đây là lý do `source_count` trong fact có ý nghĩa: một entity có thể được nhiều sàn cùng đăng.

**(3) SCD Type 2** — `src/etl/entity_lifecycle.py`

Entity không bị ghi đè. Tin tăng lương 20 → 25 triệu thì có **hai dòng**: bản cũ đóng lại, bản mới `is_current = true`.

**Đây là chỗ hội đồng rất dễ hỏi:** vì sao `dim_job` có 24.900 dòng mà dashboard báo 5.384 tin?

Trả lời chuẩn, thuộc lòng:
- **24.900** = số *phiên bản* trong `dim_job` (gồm cả lịch sử SCD2)
- **5.709** = số entity *đang hiệu lực* (`is_current = true`, cũng là số dòng của `v_dim_job_current`)
- **5.384** = số tin trong *cửa sổ snapshot* ngày 12/12 (`v_job_snapshot`)

Ba con số trả lời ba câu hỏi khác nhau, không con số nào sai.

**(4) Cổng chất lượng + review queue**

Quan sát thiếu trường bắt buộc hoặc entity xung đột → không vào Silver chính thức mà vào hàng chờ. Có DAG 06:15 dọn hàng chờ hằng ngày.

---

## 7. Tầng Gold — phần của bạn, giải thích sâu

### 7.1 Vì sao chọn mô hình hình sao (star schema)

Đây là câu hội đồng **chắc chắn** hỏi. Trả lời theo 3 bước:

1. **Câu hỏi nghiệp vụ là dạng "theo chiều nào, trong khoảng thời gian nào"** — ví dụ "lương trung vị theo kỹ năng theo tháng". Đó là dạng câu hỏi mà bảng chiều + fact trả lời nhanh nhất.
2. **Bảng chiều thay đổi chậm, bảng fact chỉ thêm** — tách như vậy thì nạp lại fact không phải sửa chiều, và lịch sử chiều được giữ bằng SCD2.
3. **Web và AI đều đọc cùng một mô hình** — nếu mỗi màn hình tự JOIN khác nhau, hai màn sẽ ra hai số khác nhau. Star schema + view dùng chung là cách duy nhất để mọi nơi ra cùng một số.

### 7.2 13 bảng — phân loại và lý do tồn tại

**5 bảng chiều:**

| Bảng | Số dòng | Vai trò | Vì sao cần |
|---|---|---|---|
| `dim_job` | 24.900 (5.709 hiệu lực) | Chiều trung tâm, SCD2 | Mọi fact đều trỏ về đây; giữ lịch sử để phân tích biến động |
| `dim_company` | 3.840 | Doanh nghiệp | Trả lời "công ty nào tuyển nhiều" |
| `dim_skill` | 132 | Kỹ năng | Trả lời "kỹ năng nào lên giá" |
| `dim_platform` | 10 | Nền tảng | So sánh nguồn; 10 vì có 1 giá trị `UNKNOWN` |
| `dim_date` | — | Lịch | Cho phép so sánh tuần/tháng mà không phải tính ngày trong SQL |

**Bảng phụ:** `job_detail` (107.367 dòng) — mô tả, yêu cầu, phúc lợi, hạn nộp, URL gốc. Tách riêng khỏi `dim_job` vì nội dung văn bản dài, không cần cho mọi truy vấn.

**7 bảng fact:**

| Bảng | Số dòng | Trả lời câu hỏi |
|---|---|---|
| `fact_job_daily_snapshot` | 206.993 (20 ngày) | Mỗi ngày có bao nhiêu tin, lương bao nhiêu |
| `fact_job_skill_daily` | 413.654 | Kỹ năng nào xuất hiện bao nhiêu lần mỗi ngày |
| `fact_skill_pair_daily` | 222.636 | Kỹ năng nào đi cặp (Java + Spring) |
| `fact_job_platform_daily` | — | Nền tảng nào đăng bao nhiêu |
| `fact_job_market_daily` | — | Tổng hợp thị trường theo ngày |
| `fact_company_hiring_daily` | — | Công ty nào tuyển bao nhiêu |
| `fact_job_change_event` | — | Tin nào mới xuất hiện / biến mất / đổi lương |

### 7.3 11 view — vì sao không để web tự JOIN

`v_job_snapshot`, `v_job_skill`, `v_job_platform`, `v_company_hiring`, `v_market_daily`, `v_dim_job_current`, `v_skill_pair`, `v_change_event`, `v_job_source_url`, `v_daily_coverage`, `v_active_release`.

Lý do: view đã lọc sẵn `gold_release_id` đang phục vụ. Nếu để web tự JOIN và tự lọc, chỉ cần một màn hình quên lọc release là nó hiển thị lẫn dữ liệu của hai bản — sai mà không ai biết.

**Nguyên tắc thiết kế nên phát biểu:** *"Bảng giữ sự thật theo ngày và không bao giờ bị sửa. View giữ cách đọc dễ và luôn lọc đúng release."*

### 7.4 33 quy tắc chất lượng — phần bạn tâm đắc nhất

Mỗi quy tắc có mã, mức độ, giá trị kỳ vọng, giá trị thực tế, và kết quả đạt/không.

- **`BLOCK`**: sai là **không cho phát hành**. Ví dụ: tin trong `dim_job` không có `company_key`; fact trỏ tới `job_key` không tồn tại; Parquet entity và SQLite registry lệch nhau (DQ-24).
- **`WARN`**: chỉ cảnh báo, vẫn phát hành. Ví dụ: tỷ lệ thiếu lương tăng bất thường.

**33 mã đang chạy:** DQ-01 → DQ-27, kèm các biến thể DQ-02b/c/d/e, DQ-23b, DQ-24b.

**Vì sao phải có cả BLOCK và WARN:** nếu mọi thứ đều BLOCK, một lỗi nhỏ cũng chặn cả đêm và hệ thống không bao giờ chạy. Nếu mọi thứ đều WARN, dữ liệu sai vẫn lên màn hình. Hai mức là cách cân bằng.

**Kết quả hiện tại: 33/33 đạt** trên release đang phục vụ.

Chỗ này có một bài học nên kể vì nó thể hiện sự trung thực: **DQ-24 đang là lỗi thiết kế**. Nó so Parquet của release **đã niêm phong** với SQLite registry **còn thay đổi**, nên release cũ bị báo "lệch" dù dữ liệu không sai. Đã gặp thật: một lần replay bị chặn với 1.078 bản ghi lệch. Hướng sửa gốc là ghi Parquet **sau khi** entity nhận hết observation, chứ không phải nới lỏng phép kiểm tra — nhưng chưa triển khai. Nói ra điều này trước hội đồng tốt hơn để bị phát hiện.

### 7.5 Release controller — điểm mạnh nhất của tầng Gold

`src/gold/release_controller.py`:

1. Build toàn bộ bảng của bản mới, gắn `gold_release_id` mới
2. Chạy 33 DQ trên bản mới
3. Có `BLOCK` fail → **không phát hành**, giữ nguyên bản cũ đang chạy
4. Đạt hết → cập nhật đúng **một dòng** `gold_control.active_release`, thời gian chuyển tính bằng mili giây

Vì sao đây là điểm mạnh: người dùng **không bao giờ** thấy dữ liệu nửa vời. Không có cảnh "đang nạp nên trang trắng", cũng không có cảnh "bản mới lỗi đã lên màn hình". Chuyển bản là nguyên tử.

**4 bảng điều khiển (`gold_control`):** `active_release` (bản đang phục vụ), `dq_result` (kết quả 33 kiểm), `load_run` (lịch sử nạp), `daily_snapshot` (mốc ngày).

### 7.6 Con số Gold thật (12/12/2026)

| Đối tượng | Số lượng |
|---|---|
| Release đang phục vụ | `gold_20261212_silver_release_manual_vsl_sweep_20261211` |
| Snapshot | 2026-12-12, chuyển lúc 05:01 |
| DQ | **33/33 đạt** |
| Tin trên snapshot | **5.384** |
| Công ty trên snapshot | 2.506 |
| Trung vị lương | 18.500.000 đ |
| Có ghi lương | 2.090 tin (38,8%) |
| Có công ty | 5.384 tin (100%) |
| Lịch sử snapshot | 20 ngày (19/11 → 12/12) |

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
PostgreSQL schema gold (đọc view là chính)
```

**Web service :8010 — 13 endpoint:** 11 endpoint nghiệp vụ (`/api/dashboard`, `/api/jobs`, `/api/jobs/{id}`, `/api/skills`, `/api/companies`, `/api/companies/{key}/profile`, `/api/trends`, `/api/quality`, `/api/filters`, `/api/health`, `/api/ready`) + 2 endpoint chuyển tiếp trợ lý (`/api/assistant/ask`, `/api/assistant/status`)

**Agent service :8021 — 3 endpoint:** `/ask`, `/health`, `/ready`

**Tổng: 16 endpoint.**

### 8.2 7 màn hình và câu hỏi nghiệp vụ chúng trả lời

| Màn hình | Trả lời câu hỏi | Dữ liệu lấy từ |
|---|---|---|
| **Tổng quan** | Thị trường hôm nay thế nào? | `v_job_snapshot` |
| **Tin tuyển dụng** | Tin nào khớp điều kiện của tôi? | `v_job_snapshot` + `job_detail` |
| **Kỹ năng** | Kỹ năng nào đang được hỏi? | `v_job_skill`, `v_skill_pair` |
| **Doanh nghiệp** | Công ty nào tuyển nhiều, tuyển gì? | `v_company_hiring` |
| **Xu hướng** | Đang tăng hay giảm? | `v_market_daily` |
| **Trạng thái dữ liệu** | Dữ liệu này có đáng tin? | `v_active_release` + `dq_result` |
| **Trợ lý AI** | Hỏi bằng tiếng Việt | Agent :8021 |

Màn **Trạng thái dữ liệu** là màn ít ai nghĩ tới nhưng lại là điểm cộng lớn khi bảo vệ: nó cho người dùng tự kiểm chứng độ tin cậy thay vì phải tin lời người làm.

### 8.3 Nguyên tắc bảo vệ

- `gold_reader` **chỉ có SELECT** — web không thể sửa dữ liệu, kể cả khi code có lỗi.
- Mọi phản hồi kèm `snapshot_date` và `gold_release_id`.
- Truy vấn nặng phải pre-aggregate. Bài học thật: bản đầu dùng `NOT EXISTS` trên view khiến trang Tổng quan quá 4 giây và trả **503** — trang trắng. Sửa bằng join đã gộp sẵn + `--limit-concurrency 48`.

Câu chuyện 503 này rất đáng kể: nó là ví dụ của việc "đúng về logic nhưng sai về vận hành". Một truy vấn cho ra số đúng vẫn có thể làm sập trang nếu chạy quá chậm.

---

## 9. Trợ lý AI — 5 bước và 4 chỗ dễ sai

Bạn không làm phần này, nhưng nó là endpoint thứ 16 của web bạn xây, và hội đồng sẽ hỏi "AI có bịa không".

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
   └─[5] Diễn giải kết quả thành tiếng Việt, sanitize bỏ SQL/lỗi kỹ thuật
```

### 9.2 Ba lớp chống bịa — nên nhớ để trả lời

1. **Guard kiểm ở tầng SQL**, không tin lời hứa của model: chỉ `SELECT`, chặn `INSERT/UPDATE/DELETE/DROP`, chặn bảng hệ thống.
2. **Quyền DB là read-only**: kể cả guard sai, dữ liệu vẫn không sửa được. Đây là lớp bảo vệ vật lý.
3. **Prompt cấm khẳng định "đang mở"**: hệ thống chỉ biết tin còn xuất hiện trên sàn trong cửa sổ quan sát, không biết tin còn tuyển hay không. Có `sanitize.py` lọc bỏ câu khẳng định sai.

### 9.3 Ranh giới trách nhiệm

Agent **không** tự tính số. Nó chỉ hỏi Gold. Nếu Gold sai thì AI sai theo — nên 33 DQ của bạn phải chạy **trước khi** phát hành, không phải sau. Đây là lý do AI đáng tin: nó không có nguồn số riêng.

---

## 10. Vận hành — cái gì chạy lúc mấy giờ

### 10.1 Airflow (4 DAG)

| Giờ | DAG | Việc |
|---|---|---|
| 02:00 | `daily_nine_platform_bronze_incremental` | Cào 9 sàn → Bronze → Silver |
| 03:30 | `bronze_compaction_daily` | Gộp tệp Bronze nhỏ |
| 05:00 | `daily_gold_mart_build` | Nạp Gold + 33 DQ + chuyển release ← **DAG của bạn** |
| 06:15 | `silver_review_queue_daily` | Dọn hàng chờ gộp entity |

**Nguyên tắc:** một nguồn lỗi **không** làm hỏng cả đêm. Audit gate trả `PARTIAL`, DAG kết thúc `SUCCESS_WITH_FAILURES` và phát cảnh báo. Điều này ảnh hưởng trực tiếp đến bạn: nếu TopCV bị chặn đêm đó, Gold vẫn build bình thường với 8 nguồn còn lại — nhưng số tin sẽ thấp hơn, và đó là lý do phải ghi ngày snapshot khi công bố.

### 10.2 Cron ngoài Airflow

| Giờ | Việc |
|---|---|
| Mỗi 60 phút | Quét dần Vieclam24h |
| 01:30 | Watchdog — DAG có chạy không |
| 04:00 | Health audit 4 tầng + **tự sửa** |
| 07:30 | Kiểm độ tươi dữ liệu |
| CN 03:00 | Sao lưu DB + state store |
| CN 04:00 | Dọn tệp Silver cũ |

### 10.3 Ba dịch vụ

| Dịch vụ | Cổng | Vai trò |
|---|---|---|
| `it-insight-web` | 8010 (công khai) | Web + API ← **phần của bạn** |
| `it-insight-agent` | 8021 (nội bộ) | Trợ lý AI |
| `it-insight-streamlit` | 8020 (nội bộ) | Bảng phụ trợ |

URL công khai: `http://womtech.io.vn:8010/`

---

## 11. Phần của THƯỞNG — chi tiết từng hạng mục

Đây là phần bạn phải kể trôi chảy nhất. Sắp theo tỷ lệ đóng góp.

### 11.1 Khảo sát 9 nguồn và bài toán nghiệp vụ — 10% (STT 10)

**Sản phẩm:** Bảng 1.1 + mục 1.1, 1.2 trong `BAO_CAO.docx`.

**Nội dung phải nắm:**
- 9 sàn, đặc điểm cấu trúc dữ liệu dị thể (bảng ở mục 4)
- Nhóm người dùng: sinh viên chọn hướng học, người tìm việc, giảng viên
- 5 nhóm câu hỏi nghiệp vụ (mục 1)

**Vì sao phần này quan trọng hơn vẻ ngoài của nó:** mọi quyết định kỹ thuật phía sau đều bắt nguồn từ đây. Vì khảo sát thấy lương ghi bằng chữ → mới có `parse_salary`. Vì thấy Devwork không có trường công ty → mới chấp nhận `UNKNOWN`. Vì thấy sàn ghim tin trả phí → mới phải sửa crawler incremental.

### 11.2 Yêu cầu chức năng, câu hỏi nghiệp vụ, phân quyền — 10% (STT 11)

**Sản phẩm:** Bảng 1.2, Bảng 2.1, Bảng 2.7.

**Điểm liên quan trực tiếp đến hệ thống:** ma trận phân quyền là **lý do kỹ thuật** đằng sau việc `gold_reader` chỉ có `SELECT`. Nếu hội đồng hỏi "vì sao không dùng một tài khoản cho tiện", câu trả lời là: vì ma trận quyền yêu cầu tách quyền đọc và quyền ghi, và tách quyền là cách duy nhất để một lỗi code không thể sửa dữ liệu.

### 11.3 Định nghĩa chỉ số — 12% (STT 12)

Đây là phần **khó nhất về học thuật** và là chỗ hội đồng hỏi sâu nhất. Bốn định nghĩa phải thuộc:

**(1) Số tin tuyển dụng**
Đếm theo `snapshot_date`, **không cộng dồn lịch sử**. Cùng một tin xuất hiện 5 ngày là 1 tin trong 5 snapshot, không phải 5 tin.
Vì sao: nếu cộng dồn, con số sẽ tăng vô hạn theo thời gian dù thị trường không đổi.

**(2) Lương công bố**
- Chỉ tính tin **có ghi lương** (2.090/5.384 = 38,8% trong snapshot 12/12)
- Loại ngoại lai
- Lấy **trung vị**, không lấy trung bình

Vì sao trung vị: phân bố lương lệch phải rất mạnh. Một tin 200 triệu sẽ kéo trung bình lên hàng chục triệu, trong khi trung vị vẫn đứng yên. Trung vị là con số đại diện cho "người bình thường".
Vì sao loại tin không ghi lương thay vì tính bằng 0: vì "không công bố" không có nghĩa là "lương bằng 0". Trộn hai thứ này là lỗi nghiêm trọng.

**(3) Phân bố kỹ năng**
Đếm theo `job_key` **distinct**, không đếm số dòng. Một tin nhắc "Java" 5 lần vẫn là 1 tin cần Java.

**(4) Độ tươi dữ liệu**
`last_seen_at` cách hôm nay bao nhiêu ngày. Tin càng lâu không thấy lại thì càng ít khả năng còn tuyển.

**Câu hỏi bẫy có thể gặp:** "Vậy tin nào đang mở?" → Không trả lời được, và **không được** trả lời. Hệ thống chỉ biết tin còn xuất hiện trên sàn trong cửa sổ quan sát. Đây là giới hạn đã ghi rõ trong báo cáo, và cũng là điều prompt của trợ lý AI bị cấm khẳng định.

### 11.4 Tầng Gold — 8% (STT 4)

**File:** `src/gold/` — `ddl.sql`, `semantic_views.sql`, `load_dimensions.py`, `load_dim_job.py`, `load_facts.py`, `load_aggregates.py`, `data_quality.py`, `release_controller.py`, `pipeline.py`, `silver_release_reader.py`, `contract.py`

Xem mục 7 để có chi tiết đầy đủ. Ba điểm phải kể được:
1. Vì sao star schema (mục 7.1)
2. Vì sao cần cả BLOCK và WARN (mục 7.4)
3. Vì sao chuyển release phải nguyên tử (mục 7.5)

### 11.5 Web API + 7 màn hình — 6% (STT 6)

**File:** `apps/gold-web/` — `server/` (FastAPI) + `frontend/src/` (React/TypeScript)

16 endpoint, 7 màn hình. Xem mục 8. Điểm phải kể: câu chuyện 503 và cách sửa; vì sao web chỉ đọc view.

### 11.6 Kiểm chứng số liệu báo cáo — 6% (STT 13)

**Sản phẩm:** Bảng 4.1.

**Cách làm:** mỗi con số công bố trong báo cáo phải truy được về một truy vấn trực tiếp trên Gold release đang phục vụ.

**Nguyên tắc quan trọng nhất:** không có con số nào được ước lượng. Nếu không đo được thì ghi "chưa đo", không suy ra từ con số khác.

Đây là lý do tài liệu này ghi rõ mọi số kèm ngày đo và release — để có thể kiểm chứng lại lần nữa trước hội đồng.

---

## 12. Phần của BẢO — hiểu đủ để không bị hỏi khó

Bạn không làm phần này, nhưng hội đồng có thể hỏi chéo. Nắm 6 ý:

### 12.1 Thu thập 9 nguồn — 10%
`src/crawlers/` — `BaseCrawler` + 9 crawler riêng. Xử lý watermark (chống cào trùng), rate limit (chờ 15–19 giây/tin với TopCV), phân biệt "không có tin mới" với "bị chặn".

**Điều bạn cần biết:** số tin mỗi đêm phụ thuộc vào việc sàn có chặn hay không. Đó là lý do số liệu luôn gắn với một ngày cụ thể.

### 12.2 Tầng Bronze — 4%
`src/storage/` — ghi JSONL.gz + manifest + SHA-256; 9 bảng state store; compaction.

**Điều bạn cần biết:** Bronze giữ **nguyên văn** những gì sàn trả về. Nếu sau này phát hiện chuẩn hoá sai, chạy lại từ Bronze mà không phải cào lại. Đây là điều làm cho việc sửa lỗi trở nên khả thi.

### 12.3 Tầng Silver — 8%
`src/etl/` — chuẩn hoá, gộp entity, SCD2, quality gate, Parquet.

**Điều bạn cần biết:** đây là nơi `NULL` được giữ là `NULL` thay vì 0 — quyết định ảnh hưởng trực tiếp đến chỉ số lương của bạn.

### 12.4 Airflow — 3%
`dags/` — 4 DAG theo lịch 02:00 / 03:30 / 05:00 / 06:15. Một nguồn lỗi không làm hỏng cả đêm (`SUCCESS_WITH_FAILURES`).

### 12.5 Trợ lý AI — 6%
`src/agent/` — 5 bước, guard SQL, trace, sanitize. Xem mục 9.

**Điều bạn cần biết:** agent dùng **cùng** `gold_reader` và **cùng** mô hình Gold bạn thiết kế. Nó không có nguồn số riêng, nên nếu Gold đúng thì AI đúng.

### 12.6 Triển khai VPS — 3%
Đóng gói release, 3 dịch vụ systemd, backup tuần, health audit 04:00 tự sửa.

---

## 13. Chỗ hai người chạm nhau — 4 hợp đồng

Đây là phần quan trọng nhất nếu hai bạn "chưa hình dung được đang làm gì". Chỉ có **4 điểm chạm**, nhớ 4 điểm này là hiểu cách hai người khớp vào nhau.

| # | Hợp đồng | Bên giao | Bên nhận | Gãy thì sao |
|---|---|---|---|---|
| 1 | **Parquet Silver**: tên trường, kiểu, partition, manifest | Bảo (Silver) | **Thưởng (Gold)** | Gold nạp lỗi hoặc thiếu cột |
| 2 | **Release Gold**: `gold_release_id`, `active_release`, 33 DQ | **Thưởng (Gold)** | Bảo (Web/AI vận hành) | Web hiển thị sai ngày hoặc 503 |
| 3 | **Quyền đọc**: `gold_reader` chỉ SELECT | **Thưởng (thiết kế quyền)** | Bảo (agent dùng) | Agent chạy được nhưng không an toàn |
| 4 | **Số liệu báo cáo**: mỗi con số truy được về một truy vấn | **Thưởng (kiểm chứng)** | Bảo (cung cấp truy vấn) | Báo cáo và dashboard lệch nhau trước hội đồng |

**Cách phối hợp hằng ngày:** Bảo lo "dữ liệu vào có sạch không"; bạn lo "dữ liệu ra có trả lời đúng câu hỏi không". Gặp nhau ở **Parquet** (1) và ở **con số cuối cùng** (4).

**Ví dụ cụ thể của việc gãy hợp đồng 1:** nếu Bảo đổi tên trường `canonical_salary_min_vnd` thành `salary_min`, `load_facts.py` sẽ nạp `NULL` cho toàn bộ lương — không có exception nào, chỉ là mọi con số lương thành rỗng. Đây là kiểu lỗi nguy hiểm nhất trong lakehouse: **sai âm thầm**. Vì vậy mới cần DQ và đối chiếu chéo.

---

## 14. Số liệu phải nhớ (bảng bảo vệ)

| Câu hỏi | Trả lời | Kiểm chứng |
|---|---|---|
| Mấy nguồn? | 9 | `ls src/crawlers/*_crawler.py` |
| Mấy tầng? | 4 (Bronze, Silver, Gold, Web) + AI là lớp phục vụ | sơ đồ mục 2 |
| Bronze có gì? | 305 object, 27.582 bản ghi, 28,6 MB | state store |
| Bao nhiêu entity? | 5.384 hiệu lực / 5.709 dòng `dim_job` current / 24.900 dòng gồm lịch sử | Gold |
| Snapshot mới nhất? | 2026-12-12, 5.384 tin, 2.506 công ty | `/api/dashboard` |
| Trung vị lương? | 18,5 triệu (trên 2.090 tin có lương = 38,8%) | `/api/dashboard` |
| Mấy bảng Gold? | 13 bảng + 11 view + 4 bảng điều khiển | `information_schema` |
| Mấy quy tắc DQ? | 33, đạt 33/33 | `gold_control.dq_result` |
| Mấy endpoint? | 16 (13 web + 3 agent) | grep `@app.` |
| Mấy màn hình? | 7 | `App.tsx` |
| Mấy ngày lịch sử? | 20 ngày (19/11 → 12/12) | `fact_job_daily_snapshot` |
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
| **Đỉnh ảo ngày đầu** | Nhiều tin có `posted_date` = 07/11 | Ngày cào đầu tiên, mọi tin đều "mới" với hệ thống — tạo đỉnh giả trên biểu đồ tuần |
| **DQ-24 là lỗi thiết kế** | So Parquet đã niêm phong với registry còn thay đổi | Release cũ bị báo "lệch" dù dữ liệu không sai |
| **Số báo cáo cũ hơn số hiện tại** | Báo cáo ghi 5.029 tin (snapshot 29/11) | Dữ liệu vẫn tăng; báo cáo phải ghi kèm ngày snapshot |

**Cách nói trước hội đồng:** "Những chỗ thiếu này là bản chất dữ liệu nguồn, không phải lỗi xử lý. Chúng em ghi rõ tỷ lệ để người đọc biết con số nào đáng tin ở mức nào — ví dụ trung vị lương 18,5 triệu chỉ tính trên 38,8% tin có công bố lương, không đại diện cho toàn bộ thị trường."

**Điều quan trọng:** với vai trò người định nghĩa chỉ số, chính bạn là người phải nói rõ giới hạn này. Nếu để người khác phát hiện, nó thành điểm trừ; nếu bạn chủ động nêu, nó thành điểm cộng về sự trung thực khoa học.

---

## 16. Tự kiểm chứng trong 2 phút

```bash
cd /home/womcloud/IT-Job-Data-Lakehouse

# 1. Dịch vụ còn sống?
curl -s http://127.0.0.1:8010/api/health
curl -s http://127.0.0.1:8010/api/ready

# 2. Dữ liệu đang phục vụ là bản nào + DQ bao nhiêu?
curl -s http://127.0.0.1:8010/api/quality | head -c 400

# 3. Số trên dashboard (đúng như màn Tổng quan)
curl -s http://127.0.0.1:8010/api/dashboard | head -c 400

# 4. Đêm qua cào được gì
lakehouse_env/bin/python -c "
import sqlite3; c=sqlite3.connect('data/state_store.db')
for r in c.execute(\"select source_name,status,records_ingested from ingestion_runs where started_at>='2026-12-11T19:00' order by 1\"): print(r)"

# 5. DAG Gold có chạy không
~/airflow_env/bin/airflow dags list-runs -d daily_gold_mart_build | head -3
```

---

## 17. Câu hỏi hội đồng có thể hỏi — và cách trả lời

**"Vì sao chọn star schema mà không phải snowflake?"**
Vì câu hỏi nghiệp vụ là "theo chiều nào, trong khoảng thời gian nào". Snowflake tách chiều thành nhiều bảng nhỏ làm mọi truy vấn phải JOIN nhiều hơn, chậm hơn, và quan trọng hơn là dễ khiến hai màn hình JOIN khác nhau rồi ra hai số khác nhau. Với 5 chiều nhỏ (công ty, kỹ năng, nền tảng, ngày, job), star schema là đủ và an toàn hơn.

**"Vì sao lấy trung vị mà không lấy trung bình?"**
Phân bố lương lệch phải rất mạnh. Một tin 200 triệu kéo trung bình lên vài triệu, trong khi trung vị gần như không đổi. Trung vị trả lời đúng câu "người bình thường được trả bao nhiêu".

**"Vì sao 61% tin không có lương mà vẫn công bố trung vị?"**
Vì trung vị tính trên mẫu có lương (38,8%), và báo cáo ghi rõ tỷ lệ mẫu. Đây là cách xử lý chuẩn trong thống kê: công bố cả con số và độ phủ của mẫu, để người đọc tự đánh giá. Điều tuyệt đối không làm là gán 0 đồng cho tin không công bố.

**"Vì sao dashboard 5.384 tin mà `dim_job` 24.900?"**
24.900 là số **phiên bản** SCD2 (giữ lịch sử biến động), 5.709 là entity **đang hiệu lực**, 5.384 là tin trong **cửa sổ snapshot** ngày 12/12. Ba con số trả lời ba câu hỏi khác nhau.

**"Nếu bản Gold mới bị lỗi thì người dùng thấy gì?"**
Không thấy gì cả. Release controller chỉ chuyển con trỏ `active_release` **sau khi** 33 DQ đạt. Nếu có BLOCK fail, bản mới không được phát hành và người dùng vẫn dùng bản cũ. Chuyển bản là nguyên tử, không có trạng thái nửa vời.

**"Làm sao biết con số trong báo cáo là đúng?"**
Mỗi con số truy được về một truy vấn trực tiếp trên release đang phục vụ, và tài liệu ghi kèm ngày snapshot + mã release. Ví dụ: 5.384 tin là `select count(*) from gold.v_job_snapshot where snapshot_date = current max`, trên release `gold_20261212_silver_release_manual_vsl_sweep_20261211`.

**"Hai bạn phân chia thế nào?"**
Bảo lo đường ống dữ liệu (cào, Bronze, Silver, Airflow, AI, triển khai). Em lo nghiệp vụ và lớp khai thác (khảo sát, yêu cầu, định nghĩa chỉ số, Gold, web, kiểm chứng số liệu). Hai bên gặp nhau ở hợp đồng Parquet và ở con số cuối cùng.

**"Phần khó nhất của đồ án là gì?"**
Không phải cào dữ liệu, mà là **giữ cho dữ liệu không âm thầm sai**. Đã có ba lần hệ thống báo `SUCCESS` trong khi dữ liệu sai: cohort phình khi replay, ghi lô đè nhau làm mất 160 tin, Devwork báo thành công 6 đêm với 0 tin. Cả ba không có exception nào. Đó là lý do phải có 33 quy tắc DQ và đối chiếu chéo giữa các tầng.

---

## 18. Việc cần chốt trước khi in báo cáo

Từ file phân công, có 4 điểm lệch với thực tế — nên sửa để không bị hỏi:

1. **STT 14–15 đang trống**, tổng mới 88%. Cần điền 12% còn lại hoặc cân lại tỷ lệ.
2. **Số tệp test:** bảng ghi 33, thực tế **40 tệp** trong `tests/` (+3 trong web) → 433 test đạt.
3. **Số object Silver:** bảng ghi 9.312, tài liệu kiểm toán cũ ghi 5.659. Cần đo lại trên MinIO rồi ghi kèm ngày đo. *(Tài liệu này chưa đo được vì tài khoản dùng để liệt kê bucket bị từ chối quyền.)*
4. **Số hiệu bảng** ở STT 11–13 (Bảng 2.5, 2.7, 4.1) chưa có trong danh mục bảng của `BAO_CAO.docx` — cần đồng bộ.

Thêm một việc nên làm vì liên quan trực tiếp đến bạn: **Bảng 4.1 phải ghi kèm ngày snapshot và mã release** cho từng con số. Hiện báo cáo ghi 5.029 tin (snapshot 29/11) trong khi hệ thống đã ở 5.384 tin (snapshot 12/12). Không sai, nhưng phải nói rõ ngày để người đọc không so với dashboard rồi tưởng lệch.

---

*Tài liệu đo trực tiếp từ hệ thống ngày 12/12/2026. Khi số liệu thay đổi, cập nhật mục 14 trước, vì đó là bảng dùng khi bảo vệ.*
