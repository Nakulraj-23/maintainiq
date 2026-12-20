import copy
from common import *
from docx.text.paragraph import Paragraph
doc = docx.Document(UP + "69ecdfc7-Project_Handbook.docx")
T = doc.tables

def uniq(row):
    seen, out = [], []
    for c in row.cells:
        if c._tc in seen: continue
        seen.append(c._tc); out.append(c)
    return out

def fill(cell, lines, size=11, align=None, bold=False):
    paras = cell.paragraphs
    tmpl = copy.deepcopy(paras[0]._p)
    for p in paras[1:]: p._p.getparent().remove(p._p)
    first = paras[0]
    for r in list(first.runs): r._r.getparent().remove(r._r)
    for i, ln in enumerate(lines):
        if i == 0: p = first
        else:
            newp = copy.deepcopy(tmpl)
            for r in newp.findall(qn("w:r")): newp.remove(r)
            cell._tc.append(newp); p = Paragraph(newp, cell)
        if align is not None: p.alignment = align
        for part in re.split(r"(\*\*.+?\*\*)", ln):
            if not part: continue
            b = part.startswith("**")
            r = p.add_run(part[2:-2] if b else part)
            set_font(r, size, True if (b or bold) else None)

def set_par_text(p, text):
    for r in p.runs[1:]: r._r.getparent().remove(r._r)
    if p.runs: p.runs[0].text = text
    else: p.add_run(text)

L = WD_ALIGN_PARAGRAPH.LEFT
# ---------------- table 0: project, site, supervision
t0 = T[0]
fill(uniq(t0.rows[0])[1], ["MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors"], 12)
fill(uniq(t0.rows[1])[1], ["SRM Institute of Science and Technology, Kattankulathur (team laptop; demo runs only)"], 12)
# row 2 keeps SRM address from template
sup = {5: ["[GUIDE NAME]", "[CO-SUPERVISOR, if any]", "[IF ANY]"],
       6: ["[DESIGNATION]", "[IF ANY]", "[IF ANY]"],
       7: ["[DEPARTMENT]", "[IF ANY]", "[IF ANY]"],
       9: ["[TELEPHONE]", "[IF ANY]", "[IF ANY]"],
       10: ["[EMAIL]", "[IF ANY]", "[IF ANY]"]}
for r, vals in sup.items():
    cs = uniq(t0.rows[r])
    for c, v in zip(cs[1:4], vals): fill(c, [v], 12)
# row 8 campus: supervisor cell has Kattankulathur already
# ---------------- table 1: students
team = [("Nakul Raj", "RA2311042010068"), ("Kevin Dhyanesh", "RA2311042010014"), ("Lakishayaa Kumar", "RA2311042010085")]
for i, (n, rn) in enumerate(team, start=1):
    cs = T[1].rows[i].cells
    for c, v in zip(cs, [n, rn, "CSE (Business Systems), DSBS", "[MOBILE]", "[EMAIL]"]): fill(c, [v], 11, L)
# ---------------- table 2: details
t2 = T[2]
spec = t2.rows[0].cells[3]
for p in spec.paragraphs:
    if "Specialisation" in p.text:
        for r in p.runs[1:]: r._r.getparent().remove(r._r)
        p.runs[0].text = "Computer Science and Engineering Specialisation with Business Systems"
