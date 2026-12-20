"""Measure the real AI path: the same alerts, diagnosed by the configured AI services and by the offline rules.

Run on a machine that has Groq or Gemini keys:  python -m app.cli evaluate-llm
For every alert we record which service answered, how long it took, the fact-check verdict and how many
statements were kept or removed (with the names of the checks that removed them). The result goes to
docs/results/llm_eval_<date>.json and a plain summary is printed.
"""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import REPO_DIR, get_settings
from app.knowledge.diagnoser import diagnose
from app.models import Asset, DocChunk
from app.replay import current_run, start_run, step_until_alert
from app.watcher.service import active_model

RESULTS_DIR = REPO_DIR / "docs" / "results"
ONLINE = ("groq", "gemini")  # services that need a key; local Ollama has a default address, so it proves nothing


def configured_online(s=None) -> list[str]:
    """Online services that are in the provider order and have a key."""
    s = s or get_settings()
    chain = [p.strip() for p in s.llm_providers.split(",") if p.strip()]
    has = {"groq": bool(s.groq_api_key.strip()), "gemini": bool(s.gemini_api_key.strip())}
    return [p for p in chain if p in ONLINE and has[p]]


def reset_replay(db: Session) -> Asset:
    """Clear alerts, diagnoses and work orders and restart the replay right after training."""
    db.rollback()
    db.execute(text("TRUNCATE work_orders, diagnoses, alerts, window_scores, replay_runs RESTART IDENTITY CASCADE"))
    db.execute(text("UPDATE downtime_slots SET booked = false"))
    db.commit()
    db.expunge_all()  # the truncated rows must not linger in the session
    asset = db.query(Asset).first()
    model = active_model(db, asset.id)
    end = db.execute(text("SELECT max(ts) FROM sensor_readings WHERE asset_id = :a"), {"a": asset.id}).scalar()
    start_run(db, asset.id, asset.data_source, model.trained_to, end, actor="evaluate-llm")
    return asset


def _removed_detail(db: Session, alert, g: dict) -> list[dict]:
    """Each removed statement with the passages and sensor facts it cited, so a person can judge the removal."""
    ev = {e.get("feature"): e for e in (alert.evidence.get("signals") if isinstance(alert.evidence, dict)
                                        else alert.evidence) or [] if isinstance(e, dict)}
    out = []
    for r in g["removed"]:
        cited = []
        for ref in r["refs"]:
            kind, _, val = str(ref).partition(":")
            if kind == "chunk" and val.isdigit():
                c = db.get(DocChunk, int(val))
                cited.append({"ref": ref, "text": f"{c.doc_title} / {c.section}: {c.text}" if c else "(missing)"})
            elif kind == "signal":
                e = ev.get(val)
                cited.append({"ref": ref, "text": (f"{e['label']} {e['direction']} than normal: observed "
                                                   f"{e['observed']:.3g}, normal {e['normal']:.3g}") if e else "(missing)"})
            else:
                cited.append({"ref": ref, "text": ""})
        out.append({"kind": r["kind"], "text": r["text"], "check": r["check"], "reason": r["reason"],
                    "support": r["support"], "cited": cited, "label": "", "label_note": ""})
    return out


def _row(alert, d, db: Session | None = None) -> dict:
    g = d.gated
    return {
        "alert_id": alert.id, "alert_start": alert.start_ts.isoformat(),
        "provider": d.provider, "model": d.model, "latency_ms": d.latency_ms, "verdict": d.verdict,
        "statements_total": g["counts"]["total"], "statements_kept": g["counts"]["kept"],
        "statements_removed": g["counts"]["removed"],
        "failed_checks": [r["check"] for r in g["removed"]],
        "failure_mode": g.get("failure_mode"),
        # label each removed statement "correct" or "wrong" (hand-labelling, see write_label_sheet)
        "removed": _removed_detail(db, alert, g) if db is not None else [],
    }


def summarise(rows: list[dict]) -> dict:
    total = sum(r["statements_total"] for r in rows)
    removed = sum(r["statements_removed"] for r in rows)
    verdicts = Counter(r["verdict"] for r in rows)
    return {
        "alerts": len(rows), "statements_total": total, "statements_removed": removed,
        "removed_pct": round(100 * removed / total, 1) if total else 0.0,
        "verdicts": {v: verdicts.get(v, 0) for v in ("supported", "partial", "abstain")},
        "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows)) if rows else 0,
        "providers": dict(Counter(f"{r['provider']} ({r['model']})" for r in rows)),
        "failed_checks": dict(Counter(c for r in rows for c in r["failed_checks"])),
    }


