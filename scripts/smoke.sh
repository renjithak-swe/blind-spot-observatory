#!/usr/bin/env bash
# Boots the real images (db -> migrate -> api, and the web image) and asks them questions.
# The other tests run the code from the checkout; this is the one that runs what would ship.
# Disposable compose project bso-smoke: fresh volumes, no published ports, removed on exit.
set -euo pipefail
cd "$(dirname "$0")/.."
compose=(docker compose -p bso-smoke -f infra/docker-compose.yml -f infra/docker-compose.smoke.yml)
web=bso-smoke-web
cleanup() {
  rc=$?
  if [ "$rc" -ne 0 ]; then
    "${compose[@]}" logs --tail 50 || true
    docker logs --tail 50 "$web" || true
  fi
  docker rm -f "$web" >/dev/null 2>&1 || true
  "${compose[@]}" down -v >/dev/null 2>&1 || true
  exit "$rc"
}
trap cleanup EXIT

"${compose[@]}" up -d --quiet-pull --build --wait api
# /health proves the process is up; the list proves it reaches the migrated database.
"${compose[@]}" exec -T api python - <<'PY'
import json, urllib.request
for path in ("/health", "/api/v1/investigations"):
    with urllib.request.urlopen("http://127.0.0.1:8000" + path, timeout=10) as r:
        json.load(r)
        print("smoke: api", path, r.status)
PY

docker build -q -t bso-smoke-web:ci apps/web >/dev/null
docker run -d --name "$web" --read-only --tmpfs /tmp bso-smoke-web:ci >/dev/null
get() { docker exec "$web" wget -q -S -O - "http://127.0.0.1:8080$1" 2>&1; }
for _ in $(seq 20); do get / >/dev/null && break; sleep 1; done
page=$(get /map)  # a client-side route must serve the app
grep -q 'id="root"' <<<"$page"
grep -qi 'Content-Security-Policy:' <<<"$page"
if get /assets/missing.js >/dev/null; then echo "smoke: a missing asset must be a 404" >&2; exit 1; fi
echo "smoke: ok"
