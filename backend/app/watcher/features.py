"""Turn raw 10-second readings into one row of features per time window.

Why windows: a single reading is noisy; a leak shows up as a change in how
the compressor behaves over minutes (it runs more often and longer, and the
pressure falls faster while it rests). Each feature below has a plain-English
name and unit so the evidence shown to users is readable.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LOADED_CURRENT_A = 2.0  # motor current above this means the compressor is loading

FEATURES: dict[str, tuple[str, str]] = {
    # key: (plain-English name, unit)
    "duty_cycle": ("Time the compressor was running", "fraction"),
    "starts": ("Times the compressor switched on", "count"),
    "rest_drop_rate": ("Pressure drop while the compressor is off", "bar/min"),
    "Reservoirs_mean": ("Air tank pressure", "bar"),
    "TP3_std": ("Pressure variation at the air panel", "bar"),
    "Oil_temperature_mean": ("Oil temperature", "deg C"),
    "Motor_current_mean": ("Motor power draw", "A"),
    "TP2_mean": ("Compressor output pressure", "bar"),
    "H1_mean": ("Oil separator pressure", "bar"),
    "DV_pressure_mean": ("Air dryer pressure", "bar"),
}

# The features the detector scores on. The others are shown as context.
KEY_FEATURES = [
    "duty_cycle", "starts", "rest_drop_rate",
    "Oil_temperature_mean", "Motor_current_mean", "Reservoirs_mean",
]
STEP_S = 10


def window_features(chunk: pd.DataFrame) -> dict[str, float]:
    """Features for one window. `chunk` has the MetroPT-3 columns, time index."""
    loaded = (chunk["Motor_current"].to_numpy() > LOADED_CURRENT_A).astype(np.int8)
    starts = int(np.sum(np.diff(loaded) == 1)) if len(loaded) > 1 else 0

    # Pressure slope during rest: only consecutive unloaded samples count.
    res = chunk["Reservoirs"].to_numpy(dtype=np.float64)
    secs = chunk.index.to_numpy().astype("datetime64[ns]").astype(np.int64) / 1e9
    dt = np.diff(secs)
    rest_pairs = (loaded[:-1] == 0) & (loaded[1:] == 0) & (dt > 0) & (dt <= 60)
    if rest_pairs.sum() >= 6:
        drops = (res[1:] - res[:-1])[rest_pairs]
        # bar per minute, positive = falling; uses real gaps between samples
        rest_drop_rate = float(-np.sum(drops) / np.sum(dt[rest_pairs]) * 60)
    else:
        rest_drop_rate = float("nan")

    return {
        "duty_cycle": float(loaded.mean()) if len(loaded) else float("nan"),
        "starts": float(starts),
        "rest_drop_rate": rest_drop_rate,
        "Reservoirs_mean": float(chunk["Reservoirs"].mean()),
        "TP3_std": float(chunk["TP3"].std()),
        "Oil_temperature_mean": float(chunk["Oil_temperature"].mean()),
        "Motor_current_mean": float(chunk["Motor_current"].mean()),
        "TP2_mean": float(chunk["TP2"].mean()),
        "H1_mean": float(chunk["H1"].mean()),
        "DV_pressure_mean": float(chunk["DV_pressure"].mean()),
    }


def frame_to_windows(df: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """One feature row per complete window, indexed by window start."""
    if df.empty:
        return pd.DataFrame(columns=list(FEATURES))
    rows = {}
    expected = minutes * 60 // STEP_S
    for start, chunk in df.groupby(pd.Grouper(freq=f"{minutes}min")):
        if len(chunk) < expected * 0.8:  # skip gaps and partial windows
            continue
        rows[start] = window_features(chunk)
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(FEATURES))
