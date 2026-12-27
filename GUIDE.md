# GUIDE.md — Cẩm nang toàn bộ dự án IT-Job-Data-Lakehouse

> File này viết để một AI (Antigravity, Claude, Cursor…) hoặc người mới đọc **toàn bộ code dự án** nắm được hệ thống trong một lượt đọc.
> Mọi số liệu đều lấy từ code/DB thật trên VPS ngày 27/12/2026. Không có số nào bịa.
> Nếu bạn là AI đang đọc repo này: đọc mục 0 và mục 11 trước, rồi mới sang các mục khác.

---

## 0. Tóm tắt 60 giây (đọc trước tiên)

**Đây là gì:** Data Lakehouse thu thập tin tuyển dụng IT từ **9 nền tảng Việt Nam**, lưu dữ liệu thô ở Bronze (MinIO/S3), chuẩn hoá và hợp nhất entity ở Silver (Parquet), rồi publish các bảng phân tích vào **PostgreSQL** (Gold). Trên Gold có web FastAPI + React (dashboard "IT Insight – Job Data Explorer") và một trợ lý AI Text-to-SQL.

**Chạy tự động thế nào (giờ Việt Nam, hằng ngày):**

| Giờ | Việc | Cơ chế |
|---|---|---|
| 01:30 | watchdog DAG nếu đêm trước chết | Hermes cron |
| 02:00 | Crawl 9 nền tảng → Bronze → audit → Silver (DAG `daily_nine_platform_bronze_incremental`) | Airflow |
| 03:30 | Compaction/rút gọn Bronze | Airflow |
| 04:00 | Health check 4 tầng + tự sửa (triage, compaction, retention) | Hermes cron |
| 05:00 | Build Gold từ Silver mới nhất → publish (DAG `daily_gold_mart_build`) | Airflow |
| 06:15 | Review queue Silver | Airflow |
| 07:30 | Cảnh báo tươi mới dữ liệu | Hermes cron |
| 3:00 CN | Backup Gold + state store | Hermes cron |
| 4:00 CN | Silver retention | Hermes cron |
| mỗi giờ | vieclam24h sweep chậm 3 trang | Hermes cron |

**Ba thứ dễ hiểu sai (rất quan trọng khi đọc code):**

1. **Gold là release-scoped.** Mọi bảng fact/dim trong `gold.*` không phải "bảng hiện tại" — chúng chứa **nhiều release**, mỗi dòng gắn `gold_release_id`. Web luôn đọc `gold_control.active_release` (bảng 1 dòng) để biết đang phục vụ release nào.
2. **`/api/ready` là cửa duy nhất** quyết định giao diện có hiện dữ liệu hay không. Các endpoint khác vẫn trả 200 với release cũ khi web "chết" chữ.
3. **`entity_registry` (SQLite) là mutable** và bị sweep hằng giờ cập nhật. Parquet Silver đã niêm phong thì bất biến. Vì vậy DQ-24 phải dùng "verdict lúc niêm phong", không được so lại sau.

---

## 1. Kiến trúc tổng thể

```
┌──────────── NGUỒN (9 nền tảng) ────────────┐
│ topcv · topdev · itviec · vietnamworks   │
│ careerviet · upzi · vietnamdevs ·        │
│ vieclam24h · devwork                      │
└──────────────────┬───────────────────────┘
                   │ HTTP (cookie/curl_cffi)
                   ▼
        src/crawlers/*_crawler.py        (~9 file, đều kế thừa BaseCrawler)
                   │ job dict (raw)
                   ▼
        MetadataEnvelope.wrap  →  JSONL + SHA-256 + schema-drift guard
                   │ stream (không giữ hết trong RAM)
                   ▼
        AtomicWriter.write_atomic  →  MinIO landing/ → verified copy → bronze/
        + ghi manifest (ingestion_objects) + watermark (ingestion_state)
                   │
                   ▼ (02:00 DAG)
        Bronze audit gate (bronze_audit_gate.py)
        - kiểm trạng thái từng nguồn
        - kiểm checksum .gz, envelope, số bản ghi
                   │ PASS/PARTIAL
                   ▼
        BronzeToSilverPipeline (business logic)
        - transform: chuẩn hoá lương, thành phố, kỹ năng, domain
        - resolve: entity_resolver (fuzzy + review decision)
        - quality gate: validate_observation / link / entity
        - lifecycle: mark_stale / close_stale (chỉ khi đủ nguồn)
                   │
                   ▼
        Silver writer: Parquet partition (platform/year/month/day)
        + seal release manifest (manifest_fingerprint, objects sha256,
          registry_divergence verdict, failed_platforms…)
                   │
                   ▼ (05:00 DAG)
        Gold pipeline (build_bundle → run_checks → load_bundle → publish)
        - đọc Silver release "consumable" (COMPLETE, không partial)
        - SCD2 dim_job, dim_company, dim_skill, dim_platform, dim_date
        - fact snapshot/platform/skill/change/market/company/skill_pair
        - DQ 33 check → PUBLISHED hoặc BLOCKED
                   │
                   ▼
        PostgreSQL (schema gold + gold_control + gold_staging)
                   │
                   ▼
        FastAPI (apps/gold-web, ·gold_reader READ ONLY)
        + React SPA (dashboard)
        + AI agent service (src/agent, port 8021, Text-to-SQL)
                   │
                   ▼
        http://womtech.io.vn:8010/   (Nginx → 127.0.0.1:8010)
```

### Ba tầng dữ liệu — định nghĩa ngắn

