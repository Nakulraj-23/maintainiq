import copy
from common import *
from docx.shared import Inches

doc = docx.Document(UP + "3ee2690b-Major_Project_Validation_Form_1.docx")
T = doc.tables

def fill(cell, lines, size=19, bold_first=False):
    """Replace the content of a cell with paragraphs (keeps the template paragraph format)."""
    paras = cell.paragraphs
    tmpl = copy.deepcopy(paras[0]._p)
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    first = paras[0]
    for r in list(first.runs):
        r._r.getparent().remove(r._r)
    for i, ln in enumerate(lines):
        if i == 0:
            p = first
        else:
            newp = copy.deepcopy(tmpl)
            for r in newp.findall(qn("w:r")): newp.remove(r)
            cell._tc.append(newp)
            from docx.text.paragraph import Paragraph
            p = Paragraph(newp, cell)
        for part in re.split(r"(\*\*.+?\*\*)", ln):
            if not part: continue
            b = part.startswith("**")
            r = p.add_run(part[2:-2] if b else part)
            r.font.size = Pt(size / 2)
            if b: r.bold = True

def set_par_text(p, text):
    for r in p.runs[1:]: r._r.getparent().remove(r._r)
    if p.runs: p.runs[0].text = text
    else: p.add_run(text)

# ------------------------------------------------------------------ A
t = T[0]
fill(t.rows[0].cells[1], ["MaintainIQ: An Evidence-Gated AI Maintenance Assistant for Industrial Air Compressors"])
fill(t.rows[1].cells[1], ["\u2612 Product-oriented (assessed on TRL)     \u2610 Research-oriented (assessed on RRL)"])
fill(t.rows[2].cells[1], ["Industrial AI: predictive and condition-based maintenance (anomaly detection, retrieval-augmented generation, tool-calling planner)"])
fill(t.rows[3].cells[1], ["\u2610 Industry use case   \u2610 Tech challenge   \u2610 Research requirement   \u2610 Societal requirement   \u2610 Own topic    [CONFIRM: tick the topic source]"])
fill(t.rows[4].cells[1], ["\u2610 No     \u2610 Yes (guide's recommendation attached)    [CONFIRM]"])
fill(t.rows[5].cells[1], ["[GUIDE NAME], [DESIGNATION], [EMAIL]"]); fill(t.rows[5].cells[3], ["[PANEL HEAD]"])
fill(t.rows[6].cells[1], ["[FACULTY ADVISOR]"]); fill(t.rows[6].cells[3], ["[IF ANY]"])

# ------------------------------------------------------------------ B
team = [("Nakul Raj", "RA2311042010068", "Product Owner; developer, Module A: Data and detection"),
        ("Kevin Dhyanesh", "RA2311042010014", "Scrum Master; developer, Module B: Trust and action"),
        ("Lakishayaa Kumar", "RA2311042010085", "Developer, Module C: Knowledge and experience")]
for i, (n, r, role) in enumerate(team, start=1):
    row = T[1].rows[i].cells
    fill(row[1], [n]); fill(row[2], [r]); fill(row[3], ["[EMAIL]", "[MOBILE]"]); fill(row[4], [role]); fill(row[5], ["[PHOTO]"])

# ------------------------------------------------------------------ C
c = T[2]
abstract = ("Maintenance teams receive alarms from condition-monitoring systems but not answers. A person still has to find out why a machine is behaving oddly, "
 "what to check, which parts are needed, when the machine can be stopped and what the work will cost. Generative AI can draft this reasoning, but it can state "
 "confident things that have no basis, and in maintenance a wrong instruction costs money or safety. MaintainIQ is a web application for industrial air compressors "
 "that turns an alarm into a checked, costed work-order draft. A Watcher scores sensor data against normal behaviour for each time of day and opens alerts with evidence. "
 "A Diagnoser retrieves matching failure-mode notes and asks a language model for a diagnosis in which every statement cites a sensor change or a note. A deterministic "
 "evidence gate removes any statement it cannot prove and can answer \"I don't know\". A bounded planner drafts a work order through three tools, and only a supervisor "
 "can approve it, with a full audit trail. We use the real MetroPT-3 dataset, free-tier language models and a laptop deployment, at zero cost.")
