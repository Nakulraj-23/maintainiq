"""Replay recorded sensor data as if it were arriving live.

The whole recording sits in the database, but the system only "knows" data
up to the replay cursor. Moving the cursor forward (a step) runs the watcher
on the newly visible windows. This lets a demo show months of plant
behaviour in minutes, and makes every run repeatable.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert, AuditEvent, ReplayRun
from app.watcher.service import process_until


def current_run(db: Session, asset_id: int) -> ReplayRun | None:
    return db.scalar(select(ReplayRun).where(ReplayRun.asset_id == asset_id).order_by(ReplayRun.id.desc()))


def start_run(db: Session, asset_id: int, source: str, start: datetime, end: datetime, actor: str) -> ReplayRun:
    run = ReplayRun(asset_id=asset_id, source=source, start_ts=start, end_ts=end, cursor_ts=start)
    db.add(run)
    db.flush()
    db.add(AuditEvent(actor=actor, action="replay.started", entity="replay_run", entity_id=run.id,
                      details={"start": start.isoformat(), "end": end.isoformat()}))
    db.commit()
    return run


def step(db: Session, run: ReplayRun, hours: float) -> list[Alert]:
    if run.status == "done":
        return []
    run.cursor_ts = min(run.cursor_ts + timedelta(hours=hours), run.end_ts)
    changed = process_until(db, run.asset_id, run.cursor_ts, run.start_ts)
    if run.cursor_ts >= run.end_ts:
        run.status = "done"
    db.commit()
    return changed


def step_until_alert(db: Session, run: ReplayRun, max_hours: float = 24 * 60, chunk_hours: float = 12) -> list[Alert]:
    """Fast-forward until a NEW alert opens (or `max_hours` pass)."""
    before = {a.id for a in db.scalars(select(Alert).where(Alert.asset_id == run.asset_id))}
    moved = 0.0
    while moved < max_hours and run.status != "done":
        changed = step(db, run, chunk_hours)
        moved += chunk_hours
        new = [a for a in changed if a.id not in before]
        if new:
            return new
    return []