| Tầng | Nơi lưu | Đơn vị | Đặc tính |
|---|---|---|---|
| **Bronze** | MinIO bucket `bronze/` (prefix `<source>/ingest_year=…/`) + manifest trong SQLite | 1 observation thô mỗi tin | Bất biến, append-only, giữ nguyên payload như đã cào |
| **Silver** | Local disk `data/silver/` (Parquet) + manifest JSON | 1 release = 1 lần chạy Silver | Niêm phong bằng fingerprint + sha256 từng object; **bất biến** |
| **Gold** | PostgreSQL `gold.*`, `gold_control.*`, `gold_staging.*` | 1 release (hoặc nhiều release lịch sử) | Fact/dim gắn `gold_release_id`; chỉ bảng control mới là trạng thái hiện tại |

---

## 2. Cây thư mục (những gì cần biết)

```
IT-Job-Data-Lakehouse/
├── README.md                  # bản cũ, hơi lạc hậu (nói 4 nguồn — thực tế 9)
├── GUIDE.md                   # file này
├── .env                       # MinIO + biến bật batch (KHÔNG commit)
├── .env.example
│
├── src/
│   ├── crawlers/              # 9 crawler + base_crawler + cookies/
│   │   ├── base_crawler.py        # BaseCrawler: lock, heartbeat, envelope, batch commit
│   │   ├── topcv_crawler.py       # có circuit breaker / cooldown 15 phút
│   │   ├── devwork_crawler.py     # đọc window.__NUXT__ qua Node subprocess
│   │   ├── topdev_crawler.py      # RSC Next.js flight (đã chết vì site tái định vị)
│   │   └── … 6 crawler còn lại
│   ├── storage/
│   │   ├── atomic_writer.py       # load_env_file, write_atomic (landing→bronze)
│   │   ├── metadata_envelope.py   # envelope + SCHEMA_CONTRACTS từng nguồn
│   │   ├── state_manager.py       # ingestion_runs / ingestion_objects / watermark
│   │   ├── entity_registry.py     # SQLite: entity_registry, source_job_registry…
│   │   ├── raw_capture.py         # giữ raw gzip trước khi parse
│   │   └── compaction_engine.py   # gộp nhiều object Bronze nhỏ
│   ├── etl/
│   │   ├── transformers.py        # chuẩn hoá field (lương, city, skill, domain)
│   │   ├── entity_resolver.py     # match tin mới ↔ entity cũ (EXACT/fuzzy/review)
│   │   ├── entity_lifecycle.py    # STALE/CLOSED theo grace period từng nguồn
│   │   ├── quality_gate.py        # validate observation/link/entity
│   │   ├── silver_writer.py       # ghi Parquet + seal release manifest
│   │   ├── bronze_to_silver.py    # pipeline tổng: process_bronze_objects()
│   │   └── review_queue.py        # hàng chờ REVIEW_REQUIRED
│   ├── gold/
│   │   ├── contract.py            # hằng số nghiệp vụ: PLATFORMS, CITY_AXIS, statuses
│   │   ├── pipeline.py            # build_bundle → GoldBundle (khối lớn)
│   │   ├── data_quality.py        # 33 check DQ, blocking_failures()
│   │   ├── silver_release_reader.py # đọc + verify Release, build_effective_entity
│   │   ├── release_controller.py  # record_load_run, load_bundle, publish, active
│   │   ├── load_dimensions.py / load_dim_job.py / load_facts.py / load_aggregates.py
│   │   ├── run_gold_mart.py       # CLI entry: build_gold_release()
│   │   ├── connection.py          # apply_ddl (chỉ khi KHÔNG --no-schema)
│   │   ├── ddl.sql / semantic_views.sql
│   ├── agent/                 # Trợ lý AI Text-to-SQL (FastAPI, port 8021)
│   │   ├── agent.py / tools.py / prompts.py / guard.py / sanitize.py
│   │   ├── service.py / schema.py / config.py
│   ├── schemas/               # schema Parquet Silver (observation, link, entity, quarantine)
│   ├── utils/                 # bronze_audit_gate, operational, preflight, backup…
├── dags/                      # 4 DAG Airflow
│   ├── dag_daily_job_lakehouse_pipeline.py   # 02:00 crawl + audit + Silver
│   ├── dag_gold_mart_build.py                # 05:00 Gold
│   ├── dag_bronze_compaction.py              # 03:30
│   └── dag_silver_review_queue.py            # 06:15
├── apps/
│   ├── gold-web/              # FastAPI + React SPA (dashboard)
│   │   ├── server/{app,repository,schemas,config}.py
│   │   ├── frontend/src/App.tsx
│   │   └── tests/             # 39 test (không cần PostgreSQL thật)
│   └── insight-streamlit/     # app.py cũ (Streamlit)
├── scripts/                   # 34 script vận hành/chẩn đoán/repair
├── tests/                     # 41 file, ~442 test (unittest)
├── docs/                      # tài liệu TK: design stages, guideline, báo cáo
├── data/                      # RUNTIME (không commit)
│   ├── state_store.db         # SQLite: runs, objects, registry, review decisions
│   ├── silver/                # Parquet releases + releases/*.json
│   ├── operational/           # cooldown, pending_review.csv, failure ledger
│   └── landing/
├── backups/                   # snapshot hằng tuần
├── infrastructure/            # docker-compose MinIO, postgres
├── lakehouse_env/             # virtualenv VPS (KHÔNG commit)
└── lo_portable/               # LibreOffice portable (cho build PDF)
```

