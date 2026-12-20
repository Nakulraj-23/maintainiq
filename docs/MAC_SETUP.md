# Running MaintainIQ on the MacBook Air (M1, 8 GB)

Two commands. Everything is free. Disk use is about 2 GB.

## Once (about 10 minutes, needs Wi-Fi)
1. Install Homebrew from https://brew.sh (paste its one-line installer into Terminal).
2. Get the code and data:
   ```bash
   git clone https://github.com/Nakulraj-23/maintainiq.git
   cd maintainiq
   ```
   Put `MetroPT3(AirCompressor).csv` from the dataset zip into the `data/` folder.
3. Run the setup script:
   ```bash
   ./scripts/setup_mac.sh
   ```
   It installs Python 3.13, Node 22, PostgreSQL 18 with pgvector (native, no Docker, so it stays light on 8 GB RAM).
   Then it creates the databases, builds the dashboard, loads the 1.5 M readings, trains the watcher and runs the tests.
   The last line should say `34 passed` and then `All good`.

## Every demo
```bash
./scripts/demo.sh --reset      # fresh replay from the start (use before the panel)
./scripts/demo.sh              # continue where you stopped
```
The browser opens http://localhost:8000. Everything runs as one program. Stop it with Ctrl+C.
Sign in as `planner` or `supervisor`; the password is `maintainiq-demo`.

## AI models (optional, free)
- With no keys the offline rule-based diagnoser answers, so the demo always works.
- Groq key: https://console.groq.com/keys, put it in `backend/.env` as `GROQ_API_KEY=...`.
- Gemini key: https://aistudio.google.com/apikey, put it in as `GEMINI_API_KEY=...`.
- Never paste keys into chat, slides or GitHub. `backend/.env` is never uploaded.

## Measuring the real AI
With a Groq or Gemini key in `backend/.env`, run `cd backend && python -m app.cli evaluate-llm` once on Wi-Fi (about 10 alerts; add `--max-alerts 5` to use fewer free calls). It replays the recording, diagnoses every alert with the real AI and again with the offline rules, and prints how many statements the fact check removed and how long answers took.
The result is saved as `docs/results/llm_eval_<date>.json` and shows on the System page as "Real AI test". The command resets the replay at the end, so the demo starts from the beginning afterwards.

## Review-day routine
1. Night before, on Wi-Fi: set `LLM_MODE=record` in `backend/.env`. Run `./scripts/demo.sh --reset` and click through the exact alerts you will show.
2. Morning of: set `LLM_MODE=replay`. The same AI answers come back instantly, even with no internet.
3. Before walking in: `./scripts/demo.sh --reset`, sign in, then leave the tab open. Close other apps and set the screen brightness and font zoom (Cmd +) so the panel can read it.
4. Plug in the charger. Turn off notifications (Focus mode).

## If something goes wrong
| Problem | Fix |
|---|---|
| `connection refused` on port 5432 | `brew services restart postgresql@18` |
| Port 8000 already in use | `lsof -ti:8000 \| xargs kill` and start again |
| Dashboard looks old after a code change | `cd frontend && npm run build` |
| No embedding model download (no internet on first setup) | Set `EMBEDDER=hashing` in `backend/.env` and run `python -m app.cli setup` again |
| Want to show the developer view | `cd backend && source .venv/bin/activate && pytest -q` (tests), http://localhost:8000/docs (live API docs) |
