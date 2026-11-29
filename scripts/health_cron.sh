#!/usr/bin/env bash
# 04:00 audit: Bronze, Silver, Gold, web and the agent, with the safe fixes applied.
# Silent when healthy; prints what it changed or could not fix.
set -uo pipefail
cd /home/womcloud/IT-Job-Data-Lakehouse || exit 1
set -a
# shellcheck disable=SC1090
. "$HOME/airflow/airflow.env"
set +a
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

out=$(lakehouse_env/bin/python scripts/system_health.py 2>&1)
status=$?
if [ $status -eq 0 ]; then
  [ -n "$out" ] && echo "$out"
  exit 0
fi
echo "KIỂM TRA HỆ THỐNG CẦN XỬ LÝ"
echo "$out" | tail -20
exit 1