---

## 3. Luồng dữ liệu chi tiết

### 3.1 Bronze — crawl & lưu thô

`BaseCrawler.run(mode, max_pages)` làm theo đúng thứ tự:

1. `acquire_run_lock(source_name, run_id)` — không cho 2 process cùng nguồn chạy song song.
2. Fetch listing → `candidate_urls`; fetch detail → dict `job`.
3. `MetadataEnvelope.wrap(source, raw_payload, run_id)`:
   - gắn `_metadata`: `ingested_at`, `observed_at`, `source`, `payload_checksum` (sha256);
   - **schema-drift guard**: chỉ giữ key thuộc `SCHEMA_CONTRACTS[source]`, key lạ vào `_rescued_data`. → Thiếu contract cho nguồn mới thì **mọi field rơi vào rescued**.
4. `AtomicWriter.write_atomic()`: ghi ra `landing/<source>/…jsonl.gz` trước, verify, rồi copy sang `bronze/<source>/ingest_year=…/ingest_month=…/ingest_day=…/part_<run_id>.jsonl.gz`. Có ghi `ingestion_objects` (object_key, records_count, checksum_sha256).
5. `commit_success()`: ghi `ingestion_runs` status=SUCCESS + watermark (`ingestion_state`).
6. Nếu lỗi: `mark_failure` + append 1 dòng vào `data/operational/source_failures.jsonl` (đã redact).

**Batch commit (quan trọng):** `.env` có `LAKEHOUSE_BRONZE_BATCH_RECORDS=20`. Khi > 0, mỗi 20 tin ghi ra một object riêng với `run_id` + `_b001/_b002/…`. Nếu bị 403 giữa lượt, phần đã cào **được giữ** (đêm 24/12: 2 object = 34 tin dù run FAILED). Khi = 0 thì chỉ ghi cuối → mất trắng nếu đứt giữa chừng. **Mỗi batch phải có object key riêng**, nếu dùng chung run_id thì lô sau đè lô trước (đã từng mất 160 tin).

**Crawler đặc thù cần biết:**
- `topcv_crawler.py`: pacing 15–19 s/tin (env `TOPCV_DELAY_MIN/MAX`), burst 8–10 request rồi nghỉ 15–20 s, **403 → ghi `data/operational/topcv_cooldown.json` + chặn 900 s** (circuit breaker). Có chế độ `TOPCV_LISTING_ONLY=1` lấy tin ngay từ card listing (không gọi trang chi tiết).
- `devwork_crawler.py`: trang 1 có thể toàn tin ghim cũ; incremental phải quét cửa sổ 2 trang, không dừng ở card đầu tiên khớp watermark.
- `topdev_crawler.py`: **hiện chết** — topdev.vn trả 503 + trang "tái định vị về Saramin".
- `incremental_scan_pages()` trong `base_crawler.py`: cửa sổ quét mặc định 2 trang (`LAKEHOUSE_INCREMENTAL_SCAN_PAGES`).

### 3.2 Audit gate (sau crawl)

`src/utils/bronze_audit_gate.py`:
- `validate_source_results(...)`:
  - thiếu kết quả nguồn → raise;
  - `SUCCESS` ok; `DEFERRED` (circuit breaker) và `FAILED` đều là **nguồn thiếu**;
  - `allow_partial=True` → trả `PARTIAL` kèm `failed_sources`, `deferred_sources`; nếu **tất cả** fail/defer → raise;
  - `allow_partial=False` → có fail/defer là raise.
  - **Lưu ý lịch sử:** trước 23/12, `DEFERRED` trả về sớm → audit bỏ qua hết checksum và Silver bị skip, che mất lỗi topdev 3 đêm. Đã sửa `cf5513d`.
- `audit_bronze_run(...)`: với mọi nguồn `SUCCESS`, đọc manifest, kiểm `stat.size` và `sha256` của file `.gz` trên MinIO, giải nén đếm bản ghi, `MetadataEnvelope.verify_integrity` từng dòng, đối chiếu `records_count`.

### 3.3 Silver — chuẩn hoá + hợp nhất

`BronzeToSilverPipeline.process_bronze_objects(state, object_reader, platforms=…)` (trong `src/etl/bronze_to_silver.py`):

- Đọc manifest object active từng platform, stream từng batch ≤ `max_records_per_batch` (5000), gọi `process(batch, partial_run=True, defer_entity_write=True)`.
- `process()`:
  - `validate_observation()` → `accepted_for_gold` hay quarantine;
  - `transformers.canonicalize_bronze_record()` → `job_title_normalized`, `salary_min/max_vnd`, `city_normalized`, `skills_standardized`, `job_domain`, `content_hash`…
  - `EntityResolver.resolve()` → quyết định `AUTO_MATCH / MANUAL_MATCH / DISTINCT_ENTITY / REVIEW_REQUIRED / UNMATCHED`; đọc `silver_review_decisions` **trước** fuzzy để decision cũ không bị lật;
  - ghi datasets Parquet: `observations`, `quarantine`, `entity_links`, `entities` (entity-shaped record 1 dòng/tin).
- Cuối: `seal_silver_release(report)` → tạo manifest trong `data/silver/releases/<id>.json` chứa:
  - `status`, `snapshot_cutoff_at`, `manifest_fingerprint`, `taxonomy_versions`,
  - `objects[]` (dataset, platform, path, records_count, sha256),
  - `partial_run`, `coverage_warning`, `failed_platforms`,
  - `sealed_at` + **`registry_divergence`** (verdict DQ-24 chụp ngay lúc niêm phong: `checked`, `divergent`, `description_only`, `missing_in_registry`, `sample`).