mission = t2.rows[3].cells[0]
fill(mission, ["Mission Statement", "To help maintenance teams turn an alarm into a checked, costed and approved maintenance plan, with an AI that shows its proof for every statement and says \"I don't know\" when it has none."], 12, WD_ALIGN_PARAGRAPH.CENTER)
mission.paragraphs[0].runs[0].bold = False
prob = {
 6: "**Problem.** Maintenance teams get alarms but not answers. A person must work out why the machine is behaving oddly, what to check, which parts are needed, when it can be stopped and what it costs. Generative AI can draft this reasoning but can state confident things with no basis; in maintenance a wrong instruction costs money or safety.",
 7: "**Product.** MaintainIQ is a web application for industrial air compressors. It watches sensor data, raises an alert with evidence, proposes a diagnosis in which every statement cites its proof, removes any statement it cannot prove, drafts a work order with tools (parts stock, downtime slot, cost) and lets only a supervisor approve it. Every action is audited.",
 8: "**Pipeline.** Sensor replay, then the Watcher (anomaly detection with per-time-of-day baselines), the Diagnoser (hybrid retrieval over 11 team-written failure-mode notes plus a language model), the Evidence Gate (six deterministic checks), the Planner (three tools, at most 5 steps) and Approval with an audit log.",
 9: "**Data.** Real MetroPT-3 data (metro train air production unit, Porto; 15 signals; Feb-Sep 2020; 1,516,948 readings at 10 s in our copy; 4 operator-reported air-leak failures), replayed as if live. The failure-mode notes are written by the team; they are not manufacturer manuals.",
 10: "**Stack.** Python 3.13, FastAPI, PostgreSQL 16 with pgvector, React 19 with TypeScript and Vite. Free language-model tiers (Groq, Google AI Studio), local Ollama and an offline fallback. Modular monolith on one laptop. SDG 9, target 9.4.",
 11: "**Results at Review 1 (target TRL 3).** Detector on real MetroPT-3: 3 of 4 air-leak failures caught with 7 false alerts (0.4 per week); Isolation Forest: 2 of 4 with 3 false alerts. Evidence gate stress test: 31 of 31 injected errors removed, 0 of 186 correct statements removed. 37 automated tests pass.",
 12: "**Not yet measured (planned).** Diagnosis accuracy with real language models, latency of live providers, and a user study. Early warning before a failure is future work.",
}
for r, txt in prob.items(): fill(uniq(t2.rows[r])[0], [txt], 11, L)
fill(uniq(t2.rows[14])[0], [
 "**Assumptions:** MetroPT-3 stands in for a depot compressor; parts, stock, downtime slots and labour rate are demo data; free tiers of Groq and Google AI Studio are available during demos (otherwise Ollama or the offline fallback is used); the guide and panel are available for feedback.",
 "**Constraints:** zero cost (free tiers only); one laptop, demo-only running; team of three; Sprint 1 is 21 Dec 2026 to 8 Jan 2027; Review 1 on 9 Jan 2027."], 11, L)
fill(uniq(t2.rows[16])[0], [
 "Maintenance planners and shift supervisors at a rail depot or plant (intended users; no real users interviewed yet); project guide [GUIDE NAME]; panel; team members Nakul Raj, Kevin Dhyanesh and Lakishayaa Kumar."], 11, L)

# ---------------- division of work
def fill_row(row, vals):
    for c, v in zip(row.cells, vals): fill(c, [v], 10, L)
S1 = ("21 Dec 2026", "8 Jan 2027")
rows1 = [
 ("Product backlog, user stories US1-US7, Sprint 1 goal (Product Owner)", "Nakul Raj (RA2311042010068)", "Kevin Dhyanesh, Lakishayaa Kumar (estimate and confirm in planning)"),
 ("MS Planner board, daily stand-ups in OneNote, sprint retrospective (Scrum Master)", "Kevin Dhyanesh (RA2311042010014)", "Nakul Raj, Lakishayaa Kumar"),
 ("Module A, data layer and replay: MetroPT-3 loader, synthetic fixture, ingest, sensor replay", "Nakul Raj (RA2311042010068)", "Code review: Lakishayaa Kumar"),
 ("Module A, watcher: features, regime-aware robust z-score detector, Isolation Forest comparison, alerting", "Nakul Raj (RA2311042010068)", "Code review: Lakishayaa Kumar"),
 ("Module A, LLM router (provider fallback, record/replay cache, call log); system integration and deployment (Docker, Alembic, CI)", "Nakul Raj (RA2311042010068)", "Code review: Lakishayaa Kumar"),
 ("Module B, evidence gate (six checks, verdicts), planner agent and tools, work-order approval rules", "Kevin Dhyanesh (RA2311042010014)", "Code review: Nakul Raj"),
 ("Module B, authentication and roles (bcrypt, JWT, authorization matrix) and audit log", "Kevin Dhyanesh (RA2311042010014)", "Code review: Nakul Raj"),
 ("Module B, quality engineering: pytest suite, functional test cases, gate stress test, CodeCarbon run", "Kevin Dhyanesh (RA2311042010014)", "Code review: Nakul Raj"),
 ("Module C, failure-mode library (11 notes, sources), chunking, embeddings, hybrid retrieval (pgvector + BM25 + RRF)", "Lakishayaa Kumar (RA2311042010085)", "Code review: Kevin Dhyanesh"),
 ("Module C, diagnoser: prompt, structured output, offline baseline", "Lakishayaa Kumar (RA2311042010085)", "Code review: Kevin Dhyanesh"),
 ("Module C, React dashboard: screens, charts, UX copy, accessibility", "Lakishayaa Kumar (RA2311042010085)", "Code review: Kevin Dhyanesh"),
 ("IEEE article draft start", "Lakishayaa Kumar (RA2311042010085)", "Nakul Raj, Kevin Dhyanesh"),
 ("Review 1 documents: each member documents their own module (Architecture, Functional, Validation Form, TRL declaration)", "All members (own module each)", "-"),
 ("Review 1 demo (9 Jan 2027): each member presents their own module and its part of the live demo", "All members (own module each)", "-"),
]
t3 = T[3]
for i, (act, ind, joint) in enumerate(rows1):
    fill_row(t3.rows[2 + i], [S1[0], S1[1], act, ind, joint])
