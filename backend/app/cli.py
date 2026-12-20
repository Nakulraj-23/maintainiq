"""Command line: `python -m app.cli <command>`.

  setup      migrate the database, load data, index the library, seed demo
             data, train the watcher and prepare a replay (run once)
  reset      clear alerts, diagnoses and work orders and restart the replay
  evaluate   run the detector and retrieval evaluations and print results
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import timedelta

from sqlalchemy import text

from app.config import BACKEND_DIR, get_settings
from app.data.ingest import ingest
from app.data.metropt import load_dataset
from app.db import SessionLocal, get_engine
from app.knowledge.library import index_library
from app.models import Asset
from app.replay import start_run
from app.seed import seed_parts, seed_slots, seed_users
from app.watcher.service import train_model

TRAIN_DAYS = {"fixture": 14, "metropt3": 45}


def setup(args) -> None:
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR, check=True)
    # A fresh setup replaces everything that came from a previous run.
    with get_engine().begin() as c:
        c.execute(text("TRUNCATE work_orders, diagnoses, alerts, window_scores, replay_runs, watcher_models, "
                       "downtime_slots RESTART IDENTITY CASCADE"))
    db = SessionLocal()
    ds = load_dataset(prefer_real=not args.fixture)
    print(f"Data source: {ds.source} ({len(ds.frame):,} readings, "
          f"{ds.frame.index[0]} to {ds.frame.index[-1]})")
    print(f"Ingested {ingest(db, ds):,} readings")
    print(f"Indexed {index_library(db)} library passages (embedder: {get_settings().embedder})")
    pw = seed_users(db)
    print(f"Seeded {seed_parts(db)} parts; users planner / supervisor / admin, password: {pw}")
    asset = db.query(Asset).first()
    start, end = ds.frame.index[0].to_pydatetime(), ds.frame.index[-1].to_pydatetime()
    print(f"Seeded {seed_slots(db, asset.id, start, end)} downtime windows")
    train_end = (start + timedelta(days=args.train_days or TRAIN_DAYS[ds.source])).replace(
        hour=0, minute=0, second=0, microsecond=0)
    m = train_model(db, asset.id, start, train_end, actor="setup")
    print(f"Trained watcher on {start:%Y-%m-%d} to {train_end:%Y-%m-%d}; alarm threshold {m.threshold:.2f}")
    start_run(db, asset.id, ds.source, train_end, end, actor="setup")
    print("Replay ready. Start the API: uvicorn app.main:app --reload")


def reset(args) -> None:
    eng = get_engine()
    with eng.begin() as c:
        c.execute(text("TRUNCATE work_orders, diagnoses, alerts, window_scores, replay_runs RESTART IDENTITY CASCADE"))
        c.execute(text("UPDATE downtime_slots SET booked = false"))
    db = SessionLocal()
    asset = db.query(Asset).first()
    from app.watcher.service import active_model
    m = active_model(db, asset.id)
    from sqlalchemy import func, select

    from app.models import SensorReading
    end = db.scalar(select(func.max(SensorReading.ts)).where(SensorReading.asset_id == asset.id))
    start_run(db, asset.id, asset.data_source, m.trained_to, end, actor="reset")
    print(f"Replay reset to {m.trained_to}")


def evaluate(args) -> None:
    from app.evaluation import run_all
    run_all(fixture=args.fixture)


def main() -> None:
    p = argparse.ArgumentParser(prog="maintainiq")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--fixture", action="store_true", help="use the synthetic fixture even if real data exists")
    s.add_argument("--train-days", type=int, default=None)
    s.set_defaults(fn=setup)
    sub.add_parser("reset").set_defaults(fn=reset)
    e = sub.add_parser("evaluate")
    e.add_argument("--fixture", action="store_true")
    e.set_defaults(fn=evaluate)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
