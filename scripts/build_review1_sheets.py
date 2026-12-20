"""Build the Review 1 spreadsheets from REAL results (pytest junit XML + functional_checks.json).

Run with a Python that has openpyxl (system python3), after:
  1. cd backend && python -m pytest -q --junitxml=../docs/results/pytest_junit.xml
  2. cd backend && python ../scripts/functional_checks.py
Then:  python3 scripts/build_review1_sheets.py
Statuses in the workbooks come only from those two result files; nothing is typed in by hand.
"""
import json
import re
import xml.etree.ElementTree as ET
from copy import copy
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "review1"
RES = ROOT / "docs" / "results"
UP = Path("/mnt/user-data/uploads")
FUNC_T = UP / "3e9f4276-Functional_Test_case_Template_6.xlsx"
RETRO_T = UP / "520ff3f1-Sprint_Retrospective_2_1.xlsx"

# ---------------------------------------------------------------- real results
root = ET.parse(RES / "pytest_junit.xml").getroot()
suite = root if root.tag == "testsuite" else root.find("testsuite")
PYT = {}
for tc in suite.iter("testcase"):
    fail = tc.find("failure")
    if fail is None:
        fail = tc.find("error")
    PYT[tc.get("name")] = ("Fail", (fail.get("message") or "").strip().split("\n")[0]) if fail is not None else ("Pass", "")
n_tests = len(PYT)
n_fail = sum(1 for v in PYT.values() if v[0] == "Fail")
secs = float(suite.get("time"))
PYTEST_LINE = (f"{n_fail} failed, {n_tests - n_fail} passed" if n_fail else f"{n_tests} passed") + f" in {secs:.2f}s"
FC = json.loads((RES / "functional_checks.json").read_text())
RUN_DATE = FC["run_date"]
SCR = FC["results"]

# What each pytest test asserts (read from backend/tests; shown as the actual outcome only when it passed).
PDESC = {
    "test_auth_required_and_bad_password": "GET /api/status without a token, POST /auth/login with wrong password, and GET /api/status with 'Bearer nonsense' all returned HTTP 401.",
    "test_find_alert_runs": "find_alert_runs([0,1,1,0,1,1,1], 2) = [(1,2),(4,6)] and find_alert_runs([1,0,1], 2) = [] (a single unusual hour opens no alert).",
    "test_detector_catches_leak_without_false_alarms": "Trained on the first 14 days of the synthetic fixture: exactly 1 alert run, starting no later than the labelled leak start and ending after it.",
    "test_evidence_names_the_leak_signature": "Evidence for the leak window contains rest_drop_rate with direction 'higher'; every evidence item has label, unit, observed, normal and z.",
    "test_service_incremental_matches_batch": "Replaying in uneven 7-hour steps gave exactly 1 alert with evidence signals and exactly 1 audit event 'alert.opened'.",
    "test_library_is_well_formed": "Library has at least 10 documents and each has Symptoms, Likely causes, Checks and Repair actions sections.",
    "test_hybrid_search_finds_leak": "Query 'pressure falls quickly while compressor is stopped...' returned air-leak or check-valve-leak first and air-leak in the top 3.",
    "test_full_flow": "login -> replay -> alert -> diagnose (air-leak, supported/partial) -> plan -> role checks -> approve -> audit (single end-to-end test).",
    "test_fallback_to_next_provider": "With Groq and Gemini both failing (ConnectError), the router fell back to the offline provider, returned its answer, and logged 2 failed calls.",
    "test_invalid_json_is_a_failure": "Text with no JSON raised LLMError; '<think>..</think>{\"a\": 1}' parsed to {'a': 1}.",
    "test_record_then_replay": "A recorded call was served from cache in replay mode with no network use (identical data, cached=True).",
    "test_valid_claim_passes": "A claim citing a matching signal and passage was kept by the gate.",
    "test_no_reference": "A claim with no references was removed at check 'has_ref'.",
    "test_fabricated_reference": "References to a non-existent chunk (99) and non-existent signal were removed at check 'ref_exists'.",
    "test_wrong_direction": "'... is lower than normal' for a signal measured higher was removed at check 'direction'.",
    "test_more_less_direction": "'ran less of the time than normal' for a higher duty cycle was removed at check 'direction'.",
    "test_invented_number": "A claim with 0.25 bar/min (not in the evidence) was removed at check 'numbers'; '37%' (0.37 observed) did not fail that check.",
    "test_unsupported_by_cited_passage": "'Replace the motor bearings...' citing the leak checks passage was removed at check 'support'.",
    "test_irrelevant_passage_cannot_back_a_finding": "A dryer-pressure finding citing the air-leak symptoms passage was removed at check 'relevance'.",
    "test_tool_numbers": "'Estimated cost is 4375 INR' citing tool:estimate_cost was kept (number matches the tool result).",
    "test_verdicts": "Gate verdicts: all kept = supported; some removed = partial; none kept = abstain; unknown failure mode = abstain.",
    "test_gate_stress_catches_all_injected_errors": "gate_stress(): every injected error was caught and 0 correct statements were wrongly removed.",
}


def p(name):
    return ("pytest", name)


def s(key):
    return ("script", key)


