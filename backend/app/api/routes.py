"""The HTTP API used by the React dashboard.

Roles:
  planner     - runs the replay, asks for diagnoses, drafts work orders
  supervisor  - approves or rejects work orders (and can do what planners do)
  admin       - everything
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import current_user, require
from app.data.ingest import readings_frame
from app.db import get_db
from app.knowledge.diagnoser import diagnose
from app.models import (
    Alert,
    Asset,
    AuditEvent,
    Diagnosis,
    DocChunk,
    DowntimeSlot,
    LLMCall,
    User,
    WindowScore,
    WorkOrder,
)
from app.planner.planner import plan
from app.replay import current_run, step, step_until_alert
from app.watcher.service import active_model

router = APIRouter(prefix="/api", tags=["maintainiq"])
CHART_SIGNALS = ["TP2", "TP3", "Reservoirs", "Oil_temperature", "Motor_current"]


def _asset(db: Session) -> Asset:
    a = db.scalar(select(Asset).order_by(Asset.id))
    if a is None:
        raise HTTPException(409, "No data loaded. Run: python -m app.cli setup")
    return a


def _run(db: Session, asset: Asset):
    run = current_run(db, asset.id)
    if run is None:
        raise HTTPException(409, "No replay prepared. Run: python -m app.cli setup")
    return run


def alert_out(a: Alert) -> dict:
    return {"id": a.id, "start": a.start_ts.isoformat(), "end": a.end_ts.isoformat(),
            "peak_score": round(a.peak_score, 2), "status": a.status,
            "top_signals": [e["label"] for e in a.evidence.get("signals", [])[:3]]}


def chunk_out(c: DocChunk) -> dict:
    return {"id": c.id, "doc_slug": c.doc_slug, "doc_title": c.doc_title, "section": c.section,
            "text": c.text, "source": c.source}


def passages_for(db: Session, ids: list[int]) -> dict[str, dict]:
    """Passages by id (string keys, as JSON objects need), for citation popovers."""
    if not ids:
        return {}
    rows = db.scalars(select(DocChunk).where(DocChunk.id.in_(ids))).all()
    return {str(c.id): chunk_out(c) for c in rows}


def diag_out(d: Diagnosis, db: Session | None = None) -> dict:
    out = {"id": d.id, "alert_id": d.alert_id, "provider": d.provider, "model": d.model, "verdict": d.verdict,
           "latency_ms": d.latency_ms, "gated": d.gated, "raw": d.raw, "retrieved": d.retrieved,
           "created_at": d.created_at.isoformat() if d.created_at else None}
    if db is not None:  # the passages the model was shown, so citations can be opened in the UI
        out["passages"] = passages_for(db, [int(i) for i in (d.retrieved or {}).get("passage_ids", [])])
    return out


def wo_out(w: WorkOrder, db: Session) -> dict:
    slot = db.get(DowntimeSlot, w.slot_id) if w.slot_id else None
    return {"id": w.id, "alert_id": w.alert_id, "diagnosis_id": w.diagnosis_id, "status": w.status,
            "title": w.title, "plan": w.plan, "cost_inr": w.cost_inr,
            "slot": {"start": slot.start_ts.isoformat(), "end": slot.end_ts.isoformat()} if slot else None,
            "created_by": w.created_by, "decided_by": w.decided_by,
            "decided_at": w.decided_at.isoformat() if w.decided_at else None,
            "decision_note": w.decision_note,
            "created_at": w.created_at.isoformat() if w.created_at else None}


@router.get("/status")
def status(db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    asset = _asset(db)
    run = _run(db, asset)
    m = active_model(db, asset.id)
    last = db.scalar(select(Diagnosis).order_by(Diagnosis.id.desc()))
    return {
        "asset": {"id": asset.id, "code": asset.code, "name": asset.name, "data_source": asset.data_source},
        "last_diagnosis": {"provider": last.provider, "model": last.model, "alert_id": last.alert_id} if last else None,
        "replay": {"start": run.start_ts.isoformat(), "end": run.end_ts.isoformat(),
                   "cursor": run.cursor_ts.isoformat(), "status": run.status},
        "watcher": {"threshold": round(m.threshold, 3) if m else None,
                    "trained_from": m.trained_from.isoformat() if m else None,
                    "trained_to": m.trained_to.isoformat() if m else None,
                    "method": m.state.get("params", {}).get("method") if m else None},
        "alerts_open": db.scalar(select(func.count()).select_from(Alert).where(Alert.status != "closed")),
        "pending_approvals": db.scalar(select(func.count()).select_from(WorkOrder)
                                       .where(WorkOrder.status == "pending_approval")),
        "library_passages": db.scalar(select(func.count()).select_from(DocChunk)),
    }


class StepIn(BaseModel):
    hours: float = Field(default=6, gt=0, le=24 * 30)
    until_alert: bool = False


@router.post("/replay/step")
def replay_step(body: StepIn, db: Session = Depends(get_db),
                user: User = Depends(require("planner", "supervisor"))) -> dict:
    asset = _asset(db)
    run = _run(db, asset)
    changed = step_until_alert(db, run) if body.until_alert else step(db, run, body.hours)
    return {"cursor": run.cursor_ts.isoformat(), "status": run.status, "alerts": [alert_out(a) for a in changed]}


@router.get("/readings")
def readings(hours: float = 48, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    """Recent readings up to the replay cursor, averaged to keep the chart light."""
    asset = _asset(db)
    run = _run(db, asset)
    hours = min(max(hours, 1), 24 * 14)
    end = run.cursor_ts
    start = end - pd.Timedelta(hours=hours)
    df = readings_frame(db, asset.id, start.to_pydatetime() if hasattr(start, "to_pydatetime") else start, end)
    if df.empty:
        return {"points": [], "bucket_minutes": 0}
    bucket = max(1, int(hours * 60 / 600))  # at most ~600 points
    agg = df[CHART_SIGNALS].resample(f"{bucket}min").mean().dropna(how="all").round(3)
    pts = [{"t": t.isoformat(), **{k: (None if pd.isna(v) else float(v)) for k, v in row.items()}}
           for t, row in agg.iterrows()]
    return {"points": pts, "bucket_minutes": bucket}


@router.get("/scores")
def scores(hours: float = 72, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    asset = _asset(db)
    run = _run(db, asset)
    m = active_model(db, asset.id)
    since = run.cursor_ts - pd.Timedelta(hours=min(max(hours, 1), 24 * 30))
    rows = db.scalars(select(WindowScore).where(WindowScore.asset_id == asset.id, WindowScore.window_start >= since)
                      .order_by(WindowScore.window_start)).all()
    return {"threshold": m.threshold if m else None,
            "points": [{"t": r.window_start.isoformat(), "score": round(r.score, 3), "flagged": r.flagged} for r in rows]}


@router.get("/alerts")
def alerts(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    out = []
    for a in db.scalars(select(Alert).order_by(Alert.start_ts.desc())):
        d = db.scalar(select(Diagnosis).where(Diagnosis.alert_id == a.id).order_by(Diagnosis.id.desc()))
        w = db.scalar(select(WorkOrder).where(WorkOrder.alert_id == a.id).order_by(WorkOrder.id.desc()))
        out.append({**alert_out(a), "verdict": d.verdict if d else None,
                    "work_order": {"id": w.id, "status": w.status} if w else None})
    return out


@router.get("/alerts/{alert_id}")
def alert_detail(alert_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(404, "Alert not found")
    ds = db.scalars(select(Diagnosis).where(Diagnosis.alert_id == a.id).order_by(Diagnosis.id.desc())).all()
    ws = db.scalars(select(WorkOrder).where(WorkOrder.alert_id == a.id).order_by(WorkOrder.id.desc())).all()
    # Readings around the alert, for the evidence chart.
    pad = pd.Timedelta(hours=12)
    run = current_run(db, a.asset_id)
    # Never show readings beyond the replay's "now": that would leak the future.
    end = min(a.end_ts + pad, run.cursor_ts) if run else a.end_ts + pad
    df = readings_frame(db, a.asset_id, a.start_ts - pad, end)
    pts = []
    if not df.empty:
        agg = df[CHART_SIGNALS].resample("10min").mean().dropna(how="all").round(3)
        pts = [{"t": t.isoformat(), **{k: (None if pd.isna(v) else float(v)) for k, v in r.items()}}
               for t, r in agg.iterrows()]
    return {**alert_out(a), "evidence": a.evidence, "readings": pts,
            "diagnoses": [diag_out(d, db) for d in ds], "work_orders": [wo_out(w, db) for w in ws]}


@router.post("/alerts/{alert_id}/diagnose")
def run_diagnosis(alert_id: int, db: Session = Depends(get_db),
                  user: User = Depends(require("planner", "supervisor"))) -> dict:
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(404, "Alert not found")
    return diag_out(diagnose(db, a, actor=user.username), db)


@router.post("/diagnoses/{diag_id}/plan")
def draft_plan(diag_id: int, db: Session = Depends(get_db),
               user: User = Depends(require("planner", "supervisor"))) -> dict:
    d = db.get(Diagnosis, diag_id)
    if d is None:
        raise HTTPException(404, "Diagnosis not found")
    run = _run(db, _asset(db))
    try:
        wo = plan(db, d, actor=user.username, now=run.cursor_ts)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return wo_out(wo, db)


@router.get("/workorders")
def workorders(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    return [wo_out(w, db) for w in db.scalars(select(WorkOrder).order_by(WorkOrder.id.desc()))]


class DecisionIn(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=1000)


@router.post("/workorders/{wo_id}/decision")
def decide(wo_id: int, body: DecisionIn, db: Session = Depends(get_db),
           user: User = Depends(require("supervisor"))) -> dict:
    w = db.get(WorkOrder, wo_id)
    if w is None:
        raise HTTPException(404, "Work order not found")
    if w.status != "pending_approval":
        raise HTTPException(409, f"Already {w.status}")
    if not body.approve and not body.note.strip():
        raise HTTPException(422, "A reason is required to reject")
    if w.created_by == user.username:
        raise HTTPException(403, "The person who drafted a work order cannot approve it")
    w.status = "approved" if body.approve else "rejected"
    w.decided_by, w.decided_at, w.decision_note = user.username, datetime.now(), body.note.strip()
    if body.approve and w.slot_id:
        slot = db.get(DowntimeSlot, w.slot_id)
        if slot.booked:
            raise HTTPException(409, "That downtime window was booked meanwhile; draft a new plan")
        slot.booked = True
    if body.approve:
        db.get(Alert, w.alert_id).status = "closed"
    db.add(AuditEvent(actor=user.username, action=f"workorder.{w.status}", entity="work_order", entity_id=w.id,
                      details={"note": w.decision_note, "cost_inr": w.cost_inr}))
    db.commit()
    return wo_out(w, db)


@router.get("/audit")
def audit(limit: int = 100, db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(min(limit, 500)))
    return [{"id": e.id, "ts": e.ts.isoformat(), "actor": e.actor, "action": e.action, "entity": e.entity,
             "entity_id": e.entity_id, "details": e.details} for e in rows]


@router.get("/llm-calls")
def llm_calls(db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    rows = db.execute(select(LLMCall.provider, LLMCall.ok, func.count(), func.avg(LLMCall.latency_ms),
                             func.sum(LLMCall.input_tokens + LLMCall.output_tokens))
                      .group_by(LLMCall.provider, LLMCall.ok)).all()
    return {"by_provider": [{"provider": p, "ok": ok, "calls": n, "avg_latency_ms": round(float(lat or 0)),
                             "tokens": int(t or 0)} for p, ok, n, lat, t in rows]}
