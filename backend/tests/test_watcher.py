"""Watcher: does it catch the injected leak, and only the leak?"""
from datetime import datetime, timedelta

import pytest

from app.data.ingest import ingest
from app.data.metropt import load_dataset
from app.models import Alert, AuditEvent
from app.watcher.detector import TrainedDetector, find_alert_runs, train
from app.watcher.features import frame_to_windows
from app.watcher.service import process_until, train_model
from tests.conftest import truncate_all

TRAIN_END = datetime(2026, 1, 15)


@pytest.fixture(scope="module")
def fixture_windows():
    ds = load_dataset(prefer_real=False)
    return ds, frame_to_windows(ds.frame, 60)


def test_find_alert_runs():
    assert find_alert_runs([0, 1, 1, 0, 1, 1, 1], 2) == [(1, 2), (4, 6)]
    assert find_alert_runs([1, 0, 1], 2) == []


def test_detector_catches_leak_without_false_alarms(fixture_windows):
    ds, w = fixture_windows
    det = train(w[w.index < TRAIN_END])
    flags = list(det.score(w) > det.threshold)
    runs = find_alert_runs(flags, 2)
    assert len(runs) == 1, runs
    start, end = w.index[runs[0][0]], w.index[runs[0][1]]
    leak = ds.failures[0]
    # The alert must overlap the labelled leak and start no later than the full leak.
    assert start <= leak.start and end >= leak.start


def test_evidence_names_the_leak_signature(fixture_windows):
    _, w = fixture_windows
    det = TrainedDetector.from_json(train(w[w.index < TRAIN_END]).to_json())
    leak = w[(w.index >= "2026-01-19 06:00") & (w.index < "2026-01-19 14:00")]
    ev = det.evidence(leak)
    top = {e["feature"]: e for e in ev}
    assert "rest_drop_rate" in top and top["rest_drop_rate"]["direction"] == "higher"
    assert all({"label", "unit", "observed", "normal", "z"} <= set(e) for e in ev)


def test_service_incremental_matches_batch(engine, db):
    truncate_all(engine)
    ds = load_dataset(prefer_real=False)
    assert ingest(db, ds) == len(ds.frame)
    asset_id = 1
    start = ds.frame.index[0].to_pydatetime()
    train_model(db, asset_id, start, TRAIN_END)
    # Replay in uneven steps, as the demo does.
    cursor = TRAIN_END
    while cursor < ds.frame.index[-1]:
        cursor += timedelta(hours=7)
        process_until(db, asset_id, cursor, TRAIN_END)
    alerts = db.query(Alert).all()
    assert len(alerts) == 1, [(a.start_ts, a.end_ts) for a in alerts]
    assert alerts[0].evidence["signals"]
    assert db.query(AuditEvent).filter_by(action="alert.opened").count() == 1
