"""Read-only endpoints added for the v2 console.

Everything here only reads. Nothing returns data from after the replay cursor,
and nothing returns a secret (the /system endpoint reports only whether an API
key is present).
"""
from __future__ import annotations

import csv
import json
import re
from datetime import timedelta

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.api.routes import _asset, _run, chunk_out
from app.config import REPO_DIR, get_settings
from app.db import get_db
from app.knowledge.library import load_library, search
from app.models import AuditEvent, DocChunk, User, WindowScore
from app.watcher.detector import TrainedDetector, regime_of
from app.watcher.features import FEATURES, KEY_FEATURES
from app.watcher.service import active_model

router = APIRouter(prefix="/api", tags=["maintainiq-v2"])
RESULTS_DIR = REPO_DIR / "docs" / "results"
BAND_WIDTH = 2.0  # the normal band is the regime median plus or minus this many scales


@router.get("/features")
def features(hours: float = Query(48, ge=1, le=24 * 14), db: Session = Depends(get_db),
             user: User = Depends(current_user)) -> dict:
    """Hourly feature windows up to the replay cursor, each with its normal band."""
    asset = _asset(db)
    run = _run(db, asset)
    m = active_model(db, asset.id)
    meta = [{"key": k, "label": FEATURES[k][0], "unit": FEATURES[k][1]} for k in KEY_FEATURES]
    if m is None:
        return {"threshold": None, "window_minutes": 0, "cursor": run.cursor_ts.isoformat(),
                "meta": meta, "points": [], "latest": None}
    win = timedelta(minutes=m.window_minutes)
    det = TrainedDetector.from_json(m.state)
    since = run.cursor_ts - timedelta(hours=hours)
    rows = db.scalars(
        select(WindowScore)
        .where(WindowScore.asset_id == asset.id, WindowScore.model_id == m.id,
               WindowScore.window_start >= since, WindowScore.window_start <= run.cursor_ts - win)
        .order_by(WindowScore.window_start)
    ).all()
    regimes = regime_of(pd.DatetimeIndex([r.window_start for r in rows]), det.regimes) if rows else []
    points = []
    for r, reg in zip(rows, regimes, strict=True):
        base = det.baseline[str(int(reg))]
        band = {k: [round(base[k]["median"] - BAND_WIDTH * base[k]["scale"], 4),
                    round(base[k]["median"] + BAND_WIDTH * base[k]["scale"], 4)] for k in KEY_FEATURES}
        points.append({"t": r.window_start.isoformat(), "score": round(r.score, 3), "flagged": r.flagged,
                       "features": {k: r.features.get(k) for k in KEY_FEATURES}, "band": band})
    latest = None
    if rows:
        last, reg = rows[-1], int(regimes[-1])
        base = det.baseline[str(reg)]
        z: dict[str, float | None] = {}
        for k in KEY_FEATURES:
            v = last.features.get(k)
            z[k] = None if v is None else round((v - base[k]["median"]) / base[k]["scale"], 2)
        latest = {"t": last.window_start.isoformat(), "z": z, "score": round(last.score, 3)}
    return {"threshold": round(m.threshold, 3), "window_minutes": m.window_minutes,
            "cursor": run.cursor_ts.isoformat(), "meta": meta, "points": points, "latest": latest}


@router.get("/library")
def library(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict]:
    ids: dict[tuple[str, str], int] = {(c.doc_slug, c.section): c.id for c in db.scalars(select(DocChunk))}
    out = []
    for d in load_library():
        sources = d.sources.strip()
        out.append({
            "slug": d.slug, "title": d.title, "parts": d.parts, "labour_hours": d.labour_hours,
            "sources": sources, "sources_todo": sources.upper().startswith("TODO") or not sources,
            "sections": [{"heading": h, "text": t, "chunk_id": ids.get((d.slug, h))} for h, t in d.sections],
        })
    return out


