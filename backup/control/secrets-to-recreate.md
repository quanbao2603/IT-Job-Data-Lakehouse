# Biến môi trường cần tạo lại (CHỈ tên biến, không có giá trị)

Các file sau KHÔNG nằm trong backup (repo PUBLIC). Khi dựng lại trên máy mới, tạo
lại từng file với đúng tên biến dưới đây rồi điền giá trị thật của bạn.

## ~/IT-Job-Data-Lakehouse/.env (MinIO + crawler)
LAKEHOUSE_BRONZE_BATCH_RECORDS
MINIO_BRONZE_BUCKET
MINIO_BROWSER_REDIRECT_URL
MINIO_ENDPOINT
MINIO_LANDING_BUCKET
MINIO_ROOT_PASSWORD
MINIO_ROOT_USER
MINIO_SECURE

## ~/gold_db.env (PostgreSQL Gold)
GOLD_READER_PASSWORD
GOLD_WRITER_PASSWORD

## ~/airflow/airflow.env (Airflow + Gold + cảnh báo)
AIRFLOW_HOME
AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION
AIRFLOW__CORE__EXECUTOR
AIRFLOW__CORE__LOAD_EXAMPLES
AIRFLOW__DATABASE__SQL_ALCHEMY_CONN
AIRFLOW__WEBSERVER__EXPOSE_CONFIG
ALERT_CHANNEL
ALERT_ENABLED
GOLD_DB_HOST
GOLD_DB_NAME
GOLD_DB_PASSWORD
GOLD_DB_PORT
GOLD_DB_READER_PASSWORD
GOLD_DB_READER_USER
GOLD_DB_USER
GOLD_HISTORY_LOOKBACK_DAYS
GOLD_HISTORY_STRICT
LAKEHOUSE_GOLD_ENABLED
LAKEHOUSE_INCREMENTAL_MAX_PAGES
LAKEHOUSE_MAX_ACTIVE_TASKS
LAKEHOUSE_PROJECT_ROOT
LAKEHOUSE_PYTHON
LAKEHOUSE_SILVER_ENABLED
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID

## ~/services/it-insight/config/web.env (web tier)
AGENT_API_URL
GOLD_DB_* (reader, host/port/db) — xem config/web.env gốc trên VPS trước khi xoá

## ~/services/it-insight-agent/config/agent.env (agent AI)
AGENT_LLM_BASE_URL
AGENT_LLM_MODEL
AGENT_LLM_PROVIDER
AGENT_MAX_ROWS
AGENT_MAX_STEPS
AGENT_SQL_TIMEOUT_MS
GOLD_DB_HOST
GOLD_DB_NAME
GOLD_DB_PORT
GOLD_DB_READER_PASSWORD
GOLD_DB_READER_USER
OPENAI_API_KEY

## Cookie crawler (đặt trong src/crawlers/cookies/)
topcv_cookie.txt
vieclam24h_cookie (xem src/crawlers/cookies/ gốc)
devworks_cookie.txt

## Ghi chú
- `backup/control/systemd-user.tar.zst` chứa 3 unit `it-insight-*.service`
  (đã bỏ EnvironmentFile — chỉ là con trỏ tới file env, không chứa bí mật).
- API key AI nằm ở `~/services/it-insight-agent/config/agent.env` (mode 600).
