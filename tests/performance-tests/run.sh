#!/usr/bin/env sh
# Запуск k6-сценарію з HTML-звітом і JSON-підсумком у reports/
# Використання: ./run.sh smoke-test   (ім'я файлу з tests/ без .js)
set -e
cd "$(dirname "$0")"
NAME="${1:-smoke-test}"
export K6_WEB_DASHBOARD=true
export K6_WEB_DASHBOARD_EXPORT="reports/${NAME}-report.html"
k6 run --summary-export="reports/${NAME}-summary.json" "tests/${NAME}.js" 2>&1 | tee "reports/${NAME}-output.txt"