@router.get("/library/search")
def library_search(q: str = Query(..., min_length=2, max_length=300), k: int = Query(6, ge=1, le=12),
                   db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    hits = search(db, q.strip(), k=k)
    return {"query": q.strip(), "hits": [
        {"chunk_id": h.chunk_id, "doc_slug": h.doc_slug, "doc_title": h.doc_title, "section": h.section,
         "text": h.text, "score": h.score, "vector_rank": h.vector_rank, "keyword_rank": h.keyword_rank}
        for h in hits]}


@router.get("/chunks/{chunk_id}")
def chunk(chunk_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    c = db.get(DocChunk, chunk_id)
    if c is None:
        raise HTTPException(404, "Passage not found")
    return chunk_out(c)


def _read_json(name: str) -> dict | None:
    try:
        return json.loads((RESULTS_DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _latest_llm_eval() -> dict | None:
    """The newest docs/results/llm_eval_<date>.json, reduced to what the System page shows."""
    files = sorted(RESULTS_DIR.glob("llm_eval_*.json"))
    if not files:
        return None
    try:
        d = json.loads(files[-1].read_text(encoding="utf-8"))
        return {"date": d["date"], "llm_mode": d.get("llm_mode"), "data_source": d.get("data_source"),
                "configured": d["configured"]["summary"], "offline": d["offline"]["summary"]}
    except (OSError, ValueError, KeyError):
        return None


def _carbon() -> dict | None:
    """Latest CodeCarbon test run: a few fields from emissions.csv and the pytest line of the write-up."""
    try:
        with (RESULTS_DIR / "emissions.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    except OSError:
        return None
    if not rows:
        return None
    last = rows[-1]

    def num(key: str) -> float | None:
        try:
            return float(last[key])
        except (KeyError, TypeError, ValueError):
            return None

    result = None
    try:
        text = (RESULTS_DIR / "carbon_test_run.md").read_text(encoding="utf-8")
        m = re.search(r"\|\s*pytest result\s*\|\s*(.+?)\s*\|", text)
        result = m.group(1) if m else None
    except OSError:
        pass
    return {"timestamp": last.get("timestamp"), "duration_s": num("duration"), "energy_kwh": num("energy_consumed"),
            "emissions_kg": num("emissions"), "country": last.get("country_name"),
            "codecarbon_version": last.get("codecarbon_version"), "machine": last.get("cpu_model"),
            "pytest_result": result, "runs_recorded": len(rows)}


@router.get("/system")
def system(db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict:
    s = get_settings()
    asset = _asset(db)
    m = active_model(db, asset.id)
    watcher = None
    if m is not None:
        trained = db.scalar(select(AuditEvent).where(AuditEvent.action == "watcher.trained",
                                                      AuditEvent.entity_id == m.id).order_by(AuditEvent.id.desc()))
        watcher = {"method": m.state.get("params", {}).get("method"), "quantile": m.state.get("params", {}).get("quantile"),
                   "trained_from": m.trained_from.isoformat(), "trained_to": m.trained_to.isoformat(),
                   "threshold": round(m.threshold, 3), "window_minutes": m.window_minutes,
                   "training_windows": (trained.details or {}).get("windows") if trained else None,
                   "regimes": m.state.get("regimes")}
    chain = [p.strip() for p in s.llm_providers.split(",") if p.strip()]
    providers = [
        # Only whether a key exists is reported, never the key itself.
        {"name": "groq", "model": s.groq_model, "configured": bool(s.groq_api_key.strip()), "in_chain": "groq" in chain},
        {"name": "gemini", "model": s.gemini_model, "configured": bool(s.gemini_api_key.strip()),
         "in_chain": "gemini" in chain},
        {"name": "ollama", "model": s.ollama_model, "configured": bool(s.ollama_url.strip()), "in_chain": "ollama" in chain},
        {"name": "offline", "model": "rules", "configured": True, "in_chain": "offline" in chain},
    ]
    checks = _read_json("functional_checks.json")
    return {
        "asset": {"code": asset.code, "name": asset.name, "data_source": asset.data_source},
        "watcher": watcher,
        "llm": {"mode": s.llm_mode, "chain": chain, "providers": providers},
        "embedder": {"name": s.embedder, "dim": s.embed_dim},
        "evaluation": {
            "detector_metropt3": _read_json("detector_metropt3.json"),
            "detector_fixture": _read_json("detector_fixture.json"),
            "gate_stress": _read_json("gate_stress.json"),
            "llm_eval": _latest_llm_eval(),
            "functional_checks": None if checks is None else {
                "run_date": checks.get("run_date"),
                "passed": sum(1 for v in checks.get("results", {}).values() if v.get("status") == "Pass"),
                "total": len(checks.get("results", {}))},
        },
        "carbon": _carbon(),
    }
