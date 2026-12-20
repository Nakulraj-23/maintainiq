from common import *
doc = docx.Document(UP + "6f0c294e-Functional_Document_3.docx")
clear_body(doc, keep=1)
w = Writer(doc)
w.p("MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors", 12, align=WD_ALIGN_PARAGRAPH.CENTER, after=2, bold=True)
w.p("Sprint 1 Functional Document | SRM Institute of Science and Technology, B.Tech CSE (Business Systems), DSBS | Major Project 2026-27 | Review 1: 9 January 2027", 10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
w.p("Team: Nakul Raj (Product Owner; Module A, data and detection), Kevin Dhyanesh (Scrum Master; Module B, trust and action), Lakishayaa Kumar (Module C, knowledge and experience). Guide: [GUIDE NAME]", 10.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)

w.h1("1. Introduction")
w.p("MaintainIQ helps a maintenance team move from an alarm to an approved plan. It watches sensor data from an industrial air compressor, raises an alert with evidence, proposes a diagnosis in which every statement shows its proof, removes the statements it cannot prove, drafts a work order and lets a supervisor approve or reject it. Every action is written to an audit log.")
w.p("Sprint 1 runs from 21 December 2026 to 8 January 2027 and ends with Review 1 on 9 January 2027. The target readiness is TRL 3 (proof of concept): the critical features work on a laptop and automated tests pass. This document lists what the product must do (user stories US1 to US7), the functional and non-functional requirements, and who may do what.")
w.p("**Note on data.** The sensor data is the real MetroPT-3 dataset (a metro train air production unit in Porto, February to September 2020), replayed as if it were live. The screenshots in this document were taken with a small synthetic test dataset, so their dates and values are not MetroPT-3 values. The screens carry a 'Synthetic test data' badge to show this.", italic=False)

w.h1("2. Product Goal")
w.p("Maintenance teams get alarms but not answers. A person must still work out why the machine is behaving oddly, what to check, which parts are needed, when the machine can be stopped and what it costs. Generative AI can draft that reasoning, but it can state confident things that have no basis, and in maintenance a wrong instruction costs money or safety.")
w.p("**Goal of the product:** turn an alarm into a checked, costed, approvable maintenance plan, and make the AI show its proof for every statement, dropping any statement it cannot prove.")
w.p("**Goals for this sprint:**", after=2, keep=True)
w.bullets([
  "Role-based login and a replay of real sensor data with a live-style dashboard (US1, US2).",
  "Anomaly alerts with evidence, and a cited diagnosis (US3, US4).",
  "The evidence gate with verdicts, and a draft work order made through tools (US5, US6).",
  "Supervisor approval or rejection with a complete audit trail (US7).",
])

w.h1("3. Demography (Users, Location)")
w.h3("Users")
w.p("The users below are personas based on how a maintenance team normally works. We have not yet interviewed or tested with real plant staff; a user study is planned for a later sprint.")
w.table(["User", "What they do", "Characteristics"], [
  ["Maintenance planner", "Follows alerts, asks for diagnoses, drafts work orders", "Technical background; knows the machine; uses a browser daily; short of time during alarms"],
  ["Shift supervisor", "Reviews drafted work orders; approves or rejects; owns the decision", "Accountable for safety and cost; needs to see the proof quickly; may use a phone or tablet in the plant"],
  ["Admin", "Looks after accounts, can use every function", "Technical; mainly for set-up and checking the audit trail"],
], [2000, 3300, 3726], size=10, bold_first_col=True)
w.h3("Location")
w.p("Target location: a rail depot or an industrial plant that runs compressed-air equipment (the data comes from a metro train compressor, so a depot is the closest example). For the Review 1 demo, the system runs on a team laptop at SRM Institute of Science and Technology, Kattankulathur, Chengalpattu District. The English interface is used.")

w.h1("4. Business Processes")
w.p("The key business processes are shown with how they work today and how MaintainIQ changes them:", keep=True)
w.table(["Process", "Today (manual)", "With MaintainIQ"], [
  ["Condition monitoring", "A monitoring system raises an alarm. A person checks the charts.", "The Watcher scores each hour against normal behaviour for that time of day and opens an alert after two unusual hours in a row, with the changed signals listed."],
  ["Diagnosis", "An engineer reads manuals and past notes to guess the cause.", "The Diagnoser retrieves matching failure-mode notes and proposes findings, checks and actions. The evidence gate keeps only statements that are backed by evidence."],
  ["Maintenance planning", "The planner finds parts, checks stock, picks a stop time and estimates cost by hand.", "The planner module calls three tools (parts stock, downtime slot, cost) and drafts a work order. Cost is computed by code."],
  ["Approval and control", "Approval is by phone, paper or message; the reason is easy to lose.", "Only a supervisor (not the drafter) can approve. A rejection needs a reason. Approval books the downtime slot."],
  ["Audit and reporting", "Records are scattered.", "Login, alert, diagnosis, draft, decision, training and replay events go to one append-only audit log. Every language-model call is logged."],
], [1800, 2900, 4326], size=10, bold_first_col=True)

w.h1("5. Features")
w.p("This sprint covers the following features. Each has a description and a user story; the requirement numbers (FR, NFR) are in sections 8 and 9.")

def feature(n, name, desc, story, accept, shots=None, trace=""):
    w.h2(f"5.{n} Feature: {name}  [{trace}]")
    w.p("**Description.** " + desc, keep=True)
    w.p("**User story.** " + story, keep=True)
    w.p("**Acceptance criteria:**", after=2, keep=True)
    w.bullets(accept)
    for s in (shots or []):
        w.figure(SHOT + s[0], s[1], caption=s[2])

feature(1, "Role-based login", "Users sign in with a username and password. The system gives a signed token that carries the user's role (planner, supervisor or admin). Every screen and API call uses the role to decide what is allowed.",
  "US1: As a maintenance planner, shift supervisor or admin, I want to log in with my own account, so that I only see and do what my role allows and my actions can be traced to me.",
  ["A correct login opens the dashboard with the user's name and role shown at the top.", "A wrong password is refused with an error message.", "An expired or invalid token sends the user back to the login screen.", "Passwords are stored only as bcrypt hashes."],
  [("1-login.png", 4.8, "Screenshot 1: Login screen (synthetic test data).")], "US1")
feature(2, "Sensor replay and live dashboard", "Real MetroPT-3 readings are replayed as if they were live. A plant-time clock moves forward when the user clicks +1 h, +6 h, +1 day or 'Run to next alert'. The system never sees data after the clock. The dashboard shows the last 48 hours of pressure, oil temperature and motor current, and an hourly anomaly score with the alarm line.",
  "US2: As a maintenance planner, I want to replay machine data and watch a live-style dashboard, so that I can see how the machine behaves and when it starts to behave oddly.",
  ["The clock advances by the chosen step and the charts update.", "No chart or score uses data after the plant time.", "'Run to next alert' stops when a new alert opens.", "The alert list on the right shows open alerts or says the compressor is behaving as usual."],
  [("2-live.png", 5.6, "Screenshot 2: Live dashboard (synthetic test data). The red dashed line is the alarm level.")], "US2")
feature(3, "Anomaly alert with evidence", "The Watcher cuts data into 60-minute windows, builds 10 features (for example the share of time the compressor runs, number of starts, pressure fall rate at rest, oil temperature, motor current) and compares them with normal behaviour for four times of day. Two unusual hours in a row open an alert. The alert page shows the chart with the alert window shaded and a 'What changed' table with observed value, normal value and the size of the change for each signal.",
  "US3: As a maintenance planner, I want an alert that shows exactly what changed compared with normal, so that I can trust why the system raised it.",
  ["An alert opens only after two unusual hours in a row.", "The 'What changed' table lists each feature with observed and normal values in real units.", "An alert has a status: open, diagnosed or closed."],
  [("3-alert.png", 5.6, "Screenshot 3: Alert detail with evidence (synthetic test data).")], "US3")
feature(4, "Cited diagnosis", "On request, the Diagnoser finds the best matching failure-mode notes (meaning search plus keyword search, merged), gives them with the alert evidence to a language model and receives a structured answer: failure mode, findings, checks and actions. Every statement must cite a sensor feature or a library passage. The notes are written by our team; they are not manufacturer manuals.",
  "US4: As a maintenance planner, I want a diagnosis in which each statement points to the sensor change or the library passage behind it, so that I can check it myself before acting.",
  ["Each kept statement shows its citations.", "The diagnosis works with Groq, Gemini, local Ollama or the offline rule-based fallback, so a demo does not stop when the internet is down.", "Each model call is logged with provider, time and tokens."],
  [("4-diagnosis.png", 4.6, "Screenshot 4: Diagnosis with verdict, kept statements with citations and statements removed by the gate (synthetic test data).")], "US4")
feature(5, "Draft work order using tools", "From a diagnosis, the planner module asks the model for one step at a time (at most five). The model can only request three tools: check parts stock, find a downtime slot, estimate cost. Code checks every request, recomputes the cost and uses only parts and slots that a tool returned. The result is a draft work order with parts, cost, downtime window and the tool-call trace. Its status is 'pending approval'.",
  "US5: As a maintenance planner, I want the system to draft a work order with parts, cost and a downtime window, so that I do not have to collect this by hand.",
  ["The work order lists parts and cost; the cost is computed by code.", "The tool-call trace shows which tools were used.", "The work order is created as 'pending approval' and cannot be approved by its drafter."],
  [("5-approved.png", 5.6, "Screenshot 5: Work order with parts and cost, downtime window, tool-call trace and the supervisor's decision (synthetic test data).")], "US5")
feature(6, "Evidence gate verdicts", "Plain code tests every statement of the diagnosis with six checks: it cites something; it cites only evidence shown for this alert; it matches the measured direction (up or down); its numbers appear in the evidence (5% tolerance); at least 50% of its key words appear in the cited evidence; at least 34% appear in the cited library passage. Statements that fail are removed and shown with the reason. The overall verdict is supported, partial or abstain ('I don't know' when no finding survives or the failure mode was not retrieved).",
  "US6: As a shift supervisor, I want unsupported statements removed and the verdict shown, so that I never approve work based on something the AI made up.",
  ["Removed statements are listed with the failed check and the reason.", "The verdict is one of supported, partial or abstain.", "In a stress test with synthetic injected errors, 31 of 31 errors were removed and 0 of 186 correct statements were removed wrongly. This tests the checks, not any language model."],
  [], "US6")
feature(7, "Approve or reject with audit trail", "A supervisor opens a pending work order and approves or rejects it. A rejection needs a written reason. The person who drafted the order cannot approve it. Approving books the downtime slot and closes the alert. Every action is added to the audit log, which the application never edits.",
  "US7: As a shift supervisor, I want to approve or reject a drafted work order with a reason and see a full history, so that decisions are accountable.",
  ["A planner who tries to approve gets 'forbidden'.", "A reject without a note is refused.", "A work order that is already decided cannot be decided again.", "The audit log shows who did what and when."],
  [("6-audit.png", 5.6, "Screenshot 6: Audit log (synthetic test data).")], "US7")
w.p("The interface also fits a small screen (screenshot below), because supervisors may check a work order on a phone.", keep=True)
w.figure(SHOT + "7-mobile.png", 2.0, caption="Screenshot 7: Mobile-width view (synthetic test data).")

w.h1("6. Authorization Matrix")
w.p("The role is stored in the user's token and checked by the API for every call. 'Yes' means allowed. Admin can do everything the other roles can do. Separation of duties applies to every role, including admin: nobody can approve a work order that they drafted.", keep=True)
w.table(["Action (API)", "Planner", "Supervisor", "Admin", "Story"], [
  ["Log in; see own profile (POST /auth/login, GET /auth/me)", "Yes", "Yes", "Yes", "US1"],
  ["View status, sensor readings and scores (GET /status, /readings, /scores)", "Yes", "Yes", "Yes", "US2"],
  ["Move plant time / replay (POST /replay/step)", "Yes", "Yes", "Yes", "US2"],
  ["View alerts and their evidence (GET /alerts, /alerts/{id})", "Yes", "Yes", "Yes", "US3"],
  ["Request a diagnosis (POST /alerts/{id}/diagnose)", "Yes", "Yes", "Yes", "US4, US6"],
  ["Draft a work order (POST /diagnoses/{id}/plan)", "Yes", "Yes", "Yes", "US5"],
  ["View work orders (GET /workorders)", "Yes", "Yes", "Yes", "US5, US7"],
  ["Approve or reject a work order (POST /workorders/{id}/decision)", "No", "Yes (not own draft)", "Yes (not own draft)", "US7"],
  ["View audit log and model-call log (GET /audit, /llm-calls)", "Yes", "Yes", "Yes", "US7"],
  ["Health check (GET /health)", "Open", "Open", "Open", "-"],
], [4026, 1000, 1500, 1500, 1000], size=9.5)
w.p("Role names in the API are `planner`, `supervisor` and `admin`. There is no screen yet for creating users; demo accounts are set up by the team.", size=10.5)

w.h1("7. Assumptions and Constraints")
w.h3("Assumptions")
w.bullets([
  "The development environment (laptop, Docker, Python 3.13, Node) stays stable through the sprint.",
  "MetroPT-3 stands in for a real depot compressor. Four operator-reported air-leak failures are in the data; other failure types are covered only by the library notes.",
  "The failure-mode library is team-written and covers 11 situations. It is not a manufacturer manual. A person still reviews every diagnosis.",
  "Parts, stock, downtime slots and the labour rate are demo data.",
  "Free tiers of Groq and Google AI Studio are available during demos; if not, local Ollama or the offline fallback is used.",
  "The guide and panel are available for feedback and clarification.",
  "Team members have the skills and time for the assigned tasks.",
])
w.h3("Constraints")
w.bullets([
  "**Cost:** zero. Only free tiers, local Ollama and open-source tools.",
  "**Deployment:** one laptop, run only for demos. Not a production system.",
  "**Architecture:** modular monolith (FastAPI, PostgreSQL with pgvector, React).",
  "**Team:** three students; each owns one module end to end (design, code, tests, documentation and demo).",
  "**Time:** Sprint 1 is 21 December 2026 to 8 January 2027; Review 1 is on 9 January 2027.",
  "**Not yet measured (planned):** diagnosis accuracy with real language models, latency of live providers and a user study. Early warning before a failure is future work.",
  "**SDG link:** SDG 9, target 9.4. No other SDG is claimed.",
])

w.h1("8. Functional Requirements")
FR = [
 ("FR-1", "A user can sign in with username and password; a wrong password is refused.", "US1", "Must"),
 ("FR-2", "The sign-in token carries the user's role, and every protected endpoint checks it. A missing or invalid token gives 401; a wrong role gives 403.", "US1", "Must"),
 ("FR-3", "The system shows plant time and progress and offers +1 h, +6 h, +1 day and 'Run to next alert'.", "US2", "Must"),
 ("FR-4", "The replay never uses data after the plant time.", "US2", "Must"),
 ("FR-5", "The dashboard shows the last 48 hours of pressure, oil temperature and motor current, and the hourly anomaly score with the alarm level.", "US2", "Must"),
 ("FR-6", "The Watcher builds 60-minute windows with 10 features, learns normal behaviour for four times of day with median and MAD, and scores each window.", "US3", "Must"),
 ("FR-7", "An alert opens after two consecutive unusual hours and stores evidence (each feature's observed value, normal value and z-score).", "US3", "Must"),
 ("FR-8", "The alert page shows the alert window on the chart and a 'What changed' table.", "US3", "Must"),
 ("FR-9", "The alert list shows status (open, diagnosed, closed).", "US3", "Should"),
 ("FR-10", "On request, the Diagnoser retrieves passages from the 11-note library (44 passages) with meaning search and keyword search merged by Reciprocal Rank Fusion.", "US4", "Must"),
 ("FR-11", "The language model must return failure mode, findings, checks and actions as JSON, each statement citing `signal:<feature>` or `chunk:<id>`.", "US4", "Must"),
 ("FR-12", "Kept statements are shown with their citations.", "US4", "Must"),
 ("FR-13", "The LLM router tries Groq, then Gemini, then Ollama, then the offline rule-based provider; it validates JSON, logs each call and can serve recorded answers without internet.", "US4, US5", "Must"),
 ("FR-14", "The evidence gate applies six checks to every statement (cites something; cites shown evidence only; direction matches; numbers in evidence within 5%; at least 50% word overlap with evidence; at least 34% overlap with the cited passage).", "US6", "Must"),
 ("FR-15", "Statements that fail are removed and shown with the failed check and the reason.", "US6", "Must"),
 ("FR-16", "The verdict is supported, partial or abstain. Abstain is used when no finding survives or the failure mode was not retrieved.", "US6", "Must"),
 ("FR-17", "The planner may request only three tools (check parts stock, find downtime slot, estimate cost), at most five steps. Code validates arguments, recomputes cost and accepts only parts and slots a tool returned.", "US5", "Must"),
 ("FR-18", "A draft work order shows parts, cost, downtime window and tool-call trace, with status 'pending approval'.", "US5", "Must"),
 ("FR-19", "A supervisor (or admin) can approve or reject a pending work order; a rejection needs a reason; a decided order cannot be decided again.", "US7", "Must"),
 ("FR-20", "The person who drafted a work order cannot approve it.", "US7", "Must"),
 ("FR-21", "Approving books the downtime slot (refused if it was booked meanwhile) and closes the alert.", "US7", "Must"),
 ("FR-22", "Login, alert, diagnosis, draft, decision, training and replay actions are written to an append-only audit log that users can view.", "US7", "Must"),
]
w.table(["ID", "Requirement", "Story", "Priority"], [list(r) for r in FR], [800, 6326, 1000, 900], size=9.5, bold_first_col=True)

w.h1("9. Non-Functional Requirements")
w.p("Targets marked 'to be measured' have not been measured yet. We do not state any number for them until we have one.", size=11)
NFR = [
 ("NFR-1", "Security", "Passwords are stored as bcrypt hashes. Tokens are signed (HS256) and carry the role. Secrets come from environment variables, not from the code.", "Code review; role-check tests", "US1, US7"),
 ("NFR-2", "Authorization", "Role rules are enforced on the server, not only in the interface.", "API tests with planner, supervisor and admin tokens", "US1, US7"),
 ("NFR-3", "Auditability", "Every important action is logged with actor, time and details. The application never edits or deletes audit rows.", "Full-flow test ends by reading the audit log", "US7"),
 ("NFR-4", "Explainability", "Every alert and every diagnosis statement shows the evidence it rests on.", "Gate tests; screens 3 and 4", "US3, US4, US6"),
 ("NFR-5", "Correctness of AI output", "Unsupported statements are removed by deterministic code; when nothing is supported the system abstains.", "Gate stress test: 31/31 errors removed, 0/186 correct statements wrongly removed (tests the checks, not a model)", "US6"),
 ("NFR-6", "Reliability", "A failing or slow language-model provider must not stop the flow: the router falls back to the next provider and finally to offline code.", "Router fallback tests", "US4, US5"),
 ("NFR-7", "Data integrity", "Approving a work order, booking the slot, closing the alert and writing the audit row happen together. Double booking is refused.", "API tests (409 on conflict)", "US7"),
 ("NFR-8", "Usability", "Plain-language labels, units shown with values, clear verdict wording, and a layout that works on a phone-width screen.", "Screenshots 1-7; user study planned", "US2-US7"),
 ("NFR-9", "Performance", "Dashboard calls and replay steps should feel immediate on a laptop. Latency of live language-model providers varies and is logged.", "Latency per call is stored in the model-call log; targets to be measured in Sprint 2", "US2, US4"),
 ("NFR-10", "Maintainability", "Code is split into modules with clear boundaries; lint (ruff), tests (pytest, 22 passing) and front-end build run in GitHub Actions.", "CI run on each push", "All"),
 ("NFR-11", "Portability", "Runs on one laptop; the database runs in Docker Compose; no cloud account is needed.", "README set-up steps", "All"),
 ("NFR-12", "Cost", "Zero running cost: free tiers, local Ollama, open-source libraries.", "No paid service in the stack", "All"),
 ("NFR-13", "Privacy", "No personal data is used. Prompts sent to outside providers contain sensor-derived evidence and library text only.", "Review of prompt content", "US4, US5"),
 ("NFR-14", "Sustainability", "Compute use of test and evaluation runs is measured with CodeCarbon [CONFIRM: tool named at Review 0].", "Carbon log kept by the team; results planned", "All"),
 ("NFR-15", "Reproducibility", "Detector and gate results can be reproduced with one command (`python -m app.cli evaluate`); results are saved as JSON.", "docs/results/*.json", "US3, US6"),
]
w.table(["ID", "Category", "Requirement", "How it is checked", "Story"], [list(r) for r in NFR], [800, 1450, 3500, 2376, 900], size=9, bold_first_col=True)

w.h1("10. Traceability: User Stories to Requirements")
w.table(["Story", "Feature", "Functional requirements", "Non-functional requirements", "Screens"], [
  ["US1 Role login", "5.1", "FR-1, FR-2", "NFR-1, NFR-2", "Screenshot 1"],
  ["US2 Replay and live dashboard", "5.2", "FR-3, FR-4, FR-5", "NFR-8, NFR-9", "Screenshot 2"],
  ["US3 Anomaly alert with evidence", "5.3", "FR-6, FR-7, FR-8, FR-9", "NFR-4, NFR-15", "Screenshot 3"],
  ["US4 Cited diagnosis", "5.4", "FR-10, FR-11, FR-12, FR-13", "NFR-4, NFR-6, NFR-13", "Screenshot 4"],
  ["US5 Draft work order via tools", "5.5", "FR-13, FR-17, FR-18", "NFR-6, NFR-7", "Screenshot 5"],
  ["US6 Evidence gate verdicts", "5.6", "FR-14, FR-15, FR-16", "NFR-4, NFR-5, NFR-15", "Screenshot 4"],
  ["US7 Approve / reject with audit trail", "5.7", "FR-19, FR-20, FR-21, FR-22", "NFR-2, NFR-3, NFR-7", "Screenshots 5, 6"],
], [2400, 800, 2300, 2100, 1426], size=9.5, bold_first_col=True)
doc.save(OUT + "MaintainIQ_Functional_Document.docx"); print("saved")
