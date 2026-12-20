"""Diagnoser: turn an alert into a cited, checked diagnosis.

Steps:
1. Describe the alert's evidence in words and search the failure-mode library
   (hybrid search). The best-matching documents are the candidates.
2. Expand: show the model every section of the top candidate documents, so
   checks and repair actions can be cited, not only symptoms.
3. Ask the model for JSON: the failure mode, findings, checks and actions,
   each with references. The model only sees numbered passages and signals.
4. Run the evidence gate. Only what survives is shown as the diagnosis.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.knowledge.library import alert_query, search
from app.llm.router import complete_json, register_offline
from app.models import Alert, AuditEvent, Diagnosis, DocChunk
from app.planner.gate import Allowed, check_claim, gate

CANDIDATE_DOCS = 3
# Units as they read in a sentence (the stored unit names are short codes).
UNIT_PHRASE = {"count": "times", "bar/min": "bar/min", "deg C": "deg C", "fraction": "as a fraction"}

SYSTEM = """You are a maintenance diagnosis assistant for an air compressor.
You receive sensor evidence for one alert and numbered passages from the plant's failure-mode library.
Choose the failure mode that best explains the evidence. If none fits, set failure_mode to "unknown".
Rules:
- Every statement must cite its proof in "refs": "signal:<key>" for sensor evidence, "chunk:<id>" for passages.
- Cite only the signals and passage ids given to you. Do not invent numbers; quote figures only from the evidence.
- Keep each statement to one sentence. Use the words of the evidence.
Return only JSON of this shape:
{"failure_mode": "<document slug or unknown>",
 "findings": [{"text": "...", "refs": ["signal:...", "chunk:..."]}],
 "checks":   [{"text": "...", "refs": ["chunk:..."]}],
 "actions":  [{"text": "...", "refs": ["chunk:..."]}]}
Give 2-4 findings, 1-3 checks and 1-3 actions."""


def build_context(db: Session, alert: Alert, k: int = 6) -> dict:
    hits = search(db, alert_query(alert.evidence), k=k)
    ranked_docs: list[str] = []
    for h in hits:
        if h.doc_slug not in ranked_docs:
            ranked_docs.append(h.doc_slug)
    docs = ranked_docs[:CANDIDATE_DOCS]
    chunks = db.scalars(select(DocChunk).where(DocChunk.doc_slug.in_(docs)).order_by(DocChunk.id)).all()
    return {
        "signals": alert.evidence["signals"],
        "candidates": docs,
        "passages": [{"id": c.id, "doc": c.doc_slug, "title": c.doc_title, "section": c.section, "text": c.text}
                     for c in chunks],
        "hits": [h.__dict__ for h in hits],
    }


def user_prompt(ctx: dict) -> str:
    sig = "\n".join(
        f"- signal:{e['feature']} = {e['label']}: {e['observed']} {e['unit']} vs normal {e['normal']} "
        f"({e['direction']}, z={e['z']})" for e in ctx["signals"]
    )
    pas = "\n".join(f"[chunk:{p['id']}] ({p['doc']} / {p['title']} / {p['section']}) {p['text']}"
                    for p in ctx["passages"])
    return f"SENSOR EVIDENCE\n{sig}\n\nLIBRARY PASSAGES\n{pas}\n\nCandidate slugs: {', '.join(ctx['candidates'])}"


def _sentences(text: str) -> list[str]:
    return [s.strip() + "." for s in text.replace("\n", " ").split(".") if len(s.strip()) > 12]


@register_offline("diagnose")
def offline_diagnose(ctx: dict) -> dict:
    """Rule-based stand-in for a model: same output shape, no network.

    It takes the best-ranked document and writes findings by pairing each
    strong signal with that document's symptoms passage.
    """
    if not ctx["candidates"]:
        return {"failure_mode": "unknown", "findings": [], "checks": [], "actions": []}
    from app.knowledge.embed import tokens
    from app.planner.gate import stem

    key = [s for s in ctx["signals"] if s.get("key")]

    def fit(doc: str) -> float:
        """How many of the alert's key signals the document's Symptoms passage talks about."""
        sym = next((p for p in ctx["passages"] if p["doc"] == doc and p["section"] == "Symptoms"), None)
        if sym is None:
            return 0.0
        words = {stem(w) for w in tokens(sym["text"])}
        score = 0.0
        for e in key:
            label = {stem(w) for w in tokens(e["label"])} - {"averag", "compressor", "window", "share"}
            score += len(label & words) / max(len(label), 1)
        return score

    # Rank candidates by symptom fit; ties keep the retrieval order.
    slug = max(ctx["candidates"], key=lambda d: (fit(d), -ctx["candidates"].index(d)))
    sec = {p["section"].lower(): p for p in ctx["passages"] if p["doc"] == slug}
    sym = sec.get("symptoms")
    findings = []
    for e in [s for s in ctx["signals"] if s.get("key")][:3]:
        unit = UNIT_PHRASE.get(e["unit"], e["unit"])
        text = (f"{e['label']} is {e['direction']} than normal "
                f"({e['observed']:.3g} vs {e['normal']:.3g} {unit}).")
        refs = [f"signal:{e['feature']}"] + ([f"chunk:{sym['id']}"] if sym else [])
        # Write only what the picked note backs. Which note is picked depends on the embedder, so without this
        # the same alert lost different statements on different machines (found 21 Dec, tests/test_embedder_parity).
        if check_claim("findings", text, refs, allowed_for(ctx)).kept:
            findings.append({"text": text, "refs": refs})
    out = {"failure_mode": slug, "findings": findings, "checks": [], "actions": []}
    for name, key in (("checks", "checks"), ("actions", "repair actions")):
        p = sec.get(key)
        if p:
            out[name] = [{"text": s, "refs": [f"chunk:{p['id']}"]} for s in _sentences(p["text"])[:2]]
    return out


def allowed_for(ctx: dict) -> Allowed:
    return Allowed(
        chunks={p["id"]: f"{p['title']} {p['section']} {p['text']}" for p in ctx["passages"]},
        signals={e["feature"]: e for e in ctx["signals"]},
    )


def diagnose(db: Session, alert: Alert, actor: str = "system", providers: list[str] | None = None) -> Diagnosis:
    ctx = build_context(db, alert)
    result = complete_json(db, "diagnose", SYSTEM, user_prompt(ctx), ctx, providers=list(providers) if providers else None)
    checked = gate(result.data, allowed_for(ctx), set(ctx["candidates"]))
    d = Diagnosis(
        alert_id=alert.id, provider=result.provider, model=result.model,
        retrieved={"hits": ctx["hits"], "candidates": ctx["candidates"],
                   "passage_ids": [p["id"] for p in ctx["passages"]]},
        raw=result.data, gated=checked, verdict=checked["verdict"], latency_ms=result.latency_ms,
    )
    db.add(d)
    alert.status = "diagnosed"
    db.flush()
    db.add(AuditEvent(actor=actor, action="alert.diagnosed", entity="alert", entity_id=alert.id,
                      details={"diagnosis_id": d.id, "verdict": d.verdict, "provider": d.provider,
                               "failure_mode": checked["failure_mode"], "removed": checked["counts"]["removed"]}))
    db.commit()
    return d


def debug_prompt(db: Session, alert: Alert) -> str:
    ctx = build_context(db, alert)
    return SYSTEM + "\n\n" + user_prompt(ctx) + "\n\n" + json.dumps(ctx["candidates"])
