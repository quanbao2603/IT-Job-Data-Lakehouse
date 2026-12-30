# TLCN — Trọn bộ backup dự án Data Lakehouse

Branch này là bản backup đầy đủ của tiểu luận chuyên ngành "IT Job Data Lakehouse"
trước khi VPS bị dọn sạch. Ngày tạo: **2026-12-30** (giờ VN).

Toàn bộ dữ liệu được chụp trong lúc hệ thống **đã dừng ghi** (cron tạm dừng, DAG
Airflow pause, MinIO stop) nên các tầng nhất quán với nhau.

## Nội dung

| Thư mục | Nội dung | Dung lượng |
|---|---|---|
| `src/`, `dags/`, `scripts/`, `tests/`, `docs/`, `GUIDE.md` | Toàn bộ mã nguồn, DAG, script, tài liệu, luận văn (PDF/DOCX/PPTX/ảnh) | như repo `main` |
| `backup/control/state_store.db.gz` | SQLite metadata store: entity registry, review decisions, watermark, ingestion runs | 27 MB |
| `backup/control/airflow_db.sql.gz` | Metadata Airflow (DAG runs, task instances). Password hash của tài khoản đã bị xoá | 1,6 MB |
| `backup/gold/gold.dump.zst.00.part` … `.06.part` | `pg_dump -Fc` của database `lakehouse` (Gold, 21 bảng, snapshot 2026-12-30) | 571 MB |
| `backup/lakes/lakes.tar.zst.00.part` … `.06.part` | Object Bronze + Silver xuất qua S3 API (Parquet/JSON thật, không phải xl.meta của MinIO), đã dedupe theo nội dung + manifest map path → sha256 | 526 MB |
| `backup/thesis/thesis.tar.zst` | Bản build luận văn `/tmp/thesis` (out.docx 24 hình / 13 bảng + ảnh render) | 45 MB |
| `backup/services/services.tar.zst` | Mã Triển khai `it-insight` web/agent/streamlit (chỉ source + deploy, không có `.venv`) | 2,6 MB |
| `backup/ops/airflow_logs.tar.zst` | Log Airflow 4 DAG | 18 MB |
| `backup/ops/hermes_scripts.tar.zst` | Script cron Hermes (vieclam24h sweep, freshness, health, retention, backup, watchdog) | nhỏ |
| `backup/control/silver_local_meta.tar.zst` | Manifest JSON của Silver local (phần metadata, không có Parquet — Parquet đã nằm trong lakes) | 0,7 MB |
| `backup/control/ops_data.tar.zst` | `data/operational` + `data/agent_trace` | 0,6 MB |
| `backup/thesis/BAO_CAO_PHAN_CHIA_CONG_VIEC.docx/.pdf` | Báo cáo phân chia công việc | 6,9 MB |
| `backup/restore_lakes.py` | Script ghi lại object vào MinIO | nhỏ |

## KHÔNG có trong backup (do repo là PUBLIC)

Các file sau chứa bí mật nên **cố ý không đưa lên GitHub**:

- `.env` (MinIO `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`)
- `gold_db.env`, `~/airflow/airflow.env` (mật khẩu PostgreSQL `lakehouse`, `airflow`)
- `services/it-insight/config/web.env`, `services/it-insight-agent/config/agent.env` (API key AI)
- `src/crawlers/cookies/*` (cookie phiên TopCV, vieclam24h, devwork)

Khi dựng lại trên máy mới: tạo lại các file trên từ biến môi trường (xem
`GUIDE.md` mục "Biến môi trường"), không cần khôi phục từ đây.

## Cách khôi phục

```bash
# 1) Ghép các mảnh (mỗi file ≤ 90 MB, do GitHub chặn file > 100 MB)
cd backup/gold && cat gold.dump.zst.*.part > /tmp/gold.dump.zst \
  && zstd -d /tmp/gold.dump.zst -o /tmp/gold.dump

# 2) Dựng lại Gold (PostgreSQL)
createdb lakehouse
pg_restore -d lakehouse --no-owner --no-privileges /tmp/gold.dump

# 3) Dựng lại SQLite state store
gunzip -c backup/control/state_store.db.gz > data/state_store.db

# 4) Dựng lại MinIO (Bronze + Silver)
#    lakes.tar.zst chứa: blobs/<sha2>/<sha256> (nội dung file) và
#    manifest_bronze.jsonl / manifest_silver.jsonl (path -> sha256).
#    Dùng scripts/restore_lakes.py (xem file trong repo) để ghi lại object
#    đúng bucket + đúng path bằng S3 API của MinIO đang chạy.
cat backup/lakes/lakes.tar.zst.*.part > /tmp/lakes.tar.zst
mkdir -p /tmp/lakes && tar --zstd -xf /tmp/lakes.tar.zst -C /tmp/lakes
python backup/restore_lakes.py --lakes-dir /tmp/lakes \
  --endpoint localhost:9000 --access-key "$MINIO_ROOT_USER" --secret-key "$MINIO_ROOT_PASSWORD"

# 5) Dựng lại Airflow (tùy chọn)
gunzip -c backup/control/airflow_db.sql.gz | psql -d airflow
#    hoặc chỉ cần dòng DAG mới: dags/ đã có đủ trong repo

# 6) Giải nén các phần khác
tar --zstd -xf backup/thesis/thesis.tar.zst -C /tmp/thesis
tar --zstd -xf backup/services/services.tar.zst -C ~/
tar --zstd -xf backup/ops/airflow_logs.tar.zst -C ~/airflow
```

Các mảnh nén `.zst.*` phải được ghép theo thứ tự tên (`.aa` → `.ab` → ...)
trước khi giải nén. `backup/MANIFEST.json` liệt kê sha256 của từng mảnh để
kiểm tra sau khi clone.

## Kiểm chứng nhanh

```bash
cd backup && sha256sum -c MANIFEST.sha256
pg_restore -l /tmp/gold.dump | head -20          # danh sách bảng trong dump
tar --zstd -tf /tmp/lakes.tar.zst | head          # nội dung lakes
```
