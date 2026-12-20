#!/usr/bin/env bash
# One-time setup on a Mac (Apple silicon, 8 GB is enough). Safe to run again.
# Usage: ./scripts/setup_mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)

command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
echo "==> Installing tools (python 3.13, node 22, postgresql 18, pgvector)"
brew install python@3.13 node@22 postgresql@18 pgvector >/dev/null
export PATH="$(brew --prefix postgresql@18)/bin:$(brew --prefix node@22)/bin:$PATH"

echo "==> Starting PostgreSQL"
brew services start postgresql@18 >/dev/null
for i in {1..20}; do pg_isready -q && break; sleep 1; done
psql -d postgres -tc "SELECT 1 FROM pg_roles WHERE rolname='maintainiq'" | grep -q 1 \
  || psql -d postgres -c "CREATE ROLE maintainiq LOGIN SUPERUSER PASSWORD 'maintainiq';"
for db in maintainiq maintainiq_test; do
  psql -d postgres -tc "SELECT 1 FROM pg_database WHERE datname='$db'" | grep -q 1 \
    || psql -d postgres -c "CREATE DATABASE $db OWNER maintainiq;"
done

echo "==> Python environment"
cd "$ROOT/backend"
[ -d .venv ] || "$(brew --prefix python@3.13)/bin/python3.13" -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
if [ ! -f .env ]; then
  cp .env.example .env
  SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
  sed -i '' "s|^JWT_SECRET=.*|JWT_SECRET=$SECRET|" .env
  echo "    Created backend/.env (add free GROQ_API_KEY / GEMINI_API_KEY there if you have them)"
fi

echo "==> Dashboard"
cd "$ROOT/frontend"
npm install --silent
npm run build --silent

echo "==> Loading data and training the watcher"
cd "$ROOT/backend"
python -m app.data.fixture >/dev/null   # synthetic test data, needed by the automated tests
if [ ! -f "$ROOT/data/MetroPT3(AirCompressor).csv" ]; then
  echo "    Real data not found in data/ -> the demo will use the synthetic test data."
fi
python -m app.cli setup
pytest -q
python -m app.cli doctor
echo
echo "Done. Start the demo with: ./scripts/demo.sh"