# (feature/story, test case, steps, expected, [checks], notes)
H = "Tested at API level (FastAPI TestClient, test database, offline LLM provider, synthetic fixture data). "
CASES = [
 ("US1 Secure sign-in and roles", "Valid login returns a token and role",
  "1. POST /api/auth/login with username planner and the demo password.\n2. Read the token and role in the response.\n3. GET /api/auth/me with the bearer token.",
  "HTTP 200 on both calls; response carries a token and role 'planner'; /auth/me returns the same user.",
  [s("login_me")], H + "Demo users are synthetic (planner, supervisor, admin)."),
 ("US1 Secure sign-in and roles", "Wrong password, missing token and invalid token are rejected",
  "1. GET /api/status with no Authorization header.\n2. POST /api/auth/login with a wrong password.\n3. GET /api/status with 'Bearer nonsense'.",
  "Each call returns HTTP 401.", [p("test_auth_required_and_bad_password")], "Covers authentication only; token expiry not tested."),
 ("US1 Secure sign-in and roles", "A planner cannot approve a work order",
  "1. Sign in as planner.\n2. POST /api/workorders/{id}/decision with approve=true for a pending work order.\n3. Read the work order status.",
  "HTTP 403 ('Needs role: supervisor'); work order stays pending_approval.", [s("planner_cannot_approve")], H + "Role claims are inside the JWT (HS256)."),
 ("US2 Replay plant time and live view", "Status shows asset, data source, replay clock, watcher and library size",
  "1. Sign in as planner.\n2. GET /api/status.", "HTTP 200; asset data_source is 'fixture' (synthetic, labelled), replay cursor present, watcher training window present, library_passages = 44.",
  [s("status")], "The fixture is synthetic; real MetroPT-3 is used only in the offline evaluation (docs/results)."),
 ("US2 Replay plant time and live view", "Replay advances plant time by the requested hours",
  "1. GET /api/status and note the cursor.\n2. POST /api/replay/step with hours=6.\n3. Compare the new cursor.",
  "HTTP 200; cursor moves forward by exactly 6 hours.", [s("step_hours")], H),
 ("US2 Replay plant time and live view", "Invalid replay steps are rejected; unauthenticated step is refused",
  "1. POST /api/replay/step with hours=0, -3 and 721.\n2. POST /api/replay/step without a token.",
  "HTTP 422 for each invalid value; HTTP 401 without a token.", [s("step_invalid")], "Upper limit is 720 hours (30 days) per request."),
 ("US2 Replay plant time and live view", "Readings and scores never go beyond plant time",
  "1. After one replay step, GET /api/readings?hours=24.\n2. GET /api/scores?hours=72.\n3. Compare the latest timestamp of each with the replay cursor.",
  "Both return points; the latest timestamp of each is not later than the cursor (system never sees the future).", [s("readings_scores")], H),
 ("US3 Alert from the Watcher with evidence", "An alert needs 2 consecutive unusual hours; detector catches the leak without false alarms (fixture)",
  "1. Run find_alert_runs on small flag lists.\n2. Train the detector on the first 14 days of the fixture and score all windows.\n3. Count alert runs and compare with the labelled leak.",
  "[0,1,1,0,1,1,1] gives two runs; a lone unusual hour gives none; the fixture gives exactly 1 alert overlapping the leak.",
  [p("test_find_alert_runs"), p("test_detector_catches_leak_without_false_alarms")], "Synthetic fixture only. On real MetroPT-3 the detector caught 3 of 4 failures with 7 false alerts (docs/results/detector_metropt3.json, not part of this sheet)."),
 ("US3 Alert from the Watcher with evidence", "Evidence names the leak signature with observed vs normal values",
  "1. Train the detector and rebuild it from JSON.\n2. Ask for evidence on the leak window.\n3. Inspect the evidence items.",
  "rest_drop_rate is present with direction 'higher'; every item has label, unit, observed, normal and z.", [p("test_evidence_names_the_leak_signature")], "Evidence feeds the 'What changed' table in the UI."),
 ("US3 Alert from the Watcher with evidence", "Step-by-step replay gives the same single alert as batch scoring, with an audit event",
  "1. Train on the first 14 days.\n2. Replay in uneven 7-hour steps to the end.\n3. Count alerts and 'alert.opened' audit events.",
  "Exactly 1 alert, with evidence signals, and exactly 1 audit event 'alert.opened'.", [p("test_service_incremental_matches_batch")], "Guards against duplicate alerts when stepping."),
 ("US3 Alert from the Watcher with evidence", "Replay until an alert stops with exactly one alert",
  "1. POST /api/replay/step with until_alert=true.\n2. Read the cursor and alert list in the response.",
  "HTTP 200; replay stops at the alert; exactly 1 alert returned with its top signals.", [s("until_alert")], H),
 ("US3 Alert from the Watcher with evidence", "Alert list and detail work; unknown alert returns 404; detail shows no future readings",
  "1. GET /api/alerts.\n2. GET /api/alerts/{id}.\n3. GET /api/alerts/999999.\n4. Compare the latest reading in the detail with the replay cursor.",
  "List has the alert; detail has evidence signals and readings, none later than the cursor; unknown id returns 404.", [s("alerts_list_detail"), s("alert_no_future")], H),
 ("US4 Diagnosis from the failure-mode library", "Library is well formed and hybrid search finds the air-leak note",
  "1. Load the 11-note library and check sections.\n2. Index it and search 'pressure falls quickly while compressor is stopped, hissing, compressor starts often'.",
  "Each note has Symptoms, Likely causes, Checks and Repair actions; air-leak is in the top 3 results (first result air-leak or check-valve-leak).",
  [p("test_library_is_well_formed"), p("test_hybrid_search_finds_leak")], "Uses the hashing embedder in tests, not bge-small. Notes are team-written, not manufacturer manuals; sources are still to be added."),
 ("US4 Diagnosis from the failure-mode library", "Diagnosing the leak alert returns failure mode air-leak with verdict supported or partial",
  "1. Reach the alert (replay until alert).\n2. POST /api/alerts/{id}/diagnose as planner.\n3. Read verdict and gated.failure_mode.",
  "HTTP 200; failure_mode 'air-leak'; verdict 'supported' or 'partial'.", [s("diagnose_plan"), p("test_full_flow")],
  H + "Offline rule-based provider only; accuracy with real LLMs is NOT yet measured (planned)."),
 ("US4 Diagnosis from the failure-mode library", "LLM router falls back to the next provider when one fails",
  "1. Make the HTTP call raise ConnectError for Groq and Gemini.\n2. Call complete_json with providers groq, gemini.\n3. Read the provider used and the logged calls.",
  "Router ends on the offline provider with its answer; 2 failed calls are logged.", [p("test_fallback_to_next_provider")], "Network failures are simulated (monkeypatch); no live provider was called."),
 ("US4 Diagnosis from the failure-mode library", "Invalid model output is a failure; recorded calls replay from cache without network",
  "1. Parse text with no JSON; parse '<think>..</think>{\"a\":1}'.\n2. Record a call, switch to replay mode, repeat the same prompt with the network blocked.",
  "First raises LLMError, second parses to {'a': 1}; the replayed call returns identical data with cached=True and no network use.",
  [p("test_invalid_json_is_a_failure"), p("test_record_then_replay")], "Supports the offline demo requirement."),
 ("US5 Draft work order with bounded tools", "Plan drafts a pending work order using the three tools in order",
  "1. POST /api/diagnoses/{id}/plan as planner.\n2. Read status, tool_calls, cost and slot.",
  "HTTP 200; status pending_approval; tools check_parts_stock, find_downtime_slot, estimate_cost in that order; cost greater than 0; a downtime slot.",
  [s("plan_draft")], H),
 ("US5 Draft work order with bounded tools", "Numbers from a tool result are accepted by the gate",
  "1. check_claim 'Estimated cost is 4375 INR' citing tool:estimate_cost whose result is 4375.",
  "The statement is kept.", [p("test_tool_numbers")], "Cost is recomputed by code, not trusted from the model."),
 ("US5 Draft work order with bounded tools", "Unknown alert, diagnosis or work order ids return 404",
  "1. POST /api/alerts/999999/diagnose.\n2. POST /api/diagnoses/999999/plan.\n3. POST /api/workorders/999999/decision.",
  "HTTP 404 for each.", [s("not_found_ids")], H),
 ("US6 Evidence gate removes unsupported statements", "A statement that cites matching evidence is kept",
  "1. Call check_claim with a pressure-fall statement citing signal:rest_drop_rate and chunk:7.",
  "The statement is kept.", [p("test_valid_claim_passes")], "Unit test of the gate (deterministic code)."),
 ("US6 Evidence gate removes unsupported statements", "Statements with no reference or a fabricated reference are removed",
  "1. check_claim with no refs.\n2. check_claim citing chunk:99 and a signal that does not exist.",
  "First is removed at check 'has_ref'; second at 'ref_exists'.", [p("test_no_reference"), p("test_fabricated_reference")], ""),
 ("US6 Evidence gate removes unsupported statements", "Statements that contradict the measured direction are removed",
  "1. Claim 'lower than normal' for a signal measured higher.\n2. Claim 'ran less of the time than normal' for a higher duty cycle.",
  "Both removed at check 'direction'.", [p("test_wrong_direction"), p("test_more_less_direction")], ""),
 ("US6 Evidence gate removes unsupported statements", "Invented numbers are removed; numbers from the evidence are accepted",
  "1. Claim 0.25 bar/min when the evidence says 0.0991.\n2. Claim 'ran 37% of the time' when the evidence says 0.37.",
  "First removed at check 'numbers'; second does not fail that check.", [p("test_invented_number")], "5% tolerance on numbers."),
 ("US6 Evidence gate removes unsupported statements", "Statements not described by the cited passage are removed",
  "1. Cite the leak checks passage for 'Replace the motor bearings and recalibrate the governor'.\n2. Cite the leak symptoms passage for a dryer-pressure finding.",
  "First removed at check 'support'; second at check 'relevance'.", [p("test_unsupported_by_cited_passage"), p("test_irrelevant_passage_cannot_back_a_finding")], ""),
 ("US6 Evidence gate removes unsupported statements", "Verdict is supported, partial or abstain",
  "1. Run gate() on: all statements valid; one valid finding plus one invalid check; only invalid findings; an unknown failure mode.",
  "Verdicts: supported, partial, abstain, abstain.", [p("test_verdicts")], "'abstain' is the system's 'I don't know'."),
 ("US6 Evidence gate removes unsupported statements", "Stress test: every injected error removed, no correct statement wrongly removed",
  "1. Run gate_stress() (hand-built case with synthetic injected errors).\n2. Compare caught with injected.",
  "caught equals injected; correct_wrongly_removed is 0 (recorded result: 31/31 caught, 0/186 wrongly removed).", [p("test_gate_stress_catches_all_injected_errors")],
  "Tests the checks, not any LLM. Result file: docs/results/gate_stress.json."),
 ("US7 Supervisor approval and audit log", "Rejection needs a reason; with a reason the work order is rejected",
  "1. Planner drafts a work order.\n2. Supervisor POSTs decision approve=false with a blank note.\n3. Repeat with note 'Wait for next shutdown'.",
  "Blank note returns 422; with a note HTTP 200 and status 'rejected', decided_by supervisor.", [s("reject_path")], H),
 ("US7 Supervisor approval and audit log", "The drafter cannot approve their own work order",
  "1. Sign in as supervisor and draft a work order.\n2. Same supervisor tries to approve it.\n3. Admin decides it.",
  "Drafter gets HTTP 403 ('The person who drafted a work order cannot approve it'); a different user can decide.", [s("author_cannot_approve")], H),
 ("US7 Supervisor approval and audit log", "Supervisor approval books the downtime slot; a second decision is refused",
  "1. Planner drafts; supervisor approves with a note.\n2. Check booked slots in the database.\n3. Send a second decision.",
  "Status 'approved'; at least 1 downtime slot booked; second decision returns HTTP 409.", [s("approve_books_slot")], H),
 ("US7 Supervisor approval and audit log", "Audit log records every action and has no write endpoint; LLM calls are logged",
  "1. GET /api/audit and list the actions.\n2. POST /api/audit and PUT /api/audit/1.\n3. GET /api/llm-calls.",
  "Actions include user.login, alert.opened, alert.diagnosed, workorder.drafted, workorder.approved, workorder.rejected; POST/PUT are not allowed (404/405); LLM calls list an ok offline provider.",
  [s("audit_actions"), s("llm_calls")], H),
]


