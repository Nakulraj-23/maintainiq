"""Watcher service: train on normal data, then score windows as the replay moves.

Alert rules:
- A window is flagged when its score is above the trained threshold.
- An alert opens when `alert_consecutive_windows` flagged windows follow each
  other. While windows stay flagged the same alert is extended; the first
  unflagged window ends it.
- Evidence is recomputed over all windows of the alert each time it grows.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.ingest import readings_frame
from app.models import Alert, AuditEvent, WatcherModel, WindowScore
from app.watcher.detector import TrainedDetector, find_alert_runs, train
from app.watcher.features import frame_to_windows


def active_model(db: Session, asset_id: int) -> WatcherModel | None:
    return db.scalar(
        select(WatcherModel)
        .where(WatcherModel.asset_id == asset_id, WatcherModel.active.is_(True))
        .order_by(WatcherModel.id.desc())
    )


def train_model(db: Session, asset_id: int, start: datetime, end: datetime, actor: str = "system") -> WatcherModel:
    minutes = get_settings().window_minutes
    windows = frame_to_windows(readings_frame(db, asset_id, start, end), minutes)
    det = train(windows)
    for old in db.scalars(select(WatcherModel).where(WatcherModel.asset_id == asset_id)):
        old.active = False
    m = WatcherModel(
        asset_id=asset_id, trained_from=start, trained_to=end, window_minutes=minutes,
        threshold=det.threshold, state=det.to_json(), active=True,
    )
    db.add(m)
    db.flush()
    db.add(AuditEvent(actor=actor, action="watcher.trained", entity="watcher_model", entity_id=m.id,
                      details={"from": start.isoformat(), "to": end.isoformat(),
                               "windows": len(windows), "threshold": round(det.threshold, 3)}))
    db.commit()
    return m


def _last_window(db: Session, asset_id: int, model_id: int) -> datetime | None:
    return db.scalar(
        select(WindowScore.window_start)
        .where(WindowScore.asset_id == asset_id, WindowScore.model_id == model_id)
        .order_by(WindowScore.window_start.desc())
    )


def process_until(db: Session, asset_id: int, cursor: datetime, start: datetime) -> list[Alert]:
    """Score every complete window between the last scored one and `cursor`.

    Returns alerts that were created or extended in this call.
    """
    m = active_model(db, asset_id)
    if m is None:
        raise RuntimeError("No trained watcher model; train one first.")
    det = TrainedDetector.from_json(m.state)
    step = timedelta(minutes=m.window_minutes)
    last = _last_window(db, asset_id, m.id)
    from_ts = (last + step) if last else start
    # Only complete windows: stop at the last window boundary before the cursor.
    end_ts = pd.Timestamp(cursor).floor(f"{m.window_minutes}min").to_pydatetime()
    if end_ts <= from_ts:
        return []

    windows = frame_to_windows(readings_frame(db, asset_id, from_ts, end_ts), m.window_minutes)
    if windows.empty:
        return []
    scores = det.score(windows)
    for (ws, row), sc in zip(windows.iterrows(), scores, strict=True):
        db.add(WindowScore(
            asset_id=asset_id, model_id=m.id, window_start=ws.to_pydatetime(), score=float(sc),
            flagged=bool(sc > det.threshold),
            features={k: (None if pd.isna(v) else round(float(v), 5)) for k, v in row.items()},
        ))
    db.flush()
    since = from_ts - step * 48
    # If the latest alert may still be running, look back to its start so it is
    # extended rather than split into a second alert.
    latest = db.scalar(select(Alert).where(Alert.asset_id == asset_id).order_by(Alert.start_ts.desc()))
    if latest is not None and latest.end_ts >= from_ts - step:
        since = min(since, latest.start_ts)
    changed = _update_alerts(db, asset_id, m, det, since)
    db.commit()
    return changed


def _update_alerts(db: Session, asset_id: int, m: WatcherModel, det: TrainedDetector,
                   since: datetime) -> list[Alert]:
    settings = get_settings()
    rows = db.scalars(
        select(WindowScore)
        .where(WindowScore.asset_id == asset_id, WindowScore.model_id == m.id,
               WindowScore.window_start >= since)
        .order_by(WindowScore.window_start)
    ).all()
    if not rows:
        return []
    runs = find_alert_runs([r.flagged for r in rows], settings.alert_consecutive_windows)
    step = timedelta(minutes=m.window_minutes)
    changed: list[Alert] = []
    for a, b in runs:
        run = rows[a:b + 1]
        start, end = run[0].window_start, run[-1].window_start + step
        windows = pd.DataFrame([r.features for r in run],
                               index=pd.DatetimeIndex([r.window_start for r in run]))
        evidence = {
            "signals": det.evidence(windows),
            "windows": [{"start": r.window_start.isoformat(), "score": round(r.score, 3)} for r in run],
            "threshold": round(det.threshold, 3),
            "method": "regime-aware robust z-score (mean of top-2 |z| over key features)",
        }
        # The look-back can start in the middle of an earlier run, so match an
        # existing alert by overlap, not by exact start time.
        existing = db.scalar(
            select(Alert).where(Alert.asset_id == asset_id, Alert.start_ts < end, Alert.end_ts >= start)
            .order_by(Alert.start_ts)
        )
        if existing is not None and existing.start_ts < start:
            # The run is a tail of an alert we already know: only extend it.
            if end <= existing.end_ts:
                continue
            start = existing.start_ts
            run = [r for r in rows if start <= r.window_start < end]
            windows = pd.DataFrame([r.features for r in run],
                                   index=pd.DatetimeIndex([r.window_start for r in run]))
            evidence["signals"] = det.evidence(windows)
            evidence["windows"] = [{"start": r.window_start.isoformat(), "score": round(r.score, 3)} for r in run]
        peak = max(r.score for r in run)
        if existing is None:
            alert = Alert(asset_id=asset_id, start_ts=start, end_ts=end, peak_score=peak, evidence=evidence)
            db.add(alert)
            db.flush()
            db.add(AuditEvent(actor="watcher", action="alert.opened", entity="alert", entity_id=alert.id,
                              details={"start": start.isoformat(), "peak": round(peak, 3)}))
            changed.append(alert)
        elif existing.end_ts != end:
            existing.end_ts, existing.peak_score, existing.evidence = end, peak, evidence
            changed.append(existing)
    return changed