fill(c.rows[1].cells[2], [abstract])
fill(c.rows[2].cells[2], [
 "**Who it is for:** maintenance planners and shift supervisors at a rail depot or plant that runs compressed-air equipment.",
 "**The need:** an alarm says something is wrong, but not why, what to check, which parts to bring, when to stop the machine or what it will cost. Today a person works this out by hand.",
 "**Key benefit:** from alarm to a drafted, costed work order in one traceable chain, where every AI statement shows its proof and unsupported statements are removed.",
 "**How it differs:** the MetroPT papers listed in section 4 focus on detecting abnormal behaviour. A plain chatbot or a basic retrieval-augmented answer can still state things the evidence does not support. MaintainIQ checks every statement against the alert evidence and the cited library passage with plain code, can say \"I don't know\", limits the planner to three validated tools and keeps a human approval step with an audit log. (This comparison is based on the papers we have read so far; a wider literature survey is planned.)"])
fill(c.rows[3].cells[2], [
 "1. Work on the MetroPT dataset focuses on detecting that the compressor behaves abnormally (references 1 to 3). Among the papers we have read, none goes from the alarm to a diagnosis, a parts and downtime plan and an approval. To be confirmed by a wider survey.",
 "2. Retrieval-augmented generation (reference 4) grounds an answer in retrieved text, but the model can still state things that neither the retrieved text nor the live sensor data support. We have not found a per-statement check against both sources with an \"I don't know\" outcome. Hypothesis to validate.",
 "3. Letting a language model plan maintenance work needs bounds: validated tool arguments, costs computed by code, human approval and a full audit trail. This is rarely shown together with real sensor data and an offline, zero-cost set-up. Hypothesis to validate."])
refs = [
 "1. Veloso et al., \"The MetroPT dataset for predictive maintenance,\" Scientific Data, vol. 9, art. no. 764, 2022, doi: 10.1038/s41597-022-01877-3. (Journal; indexing [TO VERIFY: SCIE / Scopus]; IF [IF to verify]; 2022)",
 "2. Davari et al., [TITLE TO CONFIRM], in Proc. IEEE DSAA, 2021, doi: 10.1109/DSAA53316.2021.9564181. (Conference; indexing [TO VERIFY]; IF not applicable; 2021)",
 "3. Barros et al., [TITLE TO CONFIRM], in IoT Streams 2020, Springer, 2020, doi: 10.1007/978-3-030-66770-2_5. (Book chapter / proceedings; indexing [TO VERIFY]; IF not applicable; 2020)",
 "4. P. Lewis et al., \"Retrieval-augmented generation for knowledge-intensive NLP tasks,\" in Advances in Neural Information Processing Systems (NeurIPS), 2020. (Conference; indexing [TO VERIFY]; IF not applicable; 2020)",
 "5. F. T. Liu, K. M. Ting and Z.-H. Zhou, \"Isolation Forest,\" in Proc. IEEE Int. Conf. Data Mining (ICDM), 2008. (Conference; indexing [TO VERIFY]; IF not applicable; 2008)",
 "6. G. V. Cormack, C. L. A. Clarke and S. Buettcher, \"Reciprocal rank fusion outperforms Condorcet and individual rank learning methods,\" in Proc. ACM SIGIR, 2009. (Conference; indexing [TO VERIFY]; IF not applicable; 2009)",
 "7. [REFERENCE TO ADD: SCI / Scopus-indexed journal article, if the panel needs five journal articles]",
 "8. [REFERENCE TO ADD: SCI / Scopus-indexed journal article on grounding or hallucination of language models in industrial use]",
 "Note: only references we could confirm are listed. Initials, full titles and pages for items 2 and 3, and all indexing and impact-factor values, are still to be checked on the publisher pages."]
fill(c.rows[4].cells[2], refs, size=17)
fill(c.rows[5].cells[2], [
 "1. Close the loop from alarm to approved plan: Watcher (anomaly detection), Diagnoser (retrieval + language model) and Planner (tools) work as one chain on real MetroPT-3 data.",
 "2. Check every AI statement with a deterministic evidence gate (six checks); remove what is not supported; abstain when nothing is.",
 "3. Keep people accountable: bounded tools, costs computed by code, supervisor approval (not the drafter) and an append-only audit log."])
fill(c.rows[6].cells[2], [
 "1. Detector: on real MetroPT-3 (train 1 Feb to 17 Mar 2020, test after), report how many of the 4 operator-reported air-leak failures are caught and the false alerts per week, for the regime-aware method and for Isolation Forest. Review 1 result: 3 of 4 with 0.4 false alerts per week, against 2 of 4 with 0.17 per week.",
 "2. Evidence gate: remove injected unsupported statements without removing correct ones. Review 1 result: 31 of 31 errors removed, 0 of 186 correct statements removed. Planned: repeat on real language-model output.",
 "3. Diagnosis quality (planned, Review 2): measure with real language models how often the right failure mode is named and how many statements the gate removes, with and without the gate; record latency of live providers.",
 "4. Prototype: login, replay, alert, diagnosis, plan, approval and audit working on one laptop at zero cost, with all automated tests passing in CI (22 tests passing at Review 1).",
 "5. Sustainability (planned): measure the carbon footprint of test and evaluation runs with CodeCarbon and report it."])
