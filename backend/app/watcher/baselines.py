"""Alternative detectors we compare against (design alternatives, rubric PO3).

Isolation Forest is the most common unsupervised anomaly detector in student
and industry predictive-maintenance projects. We keep it here, trained on the
same key features plus time-of-day, so the evaluation script can report both
methods side by side on the same data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.watcher.features import KEY_FEATURES


def _with_hour(windows: pd.DataFrame) -> pd.DataFrame:
    x = windows[KEY_FEATURES].astype("float64").copy()
    x = x.fillna(x.median())
    h = np.asarray(windows.index.hour)
    x["hour_sin"] = np.sin(2 * np.pi * h / 24)
    x["hour_cos"] = np.cos(2 * np.pi * h / 24)
    return x


class IsolationForestDetector:
    def __init__(self, quantile: float = 0.995, seed: int = 0):
        self.quantile = quantile
        self.pipe = make_pipeline(StandardScaler(), IsolationForest(n_estimators=300, random_state=seed))
        self.threshold = 0.0

    def fit(self, windows: pd.DataFrame) -> IsolationForestDetector:
        x = _with_hour(windows)
        self.pipe.fit(x)
        self.threshold = float(np.quantile(self.score(windows), self.quantile))
        return self

    def score(self, windows: pd.DataFrame) -> np.ndarray:
        return -self.pipe.score_samples(_with_hour(windows))
