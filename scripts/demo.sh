#!/usr/bin/env bash
# Start MaintainIQ for a demo: one process, one browser tab.
# Usage: ./scripts/demo.sh            (continue where the replay stopped)
#        ./scripts/demo.sh --reset    (restart the replay from the beginning)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
export PATH="$(brew --prefix postgresql@18)/bin:$(brew --prefix node@22)/bin:$PATH"

brew services start postgresql@18 >/dev/null 2>&1 || true
for i in {1..20}; do pg_isready -q && break; sleep 1; done

cd "$ROOT/backend"
source .venv/bin/activate
if [ "${1:-}" = "--reset" ]; then python -m app.cli reset; fi

# Rebuild the dashboard only if its source changed since the last build.
if [ -z "$(ls "$ROOT/frontend/dist/index.html" 2>/dev/null)" ] || \
   [ -n "$(find "$ROOT/frontend/src" -newer "$ROOT/frontend/dist/index.html" -print -quit)" ]; then
  (cd "$ROOT/frontend" && npm run build --silent)
fi

python -m app.cli doctor || true
echo
echo "MaintainIQ on http://localhost:8000  (Ctrl+C to stop)"
( sleep 2 && open "http://localhost:8000" ) &
exec uvicorn app.main:app --port 8000