rows2 = [
 ("9 Jan 2027", "2 Mar 2027", "Sprint 2 (planned): evaluate diagnoses with real language models, with and without the gate; measure live-provider latency", "Lakishayaa Kumar (RA2311042010085)", "Nakul Raj (provider runs via the router, latency); Kevin Dhyanesh (gate on/off runs, test records)"),
 ("9 Jan 2027", "2 Mar 2027", "Sprint 2 (planned): labelled diagnosis test cases from library and MetroPT-3 failure events", "Lakishayaa Kumar (RA2311042010085)", "Nakul Raj (failure events from the data layer)"),
 ("9 Jan 2027", "2 Mar 2027", "Sprint 2 (planned): detector false-alert analysis (test the COVID-19 lockdown hypothesis); carbon log", "Nakul Raj (detector); Kevin Dhyanesh (carbon log)", "Code review: Lakishayaa Kumar (detector)"),
 ("9 Mar 2027", "20 Apr 2027", "Sprint 3 (planned): user feedback session, fixes, final evaluation", "Kevin Dhyanesh (RA2311042010014)", "Nakul Raj, Lakishayaa Kumar"),
 ("9 Mar 2027", "20 Apr 2027", "Sprint 3 (planned): IEEE-format article with measured results", "Lakishayaa Kumar (RA2311042010085)", "Nakul Raj"),
 ("28 Apr 2027", "6 May 2027", "Project report", "All members (own module each)", "-"),
 ("7 May 2027", "15 May 2027", "Viva preparation and demo", "All members", "-"),
]
t4 = T[4]
for i, vals in enumerate(rows2):
    fill_row(t4.rows[2 + i], list(vals))

# labels above the division-of-work tables and meeting tables
paras = doc.paragraphs
dw = [p for p in paras if p.text.strip() == "Division of work and contributors"]
set_par_text(dw[0], "Division of work and contributors - Sprint 1 (21 Dec 2026 to 8 Jan 2027; by module owner)")
set_par_text(dw[1], "Division of work and contributors - Sprints 2 and 3 and final deliverables (plan)")
# project title in the meeting tables
title = "MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors"
for t in (T[5], T[6], T[7]):
    c = uniq(t.rows[0])[-1]
    p = c.paragraphs[0]
    r = p.add_run(" " + title); set_font(r, 11)

# worksheet and publication notes: write into the first empty paragraph after each heading
def after(heading_start, lines):
    ps = doc.paragraphs
    for i, p in enumerate(ps):
        if p.text.strip().startswith(heading_start):
            j = i + 1
            for ln in lines:
                while j < len(ps) and ps[j].text.strip(): j += 1
                add_runs(ps[j], ln, 11); ps[j].alignment = L; j += 1
            return
after("Worksheet / Data collection", [
 "Data source: MetroPT-3 (Veloso et al., Scientific Data 9:764, 2022; doi 10.1038/s41597-022-01877-3). Metro train air production unit, Porto; 15 signals; Feb-Sep 2020; 1,516,948 readings at 10 s in our copy; 4 operator-reported air-leak failures.",
 "Detector test: trained on 1 Feb to 17 Mar 2020, tested after. Regime robust-z caught 3 of 4 failures with 7 false alerts (0.4 per week); Isolation Forest caught 2 of 4 with 3 false alerts (0.17 per week). Most detections came during the failure window, not before it.",
 "Gate stress test (synthetic injected errors): 31 of 31 removed, 0 of 186 correct statements removed.",
 "Reproduce with: python -m app.cli evaluate (JSON in docs/results/ in the repository https://github.com/Nakulraj-23/maintainiq)."])
after("Journal Publication Details", [
 "IEEE-format article in preparation (planned). Target venue: [TARGET VENUE]. Target submission date: [DATE]. Status: [STATUS]."])
# page layout: each block starts on its own page; remove the blank spacer paragraphs before it
heads = ("Division of work and contributors", "Summary record of major progress meetings", "Worksheet / Data collection", "Journal Publication Details")
for p in list(doc.paragraphs):
    if p.text.strip().startswith(heads):
        prev = p._p.getprevious()
        while prev is not None and prev.tag == qn("w:p") and not "".join(prev.itertext()).strip() and prev.find(".//" + qn("w:sectPr")) is None:
            nxt = prev.getprevious(); prev.getparent().remove(prev); prev = nxt
        p.paragraph_format.page_break_before = True
doc.save(OUT + "MaintainIQ_Project_Handbook.docx"); print("saved")