- `is_consumable` (trong `silver_release_reader.py`): chỉ release `COMPLETE`, không partial, không coverage_warning, không failed_platforms, và `verify_release()` sạch sha256.

**Lifecycle** (`entity_lifecycle.py`): `SOURCE_GRACE_PERIOD_DAYS` = careerviet 14, upzi 14, vietnamdevs 14, vieclam24h 14, devwork 14, itviec 7, topcv 14, topdev 10, vietnamworks 21. Chỉ chạy `mark_stale_entities` / `close_stale_entities` khi **không** partial và không có failed_platforms.

**Review** (`review_queue.py`): link `REVIEW_REQUIRED` vào `pending_review.csv` + bảng `silver_review_decisions`; quyết định ACCEPT/REJECT bền qua replay (resolver đọc trước fuzzy).

### 3.4 Gold — vì sao phức tạp

Điểm vào: `src/gold/run_gold_mart.py::build_gold_release(...)`.

**Bước 0 — guard tái dùng release** (mới, `5442950`): `gold_release_id` mặc định là `gold_<snapshot_date>_<silver_release_id>` (tất định). Nếu id suy ra == `active_release.gold_release_id` → **return ngay** `reused_active_release: true`, không build lại (tránh retry đè release đang phục vụ).

**Bước 1 — `build_bundle()`** (`pipeline.py`):
- đọc release Silver mới nhất "consumable" (`latest_release`);
- `verify_release()`; đọc datasets `entities`, `entity_links`, `observations` + lịch sử (`load_historical_release_data`);
- `build_effective_entity(entities, registry_entities=…, sealed_verdict=…)`:
  - D-G06: **registry thắng** cho field entity (title/company/city/salary/description/status);
  - nếu có `sealed_verdict` (verdict lúc niêm phong) thì **không so lại** divergence — tin verdict, chỉ còn áp field từ registry;
  - nếu không có verdict → so trực tiếp như cũ (để test cũ/tương thích).
- `build_effective_link()`, `build_source_observation()` (dedupe theo cutoff, release hiện tại thắng lịch sử);
- `build_dim_skill`, `build_dim_company`, `build_dim_platform`, `plan_dim_job` (SCD2);
- trả `GoldBundle` gồm toàn bộ rows + `conflicts` + `reports` + `registry_divergence`.

**Bước 2 — `run_checks(bundle)`** (`data_quality.py`): 33 check (28 BLOCK + 5 WARN).
- DQ-24: đọc `bundle.registry_divergence` nếu có (divergence = `divergent + missing_in_registry`), else đếm `conflicts` `SOURCE_DIVERGENCE`.
- DQ-24b: description-only drift, ngưỡng `max(1, len(dim_job)//100)`, WARN.
- Các nhóm khác: DQ-01..DQ-33 (đầy đủ tên trong `data_quality.py`; chạy `python -m src.gold.data_quality` không có entry, hãy đọc `run_checks`).
- `blocking_failures(results)` → danh sách check_code BLOCK không pass.

**Bước 3 — load + publish** (`release_controller.py`):
- `record_load_run(..., "RUNNING", finished=False)` — có guard: **không hạ cấp row đang SUCCESS** xuống RUNNING/FAILED (chỉ có hiệu lực cho cùng `gold_release_id`).
- `load_bundle()`: xoá fact cũ của cùng `gold_release_id` (idempotent), đóng SCD2 cũ (`dim_job_closes`), upsert dims + facts theo `LOAD_ORDER`, staging `gold_staging.effective_entity/link/source_observation/conflict_report`.
- `record_dq()` ghi `gold_control.dq_result`.
- Nếu `publish_allowed`: `publish()`:
  - cập nhật `gold_control.active_release` (id=1) → `gold_release_id`, `snapshot_date`, `switched_at`, `previous_release`;
  - upsert `gold_control.daily_snapshot` status `LOADED`;
  - `load_run` → SUCCESS.
- Nếu bị chặn: `record_load_run(FAILED, "blocked by DQ-…")` + `record_blocked_snapshot` (không ghi đè ngày đã LOADED) → `status: BLOCKED`.
- CLI: `python -m src.gold.run_gold_mart --gold-release-id <id> --no-schema --no-mark-missing-day`.
  **Production luôn dùng `--no-schema --no-mark-missing-day`.**

### 3.5 Web + AI

`apps/gold-web/server/repository.py` (`GoldRepository`, kết nối `gold_reader`, transaction READ ONLY):
- `_release_context_from_cursor`:
  - join `active_release a`
  - LATERAL từ `load_run` cho `a.gold_release_id` — nhưng **CASE WHEN bool_or(status='SUCCESS') THEN 'SUCCESS'** để retry hỏng không làm mất trạng thái cũ;
  - `EXISTS (SELECT 1 FROM daily_snapshot WHERE gold_release_id=a.gold_release_id AND status='LOADED') AS published`.
