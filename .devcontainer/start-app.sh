#!/usr/bin/env bash
# Starts the backend and the frontend in a GitHub Codespace (or any Linux machine).
#
#   bash .devcontainer/start-app.sh          start with the last mode (first time: auto)
#   bash .devcontainer/start-app.sh auto     real data with review cases, with nothing to type:
#                                            downloads real-data.zip from the repository's
#                                            GitHub release "real-data" (once) and starts the
#                                            demo; without that release, starts real mode
#   bash .devcontainer/start-app.sh test     synthetic test releases with two demo review cases
#   bash .devcontainer/start-app.sh real     real Fimea data in backend/data/real; downloads
#                                            today's release and shortages when they are due
#   bash .devcontainer/start-app.sh demo     review cases from the newest real change
#                                            (backend/tools/make_real_demo.py; needs two real
#                                            releases, e.g. imported from your computer)
#   bash .devcontainer/start-app.sh import real-data.zip
#                                            unpack a zip of backend\data\real from your
#                                            computer, then start in real mode
#
# The chosen mode is remembered for the next start of the codespace.
# Logs: /tmp/backend.log and /tmp/frontend.log.
set -u
cd "$(dirname "$0")/.."
mkdir -p backend/data
mode_file=backend/data/codespace-mode

import_zip() {  # unpack a zip of backend\data\real (also when made on Windows)
  local zip="$1"
  if [ -e backend/data/real ]; then
    mv backend/data/real "backend/data/real-before-import-$(date +%Y%m%d-%H%M%S)"
  fi
  python - "$zip" <<'PY' || return 1
import pathlib, sys, zipfile
target = pathlib.Path("backend/data")
with zipfile.ZipFile(sys.argv[1]) as archive:
    for entry in archive.infolist():
        name = entry.filename.replace("\\", "/").lstrip("/")
        if not name.startswith("real/"):
            name = "real/" + name  # zip made of the folder's contents
        if name.endswith("/") or ".." in name.split("/"):
            continue
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(entry) as source, path.open("wb") as out:
            while block := source.read(1 << 20):
                out.write(block)
database = target / "real" / "real.sqlite3"
if not database.exists():
    sys.exit("The zip has no real.sqlite3. Zip the folder backend\\data\\real itself.")

# The database stores file locations as text; on Windows they use backslashes
# (backend\data\real\source-releases\...). Rewrite them for Linux.
import re, sqlite3
connection = sqlite3.connect(database)
fixed = 0
for (table,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
    columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
    for column in columns:
        rows = connection.execute(
            f'SELECT rowid, "{column}" FROM "{table}" WHERE typeof("{column}") = \'text\''
            f' AND instr("{column}", \'\\\') > 0'
        ).fetchall()
        for rowid, value in rows:
            match = re.search(r"(backend\\data\\.*)$", value)
            if match and "\n" not in value:
                connection.execute(
                    f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ?',
                    (match.group(1).replace("\\", "/"), rowid),
                )
                fixed += 1
connection.commit()
connection.close()
print(f"Imported into backend/data/real ({fixed} Windows file paths converted).")
PY
  touch backend/data/real/.imported
}

mode="${1:-$(cat "$mode_file" 2>/dev/null || echo auto)}"
if [ "$mode" = "import" ]; then
  zip="${2:-}"
  if [ -z "$zip" ] || [ ! -f "$zip" ]; then
    echo "Usage: bash .devcontainer/start-app.sh import <zip of backend\\data\\real>"; exit 1
  fi
  import_zip "$zip" || exit 1
  mode=real
fi

saved_mode="$mode"
if [ "$mode" = "auto" ]; then
  if [ ! -f backend/data/real/.imported ]; then
    repo=$(git remote get-url origin 2>/dev/null | sed -E 's#^.*github\.com[:/]##; s#\.git$##')
    url="${REAL_DATA_URL:-https://github.com/$repo/releases/download/real-data/real-data.zip}"
    echo "Looking for real data: $url"
    if curl -fsL -o /tmp/real-data.zip "$url"; then
      import_zip /tmp/real-data.zip && rm -f /tmp/real-data.zip
    else
      echo "No real-data release found; using today's Fimea release instead."
    fi
  fi
  if [ -f backend/data/real/.imported ]; then mode=demo; else mode=real; fi
fi

case "$mode" in
  test)
    export DATABASE_URL="sqlite:///backend/data/codespace/app.sqlite3"
    export SOURCE_RELEASE_STORAGE_DIR="backend/data/codespace/source-releases"
    export DAILY_UPDATE_TIME="off"
    mkdir -p backend/data/codespace ;;
  real)
    export DATABASE_URL="sqlite:///backend/data/real/real.sqlite3"
    export SOURCE_RELEASE_STORAGE_DIR="backend/data/real/source-releases"
    export DAILY_UPDATE_TIME="00:00"  # due at any start; runs at most once a day
    mkdir -p backend/data/real ;;
  demo) ;;
  *) echo "Unknown mode: $mode (use auto, test, real, demo or import)"; exit 1 ;;
esac
echo "$saved_mode" > "$mode_file"

pkill -f "uvicorn backend.src.main:app" 2>/dev/null
pkill -f "make_real_demo.py" 2>/dev/null
pkill -f "node .*vite" 2>/dev/null
sleep 1

if [ "$mode" = "demo" ]; then
  if [ ! -f backend/data/real/real.sqlite3 ]; then
    echo "No real data yet: run 'start-app.sh import <zip>' or 'start-app.sh real' first."; exit 1
  fi
  setsid nohup python backend/tools/make_real_demo.py --offline > /tmp/backend.log 2>&1 < /dev/null &
  wait_seconds=600  # the first build checks Fimea and loads two releases
else
  setsid nohup python -m uvicorn backend.src.main:app --port 8000 \
    > /tmp/backend.log 2>&1 < /dev/null &
  wait_seconds=60
fi
echo "Starting the backend ($mode) ..."
for _ in $(seq 1 "$wait_seconds"); do
  curl -sf http://127.0.0.1:8000/health > /dev/null && break
  sleep 1
done

# Test mode, first start: load the two synthetic releases, older first, so the
# comparison creates the demo review cases.
if [ "$mode" = "test" ]; then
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
fi

setsid nohup bash -c 'cd frontend && exec npm run dev' > /tmp/frontend.log 2>&1 < /dev/null &
for _ in $(seq 1 60); do
  curl -sf http://127.0.0.1:5173 > /dev/null && break
  sleep 1
done
echo "The app runs at port 5173 (Ports tab: 'App'), mode: $mode."
if [ "$mode" = "real" ]; then
  echo "Today's Fimea update runs in the background (1-2 minutes); see Source History."
fi
echo "Logs: /tmp/backend.log, /tmp/frontend.log"