def eval_case(checks):
    parts, ok = [], True
    for kind, key in checks:
        if kind == "pytest":
            st, msg = PYT[key]
            parts.append(f"[pytest {key}] " + (f"PASSED. {PDESC[key]}" if st == "Pass" else f"FAILED: {msg}"))
        else:
            r = SCR[key]
            st = r["status"]
            parts.append(f"[script check {key}] " + (r["actual"] if st == "Pass" else "FAILED: " + r["actual"]))
        ok &= st == "Pass"
    return "\n".join(parts), "Pass" if ok else "Fail"


EVAL = [eval_case(c[4]) for c in CASES]
STATUS_BY_STORY = {}
for c, (_, st) in zip(CASES, EVAL):
    STATUS_BY_STORY.setdefault(c[0].split()[0], []).append(st)

thin = Side(style="thin")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
TNR = "Times New Roman"


def fit(wb):
    from openpyxl.worksheet.properties import PageSetupProperties
    for w in wb.worksheets:
        w.page_setup.orientation = "landscape"
        w.page_setup.fitToWidth = 1
        w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def est_height(texts_widths, base=15.0):
    lines = 1
    for t, w in texts_widths:
        n = 0
        for ln in str(t).split("\n"):
            n += max(1, -(-len(ln) // max(1, int(w * 1.05))))
        lines = max(lines, n)
    return min(409, max(base, lines * 14.2 + 4))


# ============================================================ 1. functional test cases
wb = load_workbook(FUNC_T)
ws = wb.active
ws.title = "Test Cases"
style = {c: copy(ws[f"{c}5"]._style) for c in "BCDEFGH"}
for r in range(5, 13):
    for c in "BCDEFGH":
        ws[f"{c}{r}"].value = None
ws["D3"].value = "MaintainIQ - Functional Test Cases (Review 1, Sprint 1)"
ws["H4"].value = "More Information"
ws["I4"].value = "Evidence (pytest test / script check)"
ws["I4"]._style = copy(ws["H4"]._style)
ws["J4"].value = "Owner (module owner of the feature tested)"
ws["J4"]._style = copy(ws["H4"]._style)
ws["B1"].value = (f"Test run {RUN_DATE}: full pytest suite (backend/tests) = {PYTEST_LINE}. "
                  f"Script scripts/functional_checks.py = {sum(v['status']=='Pass' for v in SCR.values())} of {len(SCR)} checks passed.")
ws["B1"].font = Font(name=TNR, size=11, bold=True)
ws["B2"].value = ("All results are from real execution on the TEST database (maintainiq_test), offline LLM provider, synthetic fixture data. "
                  "Not covered here: UI (manual), real-LLM accuracy, live-provider latency, user study (all planned). "
                  "Cloud Linux container, not yet re-run on the team's Mac.")
ws["B2"].font = Font(name=TNR, size=10, italic=True)
for rr in (1, 2):
    ws.merge_cells(f"B{rr}:J{rr}")
    ws[f"B{rr}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[rr].height = 34
ws.column_dimensions["I"].width = 36
ws.column_dimensions["J"].width = 20
ws.column_dimensions["B"].width = 26
ws.column_dimensions["C"].width = 30
ws.column_dimensions["D"].width = 46
ws.column_dimensions["E"].width = 40
ws.column_dimensions["F"].width = 62
ws.column_dimensions["H"].width = 40
widths = {c: ws.column_dimensions[c].width for c in "BCDEFGHI"}
# Module owner of each tested feature, in CASES order (A = Nakul, B = Kevin, C = Lakishayaa).
TC_OWNER = (["Kevin"] * 3 + ["Nakul"] * 4 + ["Nakul"] * 5 + ["Lakishayaa"] * 2 + ["Nakul"] * 2
            + ["Kevin"] * 7 + ["Kevin"] * 3 + ["Kevin"] * 4)
assert len(TC_OWNER) == len(CASES), (len(TC_OWNER), len(CASES))
GREEN, RED = PatternFill("solid", fgColor="C6EFCE"), PatternFill("solid", fgColor="FFC7CE")
for i, (case, (actual, status)) in enumerate(zip(CASES, EVAL)):
    r = 5 + i
    feat, tc, steps, exp, checks, notes = case
    ev = "\n".join(f"pytest: {k}" if kd == "pytest" else f"scripts/functional_checks.py: {k}" for kd, k in checks)
    vals = {"B": feat, "C": f"TC-{i+1:02d} {tc}", "D": steps, "E": exp, "F": actual, "G": status, "H": notes, "I": ev, "J": TC_OWNER[i]}
    for c, v in vals.items():
        cell = ws[f"{c}{r}"]
        cell.value = v
        if c in style:
            cell._style = copy(style[c])
        else:
            cell._style = copy(style["H"])
        cell.font = Font(name=TNR, size=11, bold=(c == "C"))
        cell.border = BOX
        cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if c == "G" else "left")
    ws[f"G{r}"].fill = GREEN if status == "Pass" else RED
    ws.row_dimensions[r].height = est_height([(vals[c], widths[c]) for c in "BCDEFHI"])
ws.freeze_panes = "B5"

# summary sheet (formulas)
sm = wb.create_sheet("Summary")
sm["B2"].value = "Results by user story (formulas count the Status column of 'Test Cases')"
sm["B2"].font = Font(name=TNR, size=12, bold=True)
for j, h in enumerate(["User story", "Test cases", "Pass", "Fail", "Pass rate"]):
    c = sm.cell(row=4, column=2 + j, value=h)
    c.font = Font(name=TNR, size=11, bold=True)
    c.fill = copy(ws["B4"].fill)
    c.border = BOX
STORIES = ["US1", "US2", "US3", "US4", "US6", "US5", "US7"]
for k, us in enumerate(STORIES):
    r = 5 + k
    sm[f"B{r}"].value = us
    sm[f"C{r}"].value = f"=COUNTIF('Test Cases'!$B$5:$B$60,B{r}&\" *\")"
    sm[f"D{r}"].value = f"=COUNTIFS('Test Cases'!$B$5:$B$60,B{r}&\" *\",'Test Cases'!$G$5:$G$60,\"Pass\")"
    sm[f"E{r}"].value = f"=COUNTIFS('Test Cases'!$B$5:$B$60,B{r}&\" *\",'Test Cases'!$G$5:$G$60,\"Fail\")"
    sm[f"F{r}"].value = f"=IF(C{r}=0,0,D{r}/C{r})"
    sm[f"F{r}"].number_format = "0%"
r = 5 + len(STORIES)
sm[f"B{r}"].value = "Total"
for c in "CDE":
    sm[f"{c}{r}"].value = f"=SUM({c}5:{c}{r-1})"
sm[f"F{r}"].value = f"=IF(C{r}=0,0,D{r}/C{r})"
sm[f"F{r}"].number_format = "0%"
for rr in range(5, r + 1):
    for c in "BCDEF":
        sm[f"{c}{rr}"].font = Font(name=TNR, size=11, bold=(rr == r))
        sm[f"{c}{rr}"].border = BOX
sm[f"B{r+2}"].value = ("User stories US1-US7 are the team's working story set (see MaintainIQ_Product_Backlog.xlsx). "
                       "A story row shows Fail when the test it names failed on the run date above; see Actual Output for the failing assertion.")
sm[f"B{r+2}"].font = Font(name=TNR, size=10, italic=True)
sm.column_dimensions["B"].width = 18
for c in "CDEF":
    sm.column_dimensions[c].width = 13
fit(wb)
wb.save(OUT / "MaintainIQ_Functional_Test_Cases.xlsx")

# ============================================================ 2. sprint retrospective
wb = load_workbook(RETRO_T)
ws = wb.active
ws.title = "Sprint 1 Retrospective"
ws["C2"].value = "Sprint Retrospective - Sprint 1 (21 Dec 2026 - 8 Jan 2027)"
ws["B2"].value = "Draft - to be completed by the team at the retrospective on [DATE]"
ws["B2"].font = Font(name=TNR, size=11, bold=True, color="C00000")
ws["B2"].alignment = Alignment(wrap_text=True, vertical="center")
ws.row_dimensions[2].height = 45
ws["F5"].value = None
ws["F4"].value = "Guidelines"
suite_note = (f"{n_tests} automated pytest tests exist (watcher, evidence gate, router fallback and replay, retrieval, full API flow). "
              f"Run on {RUN_DATE}: {PYTEST_LINE}.")
well = [
    "Evidence gate stress test: 31 of 31 injected errors removed and 0 of 186 correct statements wrongly removed (hand-built case, synthetic errors; it tests the checks, not any LLM).",
    suite_note,
    "Detector on real MetroPT-3 (trained 1 Feb-17 Mar 2020, tested after): regime robust-z caught 3 of 4 air-leak failures with 7 false alerts (0.4/week); Isolation Forest caught 2 of 4 with 3 (0.17/week).",
    "The whole pipeline is built end to end at zero cost: sensor replay, Watcher, Diagnoser, evidence gate, Planner, approval and audit log, with an offline fallback so the demo works without internet.",
    "Approval controls work as designed in the API run on " + RUN_DATE + ": planner cannot approve, rejection needs a reason, the drafter cannot approve their own work order.",
]
poor = [
    "Early warning is weak: most detections happen during the failure window, not before it (from the real MetroPT-3 evaluation).",
    "False alerts: 7 with the regime robust-z detector (3 with Isolation Forest). A likely cause is that operations changed after mid-March 2020 (COVID-19 lockdown period) compared with the training period. This is a hypothesis to test, not a finding.",
    "The failure-mode notes are team-written, not manufacturer manuals, and still need public sources (the notes currently carry 'sources: TODO').",
    "Not yet measured: diagnosis accuracy with real LLMs, latency of live providers, and any user study.",
]
if n_fail:
    bad = [k for k, v in PYT.items() if v[0] == "Fail"]
    DIAG_TC = next(i + 1 for i, c in enumerate(CASES) if ("pytest", "test_full_flow") in c[4])
    poor.insert(0, f"On {RUN_DATE} the test {', '.join(bad)} failed: the offline diagnosis on the synthetic fixture no longer returned 'air-leak' (see Functional Test Cases, TC-{DIAG_TC:02d}). Cause not yet confirmed.")
ideas = [
    "Add an early-warning measure: report how many hours before each failure the first alert appears (lead time), and improve the detector against it. Planned for Sprint 2.",
    "Test the lockdown hypothesis: compare the dates of false alerts with changes in operating pattern after mid-March 2020.",
    "Build an evaluation set and measure diagnosis accuracy with the live providers (Groq, Gemini) and local Ollama. Planned.",
    "Lakishayaa to add public sources for each of the 11 failure-mode notes and keep the label 'team-written, not a manufacturer manual'.",
]
acts = [
    "[Team to decide at the retrospective]\nProposed: keep the evidence-gate stress test in the test suite and CI.",
    "[Team to decide at the retrospective]\nProposed: Kevin to re-run the suite and carbon test on the Mac and record both.",
    "[Team to decide at the retrospective]\nProposed: backlog US8 (early-warning detector) and US17 (false-alert investigation) in Sprint 2.",
    "[Team to decide at the retrospective]\nProposed: backlog US9 (live LLM evaluation set) in Sprint 2.",
    "[Team to decide at the retrospective]\nProposed: backlog US16 (library sources) in Sprint 2, owner Lakishayaa.",
]
base = {c: copy(ws[f"{c}5"]._style) for c in "BCDE"}
for c in "BCDEF":
    ws[f"{c}5"].value = None
nrows = max(len(well), len(poor), len(ideas), len(acts))
for i in range(nrows):
    r = 5 + i
    for c, lst in zip("BCDE", (well, poor, ideas, acts)):
        cell = ws[f"{c}{r}"]
        cell._style = copy(base[c])
        cell.value = lst[i] if i < len(lst) else None
        cell.font = Font(name=TNR, size=11)
        cell.border = BOX
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[r].height = est_height([((lst[i] if i < len(lst) else ""), 46) for lst in (well, poor, ideas, acts)])
fit(wb)
wb.save(OUT / "MaintainIQ_Sprint_Retrospective.xlsx")

# ============================================================ 3. product backlog
def story_status(us):
    sts = STATUS_BY_STORY.get(us, [])
    if sts and all(x == "Pass" for x in sts):
        return "Done"
    if sts:
        return "In progress (a linked test is failing)"
    return "To do"


GWT = lambda *t: "\n".join(f"{i+1}. {x}" for i, x in enumerate(t))
BACKLOG = [
 ("US1", "As a maintenance planner or supervisor, I want to sign in and have my role limit what I can do, so that only authorised people can draft or approve work.",
  GWT("Given valid credentials, When I sign in, Then I receive a session token with my role.", "Given a wrong password or no token, When I call any protected endpoint, Then access is refused (401).", "Given I am a planner, When I try to approve a work order, Then it is refused (403)."),
  "Must", 3, "Sprint 1", story_status("US1"), "Kevin (login screen: Lakishayaa)"),
 ("US2", "As a planner, I want to replay real sensor history as if it were live, so that I can see plant status without seeing the future.",
  GWT("Given the replay is prepared, When I step forward by N hours, Then plant time advances by exactly N hours.", "Given plant time, When I view readings and anomaly scores, Then nothing later than plant time is shown.", "Given an invalid step size, When I submit it, Then it is rejected (422)."),
  "Must", 5, "Sprint 1", story_status("US2"), "Nakul (dashboard part: Lakishayaa)"),
 ("US3", "As a planner, I want the Watcher to open an alert with evidence of what changed, so that I know which signals are unusual and by how much.",
  GWT("Given 2 consecutive unusual hourly windows, When replay reaches them, Then exactly one alert opens and an audit event is written.", "Given an alert, When I open it, Then I see each signal's observed value, normal value and direction.", "Given an unknown alert id, When I request it, Then I get 404."),
  "Must", 8, "Sprint 1", story_status("US3"), "Nakul"),
 ("US4", "As a planner, I want a diagnosis drawn from the failure-mode library, so that I get likely causes, checks and repair actions with their sources.",
  GWT("Given an alert, When I request a diagnosis, Then the system retrieves library passages and returns a failure mode with cited statements.", "Given a model provider is down, When a diagnosis is requested, Then the router falls back to the next provider and logs every call.", "Given the same prompt in replay mode, Then the stored answer is used without network."),
  "Must", 8, "Sprint 1", story_status("US4"), "Lakishayaa (LLM router: Nakul)"),
 ("US5", "As a planner, I want a draft work order with parts, downtime window and cost, so that the fix can be scheduled quickly.",
  GWT("Given a diagnosis, When I request a plan, Then a work order is drafted with status pending_approval.", "Given the plan, Then it records which tools were called (parts stock, downtime slot, cost) and cost is recomputed by code.", "Given an unknown diagnosis id, Then I get 404."),
  "Must", 5, "Sprint 1", story_status("US5"), "Kevin (work-order screen: Lakishayaa)"),
("US6", "As a supervisor, I want every AI statement checked against its evidence, so that unsupported statements are removed and I can see why.",
  GWT("Given a statement with no citation, a fabricated citation, a wrong direction or an invented number, When the gate runs, Then it is removed with the reason.", "Given a statement backed by its evidence, Then it is kept.", "Given no statement survives, Then the verdict is 'abstain' (I don't know)."),
  "Must", 8, "Sprint 1", story_status("US6"), "Kevin (verdict screen: Lakishayaa)"),
 
 ("US7", "As a supervisor, I want to approve or reject work orders and see an audit log, so that every decision is accountable.",
  GWT("Given a pending work order drafted by someone else, When I approve, Then it is approved and the downtime slot is booked.", "Given I reject, When I give no reason, Then it is refused; with a reason, it is rejected and recorded.", "Given any action, Then it appears in the audit log, which the app never edits."),
  "Must", 5, "Sprint 1", story_status("US7"), "Kevin (UI part: Lakishayaa)"),
 ("US8", "As a maintenance planner, I want alerts to appear before a failure, so that I can act while the machine still runs.",
  GWT("Given the real MetroPT-3 failures, When the detector is evaluated, Then lead time before each failure is reported.", "Given a change to the detector, When re-evaluated, Then caught failures and false alerts per week are reported next to the baseline.", "Given the results, Then they are saved in docs/results and any target is stated as [target to be agreed]."),
  "Should", 8, "Sprint 2", "To do", "Nakul"),
 ("US9", "As a team member, I want an evaluation set for diagnoses with live LLMs, so that we can measure diagnosis accuracy instead of assuming it.",
  GWT("Given a set of alerts with a known failure mode, When each live provider diagnoses them, Then accuracy, latency and gate removals are recorded.", "Given the offline provider, Then it is reported as a separate baseline.", "Given the results, Then the method and limits are written down."),
  "Must", 8, "Sprint 2", "To do", "Lakishayaa (evaluation set); Nakul (provider runs via the router)"),
 ("US10", "As a supervisor, I want to export a work order as a PDF, so that I can print or share it with the crew.",
  GWT("Given an approved work order, When I choose export, Then a PDF is downloaded with parts, slot, cost and approver.", "Given a pending work order, Then the PDF is marked as not approved.", "Given the export, Then the action is written to the audit log."),
  "Could", 3, "Sprint 3", "To do", "Kevin (PDF export); Lakishayaa (export button)"),
 ("US11", "As a planner, I want to be notified when a new alert opens, so that I do not have to keep the page open.",
  GWT("Given a new alert opens, When I am signed in, Then I see a notification in the app.", "Given I open the notification, Then I land on that alert.", "Given the notification channel is unavailable, Then alerts are still listed in the app."),
  "Should", 5, "Sprint 3", "To do", "Lakishayaa (notification UI); Nakul (alert trigger)"),
 ("US12", "As a maintenance manager, I want to monitor more than one compressor, so that the tool covers a whole plant.",
  GWT("Given two assets, When I choose one, Then readings, alerts and work orders show only that asset.", "Given each asset, Then it has its own trained Watcher model.", "Given one asset has no data, Then the other still works."),
  "Could", 8, "Sprint 3", "To do", "Nakul (data and detector); Lakishayaa (asset selector)"),
 ("US13", "As a team member, I want a model drift report, so that we know when the detector's idea of normal needs retraining.",
  GWT("Given replayed data, When I open the report, Then it compares recent feature values with the training period.", "Given a feature has moved beyond a set limit [limit to be agreed], Then it is flagged.", "Given the report, Then it is saved with the date and model version."),
  "Should", 5, "Sprint 3", "To do", "Nakul (detector); Lakishayaa (report screen)"),
 ("US14", "As a user with accessibility needs, I want the screens to work with keyboard and screen reader and have enough contrast, so that I can use the tool.",
  GWT("Given any screen, When I use only the keyboard, Then I can reach every control.", "Given the screens, When checked with an accessibility tool, Then findings are listed and fixed or recorded.", "Given charts, Then key values are also available as text."),
  "Should", 5, "Sprint 3", "To do", "Lakishayaa (build); Kevin (test)"),
 ("US15", "As a new team member, I want to start the whole system with one command, so that setup does not take a day.",
  GWT("Given a clean machine with Docker, When I run one command, Then database, backend and frontend start.", "Given the first start, Then demo data is prepared without manual steps.", "Given the README, Then it lists the command and how to stop."),
  "Should", 5, "Sprint 2", "To do", "Nakul"),
 ("US16", "As a maintenance planner, I want each failure-mode note to cite public sources, so that I can judge how much to trust it.",
  GWT("Given each of the 11 notes, When I open it, Then it lists its public sources.", "Given a note, Then it is still labelled team-written, not a manufacturer manual.", "Given a passage with no source, Then it is flagged for review."),
  "Must", 5, "Sprint 2", "To do", "Lakishayaa"),
 ("US17", "As a team member, I want to test why false alerts appear after March 2020, so that we know whether operations changed or the detector is weak.",
  GWT("Given the false alerts on real MetroPT-3, When compared with operating patterns, Then the findings are written up, including if the hypothesis is not supported.", "Given a candidate fix, When re-evaluated, Then false alerts per week and caught failures are reported.", "Given the work, Then it is described as a test of a hypothesis, not as a result, until evidence exists."),
  "Should", 5, "Sprint 2", "To do", "Nakul"),
]
TODO_UI = "To do - React screen exists in the repo; owner to review, test and document"
S1 = [  # story, task, assignee (= owner of the module the task belongs to), est hours, status
 ("US1", "Login, bcrypt passwords, JWT with role claims, role checks (Module B)", "Kevin", 4, "Done"),
 ("US1", "Test cases for login and roles (run and record)", "Kevin", 2, "Draft prepared - Kevin to re-run and sign off"),
 ("US1", "Login screen (React) and its UX copy", "Lakishayaa", 1, TODO_UI),
 ("US2", "Replay engine with plant-time cursor and step API (Module A)", "Nakul", 6, "Done"),
 ("US2", "Readings and scores endpoints bounded by plant time", "Nakul", 3, "Done"),
 ("US2", "Live dashboard screen: wireframe, sensor and score charts (React)", "Lakishayaa", 3, TODO_UI),
 ("US3", "Windowing and 10 features, regime robust-z detector, Isolation Forest comparison", "Nakul", 12, "Done"),
 ("US3", "Alert opening with evidence and audit event", "Nakul", 4, "Done"),
 ("US3", "Explore real MetroPT-3 data and failure labels (data layer)", "Nakul", 6, "To do"),
 ("US4", "Failure-mode library loader, embeddings and hybrid retrieval (pgvector + BM25 + RRF) (Module C)", "Lakishayaa", 10, "Done"),
 ("US4", "LLM router with fallback, logging and record/replay (Module A)", "Nakul", 8, "Done"),
 ("US4", "Diagnoser: prompt, JSON output and gate wiring", "Lakishayaa", 6, "BUILT_DIAG"),
 ("US4", "Add public sources to the 11 failure-mode notes", "Lakishayaa", 5, "To do"),
 ("US5", "Planner with bounded tool calling (parts, slot, cost)", "Kevin", 8, "BUILT_PLAN"),
 ("US5", "Work order screen (React) and wireframe", "Lakishayaa", 3, TODO_UI),
 ("US6", "Evidence gate (6 checks) and verdicts (Module B)", "Kevin", 10, "Done"),
 ("US6", "Gate stress test", "Kevin", 3, "Done"),
 ("US6", "Run gate tests and record results", "Kevin", 1, "Draft prepared - Kevin to re-run and sign off"),
 ("US6", "Diagnosis screen: verdict, kept and removed statements (React)", "Lakishayaa", 1, TODO_UI),
 ("US7", "Approval, rejection with reason, audit log", "Kevin", 5, "Done"),
 ("US7", "Run full API flow tests and record results", "Kevin", 1, "Draft prepared - Kevin to re-run and sign off"),
 ("US7", "Approve/reject and audit log screens (React)", "Lakishayaa", 2, TODO_UI),
 ("Team", "Set up MS Planner board and enter this backlog", "Kevin", 2, "To do"),
 ("Team", "Daily stand-ups in OneNote (entries start at the first real stand-up)", "Kevin", 1, "To do"),
 ("Team", "Carbon log: first run recorded 20 Dec 2026 (cloud); re-run on Mac", "Kevin", 1, "In progress"),
 ("Team", "Sprint 1 retrospective (template drafted)", "Kevin", 1, "To do"),
 ("Team", "IEEE article draft", "Lakishayaa", 8, "To do"),
 ("Team", "Review 1 demo: data and detection part (Module A)", "Nakul", 1, "To do"),
 ("Team", "Review 1 demo: trust and action part (Module B)", "Kevin", 1, "To do"),
 ("Team", "Review 1 demo: knowledge and experience part (Module C) and dashboard", "Lakishayaa", 1, "To do"),
]
REVIEWER = {"Nakul": "Lakishayaa", "Kevin": "Nakul", "Lakishayaa": "Kevin"}  # code-review pairings
S1 = [(u, t, a, h, ("Done" if SCR[{"BUILT_DIAG": "diagnose_plan", "BUILT_PLAN": "plan_draft"}[st]]["status"] == "Pass" else "Built; its test case is failing (see Functional Test Cases)") if st.startswith("BUILT") else st)
      for u, t, a, h, st in S1]
S1 = [(u, t, a, h, st, ("-" if u == "Team" else REVIEWER[a])) for u, t, a, h, st in S1]
REL = [
 ("Sprint 1", date(2026, 12, 21), date(2027, 1, 8), "Core pipeline working on a laptop (TRL 3): replay, Watcher, Diagnoser, evidence gate, Planner, approval, audit; tests, test cases, carbon log", "Review 1: 9 Jan 2027"),
 ("Sprint 2", date(2027, 1, 12), date(2027, 2, 27), "Measure and improve: early-warning detector, live LLM evaluation set, library sources, false-alert investigation, one-command Docker start", "Review 2: 2-9 Mar 2027"),
 ("Sprint 3", date(2027, 3, 9), date(2027, 4, 17), "Polish and extend: PDF export, notifications, multi-asset, drift report, accessibility pass; final evaluation and report", "Review 3: 20-24 Apr 2027"),
]

wb = __import__("openpyxl").Workbook()
HDR = PatternFill("solid", fgColor="1F4E78")
HF = Font(name=TNR, size=11, bold=True, color="FFFFFF")
BF = Font(name=TNR, size=11)


def header(ws, row, names):
    for j, n in enumerate(names):
        c = ws.cell(row=row, column=1 + j, value=n)
        c.font, c.fill, c.border = HF, HDR, BOX
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")


ws = wb.active
ws.title = "Product Backlog"
ws["A1"].value = "MaintainIQ - Product Backlog (for MS Planner entry)"
ws["A1"].font = Font(name=TNR, size=14, bold=True)
ws["A2"].value = (f"Status as of {RUN_DATE}: 'Done' only where every linked test case passed (see MaintainIQ_Functional_Test_Cases.xlsx). "
                  "Story points are the Product Owner's draft estimates (Fibonacci) for the team to confirm in planning. US1-US7 are the working Sprint 1 story set; US8-US17 are proposed. "
                  "Owner = the person who owns that story's module (design, code ownership, tests, documentation and demo); the name in brackets owns the shared part. "
                  "Columns I-K split the Sprint 1 points by ownership share (totals unchanged).")
ws["A2"].font = Font(name=TNR, size=10, italic=True)
ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
ws.merge_cells("A2:H2")
ws.row_dimensions[2].height = 70
cols = ["ID", "User story", "Acceptance criteria (Given / When / Then)", "MoSCoW priority", "Story points", "Sprint", "Status", "Owner"]
header(ws, 4, cols)
wid = [8, 52, 70, 12, 10, 11, 24, 24]
for j, w in enumerate(wid):
    ws.column_dimensions[chr(65 + j)].width = w
for i, row in enumerate(BACKLOG):
    r = 5 + i
    for j, v in enumerate(row):
        c = ws.cell(row=r, column=1 + j, value=v)
        c.font, c.border = BF, BOX
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if j in (0, 3, 4, 5) else "left")
    ws.row_dimensions[r].height = est_height([(row[1], wid[1]), (row[2], wid[2]), (row[6], wid[6]), (row[7], wid[7])])
last = 4 + len(BACKLOG)
# Sprint 1 points split by ownership share (sums equal the story points in column E)
SPLIT = {"US1": (0, 2, 1), "US2": (3, 0, 2), "US3": (8, 0, 0), "US4": (3, 0, 5), "US6": (0, 7, 1), "US5": (0, 3, 2), "US7": (0, 2, 3)}
for j, nm in enumerate(["Points: Nakul", "Points: Kevin", "Points: Lakishayaa"]):
    ws.column_dimensions[chr(73 + j)].width = 13
header(ws, 4, cols + ["Points: Nakul", "Points: Kevin", "Points: Lakishayaa"])
for i, row in enumerate(BACKLOG):
    if row[0] in SPLIT:
        assert sum(SPLIT[row[0]]) == row[4], row[0]
        for j, v in enumerate(SPLIT[row[0]]):
            c = ws.cell(row=5 + i, column=9 + j, value=v)
            c.font, c.border = BF, BOX
            c.alignment = Alignment(vertical="top", horizontal="center")
ws.freeze_panes = "A5"
ws.cell(row=last + 2, column=2, value="Total story points").font = Font(name=TNR, size=11, bold=True)
c = ws.cell(row=last + 2, column=5, value=f"=SUM(E5:E{last})")
c.font = Font(name=TNR, size=11, bold=True)
ws.cell(row=last + 3, column=2, value="Sprint 1 points by owner (US1-US7)").font = Font(name=TNR, size=11, bold=True)
for j in range(3):
    col = chr(73 + j)
    cc = ws.cell(row=last + 3, column=9 + j, value=f"=SUM({col}5:{col}11)")
    cc.font = Font(name=TNR, size=11, bold=True)
    cc.alignment = Alignment(horizontal="center")
BL_LAST = last

# sheet 2
w2 = wb.create_sheet("Sprint 1 Backlog")
w2["A1"].value = "Sprint 1 Backlog (21 Dec 2026 - 8 Jan 2027)"
w2["A1"].font = Font(name=TNR, size=14, bold=True)
w2["A2"].value = ("Hours are planning estimates, not logged time. Each task goes to the owner of the module it belongs to: Nakul = Module A (data and detection), "
                  "Kevin = Module B (trust and action), Lakishayaa = Module C (knowledge and experience). Assignee shows ownership, not a record of who typed the code. "
                  "Code review pairings: Nakul reviews Kevin's module, Kevin reviews Lakishayaa's, Lakishayaa reviews Nakul's. Status reflects real test results as of " + RUN_DATE + ".")
w2["A2"].alignment = Alignment(wrap_text=True, vertical="top")
w2.merge_cells("A2:F2")
w2.row_dimensions[2].height = 58
w2["A2"].font = Font(name=TNR, size=10, italic=True)
header(w2, 4, ["Story", "Task", "Assignee", "Estimate (hours)", "Status", "Code reviewer"])
for j, w in enumerate([9, 70, 14, 16, 42, 15]):
    w2.column_dimensions[chr(65 + j)].width = w
for i, row in enumerate(S1):
    r = 5 + i
    for j, v in enumerate(row):
        c = w2.cell(row=r, column=1 + j, value=v)
        c.font, c.border = BF, BOX
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if j in (0, 2, 3, 5) else "left")
    w2.row_dimensions[r].height = est_height([(row[1], 70), (row[4], 42)])
