# Brief for writing the Review 1 documents (MaintainIQ)

Read this whole file before writing anything. Facts here are verified; do not
add facts that are not here or in the code. If something is unknown, write a
visible placeholder in square brackets, e.g. `[GUIDE NAME]`, never invent it.

## Project
- Title: **MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors**
- SRM Institute of Science and Technology, B.Tech CSE (Business Systems), DSBS department, major project AY 2026-27.
- Team: Nakul Raj (RA2311042010068), Kevin Dhyanesh (RA2311042010014), Lakishayaa Kumar (RA2311042010085).
  Guide: `[GUIDE NAME]`, `[DESIGNATION]`, `[EMAIL]`. Member emails/phones: placeholders.
- Roles: all three are developers with equal weight. Each owns a module end to end (design, code ownership, tests,
  documentation and demo of that part). Describe roles as ownership and responsibilities only; do not claim any past
  work by anyone beyond this brief. Scrum roles: Nakul Raj = Product Owner; Kevin Dhyanesh = Scrum Master (MS Planner
  board, daily stand-ups in OneNote); Lakishayaa Kumar = developer (no extra Scrum role).
  - **Module A "Data and detection"** - Nakul Raj (RA2311042010068): data layer (MetroPT-3 loader, synthetic fixture,
    ingest), sensor replay, watcher (feature engineering, regime-aware robust z-score detector, Isolation Forest
    comparison, alerting), LLM router (provider fallback, record/replay cache, call log), system integration and
    deployment (Docker, Alembic, CI). Files: backend/app/data/, replay.py, watcher/, llm/, cli.py, docker-compose.yml, .github/.
  - **Module B "Trust and action"** - Kevin Dhyanesh (RA2311042010014): evidence gate (six checks, verdicts), planner
    agent and its tools (stock, downtime slot, cost, bounded loop), work-order approval rules, authentication and roles
    (bcrypt, JWT, authorization matrix), audit log, quality engineering (pytest suite, functional test cases, gate stress
    test, CodeCarbon run), MS Planner board and OneNote stand-ups. Files: backend/app/planner/, api/auth.py, the decision
    endpoint in api/routes.py, tests/, scripts/carbon_test_run.py, scripts/functional_checks.py.
  - **Module C "Knowledge and experience"** - Lakishayaa Kumar (RA2311042010085): failure-mode library (11 notes,
    sources), document chunking, embeddings, hybrid retrieval (pgvector + BM25 + Reciprocal Rank Fusion), diagnoser
    (prompt, structured output, offline baseline), React dashboard (screens, charts, UX copy, accessibility), IEEE
    article draft. Files: backend/app/knowledge/, frontend/src/.
  - Shared: all three present their own module and its part of the live demo; architecture decisions were made together.
  - Code-review pairings: Nakul reviews Kevin's module, Kevin reviews Lakishayaa's, Lakishayaa reviews Nakul's.
  - Story ownership (Sprint 1): login/roles Kevin; replay and live dashboard Nakul (dashboard part Lakishayaa); anomaly
    alert with evidence Nakul; cited diagnosis Lakishayaa; draft work order via tools Kevin; evidence gate verdicts Kevin;
    supervisor approve/reject with audit trail Kevin (UI part Lakishayaa). Sprint 1 hours: 40 / 40 / 40.
- Review 1: 9 January 2027. Target TRL 3 (proof of concept: critical features working on a laptop, tests passing).
- Sprint 1: 21 Dec 2026 to 8 Jan 2027. Architecture style declared: **modular monolith** (compare against microservices
  and event-driven; explain why monolith fits a 3-person team, one laptop, demo-only running, zero budget).
- SDG 9 (Industry, Innovation and Infrastructure), target 9.4 (upgrade infrastructure and retrofit industries for
  resource efficiency); secondary link 12.5 is NOT claimed. Sustainability tool: CodeCarbon (`[CONFIRM: tool named at Review 0]`).
- Cost: zero. Free tiers only (Groq, Google AI Studio Gemini), local Ollama, and an offline rule-based fallback.

## Problem
Maintenance teams get alarms but not answers. Condition monitoring flags that a machine is behaving oddly; a person
must then work out why, what to check, which parts are needed, when the machine can be stopped and what it costs.
Generative AI can draft that reasoning, but it can state confident things with no basis; in maintenance a wrong
instruction costs money or safety. MaintainIQ makes the AI show its proof for every statement and drops any it cannot prove.

## What it does (the pipeline, all built and tested)
1. **Sensor replay**: real MetroPT-3 data (metro train air production unit, Porto; 15 signals; Feb-Sep 2020;
   1,516,948 readings at 10 s in our copy; 4 operator-reported air-leak failures) is replayed as if live. A cursor
   ("plant time") moves forward; the system never sees data after the cursor.
2. **Watcher** (anomaly detection, classical ML/statistics): 60-minute windows -> 10 engineered features
   (compressor duty cycle, starts, pressure fall rate while resting, oil temperature, motor current, pressures).
   Normal behaviour is learned separately for 4 times of day (regimes) using median and MAD (robust z-scores).
   Score = mean of the two largest |z| over 6 key features; alarm level = 99.5th percentile of training scores;
   2 consecutive unusual hours open an alert. Evidence = each feature's observed vs normal value and z.
   Compared alternative: Isolation Forest.
3. **Diagnoser** (RAG): a failure-mode library of 11 team-written notes (air leak, oil overheating, dryer fault,
   intake valve, pressure switch, motor overload, separator clogging, check-valve leak, sensor fault, low oil,
   normal high demand), each split into Symptoms / Likely causes / Checks / Repair actions (44 passages).
   Hybrid retrieval: pgvector cosine similarity (BAAI/bge-small-en-v1.5 embeddings via fastembed) + BM25 keyword
   search, merged by Reciprocal Rank Fusion; top documents expanded to all their sections. The LLM returns JSON:
   failure_mode, findings, checks, actions, each citing `signal:<feature>` or `chunk:<id>`.
