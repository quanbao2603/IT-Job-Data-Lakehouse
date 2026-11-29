"""Collect every number the report needs, from the same sources the dashboard reads.

Queries are written to finish in seconds: the obvious NOT EXISTS over v_job_snapshot takes over
forty seconds and was what hung the first attempt, so the one membership test uses a pre-aggregated
join instead, and completeness is taken from /api/quality where it is already computed with indexes.
"""
import glob
import json
import os
import sqlite3
import subprocess
import sys
import time
import urllib.request

PROJECT_ROOT = "/home/womcloud/IT-Job-Data-Lakehouse"
sys.path.insert(0, PROJECT_ROOT)
os.chdir(PROJECT_ROOT)

import psycopg2
import pyarrow.parquet as pq

from src.storage.atomic_writer import load_env_file

load_env_file()
out: dict = {}

conn = psycopg2.connect(
    host="127.0.0.1", port="5432", dbname=os.environ["GOLD_DB_NAME"],
    user=os.environ["GOLD_DB_READER_USER"], password=os.environ["GOLD_DB_READER_PASSWORD"],
)
conn.set_session(readonly=True)
cur = conn.cursor()
cur.execute("set statement_timeout = '120s'")

cur.execute("select gold_release_id, snapshot_date, switched_at, previous_release from gold_control.active_release")
rel, snap, switched, previous = cur.fetchone()
out["release"], out["snapshot"], out["previous_release"] = rel, str(snap), previous
out["switched_at"] = str(switched)
cur.execute("select distinct silver_release_id from gold.v_job_snapshot where gold_release_id=%s", (rel,))
out["silver_release"] = cur.fetchone()[0]

cur.execute("select count(*), count(distinct company_key) from gold.v_job_snapshot where gold_release_id=%s", (rel,))
out["jobs"], out["companies"] = (int(x) for x in cur.fetchone())
cur.execute("select count(*) from gold.dim_skill where not is_unknown")
out["skills"] = int(cur.fetchone()[0])
cur.execute("""select count(*), percentile_cont(0.5) within group (order by salary_midpoint_vnd)
               from gold.v_job_snapshot where gold_release_id=%s and salary_midpoint_vnd is not null""", (rel,))
samples, median = cur.fetchone()
out["salary_samples"], out["salary_median_m"] = int(samples), round(float(median) / 1e6, 1)

cur.execute("""select p.platform_name, count(distinct f.job_key) c from gold.fact_job_platform_daily f
               join gold.dim_platform p using(platform_key) group by 1 order by 2 desc""")
out["platforms"] = [(n, int(c)) for n, c in cur.fetchall()]

cur.execute("""select count(*) filter (where last_seen_at >= now() - interval '7 days'),
                      count(*) filter (where last_seen_at >= now() - interval '14 days'),
                      count(*) filter (where last_seen_at >= now() - interval '30 days')
               from gold.v_job_snapshot where gold_release_id=%s""", (rel,))
out["fresh_7"], out["fresh_14"], out["fresh_30"] = (int(x) for x in cur.fetchone())

cur.execute("select count(*) filter (where passed), count(*) from gold_control.dq_result where gold_release_id=%s", (rel,))
out["dq_passed"], out["dq_total"] = (int(x) for x in cur.fetchone())
cur.execute("select count(*) from gold_control.dq_result where gold_release_id=%s and severity='WARN'", (rel,))
out["dq_warn_checks"] = int(cur.fetchone()[0])

cur.execute("""select s.skill_name, count(*) c from gold.fact_job_skill_daily f
               join gold.dim_skill s using(skill_key) group by 1 order by 2 desc limit 12""")
out["top_skills"] = [(n, int(c)) for n, c in cur.fetchall()]
cur.execute("""select j.city_bucket, count(*) c from gold.v_job_snapshot s
               join gold.dim_job j on j.job_key=s.job_key where s.gold_release_id=%s
               group by 1 order by 2 desc limit 8""", (rel,))
out["top_cities"] = [(n, int(c)) for n, c in cur.fetchall()]
cur.execute("""select coalesce(j.job_level,'UNKNOWN'), count(*) c from gold.v_job_snapshot s
               join gold.dim_job j on j.job_key=s.job_key where s.gold_release_id=%s
               group by 1 order by 2 desc limit 7""", (rel,))
out["levels"] = [(n, int(c)) for n, c in cur.fetchall()]
cur.execute("""select c.company_display_name, count(*) c from gold.v_job_snapshot s
               join gold.dim_company c on c.company_key=s.company_key
               where s.gold_release_id=%s and not c.is_unknown group by 1 order by 2 desc limit 10""", (rel,))
out["top_companies"] = [(n, int(c)) for n, c in cur.fetchall()]

cur.execute("""select date_trunc('week', j.canonical_posted_date)::date d, count(*) c
               from gold.v_job_snapshot s join gold.dim_job j on j.job_key=s.job_key
               where s.gold_release_id=%s and j.canonical_posted_date >= current_date - 70
               group by 1 order by 1""", (rel,))
out["weekly"] = [(str(d), int(c)) for d, c in cur.fetchall()]