l2 = 4 + len(S1)
w2.freeze_panes = "A5"
t = l2 + 2
w2.cell(row=t, column=2, value="Estimated hours by assignee").font = Font(name=TNR, size=11, bold=True)
for k, who in enumerate(["Nakul", "Kevin", "Lakishayaa"]):
    w2.cell(row=t + 1 + k, column=2, value=who).font = BF
    cc = w2.cell(row=t + 1 + k, column=4, value=f"=SUMIF($C$5:$C${l2},B{t+1+k},$D$5:$D${l2})")
    cc.font = BF
w2.cell(row=t + 4, column=2, value="Total").font = Font(name=TNR, size=11, bold=True)
w2.cell(row=t + 4, column=4, value=f"=SUM(D{t+1}:D{t+3})").font = Font(name=TNR, size=11, bold=True)

# sheet 3
w3 = wb.create_sheet("Release Plan")
w3["A1"].value = "Release Plan - Sprints 1 to 3"
w3["A1"].font = Font(name=TNR, size=14, bold=True)
w3["A2"].value = "Dates from the project calendar. Sprint content beyond Sprint 1 is a plan and may change after each review."
w3["A2"].font = Font(name=TNR, size=10, italic=True)
header(w3, 4, ["Sprint", "Start", "End", "Days", "Goal", "Backlog items", "Story points", "Review milestone"])
for j, w in enumerate([11, 13, 13, 8, 70, 14, 13, 26]):
    w3.column_dimensions[chr(65 + j)].width = w