def run_llm_eval(db: Session, *, configured: list[str] | None = None, max_alerts: int = 10,
                 out_dir: Path | None = None, today: date | None = None,
                 say: Callable[[str], None] = print) -> tuple[dict, Path]:
    """Replay from the start; at each new alert diagnose with `configured` services, then with offline only.

    `configured=None` uses the provider order from the settings. The replay is reset at the start and again
    at the end, so the demo state is left clean.
    """
    from app.llm import router
    s = get_settings()
    # A measurement run may wait out the free tier's per-minute limit; the live app keeps the short wait.
    saved_wait, router.RATE_WAIT_MAX_S = router.RATE_WAIT_MAX_S, 90.0
    asset = reset_replay(db)
    run = current_run(db, asset.id)
    real_rows: list[dict] = []
    offline_rows: list[dict] = []
    say(f"Replaying {asset.data_source} data and diagnosing up to {max_alerts} alerts...")
    while len(real_rows) < max_alerts:
        new = step_until_alert(db, run)
        if not new:
            break
        for alert in new:
            if len(real_rows) >= max_alerts:
                break
            for rows, providers in ((real_rows, configured), (offline_rows, ["offline"])):
                d = diagnose(db, alert, actor="evaluate-llm", providers=providers)
                rows.append(_row(alert, d, db))
            say(f"  alert {alert.id}: {real_rows[-1]['provider']} answered in {real_rows[-1]['latency_ms']} ms, "
                f"verdict {real_rows[-1]['verdict']}, {real_rows[-1]['statements_removed']} of "
                f"{real_rows[-1]['statements_total']} statements removed")
    reset_replay(db)
    router.RATE_WAIT_MAX_S = saved_wait

    today = today or date.today()
    chain = [p.strip() for p in s.llm_providers.split(",") if p.strip()]
    result = {
        "date": today.isoformat(), "generated_at": datetime.now().isoformat(timespec="seconds"),
        "llm_mode": s.llm_mode, "data_source": asset.data_source,
        "providers_requested": configured if configured is not None else chain,
        "configured": {"summary": summarise(real_rows), "alerts": real_rows},
        "offline": {"summary": summarise(offline_rows), "alerts": offline_rows},
    }
    out_dir = out_dir or RESULTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"llm_eval_{today.isoformat()}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result, path


def write_label_sheet(result: dict, path: Path) -> Path:
    """Markdown sheet listing every statement the real AI wrote that the fact check removed, to label by hand.

    Fill in `Label:` with CORRECT removal (the statement really was unsupported or wrong) or WRONG removal
    (the statement was fine and the check was too strict). Precision of the check = CORRECT / all removed.
    """
    lines = ["# Removed statements to label", "",
             "For each one write `Label: CORRECT` (it deserved removal) or `Label: WRONG` (it was fine).", ""]
    n = 0
    for a in result["configured"]["alerts"]:
        for r in a.get("removed", []):
            n += 1
            lines += [f"## {n}. Alert {a['alert_id']} ({a['provider']}), {r['kind']}, removed by `{r['check']}`", "",
                      f"- Claim: {r['text']}", f"- Why removed: {r['reason']}"]
            lines += [f"- Cited {c['ref']}: {c['text']}" for c in r["cited"]]
            lines += ["", "Label: ", "Note: ", ""]
    out = path.with_suffix(".labels.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def _secs(ms: int) -> str:
    return f"{ms} ms" if ms < 950 else f"{ms / 1000:.1f} s"


def print_summary(result: dict, path: Path, say: Callable[[str], None] = print) -> None:
    a, b = result["configured"]["summary"], result["offline"]["summary"]
    who = ", ".join(a["providers"]) or "none"
    rows = [
        ("Alerts tested", str(a["alerts"]), str(b["alerts"])),
        ("Statements written", str(a["statements_total"]), str(b["statements_total"])),
        ("Removed by the fact check", f"{a['statements_removed']} ({a['removed_pct']}%)",
         f"{b['statements_removed']} ({b['removed_pct']}%)"),
        ("All statements backed", str(a["verdicts"]["supported"]), str(b["verdicts"]["supported"])),
        ("Some statements removed", str(a["verdicts"]["partial"]), str(b["verdicts"]["partial"])),
        ("Not enough evidence", str(a["verdicts"]["abstain"]), str(b["verdicts"]["abstain"])),
        ("Average answer time", _secs(a["avg_latency_ms"]), _secs(b["avg_latency_ms"])),
    ]
    say("")
    say(f"{'':28s}{'Real AI':>22s}{'Built-in rules':>18s}")
    for k, x, y in rows:
        say(f"{k:28s}{x:>22s}{y:>18s}")
    say(f"Answered by: {who}")
    if a["failed_checks"]:
        say("Why statements were removed: " + ", ".join(f"{k} x{v}" for k, v in a["failed_checks"].items()))
    say(f"Saved to {path}")
