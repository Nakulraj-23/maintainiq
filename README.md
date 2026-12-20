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
Nakul Raj (RA2311042010068), Kevin Dhyanesh (RA2311042010014),
Lakishayaa Kumar (RA2311042010085). SRM Institute of Science and Technology.

Data: MetroPT-3 (Veloso et al., Scientific Data 2022), CC BY 4.0.
