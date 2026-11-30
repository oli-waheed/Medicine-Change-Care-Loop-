#!/usr/bin/env bash
# Starts the backend and the frontend in a GitHub Codespace (or any Linux machine)
# with the synthetic test releases, so the app opens with review cases to show.
# Uses its own database under backend/data/codespace (git-ignored).
# Logs: /tmp/backend.log and /tmp/frontend.log. Run again to restart the app.
set -u
cd "$(dirname "$0")/.."

export DATABASE_URL="sqlite:///backend/data/codespace/app.sqlite3"
export SOURCE_RELEASE_STORAGE_DIR="backend/data/codespace/source-releases"
export DAILY_UPDATE_TIME="off"
mkdir -p backend/data/codespace

pkill -f "uvicorn backend.src.main:app" 2>/dev/null
pkill -f "node .*vite" 2>/dev/null
sleep 1

setsid nohup python -m uvicorn backend.src.main:app --port 8000 \
  > /tmp/backend.log 2>&1 < /dev/null &
for _ in $(seq 1 60); do
  curl -sf http://127.0.0.1:8000/health > /dev/null && break
  sleep 1
done

# First start: load the two synthetic releases (tests/fixtures), older first,
# so the comparison creates the demo review cases.
releases=$(curl -s http://127.0.0.1:8000/api/source-history \
  | python -c 'import json, sys; print(len(json.load(sys.stdin)["basicRegister"]))' 2>/dev/null)
if [ "${releases:-0}" = "0" ]; then
  day=1
  for name in prior-release current-release; do
    curl -s -o /dev/null -X POST http://127.0.0.1:8000/api/source-releases/ingest \
      -F "file=@tests/fixtures/fimea-basic-register/$name.xml" \
      -F "sourceName=Fimea Basic Register" \
      -F "sourceReleaseReference=<tests/fixtures/acceptance/source-release-reference.json" \
      -F "retrievedAt=2026-11-0${day}T10:00:00+00:00"
    day=$((day + 1))
  done
fi

cd frontend
setsid nohup npm run dev > /tmp/frontend.log 2>&1 < /dev/null &
for _ in $(seq 1 60); do
  curl -sf http://127.0.0.1:5173 > /dev/null && break
  sleep 1
done
echo "The app runs at port 5173 (Ports tab: 'App'). Logs: /tmp/backend.log, /tmp/frontend.log"
