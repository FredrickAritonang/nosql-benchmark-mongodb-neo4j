#!/usr/bin/env bash
# Usage: ./run_all.sh [N_RECORDS] [REPS]   -- fresh containers + volumes for every repetition
set -euo pipefail
N=${1:-100000}; REPS=${2:-3}
python -m pip install -q -r benchmark/requirements.txt
wait_healthy() { until [ "$(docker inspect -f '{{.State.Health.Status}}' "$1")" = healthy ]; do sleep 3; done; }
for r in $(seq 1 "$REPS"); do
  echo "=== repetition $r/$REPS ==="
  docker compose down -v >/dev/null 2>&1 || true
  docker compose up -d
  wait_healthy bench-mongo; wait_healthy bench-neo4j
  python benchmark/bench_mongo.py --n "$N" --rep "$r"
  python benchmark/bench_neo4j.py --n "$N" --rep "$r"
done
docker compose down
python benchmark/analyze.py
