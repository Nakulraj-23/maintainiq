# Running MaintainIQ on the MacBook Air (M1, 8 GB)

Everything here is free. Total disk: about 2 GB (plus 2.6 GB if you add Ollama).

## 1. One-time installs
1. Homebrew: https://brew.sh (paste the one-line installer in Terminal).
2. Tools:
   ```bash
   brew install python@3.13 node@22 git
   ```
3. Database, pick ONE:
   - **Docker Desktop** (free for students): install from docker.com, open it once, then in the repo run
     `docker compose up -d`. Uses about 1 GB of RAM while running.
   - **Without Docker** (lighter on 8 GB):
     ```bash
     brew install postgresql@16 pgvector
     brew services start postgresql@16
     psql postgres -c "CREATE ROLE maintainiq LOGIN SUPERUSER PASSWORD 'maintainiq';"
     psql postgres -c "CREATE DATABASE maintainiq OWNER maintainiq;"
     psql postgres -c "CREATE DATABASE maintainiq_test OWNER maintainiq;"
     ```

## 2. Get the code and data
```bash
git clone https://github.com/Nakulraj-23/maintainiq.git
cd maintainiq
# put MetroPT3(AirCompressor).csv (from the dataset zip) into the data/ folder
```

## 3. Backend
```bash
cd backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then open .env and set JWT_SECRET to any long random text
python -m app.cli setup     # about 1 minute: loads 1.5 M readings, trains the watcher
uvicorn app.main:app --reload
```
The first setup downloads the embedding model (~130 MB) once. With no internet, set
`EMBEDDER=hashing` in `.env`.

## 4. Frontend (new Terminal tab)
```bash
cd frontend && npm install && npm run dev
```
Open http://localhost:5173 and sign in as `planner` / `maintainiq-demo`.

## 5. Language models (all optional, all free)
- Groq key: https://console.groq.com/keys -> paste into `GROQ_API_KEY` in `backend/.env`.
- Gemini key: https://aistudio.google.com/apikey -> `GEMINI_API_KEY`.
- Local model (works offline, slower): `brew install ollama && ollama pull qwen3:4b`.
  On 8 GB close Chrome tabs first; the model needs about 3 GB.
- With none of these, the offline rule-based provider answers, so the demo never breaks.
- Never paste keys into chat, slides or GitHub. `.env` is git-ignored.

## 6. Demo day routine
1. Night before, with Wi-Fi: set `LLM_MODE=record`, run through the demo once (diagnose + plan on the alerts you will show).
2. On the day: set `LLM_MODE=replay`. The same answers come back instantly, even without internet.
3. `python -m app.cli reset` restarts the replay from the beginning.

## 7. Checks
```bash
cd backend && pytest -q          # all tests should pass
python -m app.cli evaluate       # detector + evidence-gate results into docs/results/
```
