# MaintainIQ

An evidence-gated AI maintenance assistant for an industrial air compressor
(SRM major project 2026-27, SDG 9.4).

It watches sensor data, raises an alert when the machine behaves unusually,
proposes a cause from a failure-mode library with citations, **removes any
statement it cannot back with evidence**, drafts a work order using tools
(stock, downtime window, cost), and waits for a supervisor's approval. Every
step is written to an append-only audit log.

```
sensor replay -> watcher (anomaly detection) -> diagnoser (hybrid retrieval + LLM)
   -> evidence gate (code) -> planner (bounded tool calls) -> supervisor approval -> audit log
```

## Results so far (real MetroPT-3 data, `python -m app.cli evaluate`)

| Detector | Air-leak failures caught | False alerts |
|---|---|---|
| Regime-aware robust z-score (ours) | 3 of 4 | 7 (0.4 per week) |
| Isolation Forest (baseline) | 2 of 4 | 3 (0.17 per week) |

Evidence gate stress test: 31 of 31 injected errors removed, 0 of 186 correct
statements wrongly removed (hand-built case; measures the checks, not a model).
Most detections come during, not before, the reported failure window. Early
warning is the next thing to improve.

## Run it (Mac, 8 GB is enough)

```bash
docker compose up -d                         # PostgreSQL 16 + pgvector
cd backend && python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                         # add free Groq / Gemini keys if you have them
python -m app.cli setup                      # loads data, trains, prepares the replay
uvicorn app.main:app --reload                # API on :8000
cd ../frontend && npm install && npm run dev # dashboard on :5173
```
Sign in as `planner`, `supervisor` or `admin` (password set by `SEED_PASSWORD`,
default `maintainiq-demo`). Tests: `cd backend && pytest`.

## Team
SRM Institute of Science and Technology. All three members are developers with equal
weight; each owns one module end to end (design, code, tests, documentation and demo of
that part). Architecture decisions were made together.

| Module | Owner | Owns |
|---|---|---|
| A: Data and detection | Nakul Raj (RA2311042010068), Product Owner | data layer, sensor replay, watcher, LLM router, integration and deployment (`backend/app/data/`, `replay.py`, `watcher/`, `llm/`, `cli.py`, `docker-compose.yml`, `.github/`) |
| B: Trust and action | Kevin Dhyanesh (RA2311042010014), Scrum Master | evidence gate, planner and tools, approval rules, authentication and roles, audit log, quality engineering (`backend/app/planner/`, `api/auth.py`, decision endpoint in `api/routes.py`, `tests/`, `scripts/carbon_test_run.py`, `scripts/functional_checks.py`) |
| C: Knowledge and experience | Lakishayaa Kumar (RA2311042010085) | failure-mode library, chunking, embeddings, hybrid retrieval, diagnoser, React dashboard (`backend/app/knowledge/`, `frontend/src/`) |

Code review pairings: Nakul reviews Kevin's module, Kevin reviews Lakishayaa's,
Lakishayaa reviews Nakul's.

Data: MetroPT-3 (Veloso et al., Scientific Data 2022), CC BY 4.0.
