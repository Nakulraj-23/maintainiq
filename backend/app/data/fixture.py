"""Generate a SYNTHETIC compressor recording with the MetroPT-3 columns.

Purpose: let us build and test every feature before the real dataset can be
downloaded, and give tests a small file with a known fault (ground truth by
construction). It is never presented as real data.

Physics, simplified:
- The reservoir loses air through normal use plus any leak.
- The compressor switches on below a low pressure and off above a high one.
- While loading, motor current is high, pressures rise, oil warms up.
- An air leak makes pressure fall faster, so the compressor runs more often
  and for longer, and the oil runs hotter. This is the classic leak signature.

Run: python -m app.data.fixture  (writes data/fixture_metropt_like.csv)
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from app.config import REPO_DIR, get_settings
from app.models import ALL_SIGNALS

STEP_S = 10  # MetroPT-3 is logged every 10 seconds


def generate(
    days: int = 21,
    start: datetime = datetime(2026, 1, 1),
    leak_start_day: float = 17.0,
    leak_ramp_hours: float = 30.0,
    leak_full_hours: float = 8.0,
    seed: int = 7,
) -> tuple[pd.DataFrame, list[dict]]:
    """Return (frame, failures). One leak: slow ramp, then a full leak."""
    rng = np.random.default_rng(seed)
    n = int(days * 24 * 3600 / STEP_S)
    ts = pd.date_range(start, periods=n, freq=f"{STEP_S}s")

    leak_start = start + timedelta(days=leak_start_day)
    leak_full = leak_start + timedelta(hours=leak_ramp_hours)
    leak_end = leak_full + timedelta(hours=leak_full_hours)

    p = 9.0          # reservoir pressure, bar
    oil = 60.0       # oil temperature, C
    loading = False
    low, high = 8.2, 10.1
    out = np.zeros((n, len(ALL_SIGNALS)), dtype=np.float32)
    dv_timer = 0

    for i in range(n):
        t = ts[i].to_pydatetime()
        hour = t.hour + t.minute / 60
        in_service = 5 <= hour < 24  # trains stop overnight
        use = (0.010 if in_service else 0.003) * (1 + 0.25 * rng.standard_normal())
        use = max(use, 0.0)
        leak = 0.0
        if leak_start <= t < leak_full:
            leak = 0.012 * (t - leak_start).total_seconds() / (leak_full - leak_start).total_seconds()
        elif leak_full <= t < leak_end:
            leak = 0.012
        p -= use + leak

        if p < low:
            loading = True
        elif p > high:
            loading = False
            dv_timer = 2  # air dryer discharge right after the compressor stops
        if loading:
            p += 0.045 * (1 + 0.05 * rng.standard_normal())
        # Heating while loading, Newton-style cooling towards 50 C otherwise.
        oil += (0.05 if loading else 0.0) - 0.0012 * (oil - 50.0) + 0.01 * rng.standard_normal()
        oil = float(np.clip(oil, 48, 85))

        tp2 = p + 0.05 * rng.standard_normal() if loading else max(0.0, 0.03 * rng.standard_normal())
        tp3 = p + 0.03 * rng.standard_normal()
        h1 = (p - 0.15 + 0.05 * rng.standard_normal()) if not loading else max(0.0, 0.02 * rng.standard_normal())
        dvp = (1.8 + 0.2 * rng.standard_normal()) if dv_timer > 0 else max(0.0, 0.01 * rng.standard_normal())
        dv_timer = max(0, dv_timer - 1)
        res = p + 0.03 * rng.standard_normal()
        motor = (6.2 + 0.25 * rng.standard_normal()) if loading else max(0.0, 0.04 + 0.01 * rng.standard_normal())

        out[i] = [
            tp2, tp3, h1, dvp, res, oil, motor,
            0.0 if loading else 1.0,          # COMP: active when not taking in air
            1.0 if loading else 0.0,          # DV_eletric: outlet valve under load
            1.0 if (i // 60) % 2 else 0.0,    # Towers: dryer tower alternates
            1.0 if loading else 0.0,          # MPG: start request from low pressure
            1.0 if p < 7.0 else 0.0,          # LPS: low pressure signal
            1.0 if p < high else 0.0,         # Pressure_switch
            1.0,                              # Oil_level ok
            1.0 if loading else 0.0,          # Caudal_impulses: air flow pulses
        ]

    df = pd.DataFrame(out, columns=ALL_SIGNALS)
    df.insert(0, "timestamp", ts)
    failures = [{
        "start": leak_full.isoformat(),
        "end": leak_end.isoformat(),
        "kind": "Air leak (synthetic)",
        "verified": True,
        "ramp_start": leak_start.isoformat(),
        "note": "Injected by app.data.fixture; ground truth by construction.",
    }]
    return df, failures


def main() -> None:
    s = get_settings()
    df, failures = generate()
    s.fixture_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(s.fixture_csv, index=False, float_format="%.4f")
    (REPO_DIR / "data" / "fixture_failures.json").write_text(
        json.dumps({"dataset": "synthetic fixture (NOT real data)", "failures": failures}, indent=2)
    )
    print(f"wrote {len(df):,} rows to {s.fixture_csv}")


if __name__ == "__main__":
    main()