for i, (sp, a, b, goal, rev) in enumerate(REL):
    r = 5 + i
    vals = [sp, a, b, f"=C{r}-B{r}+1", goal, f"=COUNTIF('Product Backlog'!$F$5:$F${BL_LAST},A{r})",
            f"=SUMIF('Product Backlog'!$F$5:$F${BL_LAST},A{r},'Product Backlog'!$E$5:$E${BL_LAST})", rev]
    for j, v in enumerate(vals):
        c = w3.cell(row=r, column=1 + j, value=v)
        c.font, c.border = BF, BOX
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="left" if j in (4, 7) else "center")
        if j in (1, 2):
            c.number_format = "dd mmm yyyy"
    w3.row_dimensions[r].height = est_height([(goal, 70), (rev, 26)])
w3.cell(row=9, column=1, value="Total").font = Font(name=TNR, size=11, bold=True)
w3.cell(row=9, column=6, value="=SUM(F5:F7)").font = Font(name=TNR, size=11, bold=True)
w3.cell(row=9, column=7, value="=SUM(G5:G7)").font = Font(name=TNR, size=11, bold=True)
fit(wb)
wb.save(OUT / "MaintainIQ_Product_Backlog.xlsx")
print("pytest:", PYTEST_LINE)
print({k: v for k, v in STATUS_BY_STORY.items()})