- `ready()`: gate **chỉ dựa vào `published`** (bằng chứng đã publish), **không** dựa vào status của lần chạy gần nhất. Đây là bản vá `5442950` cho sự cố 13–20/12.
- Endpoints (`app.py`): `/api/health`, `/api/ready`, `/api/filters`, `/api/dashboard`, `/api/jobs`, `/api/jobs/{id}`, `/api/skills`, `/api/companies`, `/api/trends`, `/api/companies/{key}/profile`, `/api/quality`, `/api/assistant/status`, `POST /api/assistant/ask`.
- `scope=all|recent` là fix cứng của code: **không xoá dữ liệu cũ để làm sạch cohort**.
- Frontend `App.tsx`: mọi trang gọi `/api/ready` trước; 503 → hiện khung "Chưa thể tải dữ liệu" (đây là triệu chứng người dùng thấy).
- Agent (port 8021): `src/agent/` — sinh SQL từ câu hỏi, chạy **chỉ SELECT**, timeout 8s, max 200 rows, 6 bước, guardrail (`guard.py`, `sanitize.py`, `prompts.py` cấm khẳng định "đang mở", không suy từ `entity_status` hoặc `is_active`).

---

## 4. Bản đồ code theo chức năng (tra cứu nhanh)

| Cần sửa gì | Vào đâu |
|---|---|
| thêm/đổi nguồn crawl | `src/crawlers/<x>_crawler.py`, `dags/…CRAWLERS`, `src/storage/metadata_envelope.py::SCHEMA_CONTRACTS`, `src/etl/bronze_to_silver.py::SUPPORTED_PLATFORMS`, `src/etl/entity_lifecycle.py::SOURCE_GRACE_PERIOD_DAYS`, `src/gold/contract.py::PLATFORMS`, `scripts/replay_silver.py::PLATFORMS`, `src/utils/bronze_audit_reporter.py` |
| luật nghiệp vụ (city, open status…) | `src/gold/contract.py` |
| thêm 1 check DQ | `src/gold/data_quality.py::run_checks` |
| đổi logic hợp nhất entity Silver | `src/etl/entity_resolver.py` + `src/gold/silver_release_reader.py::build_effective_entity` |
| đổi cách Gold publish | `src/gold/release_controller.py::publish` |
| sửa web/API | `apps/gold-web/server/{app,repository,schemas}.py` |
| sửa giao diện | `apps/gold-web/frontend/src/App.tsx` |
| sửa lịch chạy | `dags/*.py` (Airflow) hoặc `~/.hermes/cron/jobs.json` (Hermes) |
| thêm endpoint AI | `src/agent/service.py` |
| thêm script vận hành | `scripts/` (xem mục 7) |

---

## 5. Mô hình dữ liệu

### 5.1 SQLite `data/state_store.db` (mutable, nguồn chân lý vận hành)

| Bảng | Vai trò |
|---|---|
| `ingestion_runs` | 1 dòng/lần crawl: run_id, source_name, mode, started/finished, status, records_ingested, bronze_s3_uri, error_message, process_id, heartbeat_at |
| `ingestion_objects` | 1 dòng mỗi object Bronze: object_key, run_id, records_count, checksum_sha256, committed_at, is_compacted, compacted_into_key |
| `ingestion_state` | watermark mỗi nguồn (datetime hoặc id cursor) |
| `entity_registry` | entity hiện tại: unified_job_id, canonical_*, entity_status, last_seen_at, … |
| `source_job_registry` | map `(platform, source_job_id) → unified_job_id` — **mọi replay phải bind** |
| `silver_observation_registry` | observation đã vào Silver |
| `silver_entity_links` | link observation↔entity |
| `silver_review_decisions` | quyết định ACCEPT/REJECT bền qua replay |
| `compaction_audit_logs` | log compaction |

### 5.2 PostgreSQL — schema `gold`

**Dimensions:** `dim_date`, `dim_company`, `dim_platform`, `dim_skill`, `dim_job` (SCD2: `valid_from_release`, `valid_to_release`, `is_current`).
**Facts (đều có `gold_release_id`)**: `fact_job_daily_snapshot`, `fact_job_platform_daily`, `fact_job_skill_daily`, `fact_job_change_event`, `fact_job_market_daily`, `fact_company_hiring_daily`, `fact_skill_pair_daily`.
**Chi tiết:** `job_detail`.
**Control:** `gold_control.active_release` (id=1), `daily_snapshot`, `load_run`, `dq_result`.
**Staging:** `gold_staging.effective_entity`, `effective_link`, `source_observation`, `conflict_report`.

**Quy ước quan trọng:**
- `platform_key` = vị trí trong `contract.PLATFORMS` + 1 (careerviet 1 … vietnamworks 9), `UNKNOWN` = 10. **Mã nguồn mới sẽ đụng key 10 = UNKNOWN → phải xử lý.**
- `OPEN_ENTITY_STATUSES = ("NEW","ACTIVE","UPDATED","REOPENED","STALE")`; đóng là `CLOSED/EXPIRED/MERGED/SPLIT`. **Không** suy "số tin đang mở" từ `entity_status` hay `observations.is_active` (DQ-23).
- `CITY_AXIS = ("Hà Nội","Hồ Chí Minh","Đà Nẵng","Khác","UNKNOWN")`.
- `EVIDENCE_WINDOW_DAYS = 14` (dùng cho platform/skill evidence).
- `dim_platform` là **dimension dùng chung**. Khi thêm nền tảng mới mà dời key/member `UNKNOWN` sẽ làm lệch FK của các release cũ.

---

## 6. Các cổng kiểm soát (gates) — đừng vô hiệu hoá