4. **Evidence gate** (deterministic code, the core novelty): each statement must (1) cite something, (2) cite only
   evidence shown for this alert, (3) match the measured direction (up/down), (4) use only numbers present in the
   evidence (5% tolerance), (5) share >= 50% of its key words with the cited evidence, (6) be described by the cited
   passage itself (>= 34% overlap). Failing statements are removed and shown with the reason. Verdict:
   supported / partial / abstain ("I don't know" when no finding survives or the failure mode was not retrieved).
5. **Planner** (bounded tool calling, max 5 steps): tools check_parts_stock, find_downtime_slot, estimate_cost.
   The model can only request tools; code validates arguments, recomputes cost, accepts only slots/parts a tool
   returned. Output: draft work order, status pending_approval.
6. **Approval + audit**: only a supervisor (not the drafter) can approve; rejection needs a reason; approving books
   the downtime slot. Every action (login, alert, diagnosis, draft, decision, training, replay) is appended to an
   audit log that the app never edits.
7. **LLM router**: providers tried in order Groq (openai/gpt-oss-120b) -> Gemini (gemini-3.5-flash) -> local Ollama
   (qwen3:4b) -> offline rule-based; JSON validated; every call logged (provider, latency, tokens, ok); record/replay
   cache so a demo works without internet.

## Tech stack
Python 3.13, FastAPI, SQLAlchemy 2.1, Alembic, PostgreSQL 16 + pgvector, pandas, NumPy, scikit-learn, rank-bm25,
fastembed, httpx, bcrypt, PyJWT (HS256, role claims), pytest, ruff, CodeCarbon; React 19 + TypeScript + Vite + Recharts;
Docker Compose for the database; GitHub Actions CI (lint, tests, frontend build). Repo: https://github.com/Nakulraj-23/maintainiq

## Data model (tables)
users, assets, sensor_readings, replay_runs, watcher_models, window_scores, alerts, doc_chunks (vector(384)),
diagnoses, parts, downtime_slots, work_orders, audit_events, llm_calls, llm_cache. See backend/app/models.py.

## API (all under /api; JWT bearer)
POST /auth/login; GET /auth/me; GET /status; POST /replay/step {hours | until_alert}; GET /readings?hours;
GET /scores?hours; GET /alerts; GET /alerts/{id}; POST /alerts/{id}/diagnose; POST /diagnoses/{id}/plan;
GET /workorders; POST /workorders/{id}/decision {approve, note}; GET /audit; GET /llm-calls; GET /health.
Roles: planner (replay, diagnose, draft), supervisor (+ approve/reject), admin (all).

## Screens (screenshots in docs/screenshots/)
Login; Live (replay clock and step buttons, 48 h sensor chart, hourly anomaly score with alarm line, alert list);
Alert detail (sensor chart with alert window shaded, "What changed" table, diagnosis with verdict, kept statements
with citations, statements removed by the gate with reasons, draft work-order button); Work order (parts and cost,
downtime window, tool-call trace, approve/reject with note); Audit log.

## Results (real, reproducible: `python -m app.cli evaluate`; JSON in docs/results/)
- Detector on real MetroPT-3 (trained on 1 Feb-17 Mar 2020, tested after): regime robust-z caught 3 of 4 air-leak
  failures with 7 false alerts (0.4/week); Isolation Forest caught 2 of 4 with 3 false alerts (0.17/week).
  Most detections come during the failure window, not before it. Early warning is future work. A likely cause of
  false alerts: operations changed after mid-March 2020 (COVID-19 lockdown period) versus the training period - a
  hypothesis to test, not a finding.
- Evidence gate stress test (hand-built case, synthetic injected errors): 31/31 errors removed, 0/186 correct
  statements wrongly removed. This tests the checks, not any LLM.
- Automated tests: 22 pytest tests passing (watcher, gate, router fallback and replay, retrieval, full API flow:
  login -> replay -> alert -> diagnose -> plan -> role checks -> approve -> audit).
- NOT yet measured (say "planned"): diagnosis accuracy with real LLMs, latency of live providers, user study.

## Known limitation of the gate (found 20 Dec on real data)
The gate's checks are lexical and numeric. It checks a claim's direction against the SENSOR, not against the cited
passage: a claim "starts are lower than normal" citing a passage that says "starts more often" can pass. Planned fix:
add a natural-language-inference (entailment) check between claim and passage. Real-data observation: on 18 Apr 2020
(reported air leak) the compressor ran continuously all day (motor current ~5.6 A, no on/off cycling), which matches a
large leak where the compressor never reaches cut-out pressure.

## Honesty rules
- Never invent results, users, meetings, stand-ups, references, impact factors or dates of past events.
- References: only ones you can verify. Known real: Veloso et al., "The MetroPT dataset for predictive maintenance",
  Scientific Data 9:764 (2022), doi 10.1038/s41597-022-01877-3; Davari et al., DSAA 2021, doi 10.1109/DSAA53316.2021.9564181;
  Barros et al., IoT Streams 2020, Springer, doi 10.1007/978-3-030-66770-2_5; Lewis et al., Retrieval-Augmented Generation,
  NeurIPS 2020; Liu, Ting, Zhou, Isolation Forest, ICDM 2008; Cormack, Clarke, Buettcher, Reciprocal Rank Fusion, SIGIR 2009.
  Impact factors: write `[IF to verify]`.
- Team-written failure-mode notes are not manufacturer manuals; say so.
- Stand-up and retrospective files are templates with the structure filled and dated rows empty, plus the first
  real entry only if stated here. Do not backfill.
