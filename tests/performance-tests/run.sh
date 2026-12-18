#!/usr/bin/env sh
# Запуск k6-сценарію з HTML-звітом, JSON-підсумком і сирими метриками у reports/
# Використання: ./run.sh smoke-test   (ім'я файлу з tests/ без .js)
# REPORTS=reports-docker ./run.sh load-test  - зберегти результати в іншу папку
set -e
cd "$(dirname "$0")"
NAME="${1:-smoke-test}"
R="${REPORTS:-reports}"
mkdir -p "$R/raw"
export K6_WEB_DASHBOARD=true
export K6_WEB_DASHBOARD_EXPORT="$R/${NAME}-report.html"
k6 run --summary-export="$R/${NAME}-summary.json" \
  --out csv="$R/raw/${NAME}.csv.gz" "tests/${NAME}.js" 2>&1 | tee "$R/${NAME}-output.txt"
