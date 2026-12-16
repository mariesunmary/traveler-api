#!/usr/bin/env sh
# Запуск k6-сценарію з HTML-звітом, JSON-підсумком і сирими метриками у reports/
# Використання: ./run.sh smoke-test   (ім'я файлу з tests/ без .js)
set -e
cd "$(dirname "$0")"
NAME="${1:-smoke-test}"
mkdir -p reports/raw
export K6_WEB_DASHBOARD=true
export K6_WEB_DASHBOARD_EXPORT="reports/${NAME}-report.html"
k6 run --summary-export="reports/${NAME}-summary.json" \
  --out csv="reports/raw/${NAME}.csv.gz" "tests/${NAME}.js" 2>&1 | tee "reports/${NAME}-output.txt"
