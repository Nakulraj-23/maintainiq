"""Evaluations we can run honestly today (`python -m app.cli evaluate`).

1. Detector comparison on labelled failures: our regime-aware robust z-score
   vs Isolation Forest (the usual baseline), same windows, same alert rule.
   Reported per method: failures caught, how early (hours before the labelled
   start), and false alerts per week on data outside the failure periods.
2. Evidence-gate stress test: start from a correct diagnosis and inject the
   five kinds of error a language model makes (missing proof, invented
   reference, wrong direction, invented number, unsupported statement).
   Reported: how many injected errors were caught, and how many correct
   statements were wrongly removed.

Results are written to docs/results/ as JSON with the data source stated.
On the synthetic fixture these numbers only show the pipeline works; the
real result needs the MetroPT-3 data.
"""
from __future__ import annotations

import copy
import json
import random
from datetime import timedelta

import pandas as pd

from app.config import REPO_DIR
from app.data.metropt import load_dataset
from app.planner.gate import Allowed, gate
from app.watcher.baselines import IsolationForestDetector
from app.watcher.detector import find_alert_runs, train
from app.watcher.features import frame_to_windows

OUT = REPO_DIR / "docs" / "results"
TRAIN_DAYS = {"fixture": 14, "metropt3": 45}
EARLY_HOURS = 48  # an alert up to 48 h before a labelled failure counts as catching it


def detector_comparison(fixture: bool) -> dict:
    ds = load_dataset(prefer_real=not fixture)
    w = frame_to_windows(ds.frame, 60)
    train_end = (w.index[0] + timedelta(days=TRAIN_DAYS[ds.source])).normalize()
    tr = w[w.index < train_end]
    test = w[w.index >= train_end]
    methods = {"regime_robust_z": train(tr)}
    methods["isolation_forest"] = IsolationForestDetector().fit(tr)
    events = [f for f in ds.failures if f.end >= train_end]
    out = {"source": ds.source, "train_end": str(train_end), "test_windows": len(test),
           "events": [{"start": str(f.start), "end": str(f.end), "verified": f.verified} for f in events]}
    for name, det in methods.items():
        flags = list(det.score(test) > det.threshold)
        runs = [(test.index[a], test.index[b] + pd.Timedelta(hours=1)) for a, b in find_alert_runs(flags, 2)]
        caught, false_alerts = [], 0
        for s, e in runs:
            hit = [f for f in events if s <= f.end and e >= f.start - pd.Timedelta(hours=EARLY_HOURS)]
            if not hit:
                false_alerts += 1
        for f in events:
            first = [s for s, e in runs if s <= f.end and e >= f.start - pd.Timedelta(hours=EARLY_HOURS)]
            caught.append({"event_start": str(f.start), "caught": bool(first),
                           "lead_hours": round((f.start - min(first)).total_seconds() / 3600, 1) if first else None})
        normal_hours = len(test) - sum(
            ((test.index >= f.start - pd.Timedelta(hours=EARLY_HOURS)) & (test.index <= f.end)).sum() for f in events)
        out[name] = {"alerts": len(runs), "caught": sum(c["caught"] for c in caught), "of": len(events),
                     "per_event": caught, "false_alerts": false_alerts,
                     "false_alerts_per_week": round(false_alerts / max(normal_hours / 168, 1e-9), 2)}
    return out


# --- gate stress test ------------------------------------------------------

SIGNALS = {
    "rest_drop_rate": {"feature": "rest_drop_rate", "label": "Pressure fall rate while the compressor rests",
                       "unit": "bar/min", "observed": 0.0825, "normal": 0.0599, "z": 14.1, "direction": "higher"},
    "starts": {"feature": "starts", "label": "Compressor starts in the window", "unit": "count",
               "observed": 1.5, "normal": 1.0, "z": 4.0, "direction": "higher"},
    "Oil_temperature_mean": {"feature": "Oil_temperature_mean", "label": "Average oil temperature", "unit": "deg C",
                             "observed": 60.6, "normal": 58.0, "z": 2.4, "direction": "higher"},
}
CHUNKS = {
    5: "Air leak Symptoms Reservoir pressure falls faster than normal while the compressor rests. The compressor starts "
       "more often and runs for a larger share of the time to hold the same pressure. Oil temperature rises because the "
       "compressor is loaded longer.",
    7: "Air leak Checks Listen for hissing near couplings and valves with the compressor stopped and the system "
       "pressurised. Apply leak-detection spray to joints.",
    8: "Air leak Repair actions Replace leaking hoses and couplings, renew joint seals, and replace a faulty drain or "
       "solenoid valve. Repeat the pressure-fall test afterwards to confirm the leak is gone.",
}
CORRECT = {"failure_mode": "air-leak", "findings": [
    {"text": "Reservoir pressure falls faster than normal while the compressor rests (0.0825 vs 0.0599 bar/min).",
     "refs": ["signal:rest_drop_rate", "chunk:5"]},
    {"text": "The compressor starts more often than normal (1.5 vs 1 starts per hour).",
     "refs": ["signal:starts", "chunk:5"]},
    {"text": "Oil temperature rises because the compressor is loaded longer.",
     "refs": ["signal:Oil_temperature_mean", "chunk:5"]},
], "checks": [
    {"text": "Listen for hissing near couplings and valves with the compressor stopped.", "refs": ["chunk:7"]},
    {"text": "Apply leak-detection spray to joints.", "refs": ["chunk:7"]},
], "actions": [
    {"text": "Replace leaking hoses and couplings and renew joint seals.", "refs": ["chunk:8"]},
    {"text": "Repeat the pressure-fall test to confirm the leak is gone.", "refs": ["chunk:8"]},
]}
UNSUPPORTED = ["Replace the motor bearings before restarting.", "Recalibrate the governor and flush the dryer.",
               "The separator element is saturated with oil.", "Check the contactor for burnt terminals."]


