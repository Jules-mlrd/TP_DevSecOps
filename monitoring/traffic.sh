#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:5001}"

echo "[traffic] normal traffic"
for i in $(seq 1 30); do
  curl -fsS "$BASE_URL/health" >/dev/null
done

# Trafic applicatif (adapter à vos endpoints)
# Ici on appelle simplement /items via le catalog ou l'api-gateway suivant BASE_URL.
curl -s "$BASE_URL/items" >/dev/null || true

# Mode “suspect” : activez-le uniquement pour tester la gate
if [ "${SUSPECT_MODE:-0}" = "1" ]; then
  echo "[traffic] suspect traffic"
  curl -s "$BASE_URL/search?q=abc" >/dev/null || true
  curl -s "$BASE_URL/report?file=../../etc/passwd" >/dev/null || true
  curl -s "$BASE_URL/debug/run?cmd=id" >/dev/null || true
fi

echo "[traffic] done"

