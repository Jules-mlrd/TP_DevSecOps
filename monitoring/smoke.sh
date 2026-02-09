#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:5001}"

echo "Running smoke check on ${BASE_URL}/health"
curl -fsS "${BASE_URL}/health" | tee smoke.json