1. **Run lock**: không 2 tiến trình cùng nguồn chạy song song.
2. **MetadataEnvelope**: sha256 payload + envelope verify từng dòng khi audit.
3. **Schema contract**: key lạ vào `_rescued_data`, không mất; nhưng nguồn không có contract → mọi field vào rescued.
4. **Audit gate** (mục 3.2): checksum `.gz` + count + envelope.
5. **Silver `is_consumable`**: Gold không đọc release partial/failed.
6. **Register source_job_id** trong `_create_distinct` (replay không sinh thêm entity).
7. **Review decision** đọc trước fuzzy (decision không bị lật).
8. **DQ-24 sealed verdict**: so divergence lúc niêm phong, không so lại với registry sống.
9. **`record_load_run` không hạ cấp SUCCESS** + **`build_gold_release` bỏ qua id đang active**.
10. **`ready()` dựa `daily_snapshot LOADED`** (bằng chứng publish).
11. **`daily_snapshot` guard**: `record_blocked_snapshot` không ghi đè ngày đã LOADED.
12. **Alert thật**: `send_alert` fail-closed nếu thiếu token/channel — không bật giả.
13. **Lifecycle** chỉ chạy khi không partial/failed.
14. **Không tự xoá dữ liệu cũ** để "làm sạch" — dùng `scope=all|recent`.

---

## 7. Vận hành (runbook)

### 7.1 Dịch vụ trên VPS

| Dịch vụ | Cổng | Quản lý |
|---|---|---|
| `it-insight-web` (FastAPI+React) | 0.0.0.0:8010 | systemd **user** unit, cwd `~/services/it-insight/current` |
| `it-insight-agent` (AI Text-to-SQL) | 127.0.0.1:8021 | systemd user |
| `it-insight-streamlit` | 0.0.0.0:8020 | systemd user |
| MinIO `datalake-minio` | 127.0.0.1:9000/9001 | Docker compose (`infrastructure/docker-compose.yml`) |
| Airflow (webserver/scheduler) | — | gunicorn + postgres `airflow` |
| PostgreSQL `lakehouse` | 127.0.0.1:5432 (và 55432) | system postgres |

```bash
# systemd user cần đặt XDG_RUNTIME_DIR nếu thiếu
export XDG_RUNTIME_DIR=/run/user/$(id -u)
systemctl --user restart it-insight-web.service
systemctl --user status it-insight-agent.service
```

**Deploy web:** web chạy từ `~/services/it-insight/releases/<timestamp>/` (symlink `current`), **không** chạy trực tiếp từ repo. Khi sửa `apps/gold-web/server/*.py` phải copy sang `~/services/it-insight/current/server/` rồi restart. Có `.venv` riêng trong release dir.

### 7.2 Các lệnh hay dùng

```bash
cd ~/IT-Job-Data-Lakehouse
set -a; . ~/airflow/airflow.env; set +a          # nạp env Gold reader

# Test (repo dùng unittest; pytest KHÔNG cài trong lakehouse_env)
lakehouse_env/bin/python -m unittest discover -s tests -p 'test_*.py'   # ~442 test
cd apps/gold-web && .venv/bin/python -m pytest -q tests                # 39 test web

# Chạy Gold tay (production flags)
lakehouse_env/bin/python -m src.gold.run_gold_mart --no-schema --no-mark-missing-day
lakehouse_env/bin/python -m src.gold.run_gold_mart --gold-release-id gold_YYYYMMDD_fix --no-schema --no-mark-missing-day

# Chạy 1 crawler
lakehouse_env/bin/python -m src.crawlers.topcv_crawler --mode incremental --max-pages 1

# Kiểm tra web
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8010/api/ready   # 200 = đang phục vụ
curl -s http://127.0.0.1:8010/api/ready | python3 -m json.tool | head -20

# Health 4 tầng (im lặng nếu ổn)
lakehouse_env/bin/python scripts/system_health.py

# Replay Silver từ Bronze
lakehouse_env/bin/python scripts/replay_silver.py --run-id <id>
```

### 7.3 Script vận hành trong `scripts/` (34 file)

- `system_health.py` — audit Bronze/Silver/Gold/Web; tự sửa (triage, compaction, retention); gọi cả `/api/ready`.
- `freshness_alert.py` — cảnh báo snapshot quá cũ.
- `backup_lakehouse.py` — backup Gold+state store (cron CN 3:00).
- `silver_retention.py` — dọn release Silver cũ (CN 4:00).
- `compact_bronze.py` — compaction Bronze.
- `collect_report_data.py` — xuất số liệu cho báo cáo.
- `build_report.py`, `build_report_docx.py`, `make_thesis_deck.py`, `make_layer_figures.py`, `make_thesis_figures.py`, `enrich_thesis.py`, `make_figure_pack.py` — dựng PDF/DOCX/PPT/hình.
- `triage_review_queue.py`, `replay_silver.py`, `repair_glued_titles.py`, `repair_titles_recrawl.sh`, `vieclam24h_sweep.py`, `full_refresh_pipeline.py`, `check_deck_layout.py`, `check_pdf_layout.py`, `_dq24_probe.py`, `_dq24_now.py`.

### 7.4 Cron ngoài Airflow (Hermes `~/.hermes/cron/jobs.json`)

| Tên | Lịch | Việc |
|---|---|---|
| `system health 04:00` | 04:00 | health 4 tầng + tự sửa |
| `freshness guard` | 07:30 | cảnh báo tươi mới |
| `storage retention` | CN 04:00 | Silver retention |
| `lakehouse backup` | CN 03:00 | backup |
| `dag watchdog` | 01:30 | cứu DAG nếu chết |
| `vieclam24h gentle sweep` | 60 phút | 3 trang/lượt, cách 120 s |