# architecture picture
cell = c.rows[7].cells[2]
fill(cell, ["Modular monolith: React front end, one FastAPI backend with separate modules (watcher, knowledge, planner and evidence gate, LLM router), PostgreSQL with pgvector in Docker, and free external language-model APIs or local Ollama. Details and all other diagrams are in the Architecture Document."])
p = cell.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(DIA + "component.png", width=Inches(4.1))
fill(c.rows[8].cells[2], [
 "1. Define users and problem; write user stories US1 to US7 in the product backlog; work in three Scrum sprints (MS Planner board, daily stand-ups in OneNote).",
 "2. Data: take the MetroPT-3 dataset (15 signals; 1,516,948 readings at 10 s in our copy; 4 operator-reported air-leak failures), load it into PostgreSQL and replay it with a moving plant-time cursor so that the system never sees future data.",
 "3. Watcher: 60-minute windows, 10 engineered features, normal behaviour learned separately for 4 times of day (median and MAD); score = mean of the two largest |z| over 6 key features; alarm level = 99.5th percentile of training scores; 2 unusual hours in a row open an alert.",
 "4. Evaluate the Watcher on real data against Isolation Forest: failures caught and false alerts per week.",
 "5. Failure-mode library: 11 team-written notes (not manufacturer manuals), each split into Symptoms, Likely causes, Checks and Repair actions (44 passages).",
 "6. Retrieval: BAAI/bge-small-en-v1.5 embeddings in pgvector plus BM25 keyword search, merged by Reciprocal Rank Fusion.",
 "7. LLM router: Groq, then Gemini, then local Ollama, then an offline rule-based fallback; JSON checked; every call logged; record/replay cache.",
 "8. Evidence gate: six deterministic checks per statement (cites something, cites shown evidence, direction, numbers within 5%, 50% word match with evidence, 34% match with the cited passage); stress test with injected errors.",
 "9. Planner with three tools (parts stock, downtime slot, cost), at most 5 steps; supervisor approval; append-only audit log.",
 "10. Test and measure: pytest, ruff and GitHub Actions; CodeCarbon; planned evaluation of real language-model diagnoses and a small user feedback session; IEEE-format article."])
fill(c.rows[9].cells[2], [
 "1. Working prototype in the GitHub repository (https://github.com/Nakulraj-23/maintainiq): replay, Watcher, Diagnoser, evidence gate, planner, approval and audit, web interface.",
 "2. Reproducible evaluation results (python -m app.cli evaluate; JSON in docs/results/): detector comparison on MetroPT-3 and gate stress test.",
 "3. Documents: Architecture Document, Functional Document, this Validation Form, Project Handbook and README.",
 "4. Demo using real MetroPT-3 replay with three roles (planner, supervisor, admin).",
 "5. IEEE-format article draft (planned) with measured results only."])
fill(c.rows[10].cells[2], [
 "1. Evidence gate: every statement of a model's diagnosis is checked by plain code against both the alert's sensor evidence (direction and numbers) and the cited library passage; unsupported statements are removed and the system can abstain.",
 "2. One traceable chain from alarm evidence to a cited diagnosis to a tool-validated, code-costed work order with human approval and audit.",
 "3. We do not claim a new detection algorithm: the novelty is the gate and how the parts are combined, tested on real data and run at zero cost, offline if needed."])

# ------------------------------------------------------------------ D
d = T[3]
def team_target(cell, new):
    for p in cell.paragraphs:
        if "Team target" in p.text:
            set_par_text(p, "Team target: " + new)