def _mutate(claim: dict, kind: str, rng: random.Random) -> dict:
    c = copy.deepcopy(claim)
    if kind == "no_reference":
        c["refs"] = []
    elif kind == "invented_reference":
        c["refs"] = c["refs"][:-1] + [rng.choice(["chunk:999", "chunk:42", "signal:Motor_current_mean"])]
    elif kind == "wrong_direction":
        c["text"] = c["text"].replace("faster", "slower").replace("more often", "less often").replace("rises", "falls")
    elif kind == "invented_number":
        c["text"] = c["text"].rstrip(".") + f", about {rng.choice([3.7, 12, 0.41, 85])} above normal."
    elif kind == "unsupported":
        c["text"] = rng.choice(UNSUPPORTED)
    return c


def gate_stress(seed: int = 0) -> dict:
    rng = random.Random(seed)
    allowed = Allowed(chunks=CHUNKS, signals=SIGNALS)
    base = gate(CORRECT, allowed, {"air-leak"})
    kinds = ["no_reference", "invented_reference", "wrong_direction", "invented_number", "unsupported"]
    rows = {k: {"injected": 0, "caught": 0} for k in kinds}
    wrongly_removed = total_correct = 0
    for k in kinds:
        for sec in ("findings", "checks", "actions"):
            for i, claim in enumerate(CORRECT[sec]):
                if k == "wrong_direction" and sec != "findings":
                    continue  # direction errors only make sense for sensor findings
                ans = copy.deepcopy(CORRECT)
                bad = _mutate(claim, k, rng)
                if bad == claim:
                    continue
                ans[sec][i] = bad
                res = gate(ans, allowed, {"air-leak"})
                rows[k]["injected"] += 1
                rows[k]["caught"] += any(r["text"] == bad["text"] and r["refs"] == bad["refs"] for r in res["removed"])
                wrongly_removed += len(res["removed"]) - (1 if any(r["text"] == bad["text"] for r in res["removed"]) else 0)
                total_correct += res["counts"]["total"] - 1
    inj = sum(r["injected"] for r in rows.values())
    cau = sum(r["caught"] for r in rows.values())
    return {"baseline_verdict": base["verdict"], "by_error": rows, "injected": inj, "caught": cau,
            "catch_rate": round(cau / inj, 3), "correct_statements_checked": total_correct,
            "correct_wrongly_removed": wrongly_removed,
            "note": "Hand-built test case with synthetic errors; measures the gate's checks, not model quality."}


def run_all(fixture: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    det = detector_comparison(fixture)
    (OUT / f"detector_{det['source']}.json").write_text(json.dumps(det, indent=2))
    g = gate_stress()
    (OUT / "gate_stress.json").write_text(json.dumps(g, indent=2))
    print(f"Detector comparison ({det['source']}):")
    for m in ("regime_robust_z", "isolation_forest"):
        r = det[m]
        print(f"  {m:18s} caught {r['caught']}/{r['of']}  false alerts {r['false_alerts']} "
              f"({r['false_alerts_per_week']}/week)  leads {[c['lead_hours'] for c in r['per_event']]}")
    print(f"Evidence gate: caught {g['caught']}/{g['injected']} injected errors; "
          f"wrongly removed {g['correct_wrongly_removed']}/{g['correct_statements_checked']} correct statements")
    for k, v in g["by_error"].items():
        print(f"  {k:20s} {v['caught']}/{v['injected']}")
