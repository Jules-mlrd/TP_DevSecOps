#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:5001}"

echo "Running supervision checks on ${BASE_URL}/health"

for i in $(seq 1 10); do
  code=$(curl -s -o /dev/null -w "%{http_code}" "${BASE_URL}/health")
  if [[ "${code}" != "200" ]]; then
    echo "KO: health returned ${code}"
    exit 1
  fi
  sleep 1
done

echo "OK: supervision checks passed"

