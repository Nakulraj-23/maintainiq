from common import *

doc = docx.Document(UP + "e075557b-Architecture_Document_3.docx")
clear_body(doc, keep=1)          # keep the template title "Architecture Document"
w = Writer(doc)
sub = w.p("MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors", 12, align=WD_ALIGN_PARAGRAPH.CENTER, after=2, bold=True)
w.p("SRM Institute of Science and Technology | B.Tech CSE (Business Systems), DSBS | Major Project 2026-27 | Review 1 (9 January 2027)", 10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
w.p("Team: Nakul Raj (RA2311042010068), Kevin Dhyanesh (RA2311042010014), Lakishayaa Kumar (RA2311042010085). Guide: [GUIDE NAME]", 10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)

# ---------------------------------------------------------------- 1
w.h1("1. Purpose and scope")
w.p("This document describes how MaintainIQ is built. Section 2 names the architecture style we chose and compares it with the other styles. Section 3 is the High-Level Design (HLD): the big blocks, how data moves between them and where they run. Section 4 is the Low-Level Design (LLD): classes, tables, algorithms, the API and the main sequence of calls. All diagrams are drawn from the code in the repository (https://github.com/Nakulraj-23/maintainiq) and their sources are in `docs/review1/diagrams/`.")
w.p("**What MaintainIQ does.** Maintenance teams get alarms but not answers. MaintainIQ watches compressor sensor data, raises an alert with evidence, proposes a diagnosis in which every statement cites a sensor change or a failure-mode note, removes any statement it cannot prove, drafts a work order using tools (parts stock, downtime slot, cost), and lets only a supervisor approve it. Every action is written to an audit log.")
w.p("**Scope at Review 1 (target TRL 3, proof of concept).** The full pipeline is built and runs on one laptop. The sensor data is the real MetroPT-3 dataset (metro train air production unit, Porto, Feb-Sep 2020), replayed as if it were live. The failure-mode library is written by our team; it is not a manufacturer manual. Parts, stock and downtime slots are demo data.")

# ---------------------------------------------------------------- 2
w.h1("2. Architecture style: modular monolith")
w.p("We selected a **modular monolith**: one backend program (FastAPI), one database (PostgreSQL), one React front end. Inside the backend the code is split into packages with clear boundaries (watcher, knowledge, planner, llm, api). The packages talk to each other through plain function calls, not over the network.")
w.h2("2.1 Why this style fits our project")
w.bullets([
  "**Team size.** Three students, one of them writing all the code. A system with many services needs many repositories, pipelines and interfaces to keep in step. We do not have the people for that.",
  "**One laptop, demo-only running.** The system runs on a laptop only while we demonstrate it. There is no production traffic, so there is nothing to scale out.",
  "**Zero budget.** One process and one Docker container (PostgreSQL) cost nothing. Message brokers, service meshes or cloud functions would add running cost or free-tier limits.",
  "**Easy to test.** The whole flow (login, replay, alert, diagnose, plan, role checks, approve, audit) is tested in one pytest run with 37 passing tests. No service has to be started or mocked over a network.",
  "**Consistent data.** An approval books a downtime slot, changes the work order and writes an audit row in one database transaction. This is simple in one database and hard across several.",
  "**Honest evidence for the project.** The Review 1 goal is to show that the idea works end to end. A monolith gets us there fastest.",
])
w.h2("2.2 Comparison of architecture styles")
w.table(["Point", "Modular monolith (chosen)", "Microservices", "Event-driven", "Serverless"], [
  ["What it is", "One deployable program with separate modules", "Many small programs, each with its own data, talking over the network", "Components send events through a broker and react to them", "Functions run on a cloud platform only when called"],
  ["Team need", "Small team can own all of it", "Needs several teams or strong DevOps", "Needs skill with brokers and event design", "Needs cloud account and platform skill"],
  ["Running cost for us", "Zero: laptop + Docker", "Higher: many containers, network, monitoring", "Needs a broker (Kafka, RabbitMQ) to run", "Pay per call or free-tier limits; cold starts"],
  ["Testing", "One test run covers the whole flow", "Needs contract tests and a test environment", "Hard: order and timing of events", "Hard to run locally exactly as in the cloud"],
  ["Data consistency", "One transaction (simple)", "Separate databases; needs sagas", "Eventual consistency only", "Stateless; needs outside database"],
  ["Offline demo", "Works (offline LLM fallback)", "Possible but heavy", "Possible but heavy", "Does not work offline"],
  ["Speed of change", "Fast: one codebase", "Slow at start, fast later at scale", "Medium", "Fast for small functions"],
  ["Main risk", "Modules can become tangled if boundaries are not kept", "Network failures, many moving parts", "Debugging event flows", "Vendor lock-in, limits"],
  ["Verdict for MaintainIQ", "**Chosen**", "Rejected: too heavy for 3 people and 1 laptop", "Rejected for now: sensor replay is one stream and needs no broker", "Rejected: cost, offline demo and lock-in"],
], [1500, 1850, 1900, 1900, 1876], size=9.5, bold_first_col=True)
w.h2("2.3 Where the other styles would help later")
w.bullets([
  "**Event-driven.** If MaintainIQ read live sensors from many machines, the Watcher would become a separate worker fed by a message queue. The Watcher module already has its own folder and takes plain data in and gives alerts out, so this change would not need a rewrite.",
  "**Microservices.** The LLM router and the evidence gate have narrow interfaces. They are the first candidates to be split out if several teams worked on the product.",
  "We do not claim this migration is built or tested. It is the reason we keep module boundaries clean now.",
])
w.h2("2.4 Rules we follow to keep the monolith modular")
w.bullets([
  "The `api` package only validates requests and calls other modules. Business rules do not live in route functions.",
  "The evidence gate (`planner/gate.py`) is pure code with no database or network access, so it can be tested alone.",
  "All LLM calls go through `llm/router.py`. No other module talks to a provider directly.",
  "All tables are defined in one file (`models.py`) and changed only through Alembic migrations.",
])

# ---------------------------------------------------------------- 3 HLD
w.h1("3. High-Level Design (HLD)")
w.h2("3.1 System context and Data Flow Diagram, Level 0")
w.p("At the highest level, three kinds of user talk to MaintainIQ. The system reads one data file offline and calls external LLM providers. Figure 4 shows this.")
w.figure(DIA + "dfd0.png", 5.6,
  legend="Square boxes are external parties. The circle is the whole system (process 0). Arrows are data flows and their labels say what moves. Grey boxes are outside systems; coloured boxes are the three user roles (planner, supervisor, admin).")
w.h2("3.2 Data Flow Diagram, Level 1")
w.p("Level 1 opens the circle into seven processes and seven data stores. It is split into two figures so the text stays readable. Figure 5A covers login, replay and the Watcher. Figure 5B covers diagnosis, the evidence gate, planning and approval.")
w.figure(DIA + "dfd1a.png", 6.0,
  legend="Ellipses are processes. Yellow boxes are data stores (database tables). Solid arrows are data flows. Dashed arrows are audit events that every process also writes to D7. D1 users; D2 sensor_readings and replay_runs; D3 watcher_models, window_scores and alerts; D7 audit_events.")
w.figure(DIA + "dfd1b.png", 5.6,
  legend="Same symbols as Figure 5A. D3 alerts; D4 doc_chunks (the failure-mode library, 44 passages); D5 diagnoses, llm_calls and llm_cache; D6 parts, downtime_slots and work_orders; D7 audit_events. The Planner process talks to the LLM only to ask for the next tool step.")
w.h2("3.3 Component diagram")
w.figure(DIA + "component.png", 5.5,
  legend="Boxes with two small tabs are components (Python modules, or React parts). Green is the single backend process. Blue is the browser app. Yellow is outside the process. Arrows mean 'calls'. The numbers 1st, 2nd and 3rd on the LLM router arrows are the order in which providers are tried (a fourth, offline rule-based provider is built in).")
w.table(["Component", "Responsibility", "Main technology"], [
  ["React front end", "Login, Live dashboard, alert detail, work orders, audit log; sends JWT with every call", "React 19, TypeScript, Vite, Recharts"],
  ["api/auth.py", "Password check (bcrypt), JWT with role claim (HS256), role guard `require(...)`", "FastAPI, PyJWT, bcrypt"],
  ["api/routes.py", "REST endpoints under /api; checks input; calls the modules below", "FastAPI, Pydantic"],
  ["replay.py", "Holds the plant-time cursor and feeds data up to the cursor only (never future data)", "pandas, SQLAlchemy"],
  ["watcher/", "Builds 60-minute window features, scores them against per-regime normal behaviour, opens alerts with evidence", "pandas, NumPy, scikit-learn (comparison only)"],
  ["knowledge/", "Failure-mode library, embeddings, hybrid retrieval, diagnosis prompt", "fastembed, pgvector, rank-bm25"],
  ["planner/gate.py", "Evidence gate: six checks per statement; verdict supported / partial / abstain", "Plain Python (deterministic)"],
  ["planner/planner.py, tools.py", "Bounded tool loop (max 5 steps) and three tools; builds the draft work order", "Plain Python"],
  ["llm/router.py", "Tries providers in order, validates JSON, logs every call, record/replay cache", "httpx"],
  ["models.py, db.py", "15 tables, sessions, migrations", "SQLAlchemy 2.1, Alembic"],
  ["cli.py", "Commands to train the Watcher and run the evaluation", "Python"],
], [1900, 4700, 2426], size=9.5, bold_first_col=True)
w.h3("Module ownership")
w.p("The three members are all developers with equal weight. Each owns one module end to end: design, code ownership, tests, documentation and the demo of that part. Architecture decisions were made together. Each person reviews another person's module (Nakul reviews Kevin's, Kevin reviews Lakishayaa's, Lakishayaa reviews Nakul's).", 11)
w.table(["Module", "Owner", "Components owned", "Reviewed by"], [
  ["A: Data and detection", "Nakul Raj (RA2311042010068), Product Owner", "data layer (backend/app/data/: MetroPT-3 loader, synthetic fixture, ingest); replay.py; watcher/ (features, regime-aware robust z-score detector, Isolation Forest comparison, alerting); llm/ (router, provider fallback, record/replay cache, call log); cli.py; system integration and deployment (docker-compose.yml, Alembic, .github/ CI)", "Lakishayaa Kumar"],
  ["B: Trust and action", "Kevin Dhyanesh (RA2311042010014), Scrum Master", "planner/ (evidence gate with six checks and verdicts; planner agent and its tools: stock, downtime slot, cost, bounded loop; work-order approval rules); api/auth.py (bcrypt, JWT, authorization matrix); decision endpoint in api/routes.py; audit log; tests/, scripts/functional_checks.py, scripts/carbon_test_run.py (pytest suite, functional test cases, gate stress test, CodeCarbon run)", "Nakul Raj"],
  ["C: Knowledge and experience", "Lakishayaa Kumar (RA2311042010085)", "knowledge/ (failure-mode library of 11 notes and sources, document chunking, embeddings, hybrid retrieval with pgvector + BM25 + Reciprocal Rank Fusion, diagnoser prompt, structured output and offline baseline); frontend/src/ (React dashboard: screens, charts, UX copy, accessibility); IEEE article draft", "Kevin Dhyanesh"],
], [1500, 1900, 4426, 1200], size=9.5, bold_first_col=True)
w.h2("3.4 Deployment diagram")
w.figure(DIA + "deployment.png", 5.8,
  legend="3-D boxes are running programs (nodes). The grey frame is the team laptop. The blue frame is Docker Compose, which runs only PostgreSQL with pgvector. The yellow frame is the internet; both providers are used on their free tiers. The browser loads the page from the Vite dev server, which forwards /api calls to FastAPI. The dashed arrow means the embedding model files are loaded from disk. The offline rule-based provider runs inside the FastAPI process, so it is not drawn as a separate node.")
w.p("Everything runs on one laptop. If there is no internet, the router uses local Ollama, then the offline rule-based provider, and the demo still works. In replay mode it can also serve earlier recorded answers from `llm_cache`, so a demo can be run without network access. A GitHub Actions workflow runs lint, tests and the front-end build on each push.")
w.h2("3.5 Technology stack")
w.table(["Layer", "Choice", "Why"], [
  ["Language, API", "Python 3.13, FastAPI", "Fast to build, automatic request checking, good data libraries"],
  ["Database", "PostgreSQL 16 + pgvector, SQLAlchemy 2.1, Alembic", "One database for readings, vectors and audit; migrations keep changes safe"],
  ["Data and ML", "pandas, NumPy, scikit-learn", "Window features, robust statistics, Isolation Forest comparison"],
  ["Retrieval", "fastembed (BAAI/bge-small-en-v1.5, 384 dimensions), pgvector, rank-bm25", "Runs locally and free; hybrid search finds both meaning and exact words"],
  ["LLMs", "Groq (openai/gpt-oss-120b), Google AI Studio (gemini-3.5-flash), Ollama (qwen3:4b), offline fallback", "Free tiers and local option; no paid service needed"],
  ["Security", "bcrypt, PyJWT (HS256) with role claims", "Standard and simple to explain"],
  ["Front end", "React 19, TypeScript, Vite, Recharts", "Typed UI and charts for time series"],
  ["Quality", "pytest, ruff, GitHub Actions, CodeCarbon", "Tests, lint, CI and carbon measurement"],
], [1700, 3700, 3626], size=9.5, bold_first_col=True)
w.h2("3.6 Cross-cutting design decisions")
w.bullets([
  "**No future data.** The replay cursor decides what the system may see. Queries never read past it, so results are not flattered by data the system could not have had.",
  "**Evidence before words.** The language model is never trusted. Its output is treated as a proposal and passes the evidence gate (section 4.5) before anyone sees it as part of a diagnosis.",
  "**Code owns the numbers.** The model can ask for a tool, but code checks the arguments, recomputes the cost and accepts only slots and parts that a tool returned.",
  "**Human decides.** A work order stays `pending_approval` until a supervisor who did not draft it approves or rejects it. A rejection needs a written reason.",
  "**Everything is logged.** Login, alert, diagnosis, draft, decision, training and replay events go to an append-only `audit_events` table. The application never updates or deletes those rows. Each LLM call is logged with provider, latency, tokens and success.",
  "**Graceful failure.** If a provider fails or returns invalid JSON, the router tries the next one. The last one is offline rule-based code and cannot fail because of the network.",
  "**Secrets.** API keys and the JWT secret come from environment variables (`.env`, not committed).",
])

# ---------------------------------------------------------------- 4 LLD
w.h1("4. Low-Level Design (LLD)")
w.h2("4.1 Use case diagram")
w.figure(DIA + "usecase.png", 5.7,
  legend="Actors are drawn as boxes: blue = Maintenance Planner, green = Shift Supervisor, yellow = Admin. Ellipses are use cases inside the system boundary (dashed frame); [US1] to [US7] link each to a user story. <<include>> means the use case always runs the other one (a diagnosis always shows its gate verdict). <<extend>> means an optional step after it (a work order can only be drafted from a diagnosis). The planner draws up work orders but cannot approve them; the admin has every right of the other roles.")
w.h2("4.2 Class diagrams")
w.p("The classes are the SQLAlchemy models in `backend/app/models.py`. They are shown in three groups so that each figure stays readable. Figure 2A holds the telemetry and detection tables, Figure 2B the diagnosis and work-order tables, and Figure 2C the platform tables. Figure 3 shows the main code classes outside the database.")
w.figure(DIA + "class_a.png", 6.2,
  legend="Each box is a table: name on top, columns below. (PK) = primary key, (FK) = foreign key, (JSON) = JSON column. A plain line with 1..* means one row on the upper side relates to many rows below. SensorReading holds the 15 MetroPT-3 signals as columns.")
w.figure(DIA + "class_b.png", 6.1,
  legend="Red boxes are the three tables that carry the main business flow (Alert, Diagnosis, WorkOrder). Solid lines are foreign keys. Dashed arrows are links stored inside JSON columns, not as foreign keys: Diagnosis.retrieved keeps the ids of the passages shown to the model; WorkOrder.plan keeps the parts used. 0..1 means a work order may have no booked slot.")
w.figure(DIA + "class_c.png", 4.6,
  legend="User holds login and role (planner, supervisor or admin). AuditEvent (yellow) is append-only and stores the actor's username as text, not as a foreign key. LLMCall logs every model call; LLMCache stores answers by prompt hash for replay mode. These four tables have no foreign keys between them.")
w.figure(DIA + "classes2.png", 5.7,
  legend="Boxes have three parts: name, data fields, methods. TrainedDetector is stored as plain JSON in `watcher_models.state` (no pickle files). Allowed lists exactly what the model was shown for one alert; the gate accepts citations only to these items. ClaimResult records the verdict for one statement. Dashed arrows are 'uses' relations.")
w.h2("4.3 Database tables")
w.table(["Table", "Purpose", "Key columns"], [
  ["users", "Accounts and roles", "username, role (planner / supervisor / admin), password_hash"],
  ["assets", "The machine (one air production unit)", "code, name, data_source (metropt3 or fixture)"],
  ["sensor_readings", "15 signals at 10-second steps", "asset_id, ts, TP2, TP3, H1, Reservoirs, Oil_temperature, Motor_current, ..."],
  ["replay_runs", "Plant-time cursor", "start_ts, end_ts, cursor_ts, status"],
  ["watcher_models", "Trained detector", "trained_from, trained_to, window_minutes, threshold, state (JSON)"],
  ["window_scores", "One score per hour", "window_start, score, flagged, features (JSON)"],
  ["alerts", "Alert with evidence", "start_ts, end_ts, peak_score, status, evidence (JSON)"],
  ["doc_chunks", "Failure-mode library passages", "doc_slug, section, text, embedding vector(384)"],
  ["diagnoses", "Model proposal and gate result", "retrieved, raw, gated (JSON), verdict, provider, latency_ms"],
  ["parts, downtime_slots", "Demo stock and maintenance windows", "stock_qty, unit_cost_inr, lead_days; start_ts, end_ts, booked"],
  ["work_orders", "Draft and decision", "status, plan (JSON), cost_inr, created_by, decided_by, decision_note"],
  ["audit_events", "Append-only history", "ts, actor, action, entity, entity_id, details"],
  ["llm_calls, llm_cache", "Model call log and replay cache", "provider, model, tokens, latency_ms, ok, cached; prompt_hash"],
], [1800, 2900, 4326], size=9.5, bold_first_col=True)

w.h2("4.4 Watcher (anomaly detection)")
w.bullets([
  "**Windows and features.** Readings are cut into 60-minute windows. Each window becomes 10 features, for example the share of time the compressor ran (duty cycle), the number of starts, the pressure fall rate while the compressor rests, oil temperature and motor current. Windows with too few readings are skipped.",
  "**Regimes.** Normal behaviour is learned separately for four times of day: 00-05, 05-12, 12-18 and 18-24 hours.",
  "**Robust z-score.** For each key feature, the distance from the regime's normal value is measured in robust standard deviations (median and MAD), so a few odd training hours do not distort what 'normal' means.",
  "**Score.** Mean of the two largest absolute z-values over six key features. Two signals must agree, which reduces single-sensor noise.",
  "**Alarm level.** The 99.5th percentile of scores in the training period.",
  "**Alert.** Two unusual hours in a row open an alert. The alert stores each feature's observed value, normal value and z-score as evidence.",
  "**Compared alternative.** Isolation Forest (scikit-learn), evaluated on the same data. Results are in section 5.",
])
w.h2("4.5 Diagnoser (RAG) and evidence gate")
w.p("**Library.** Eleven failure-mode notes written by our team (air leak, oil overheating, dryer fault, intake valve, pressure switch, motor overload, separator clogging, check-valve leak, sensor fault, low oil, normal high demand). They are not manufacturer manuals. Each note is split into Symptoms, Likely causes, Checks and Repair actions: 44 passages in total.")
w.p("**Retrieval.** Two searches run side by side: pgvector cosine similarity on BAAI/bge-small-en-v1.5 embeddings, and BM25 keyword search. Their rankings are merged by Reciprocal Rank Fusion. The best documents are expanded to all their sections. The LLM then gets the alert evidence and these passages and must return JSON with failure_mode, findings, checks and actions. Every statement must cite `signal:<feature>` or `chunk:<id>`.")
w.p("**The evidence gate** is plain code. It tests every statement against six checks and removes any that fail, recording the reason:", keep=True)
w.table(["#", "Check", "What it tests"], [
  ["1", "Has a citation", "The statement cites at least one item"],
  ["2", "Citation is real", "It cites only evidence that was shown for this alert (no invented ids)"],
  ["3", "Direction matches", "If it says a signal went up or down, the measured change agrees"],
  ["4", "Numbers are real", "Every number appears in the cited evidence (5% tolerance)"],
  ["5", "Words match evidence", "At least 50% of its key words are found in the cited evidence"],
  ["6", "Passage supports it", "At least 34% of its key words are found in the cited library passage itself"],
], [500, 2300, 6226], size=10, bold_first_col=False)
w.p("**Verdict.** `supported` (all kept), `partial` (some removed) or `abstain` (no finding survived, or the failure mode was not among the retrieved documents). Abstain shows 'I don't know' instead of a guess. The gate checks that the statement is backed by what we gave the model; it does not prove that the repair advice is physically right. A person still reviews it.")
w.h2("4.6 Planner and tools")
w.bullets([
  "The planner asks the model for one step at a time, at most 5 steps (stock, slot, cost, finish and one spare).",
  "The model can only request three tools: `check_parts_stock`, `find_downtime_slot` and `estimate_cost`.",
  "Code validates each tool request and its arguments. The cost is recomputed by code (parts plus labour at an assumed demo rate), not taken from the model.",
  "Only parts and slots that a tool actually returned can appear in the work order.",
  "The result is a draft work order with status `pending_approval`, including the tool-call trace.",
])
w.h2("4.7 LLM router")
w.p("Providers are tried in this order: Groq (openai/gpt-oss-120b), Google AI Studio (gemini-3.5-flash), local Ollama (qwen3:4b), then the offline rule-based provider. The answer must be valid JSON or the next provider is tried. Each call is stored in `llm_calls` (provider, model, prompt hash, tokens, latency, ok, cached). In replay mode a stored answer for the same prompt is served from `llm_cache` and the network is not touched.")
w.h2("4.8 API")
w.p("All endpoints are under `/api` and need a JWT bearer token except login and health. The role column shows who may call it. Admin may call everything.", keep=True)
w.table(["Method and path", "What it does", "Roles"], [
  ["POST /auth/login", "Returns a token with the user's role", "Anyone with an account"],
  ["GET /auth/me", "Who am I", "Any signed-in user"],
  ["GET /status", "Plant time, counts, data source", "Any signed-in user"],
  ["POST /replay/step", "Move plant time ahead by hours, or until the next alert", "planner, supervisor, admin"],
  ["GET /readings?hours, GET /scores?hours", "Chart data up to the cursor", "Any signed-in user"],
  ["GET /alerts, GET /alerts/{id}", "Alert list and detail with evidence and diagnosis", "Any signed-in user"],
  ["POST /alerts/{id}/diagnose", "Run retrieval, LLM and evidence gate", "planner, supervisor, admin"],
  ["POST /diagnoses/{id}/plan", "Draft a work order with tools", "planner, supervisor, admin"],
  ["GET /workorders", "List work orders", "Any signed-in user"],
  ["POST /workorders/{id}/decision", "Approve or reject (rejection needs a note); drafter cannot approve own order; approval books the slot", "supervisor, admin"],
  ["GET /audit, GET /llm-calls", "Audit trail and model call log", "Any signed-in user"],
  ["GET /health", "Liveness check", "Open"],
], [2900, 4326, 1800], size=9.5, bold_first_col=True)
w.h2("4.9 Sequence diagram: alert, diagnose, gate, plan, approve")
w.figure(DIA + "sequence.png", 6.2,
  legend="Vertical dashed lines are participants over time. Solid arrows are calls; dashed arrows are returns. Numbers show the order. Steps 1-4 create the alert, 5-13 diagnose it and apply the gate, 14-18 draft the work order, and 19-21 are the supervisor's decision. A self-arrow (step 17) is work done inside the same module. Steps 1, 5 and 14 are by a planner; step 19 is by a supervisor, who must be a different person from the drafter.")
w.h2("4.10 Error handling and security details")
w.bullets([
  "Missing or bad token: 401. Wrong role: 403. Unknown work order: 404. Work order already decided or slot already booked: 409. Reject without a reason: 422.",
  "A drafter trying to approve their own work order gets 403 (separation of duties).",
  "Passwords are stored as bcrypt hashes only.",
  "Prompts sent to external providers hold sensor-derived evidence and library text only. They contain no personal data.",
])

# ---------------------------------------------------------------- 5
w.h1("5. Measured results that support the design")
w.p("These numbers are reproducible with `python -m app.cli evaluate`; the JSON files are in `docs/results/`.")
w.table(["Test", "Result", "Meaning"], [
  ["Detector on real MetroPT-3 (trained 1 Feb-17 Mar 2020, tested after)", "Regime robust-z: caught 3 of 4 air-leak failures, 7 false alerts (0.4 per week). Isolation Forest: caught 2 of 4, 3 false alerts (0.17 per week).", "Most detections came during the failure window, not before it. Early warning is future work. A possible cause of the false alerts is a change in operations after mid-March 2020 (COVID-19 lockdown period). This is a hypothesis to test, not a finding."],
  ["Evidence gate stress test (hand-built case, synthetic injected errors)", "31 of 31 errors removed; 0 of 186 correct statements removed wrongly", "This tests the six checks, not any language model."],
  ["Automated tests", "22 pytest tests pass", "Watcher, gate, router fallback and replay, retrieval and the full API flow with role checks."],
], [2700, 3200, 3126], size=9.5, bold_first_col=True)
w.p("**Not yet measured (planned):** diagnosis accuracy with real language models, latency of live providers, and a user study.")
w.h1("6. Limitations")
w.bullets([
  "The screenshots and some tests use a synthetic test dataset; the headline detector numbers use real MetroPT-3.",
  "The library is team-written, so diagnoses are only as good as those notes.",
  "Parts, stock, slots and labour rate are demo data.",
  "The system has not been run on a live plant.",
])
doc.save(OUT + "MaintainIQ_Architecture_Document.docx")
print("saved")
