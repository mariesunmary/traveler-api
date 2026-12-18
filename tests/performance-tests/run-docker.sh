#!/usr/bin/env bash
# Запуск k6-сценаріїв проти контейнеризованого API (docker compose up -d у корені проєкту).
# Перед кожним тестом очищає БД, під час тесту кожні 5 с записує docker stats.
# Результати: reports-docker/ (вивід k6, HTML, JSON), reports-docker/stats/ (docker stats)
# Використання: ./run-docker.sh smoke-test [load-test stress-test spike-test endurance-test]
set -e
cd "$(dirname "$0")"
DB_USER=$(grep -E '^DB_USER=' ../../.env | cut -d= -f2)
DB_NAME=$(grep -E '^DB_NAME=' ../../.env | cut -d= -f2)
mkdir -p reports-docker/stats
for NAME in "${@:-smoke-test}"; do
  docker exec traveler_db psql -q -U "$DB_USER" -d "$DB_NAME" -c "TRUNCATE travel_plans CASCADE"
  (while true; do
     docker stats --no-stream --format '{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.NetIO}},{{.PIDs}}' | sed "s/^/$(date +%s),/"
     sleep 5
   done) > "reports-docker/stats/${NAME}-stats.csv" &
  STATS_PID=$!
  echo "=== ${NAME}: start $(date +%H:%M:%S)"
  REPORTS=reports-docker ./run.sh "$NAME" || true
  kill "$STATS_PID" 2>/dev/null || true
  echo "=== ${NAME}: done $(date +%H:%M:%S)"
  sleep 20
done
