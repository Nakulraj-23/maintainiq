"""The anomaly detector: a regime-aware statistical baseline.

How it works:
1. Readings are grouped into 60-minute windows and summarised as features
   (see features.py), e.g. "share of time the compressor ran".
2. Trains behave differently at night than in service hours, so "normal" is
   learned separately for each operating regime (time-of-day bucket).
3. For a new window we measure how far each key feature is from its normal
   value for that regime, in robust standard deviations (median and MAD, so a
   few odd training windows do not distort "normal"). That is a z-score.
4. The window's anomaly score is the average of its two largest |z| values:
   two signals must agree, which suppresses single-sensor noise.
5. The alarm level is the score that only the top 0.5% of normal training
   windows reached. An alert needs several windows in a row above it.

Why not Isolation Forest as the main model? We tried it (see
app/watcher/baselines.py and the evaluation script). On our test data it
missed the leak while this method caught it with no false alarms. We keep it
as a compared alternative and re-run the comparison on the real dataset.
The evidence for an alert is the same z-scores, shown with the observed and
normal values in real units, so the decision is explainable line by line.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.watcher.features import FEATURES, KEY_FEATURES

# Time-of-day buckets: [start_hour, end_hour). Configurable per asset later.
DEFAULT_REGIMES: list[tuple[int, int]] = [(0, 5), (5, 12), (12, 18), (18, 24)]


def regime_of(index: pd.DatetimeIndex, regimes: list[tuple[int, int]]) -> np.ndarray:
    hours = np.asarray(index.hour)
    out = np.full(len(index), -1, dtype=int)
    for i, (a, b) in enumerate(regimes):
        out[(hours >= a) & (hours < b)] = i
    return out


@dataclass
class TrainedDetector:
    regimes: list[tuple[int, int]]
    # baseline[regime_index][feature] = {"median", "scale", "mean"}
    baseline: dict[str, dict[str, dict[str, float]]]
    threshold: float
    params: dict = field(default_factory=dict)

    def _z(self, windows: pd.DataFrame, features: list[str]) -> pd.DataFrame:
        reg = regime_of(windows.index, self.regimes)
        z = pd.DataFrame(index=windows.index, columns=features, dtype="float64")
        for r in range(len(self.regimes)):
            sel = reg == r
            if not sel.any():
                continue
            b = self.baseline[str(r)]
            for f in features:
                col = windows.loc[sel, f].astype("float64").fillna(b[f]["median"])
                z.loc[sel, f] = (col - b[f]["median"]) / b[f]["scale"]
        return z

    def score(self, windows: pd.DataFrame) -> np.ndarray:
        """Higher = more unusual. Mean of the two largest |z| over key features."""
        if windows.empty:
            return np.array([])
        z = self._z(windows, KEY_FEATURES).abs().to_numpy(dtype=np.float64)
        top2 = np.sort(z, axis=1)[:, -2:]
        return top2.mean(axis=1)

    def evidence(self, windows: pd.DataFrame, top: int = 5) -> list[dict]:
        """Which features moved most from normal over these windows, in real units."""
        z = self._z(windows, list(FEATURES))
        reg = regime_of(windows.index, self.regimes)
        out = []
        for f, (label, unit) in FEATURES.items():
            zf = z[f].astype("float64")
            if zf.isna().all():
                continue
            mean_z = float(zf.mean())
            observed = float(np.nanmean(windows[f].to_numpy(dtype=np.float64)))
            normal = float(np.mean([self.baseline[str(r)][f]["median"] for r in reg]))
            if math.isnan(observed) or math.isnan(mean_z):
                continue
            out.append({
                "feature": f,
                "label": label,
                "unit": unit,
                "observed": round(observed, 4),
                "normal": round(normal, 4),
                "z": round(mean_z, 2),
                "direction": "higher" if mean_z > 0 else "lower",
                "key": f in KEY_FEATURES,
            })
        # The signals the detector scores on come first: they are why the alert fired. Side-effects of the same
        # behaviour (for example dryer or separator pressure while the compressor is loaded) can move far more in
        # z terms, and used to crowd them out, which sent the library search to the wrong notes.
        out.sort(key=lambda e: abs(e["z"]), reverse=True)
        key = [e for e in out if e["key"] and abs(e["z"]) >= 2][: top - 1]
        rest = [e for e in out if e not in key]
        return key + rest[: top - len(key)]

    def to_json(self) -> dict:
        return {"regimes": self.regimes, "baseline": self.baseline,
                "threshold": self.threshold, "params": self.params}

    @classmethod
    def from_json(cls, d: dict) -> TrainedDetector:
        return cls([tuple(r) for r in d["regimes"]], d["baseline"], d["threshold"], d.get("params", {}))


def train(
    windows: pd.DataFrame,
    regimes: list[tuple[int, int]] | None = None,
    quantile: float = 0.995,
    min_windows_per_regime: int = 10,
) -> TrainedDetector:
    regimes = regimes or DEFAULT_REGIMES
    reg = regime_of(windows.index, regimes)
    baseline: dict[str, dict[str, dict[str, float]]] = {}
    for r in range(len(regimes)):
        part = windows[reg == r]
        if len(part) < min_windows_per_regime:
            raise ValueError(
                f"Regime {regimes[r]} has only {len(part)} normal windows; need {min_windows_per_regime}."
            )
        baseline[str(r)] = {}
        for f in FEATURES:
            col = part[f].astype("float64").dropna()
            med = float(col.median()) if len(col) else 0.0
            mad = float((col - med).abs().median() * 1.4826) if len(col) else 0.0
            std = float(col.std()) if len(col) > 1 else 0.0
            # Guard: a feature that never varies would give infinite z-scores.
            scale = max(mad, 0.25 * std, 1e-3)
            baseline[str(r)][f] = {"median": med, "scale": scale, "mean": float(col.mean()) if len(col) else 0.0}
    det = TrainedDetector(regimes, baseline, threshold=0.0,
                          params={"quantile": quantile, "method": "regime_robust_z_top2"})
    det.threshold = float(np.quantile(det.score(windows), quantile))
    return det


def find_alert_runs(flags: list[bool], min_run: int) -> list[tuple[int, int]]:
    """Index ranges [start, end] of runs of True at least `min_run` long."""
    runs, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if i - start >= min_run:
                runs.append((start, i - 1))
            start = None
    return runs
