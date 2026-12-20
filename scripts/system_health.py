"""One pass over Bronze, Silver, Gold and the web tier; fix what is safely fixable.

Run daily at 04:00 (after the 02:00 pipeline, before anyone reads the dashboard). It prints
nothing when everything is healthy, so a quiet morning means a verified system; anything it
changed or could not fix is reported.

Safe fixes it performs on its own:
  * triage links waiting for review (deterministic rule, see triage_review_queue)
  * compact old Bronze partitions and expire raw copies / logs past retention
  * restart the user services that serve the dashboard when they are down
  * re-run compaction audit pruning only — never re-publishes Gold on its own

It never deletes business data and never rewrites a published release.

    lakehouse_env/bin/python scripts/system_health.py [--json] [--no-fix]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

WEB = "http://127.0.0.1:8010"
AGENT = "http://127.0.0.1:8021"
SERVICES = ("it-insight-web", "it-insight-agent", "it-insight-streamlit")
MIN_FREE_GB = 8


def _env() -> dict:
    """systemctl --user needs the session bus even when this runs from cron."""
    env = dict(os.environ)
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    return env


def run(cmd: list[str], timeout: int = 300) -> tuple[int, str]:
    try:
        done = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True,
                              timeout=timeout, env=_env())
        return done.returncode, (done.stdout or "") + (done.stderr or "")
    except Exception as exc:  # pragma: no cover - environment dependent
        return 1, f"{type(exc).__name__}: {exc}"


def http(url: str, timeout: float = 20.0) -> tuple[int, float, str]:
    started = datetime.now()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            body = response.read(4000).decode("utf-8", "replace")
            return response.status, (datetime.now() - started).total_seconds(), body
    except urllib.error.HTTPError as exc:
        return exc.code, 0.0, ""
    except Exception:
        return 0, 0.0, ""


def service_active(name: str) -> bool:
    code, out = run(["systemctl", "--user", "is-active", f"{name}.service"], timeout=30)
    return out.strip() == "active"


def gold_checks() -> dict:
    import psycopg2

    conn = psycopg2.connect(
        host=os.getenv("GOLD_DB_HOST", "127.0.0.1"),
        port=os.getenv("GOLD_DB_PORT", "5432"),
        dbname=os.environ["GOLD_DB_NAME"],
        user=os.environ["GOLD_DB_READER_USER"],
        password=os.environ["GOLD_DB_READER_PASSWORD"],
    )
    out: dict = {}
    try:
        conn.set_session(readonly=True)
        cur = conn.cursor()
        cur.execute("select gold_release_id, snapshot_date from gold_control.active_release")
        row = cur.fetchone()
        out["release"] = row[0] if row else None
        out["snapshot_date"] = str(row[1]) if row else None
        if not row:
            out["problem"] = "no active release"
            return out
        release = row[0]
        out["snapshot_age_days"] = (date.today() - row[1]).days

        cur.execute("select count(*) filter (where passed), count(*) from gold_control.dq_result where gold_release_id=%s", (release,))
        passed, total = cur.fetchone()
        out["dq_passed"], out["dq_total"] = int(passed), int(total)

        cur.execute("select count(*), count(distinct company_key) from gold.v_job_snapshot where gold_release_id=%s", (release,))
        out["jobs"], out["companies"] = (int(x) for x in cur.fetchone())

        cur.execute("""select count(*) from gold.fact_job_skill_daily f
                       left join gold.dim_job j using(job_key) where j.job_key is null""")
        out["orphan_skill_facts"] = int(cur.fetchone()[0])
        cur.execute("""select count(*) from gold.fact_job_platform_daily f
                       left join gold.dim_job j using(job_key) where j.job_key is null""")
        out["orphan_platform_facts"] = int(cur.fetchone()[0])

        cur.execute("""select count(*) from gold.v_job_snapshot where gold_release_id=%s
                       and canonical_salary_min_vnd is not null
                       and canonical_salary_min_vnd > canonical_salary_max_vnd""", (release,))
        out["salary_inverted"] = int(cur.fetchone()[0])

        cur.execute(r"""select count(*) from gold.v_job_snapshot s join gold.dim_job j on j.job_key=s.job_key
                        where s.gold_release_id=%s and j.canonical_title ~ '\m[a-zà-ỹ]{16,}\M'""", (release,))
        out["glued_titles"] = int(cur.fetchone()[0])

        cur.execute("""select count(*) from (select j.canonical_title, s.company_key, j.city_bucket
                       from gold.v_job_snapshot s join gold.dim_job j on j.job_key=s.job_key
                       where s.gold_release_id=%s group by 1,2,3 having count(*)>1) t""", (release,))
        out["duplicate_groups"] = int(cur.fetchone()[0])
    finally:
        conn.close()
    return out


def silver_checks() -> dict:
    import sqlite3

    db = sqlite3.connect(os.getenv("LAKEHOUSE_STATE_DB_PATH", str(PROJECT_ROOT / "data/state_store.db")))
    out: dict = {}
    try:
        out["review_required"] = db.execute(
            "select count(*) from silver_entity_links where match_status='REVIEW_REQUIRED'"
        ).fetchone()[0]
        out["entities"] = db.execute("select count(*) from entity_registry").fetchone()[0]
        out["failed_runs_24h"] = db.execute(
            "select count(*) from ingestion_runs where status='FAILED' "
            "and started_at >= datetime('now','-1 day')"
        ).fetchone()[0]
        out["running_runs"] = db.execute(
            "select count(*) from ingestion_runs where status='RUNNING'"
        ).fetchone()[0]
        out["compaction_rows_7d"] = db.execute(
            "select count(*) from compaction_audit_logs where executed_at >= datetime('now','-7 day')"
        ).fetchone()[0]
    finally:
        db.close()
    root = Path(os.getenv("LAKEHOUSE_SILVER_ROOT", PROJECT_ROOT / "data" / "silver"))
    releases = [p for p in root.iterdir() if p.is_dir() and p.name not in
                {"releases", "audit_logs", "entities", "entity_links", "observations", "quarantine"}]
    # Quarantine share of the newest release: a parser regression shows up here first.
    newest = max(releases, key=lambda item: item.stat().st_mtime) if releases else None
    if newest is not None:
        import glob

        import pyarrow.parquet as pq

        def rows_in(part: str) -> int:
            files = glob.glob(str(newest / part / "**" / "*.parquet"), recursive=True)
            return sum(pq.read_table(path).num_rows for path in files)

        observed, quarantined = rows_in("observations"), rows_in("quarantine")
        out["quarantine_pct"] = round(100 * quarantined / max(1, observed + quarantined), 2)
    out["silver_releases"] = len(releases)
    out["silver_gb"] = round(sum(f.stat().st_size for f in root.rglob("*") if f.is_file()) / 1e9, 2)
    return out


def bronze_checks() -> dict:
    import hashlib
    import sqlite3

    from minio import Minio

    from src.storage.atomic_writer import load_env_file

    load_env_file()
    client = Minio(
        os.getenv("MINIO_ENDPOINT", "localhost:9000").replace("http://", ""),
        access_key=os.getenv("MINIO_ROOT_USER"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
        secure=os.getenv("MINIO_SECURE", "false").lower() == "true",
    )
    objects = raw = 0
    size = 0
    for item in client.list_objects(os.getenv("MINIO_BRONZE_BUCKET", "bronze"), recursive=True):
        if item.object_name.startswith("archive/"):
            continue
        if item.object_name.startswith("raw/"):
            raw += 1
        else:
            objects += 1
        size += item.size or 0

    # Read a few objects back and compare the stored checksum. The writer stores sha256 of the
    # gzipped file, so the bytes on the wire are what must match — hashing the decompressed text
    # reports a false alarm on every object.
    db = sqlite3.connect(os.getenv("LAKEHOUSE_STATE_DB_PATH", str(PROJECT_ROOT / "data/state_store.db")))
    good = bad = 0
    try:
        rows = db.execute(
            """select object_key, checksum_sha256 from ingestion_objects
               where is_compacted = 0 and checksum_sha256 is not null
               order by committed_at desc limit 3"""
        ).fetchall()
        for key, expected in rows:
            try:
                response = client.get_object(os.getenv("MINIO_BRONZE_BUCKET", "bronze"), key)
                payload = response.read()
                response.close()
                response.release_conn()
                if hashlib.sha256(payload).hexdigest() == expected:
                    good += 1
                else:
                    bad += 1
            except Exception:
                bad += 1
    finally:
        db.close()

    return {
        "bronze_objects": objects,
        "raw_objects": raw,
        "bronze_gb": round(size / 1e9, 2),
        "checksum_ok": good,
        "checksum_bad": bad,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit and self-heal the lakehouse")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--no-fix", action="store_true")
    args = parser.parse_args(argv)

    findings: list[str] = []
    fixes: list[str] = []
    report: dict = {"checked_at": datetime.now().isoformat(timespec="seconds")}

    # --- platform ---
    usage = shutil.disk_usage("/")
    free_gb = usage.free / 1e9
    report["disk_free_gb"] = round(free_gb, 1)
    if free_gb < MIN_FREE_GB:
        findings.append(f"đĩa chỉ còn {free_gb:.1f} GB")

    for service in SERVICES:
        if not service_active(service):
            findings.append(f"{service} không chạy")
            if not args.no_fix:
                run(["systemctl", "--user", "restart", f"{service}.service"], timeout=120)
                if service_active(service):
                    fixes.append(f"khởi động lại {service}")
                else:
                    findings.append(f"{service} vẫn không lên sau khi restart")

    # --- web ---
    for path, budget in (("/", 3.0), ("/api/dashboard", 2.0), ("/api/trends", 2.0), ("/api/quality", 2.0)):
        status, seconds, _ = http(f"{WEB}{path}")
        if status != 200:
            findings.append(f"GET {path} trả {status or 'không phản hồi'}")
        elif seconds > budget:
            findings.append(f"GET {path} mất {seconds:.1f}s (ngưỡng {budget}s)")
        report[f"web{path}"] = f"{status} {seconds:.2f}s"
    # /api/ready is the gate the UI itself uses: when it answers 503 the dashboard shows
    # "Chưa thể tải dữ liệu" even though every other endpoint still returns 200 from the
    # previous release. Report it in those words, not as a generic data drift.
    ready_status, ready_seconds, ready_body = http(f"{WEB}/api/ready")
    report["web/api/ready"] = f"{ready_status} {ready_seconds:.2f}s"
    if ready_status != 200:
        findings.append(
            f"WEB ĐANG KHÔNG PHỤC VỤ ĐƯỢC: /api/ready trả {ready_status} — giao diện hiện "
            f"'Chưa thể tải dữ liệu' ({ready_body[:140]})"
        )
    status, _, body = http(f"{AGENT}/ready")
    report["agent_ready"] = status
    if status != 200 or '"ready"' not in body:
        findings.append("trợ lý AI không ở trạng thái ready")

    # --- data tiers ---
    gold = gold_checks()
    report["gold"] = gold
    if gold.get("problem"):
        findings.append(f"Gold: {gold['problem']}")
    if gold.get("dq_total") and gold.get("dq_passed") != gold.get("dq_total"):
        findings.append(f"DQ {gold['dq_passed']}/{gold['dq_total']} — có kiểm tra không đạt")
    if gold.get("snapshot_age_days", 0) > 2:
        findings.append(f"Gold snapshot cũ {gold['snapshot_age_days']} ngày")
    for key, label in (("orphan_skill_facts", "fact kỹ năng mồ côi"),
                       ("orphan_platform_facts", "fact nền tảng mồ côi"),
                       ("salary_inverted", "lương min > max")):
        if gold.get(key):
            findings.append(f"Gold: {gold[key]} {label}")
    if gold.get("jobs", 0) < 1000:
        findings.append(f"Gold chỉ còn {gold.get('jobs')} tin — nghi thiếu dữ liệu")

    silver = silver_checks()
    report["silver"] = silver
    # Gold and Silver must agree: a partial publish leaves the dashboard short without any error.
    entity_count = silver.get("entities") or 0
    if entity_count and gold.get("jobs"):
        drift = abs(gold["jobs"] - entity_count)
        report["entity_drift"] = drift
        if drift > max(5, int(entity_count * 0.005)):
            findings.append(f"Gold {gold['jobs']} tin lệch {drift} so với Silver {entity_count} entity")
    if silver["review_required"] > 0 and not args.no_fix:
        code, out = run([sys.executable, "scripts/triage_review_queue.py", "--apply"], timeout=900)
        if code == 0 and '"applied"' in out:
            fixes.append(f"triage {silver['review_required']} liên kết chờ duyệt")
        else:
            findings.append("triage hàng đợi review thất bại")
    if silver["compaction_rows_7d"] == 0 and not args.no_fix:
        code, _ = run([sys.executable, "scripts/compact_bronze.py", "--window-days", "30"], timeout=3600)
        if code == 0:
            fixes.append("chạy compaction Bronze (7 ngày qua chưa có bản ghi)")
        else:
            findings.append("compaction Bronze thất bại")
    if silver.get("quarantine_pct", 0) > 5:
        findings.append(f"Silver quarantine {silver['quarantine_pct']:.1f}% (>5%)")
    if silver["running_runs"] > 0:
        findings.append(f"{silver['running_runs']} run đang treo ở RUNNING")

    bronze = bronze_checks()
    report["bronze"] = bronze
    if bronze["bronze_objects"] == 0:
        findings.append("Bronze rỗng")
    if bronze["checksum_bad"]:
        findings.append(f"Bronze: {bronze['checksum_bad']} object sai checksum khi đọc lại")

    # --- retention housekeeping ---
    if not args.no_fix:
        for label, cmd in (
            ("Silver retention", [sys.executable, "scripts/silver_retention.py", "--apply"]),
            ("raw retention", [sys.executable, "scripts/raw_retention.py", "--apply"]),
        ):
            code, out = run(cmd, timeout=1800)
            if code == 0 and ('"pruned_count": 0' not in out and '"expired_objects": 0' not in out):
                fixes.append(f"{label}: dọn bớt tệp cũ")

    report["findings"] = findings
    report["fixes"] = fixes
    report["status"] = "OK" if not findings else "ATTENTION"

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        if fixes:
            print("Đã tự sửa: " + "; ".join(fixes))
        if findings:
            print("Cần xem: " + "; ".join(findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