cur.execute("""with recent as (select skill_key, count(*) c from gold.fact_job_skill_daily
                 where snapshot_date >= current_date - 28 group by 1),
                prior as (select skill_key, count(*) c from gold.fact_job_skill_daily
                 where snapshot_date >= current_date - 56 and snapshot_date < current_date - 28 group by 1)
               select s.skill_name, coalesce(r.c,0)::int, coalesce(p.c,0)::int
               from gold.dim_skill s left join recent r using(skill_key) left join prior p using(skill_key)
               where coalesce(r.c,0) >= 10 and coalesce(p.c,0) >= 10
               order by (coalesce(r.c,0)::float / greatest(coalesce(p.c,0),1)) desc limit 8""")
out["rising_skills"] = [(n, r, p) for n, r, p in cur.fetchall()]

cur.execute("""select count(*) from gold.v_job_snapshot s
               left join (select distinct job_key from gold.fact_job_skill_daily) f on f.job_key = s.job_key
               where s.gold_release_id=%s and f.job_key is null""", (rel,))
out["no_skills"] = int(cur.fetchone()[0])
cur.execute("""select count(*) from gold.fact_job_skill_daily f
               left join gold.dim_job j on j.job_key=f.job_key where j.job_key is null""")
out["orphan_skill_facts"] = int(cur.fetchone()[0])
cur.execute(r"""select count(*) from gold.v_job_snapshot s join gold.dim_job j on j.job_key=s.job_key
                where s.gold_release_id=%s and j.canonical_title ~ '\m[a-zà-ỹ]{16,}\M'""", (rel,))
out["glued_titles"] = int(cur.fetchone()[0])
cur.execute("""select count(*) from (select j.canonical_title, s.company_key, j.city_bucket
               from gold.v_job_snapshot s join gold.dim_job j on j.job_key=s.job_key
               where s.gold_release_id=%s group by 1,2,3 having count(*)>1) t""", (rel,))
out["duplicate_groups"] = int(cur.fetchone()[0])
cur.execute("""select count(*) from gold.v_job_snapshot where gold_release_id=%s
               and salary_midpoint_vnd is not null and canonical_salary_min_vnd > canonical_salary_max_vnd""", (rel,))
out["salary_inverted"] = int(cur.fetchone()[0])
conn.close()

with urllib.request.urlopen("http://127.0.0.1:8010/api/quality", timeout=30) as response:
    quality = json.load(response)
out["completeness"] = quality["completeness"]
out["meta_web"] = quality["meta"]

def probe(path):
    started = time.time()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:8010{path}", timeout=25) as response:
            response.read(200)
            return response.status, int((time.time() - started) * 1000)
    except Exception:
        return 0, 0
out["web_probe"] = {p: probe(p) for p in (
    "/api/dashboard", "/api/trends", "/api/jobs?limit=20", "/api/skills", "/api/quality", "/api/companies")}

db = sqlite3.connect("data/state_store.db")
out["entities"] = db.execute("select count(*) from entity_registry").fetchone()[0]
out["review_required"] = db.execute("select count(*) from silver_entity_links where match_status='REVIEW_REQUIRED'").fetchone()[0]
out["links"] = db.execute("select count(*) from silver_entity_links").fetchone()[0]
out["decisions"] = db.execute("select count(*) from silver_review_decisions").fetchone()[0]
out["compactions"] = db.execute("select count(*) from compaction_audit_logs").fetchone()[0]
out["runs_failed_7d"] = db.execute("select count(*) from ingestion_runs where status='FAILED' and started_at >= datetime('now','-7 day')").fetchone()[0]
out["recent_runs"] = [tuple(r) for r in db.execute(
    """select source_name, status, records_ingested, substr(started_at,12,5)
       from ingestion_runs where started_at >= datetime('now','-1 day')
       order by source_name, started_at desc""")]
db.close()

releases = [p for p in os.listdir("data/silver")
            if os.path.isdir(f"data/silver/{p}") and p not in
            {"releases", "audit_logs", "entities", "entity_links", "observations", "quarantine"}]
out["silver_releases"] = len(releases)
newest = max(releases, key=lambda n: os.path.getmtime(f"data/silver/{n}"))
def rows_in(part):
    files = glob.glob(f"data/silver/{newest}/{part}/**/*.parquet", recursive=True)
    return sum(pq.read_table(f).num_rows for f in files)
obs, quar = rows_in("observations"), rows_in("quarantine")
out["quarantine_pct"] = round(100 * quar / max(1, obs + quar), 2)
out["silver_obs_newest"] = obs
out["silver_bytes"] = sum(
    os.path.getsize(os.path.join(root, f))
    for root, _, files in os.walk("data/silver") for f in files if os.path.isfile(os.path.join(root, f)))

from minio import Minio
client = Minio(os.getenv("MINIO_ENDPOINT", "localhost:9000").replace("http://", ""),
               os.getenv("MINIO_ROOT_USER"), os.getenv("MINIO_ROOT_PASSWORD"), secure=False)
objs = raw = 0
size = 0
for item in client.list_objects("bronze", recursive=True):
    if item.object_name.startswith("archive/"):
        continue
    if item.object_name.startswith("raw/"):
        raw += 1
    else:
        objs += 1
    size += item.size or 0
out["bronze_objects"], out["raw_objects"], out["bronze_gb"] = objs, raw, round(size / 1e9, 2)

out["head"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
out["commits"] = int(subprocess.run(["git", "rev-list", "--count", "HEAD"], capture_output=True, text=True).stdout.strip())
tests = subprocess.run(["lakehouse_env/bin/python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
                       capture_output=True, text=True)
out["tests"] = [line for line in tests.stderr.strip().splitlines() if line.startswith(("Ran", "OK", "FAILED"))]

print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
