#!/usr/bin/env sh
set -eu

MODE="${1:-normal}"
COUNT="${2:-10}"
DELAY="${3:-0.25}"
BASE_URL="${BASE_URL:-http://localhost:8080}"

i=1
while [ "$i" -le "$COUNT" ]; do
  curl -sS -o /tmp/lgtm-lab-response.json -w "[$i/$COUNT] $MODE -> HTTP %{http_code}\n" \
    -H "content-type: application/json" \
    -d "{\"mode\":\"$MODE\"}" \
    "$BASE_URL/checkout"
  sleep "$DELAY"
  i=$((i + 1))
done

