"""Command line: `python -m app.cli <command>`.

  setup      migrate the database, load data, index the library, seed demo
             data, train the watcher and prepare a replay (run once)
  reset      clear alerts, diagnoses and work orders and restart the replay
  evaluate   run the detector and retrieval evaluations and print results
  evaluate-llm  measure the real AI services against the offline rules (needs keys)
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


def doctor(args) -> None:
    """Pre-demo check: prints OK / FIX for everything the demo depends on."""
    import httpx
    from sqlalchemy import func, select

    from app.config import REPO_DIR
    from app.models import DocChunk, SensorReading, User
    from app.replay import current_run
    from app.watcher.service import active_model

    s = get_settings()
    bad = 0

    def line(ok: bool, what: str, fix: str = "") -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"  {'OK ' if ok else 'FIX'}  {what}" + ("" if ok else f"  ->  {fix}"))

    print("MaintainIQ pre-demo check")
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        line(True, "Database reachable")
    except Exception as exc:  # noqa: BLE001
        line(False, f"Database reachable ({exc.__class__.__name__})", "brew services restart postgresql@18")
        print(f"\n{bad} problem(s).")
        return
    asset = db.query(Asset).first()
    n = db.scalar(select(func.count()).select_from(SensorReading)) or 0
    line(asset is not None and n > 0, f"Sensor data loaded ({n:,} readings, source: {asset.data_source if asset else '-'})",
         "python -m app.cli setup")
    if asset is not None and asset.data_source != "metropt3":
        line(False, "Real MetroPT-3 data in use", "put MetroPT3(AirCompressor).csv in data/ and run python -m app.cli setup")
    line(asset is not None and active_model(db, asset.id) is not None, "Watcher trained", "python -m app.cli setup")
    run = current_run(db, asset.id) if asset else None
    line(run is not None, f"Replay ready (plant time {run.cursor_ts if run else '-'})", "python -m app.cli reset")
    chunks = db.scalar(select(func.count()).select_from(DocChunk)) or 0
    line(chunks > 0, f"Library indexed ({chunks} passages)", "python -m app.cli setup")
    line(db.scalar(select(func.count()).select_from(User)) >= 3, "Demo users exist", "python -m app.cli setup")
    line((REPO_DIR / "frontend" / "dist" / "index.html").exists(), "Dashboard built", "cd frontend && npm run build")
    secret_ok = not s.jwt_secret.startswith("change-me") and len(s.jwt_secret) >= 32
    line(secret_ok, "JWT secret set", "set JWT_SECRET in backend/.env")
    print(f"  ..   LLM mode: {s.llm_mode}; providers: {s.llm_providers}")
    for name, key in (("Groq", s.groq_api_key), ("Gemini", s.gemini_api_key)):
        if not key:
            print(f"  ..   {name}: no key (optional; offline fallback will answer)")
            continue
        url = ("https://api.groq.com/openai/v1/models" if name == "Groq"
               else "https://generativelanguage.googleapis.com/v1beta/openai/models")
        try:
            r = httpx.get(url, headers={"Authorization": f"Bearer {key}"}, timeout=10)
            line(r.status_code == 200, f"{name} key works", f"HTTP {r.status_code}: check the key in backend/.env")
        except httpx.HTTPError as exc:
            line(False, f"{name} reachable", f"no internet? ({exc.__class__.__name__}); use LLM_MODE=replay")
    print("\nAll good. Start with ./scripts/demo.sh" if bad == 0 else f"\n{bad} problem(s) to fix (see FIX lines).")


def evaluate(args) -> None:
    from app.evaluation import run_all
    run_all(fixture=args.fixture)


def evaluate_llm(args) -> None:
    """Needs Groq or Gemini keys (run it on the Mac). Resets the replay before and after."""
    from app.llm_eval import configured_online, print_summary, run_llm_eval

    s = get_settings()
    online = configured_online(s)
    if not online and s.llm_mode != "replay":
        print("No AI key is set, so there is no real AI to measure.\n"
              "Put GROQ_API_KEY or GEMINI_API_KEY in backend/.env and run this again.\n"
              "(The built-in offline rules are always tested by 'python -m app.cli evaluate'.)")
        return
    print(f"LLM mode: {s.llm_mode}; services tried in order: {', '.join(online) or 'saved answers only'}, then offline")
    db = SessionLocal()
    result, path = run_llm_eval(db, max_alerts=args.max_alerts)
    print_summary(result, path)
    from app.llm_eval import write_label_sheet
    print(f"Label sheet: {write_label_sheet(result, path)}")
    print("The replay was reset, so the demo starts from the beginning.")


def main() -> None:
    p = argparse.ArgumentParser(prog="maintainiq")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--fixture", action="store_true", help="use the synthetic fixture even if real data exists")
    s.add_argument("--train-days", type=int, default=None)
    s.set_defaults(fn=setup)
    sub.add_parser("reset").set_defaults(fn=reset)
    sub.add_parser("doctor", help="pre-demo check").set_defaults(fn=doctor)
    e = sub.add_parser("evaluate")
    e.add_argument("--fixture", action="store_true")
    e.set_defaults(fn=evaluate)
    el = sub.add_parser("evaluate-llm", help="measure the real AI path (needs Groq/Gemini keys)")
    el.add_argument("--max-alerts", type=int, default=10, help="stop after this many alerts (saves free-tier calls)")
    el.set_defaults(fn=evaluate_llm)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