---

## 8. Biến môi trường

| Biến | Ở đâu | Ý nghĩa |
|---|---|---|
| `MINIO_*` | `.env` | endpoint/user/password/buckets |
| `LAKEHOUSE_BRONZE_BATCH_RECORDS` | `.env` | 20 = ghi theo lô; 0 = tắt batching |
| `LAKEHOUSE_PROJECT_ROOT`, `_PYTHON`, `_STATE_DB_PATH`, `_SILVER_ROOT` | `~/airflow/airflow.env` | đường dẫn runtime cho DAG |
| `LAKEHOUSE_SILVER_ENABLED` | airflow.env | bật Silver trong DAG |
| `LAKEHOUSE_INCREMENTAL_SCAN_PAGES`, `_MAX_PAGES`, `_MAX_ACTIVE_TASKS` | airflow.env | cửa sổ quét, giới hạn |
| `GOLD_DB_*` (writer), `GOLD_DB_READER_*` (read-only) | airflow.env | kết nối Gold |
| `TOPCV_DELAY_MIN/MAX`, `TOPCV_BURST_MIN/MAX`, `TOPCV_COOLDOWN_MIN/MAX`, `TOPCV_LISTING_ONLY` | env | điều tiết TopCV |
| `LAKEHOUSE_FAILURE_LEDGER` | env | đường dẫn jsonl lỗi nguồn |
| `AGENT_LLM_*`, `OPENAI_API_KEY` | `~/services/it-insight-agent/config/agent.env` (600) | cấu hình trợ lý AI (provider openai, base https://api.vilao.ai/v1, model chib/deepseek-v4.1-flash) |

> Không bao giờ in/ghi giá trị secret (key, password, cookie). Cookie nằm `src/crawlers/cookies/` (600, không commit).

---

## 9. Kiểm thử

- 41 file test trong `tests/`, dùng `unittest`. Chạy: `lakehouse_env/bin/python -m unittest discover -s tests -p 'test_*.py'` → ~442 test, `OK (skipped=6)`.
- 6 test bị skip: nhóm cần Airflow venv (`test_dag_contract.py`) — chạy khi `importlib.util.find_spec("airflow")` có.
- Web: `apps/gold-web/.venv/bin/python -m pytest -q tests` → 39 passed (không cần PostgreSQL thật; có `FakeConnection`).
- Test quan trọng hay dùng khi refactor:
  - `test_gold_mart.py` — DQ + bundle (fixture `_simple_fixture`, `build_effective_entity`…)
  - `test_operational_gates.py` — audit gate, DEFERRED/PARTIAL
  - `test_gold_retry_guards.py` — retry không đè release đang phục vụ; DQ-24 verdict
  - `test_bronze_batch_commit.py` — batching, key riêng từng lô
  - `test_dag_contract.py` — cấu trúc DAG
  - `test_distinct_entity_stability.py` — replay không sinh entity mới
  - `test_incremental_scan_window.py`, `test_devwork_pinned_listings.py` — crawler dễ sai

---

## 10. Lịch sử sự cố & bài học (đọc để không lặp lỗi)

| Ngày | Sự cố | Nguyên nhân gốc | Cách sửa |
|---|---|---|---|
| 08/12 | TopCV 403 ở tin 15 làm mất 14 tin | write_atomic chỉ ghi cuối generator | batch commit `LAKEHOUSE_BRONZE_BATCH_RECORDS` |
| 08/12 | batch báo 204 tin nhưng Bronze còn 44 | mọi lô dùng chung `run_id` → đè nhau | `run_id_b001…` cho từng lô; test chống đè |
| 13–20/12 | dashboard "Chưa thể tải dữ liệu" nhiều ngày | retry hằng ngày sinh cùng `gold_release_id`, DQ-24 fail (registry đã di chuyển sau seal) và ghi FAILED đè release đang phục vụ | `record_load_run` không hạ SUCCESS; skip id đang active; DQ-24 đọc verdict lúc niêm phong; `ready()` dựa `daily_snapshot LOADED`; health gọi `/api/ready` (`5442950`) |
| 21–23/12 | topdev FAILED 3 đêm nhưng không ai biết | DEFERRED của TopCV làm audit trả sớm, skip Silver, che lỗi topdev | bỏ nhánh DEFERRED; DEFERRED tính như nguồn thiếu → PARTIAL (`cf5513d`) |
| 24–25/12 | TopCV vẫn 403 mỗi đêm | Cloudflare chặn sau ~30 request chi tiết; cookie mới chỉ kéo dài | batching đã bật lại giữ được tin; cần ít request hơn (listing-only) / nghỉ dài hơn |
| 20/12 | cohort phình khi replay | `_create_distinct` không bind source_job_id | bind + test |
| — | 298 entity rác từ bản vá REJECT | REJECT tạo entity mới | REJECT → UNMATCHED; tạo test |
| — | checksum Bronze báo sai 5/5 | hash nội dung giải nén thay vì file `.gz` | hash đúng raw `.gz` |
| — | nhiều tin mất vì incremental dừng ở card đầu khớp watermark | listing ghim tin trả phí (devwork) | `continue` qua trang rỗng, quét cửa sổ 2 trang |

---

## 11. Trạng thái hiện tại & việc còn mở (27/12/2026)

**Đang chạy tốt:**
- Web `/api/ready` 200, snapshot 26/12, `stale: false`; Gold 3 đêm liền SUCCESS (24–26/12).
- `system_health` phát hiện được web chết; audit không còn che lỗi (summary đêm 26/12 ghi `SUCCESS_WITH_FAILURES`, `deferred_sources: topcv`, `failed_sources: topdev`).
- Batching hoạt động: đêm 24/12 giữ 34 tin TopCV dù run FAILED.
- 442 test root OK, 39 test web OK.

**Còn mở:**
1. **TopCV**: cookie mới qua được ~8 trang listing nhưng vẫn 403 ở ~tin 30 chi tiết. Cooldown 900s. Hướng chưa làm: dùng `TOPCV_LISTING_ONLY=1` (lấy từ listing card, ít request), hoặc giãn delay, hoặc chia nhỏ theo buổi.
2. **TopDev đã chết**: topdev.vn → trang "tái định vị về Saramin". Chưa chuyển nguồn. Phương án đã phân tích: Saramin có JSON-LD `JobPosting` đầy đủ, search `https://saramin.vn/tim-kiem?keyword=IT&page=N` (30 trang). Nhưng thêm `saramin` phá `platform_key`/`UNKNOWN` và DDL/report; cần chốt hướng (thay hẳn hay thêm nền tảng thứ 10) rồi rebuild Gold.
3. **Cảnh báo Telegram** từ Hermes cron: `deliveries.db` chỉ có 1 dòng cũ, `dispatch_held.json` tồn tại → chưa xác minh được cảnh báo thật sự tới người dùng. Cần truy đường gửi.
4. 109 entity topdev NEW/UPDATED sẽ bị đánh STALE/CLOSED sau grace 10 ngày (~31/12) nếu site vẫn chết.

---

## 12. Nếu bạn là AI (Antigravity) đọc repo này — làm việc thế nào

1. **Đọc thứ tự:** `GUIDE.md` (file này) → `README.md` → `docs/project-structure.md` → `docs/bronze-design-stages.md` → `docs/silver-design-stages.md` → `docs/gold-design-stages.md` → `docs/web/` (nếu sửa web).
2. **Trước khi sửa, chạy test** để biết baseline: `lakehouse_env/bin/python -m unittest discover -s tests -p 'test_*.py'` (kỳ vọng 442 OK) và web test 39 passed.
3. **Đừng phá các gate ở mục 6.** Nếu phải đổi, cập nhật test tương ứng *cùng commit*.
4. **Không chạy lệnh production khi chưa hỏi:**
   - `python -m src.gold.run_gold_mart` **không có** `--no-schema --no-mark-missing-day` (sẽ chạy DDL/mark missing).
   - `airflow db init` (không chạy).
   - Không xoá/ghi đè dữ liệu Bronze/Silver/Gold cũ; dùng replay + release mới.
   - Không reset `data/state_store.db` / không xoá `entity_registry`.
5. **Không commit:** `.env`, cookie, `data/`, `backups/`, log, `lakehouse_env/`, `lo_portable/`.
6. **Quy ước code:**
   - Python 3.10, type hints `from __future__ import annotations`, docstring giải thích *lý do* chứ không mô tả lại code.
   - Tên field DB giữ snake_case; comment trong repo phần lớn tiếng Việt, log crawler tiếng Việt.
   - Test dùng `unittest` (không phải pytest) cho `tests/`; web dùng pytest.
   - Mỗi bản vá kèm test pin ca vừa sửa (xem `tests/test_gold_retry_guards.py` để thấy mẫu).
7. **Một regression thật để học:** nếu bản vá "dễ" làm DQ-24 luôn pass, bản vá đó **sai thiết kế** — hãy dừng lại và đo đúng thời điểm.
8. **Kiểm tra số liệu trước khi viết vào báo cáo.** Mọi con số phải từ DB/endpoint thật (`scripts/collect_report_data.py` là nguồn chuẩn).
9. **Khi sửa `apps/gold-web/server/*.py`**, nhớ web chạy từ `~/services/it-insight/current/` (bản copy), không phải repo — copy sang rồi `systemctl --user restart it-insight-web`.
10. **Tài liệu tham khảo cho mô tả hệ thống:** `docs/Bao_giai_thich_he_thong_full.md` và `docs/Thuong_giai_thich_he_thong_full.md` (viết cho người đọc, giọng đơn giản, có bản đồ luồng).

---

## 13. FAQ ngắn

- **"Web trắng trang dù dữ liệu còn?"** Gọi `curl -i http://127.0.0.1:8010/api/ready`. Nếu 503 trong khi `curl http://127.0.0.1:8010/api/dashboard` là 200 → lỗi nằm ở predicate ready (xem mục 3.5).
- **"Build Gold bị BLOCKED DQ-24?"** Xem `dq_result` → xem manifest Silver có `registry_divergence` chưa; nếu chưa (release cũ) thì phải replay Silver mới để sinh verdict, không được nới DQ.
- **"Crawler SUCCESS mà 0 tin?"** Có thể thật sự không có tin mới; kiểm nguồn khác/ngày khác, hoặc `records_ingested` thực trong `ingestion_runs` so với `ingestion_objects.sum(records_count)`.
- **"Muốn thêm 1 nền tảng?"** Xem checklist ở mục 4 (dòng "thêm/đổi nguồn crawl") — 8 chỗ phải sửa, chưa kể `dim_platform` key và báo cáo.
- **"Muốn chạy thử mà không đụng production?"** `--no-publish` cho `run_gold_mart`; `--dry-run` ở một số script; luôn backup `data/state_store.db` trước.