rows = [
 ("Nov 2026", ["Topic shortlist, problem definition and draft validation form (Review 0)."], "TRL 2 [CONFIRM]"),
 ("Jan 2027 (Review 1: 9 Jan)", ["Sprint 1 (21 Dec 2026 to 8 Jan 2027): full pipeline on a laptop (replay, Watcher, Diagnoser, evidence gate, planner, approval, audit, web UI); detector evaluation on real MetroPT-3; gate stress test; 22 automated tests and CI; Architecture, Functional, Validation and Handbook documents."], "TRL 3"),
 ("Mar 2027 (Review 2: 2-9 Mar)", ["Sprint 2 (planned): evaluate diagnoses with real language models, with and without the gate; measure live-provider latency; improve the detector and library; carbon log with CodeCarbon; IEEE article draft."], "TRL 4 [CONFIRM]"),
 ("Apr 2027 (Review 3: 20-24 Apr)", ["Sprint 3 (planned): user feedback session; fixes; final evaluation; project report (28 Apr to 6 May 2027) and demo; article ready for submission. Viva: 7-15 May 2027."], "TRL 5 [CONFIRM]"),
]
for i, (mon, deliver, tgt) in enumerate(rows, start=1):
    fill(d.rows[i].cells[1], [mon]); fill(d.rows[i].cells[2], deliver); team_target(d.rows[i].cells[3], tgt)

# ------------------------------------------------------------------ E
e = T[4]
fill(e.rows[0].cells[1], ["\u2612 TRL 3      \u2610 RRL ___      Evidence: proof of concept running on a laptop; full pipeline built; 22 automated tests passing; detector and gate results reproducible with one command (docs/results/)."])
fill(e.rows[1].cells[1], ["\u2612 TRL 5 [CONFIRM with guide]      \u2610 RRL ___"])

# ------------------------------------------------------------------ F
f = T[5]
fill(f.rows[0].cells[2], ["Agile - Scrum. Sprint 1: 21 December 2026 to 8 January 2027 (19 days); later sprints end at Review 2 (2-9 March 2027) and Review 3 (20-24 April 2027). MS Planner board: [BOARD LINK]. Daily stand-ups are recorded in OneNote by the Scrum Master (Kevin Dhyanesh). Sprint retrospective at the end of each sprint. Product Owner: Nakul Raj."])
fill(f.rows[1].cells[2], ["SDG: 9 (Industry, Innovation and Infrastructure)     Target: 9.4",
 "Target 9.4 asks for upgrading infrastructure and retrofitting industries for resource efficiency. MaintainIQ works on top of sensors a plant already has and helps teams diagnose faults and plan repairs on existing equipment. We do not claim measured savings; any impact will be argued from our evaluation results. No other SDG is claimed."])
fill(f.rows[2].cells[2], [
 "**Environmental impact:** development and demos run on one laptop; language models run on free tiers or locally. We measure the compute of test and evaluation runs with CodeCarbon [CONFIRM: tool named at Review 0].",
 "**Data privacy:** the data is a public machine dataset; no personal data is used. Prompts sent to outside providers contain sensor-derived evidence and library text only. Keys are kept in environment variables.",
 "**AI and ethical risks:** a wrong instruction could cost money or safety. Mitigations: evidence gate, \"I don't know\" answers, validated tools, human approval by a supervisor, audit log. The failure-mode notes are written by the team and are not manufacturer manuals."])
fill(f.rows[3].cells[2], ["1. [CONFIRM: industry / research-centre collaborator, contact person and approval letter, or write \"None\"]",
 "2. Data source: public MetroPT-3 dataset (Veloso et al., Scientific Data, 2022). [CONFIRM dataset licence and citation text]"])
fill(f.rows[4].cells[2], ["IEEE-format article being drafted by Lakishayaa Kumar from measured results only.",
 "Target venue: [TARGET VENUE] (indexing: [TO VERIFY]). Target submission date: [DATE].",
 "Patent route: [CONFIRM whether to pursue]."])

# header: template says 2027-2028; correct to this academic year
for sec in doc.sections:
    for p in sec.header.paragraphs:
        if "Batch No." in p.text:
            txt = p.text.replace("2027\u20132028", "2026\u20132027").replace("________", "[BATCH NO.]")
            set_par_text(p, txt)
for p in doc.paragraphs:
    if p.text.startswith("Fill in the planned deliverables"):
        set_par_text(p, "Planned deliverables and readiness target for each review, Academic Year 2026-27.")
# start section C on a new page so its header row is not stranded
for p in doc.paragraphs:
    if p.text.strip().startswith("C. Project definition"):
        p.paragraph_format.page_break_before = True
# drop trailing empty paragraphs after the last table (avoid a blank last page)
body = doc.element.body
last = [k for k in body.iterchildren() if k.tag != qn("w:sectPr")]
while last and last[-1].tag == qn("w:p") and not "".join(last[-1].itertext()).strip():
    body.remove(last.pop())
doc.save(OUT + "MaintainIQ_Validation_Form.docx"); print("saved")
import re as _r
print(len(abstract.split()), "abstract words")
