"""`evaluate-llm` with offline only: checks the result file's shape and that the replay is left reset."""
import json
from datetime import date, datetime

import pytest

from app.data.ingest import ingest
from app.data.metropt import load_dataset
from app.knowledge.library import index_library
from app.llm_eval import configured_online, print_summary, run_llm_eval, write_label_sheet
from app.models import Alert
from app.replay import current_run, start_run
from app.seed import seed_parts, seed_slots, seed_users
from app.watcher.service import train_model
from tests.conftest import truncate_all

ROW_KEYS = {"alert_id", "alert_start", "provider", "model", "latency_ms", "verdict", "statements_total",
            "statements_kept", "statements_removed", "failed_checks"}


@pytest.fixture
def seeded(engine, db):
    truncate_all(engine)
    ds = load_dataset(prefer_real=False)
    ingest(db, ds)
    index_library(db)
    seed_users(db)
    seed_parts(db)
    start, end = ds.frame.index[0].to_pydatetime(), ds.frame.index[-1].to_pydatetime()
    seed_slots(db, 1, start, end)
    train_model(db, 1, start, datetime(2026, 1, 15))
    start_run(db, 1, ds.source, datetime(2026, 1, 15), end, actor="test")
    return db


def test_evaluate_llm_offline_writes_expected_json(seeded, tmp_path):
    lines: list[str] = []
    result, path = run_llm_eval(seeded, configured=["offline"], max_alerts=2, out_dir=tmp_path,
                                today=date(2026, 12, 20), say=lines.append)
    assert path == tmp_path / "llm_eval_2026-12-20.json"
    on_disk = json.loads(path.read_text())
    assert on_disk["date"] == "2026-12-20" and on_disk["data_source"] == "fixture"
    for part in ("configured", "offline"):
        block = on_disk[part]
        assert set(block) == {"summary", "alerts"}
        assert 1 <= len(block["alerts"]) <= 2
        for row in block["alerts"]:
            assert ROW_KEYS <= set(row)
            assert row["provider"] == "offline" and row["verdict"] in ("supported", "partial", "abstain")
            assert row["statements_kept"] + row["statements_removed"] == row["statements_total"]
            assert isinstance(row["failed_checks"], list)
        sm = block["summary"]
        assert sm["alerts"] == len(block["alerts"]) and set(sm["verdicts"]) == {"supported", "partial", "abstain"}
        assert 0 <= sm["removed_pct"] <= 100
    assert len(on_disk["configured"]["alerts"]) == len(on_disk["offline"]["alerts"])
    # The demo state is left clean: no alerts, replay back at the start.
    assert seeded.query(Alert).count() == 0
    assert current_run(seeded, 1).cursor_ts == datetime(2026, 1, 15)
    for row in on_disk["configured"]["alerts"]:
        assert len(row["removed"]) == row["statements_removed"]
        for r in row["removed"]:
            assert {"text", "check", "reason", "cited", "label"} <= set(r)
    sheet = write_label_sheet(result, path)
    assert "Label:" in sheet.read_text() or result["configured"]["summary"]["statements_removed"] == 0
    out: list[str] = []
    print_summary(result, path, say=out.append)
    assert any("Removed by the fact check" in ln for ln in out)


def test_no_key_means_nothing_to_measure(monkeypatch):
    from app.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "groq_api_key", "")
    monkeypatch.setattr(s, "gemini_api_key", "")
    monkeypatch.setattr(s, "llm_providers", "groq,gemini,offline")
    assert configured_online(s) == []
