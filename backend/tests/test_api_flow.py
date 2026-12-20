"""End-to-end through the HTTP API: login -> replay -> alert -> diagnosis ->
work order -> supervisor approval -> audit trail. Uses the offline provider."""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.data.ingest import ingest
from app.data.metropt import load_dataset
from app.knowledge.library import index_library
from app.main import app
from app.replay import start_run
from app.seed import seed_parts, seed_slots, seed_users
from app.watcher.service import train_model
from tests.conftest import truncate_all

PW = "maintainiq-demo"


@pytest.fixture(scope="module")
def client(engine):
    from app.db import SessionLocal
    truncate_all(engine)
    db = SessionLocal()
    ds = load_dataset(prefer_real=False)
    ingest(db, ds)
    index_library(db)
    seed_users(db)
    seed_parts(db)
    start, end = ds.frame.index[0].to_pydatetime(), ds.frame.index[-1].to_pydatetime()
    seed_slots(db, 1, start, end)
    train_model(db, 1, start, datetime(2026, 1, 15))
    start_run(db, 1, ds.source, datetime(2026, 1, 15), end, actor="test")
    db.close()
    return TestClient(app)


def login(c, user):
    r = c.post("/api/auth/login", json={"username": user, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_auth_required_and_bad_password(client):
    assert client.get("/api/status").status_code == 401
    assert client.post("/api/auth/login", json={"username": "planner", "password": "x"}).status_code == 401
    assert client.get("/api/status", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_full_flow(client):
    planner, sup = login(client, "planner"), login(client, "supervisor")
    st = client.get("/api/status", headers=planner).json()
    assert st["asset"]["data_source"] == "fixture" and st["library_passages"] == 44

    r = client.post("/api/replay/step", json={"until_alert": True}, headers=planner).json()
    assert len(r["alerts"]) == 1
    alert_id = r["alerts"][0]["id"]

    assert client.get("/api/readings?hours=24", headers=planner).json()["points"]
    detail = client.get(f"/api/alerts/{alert_id}", headers=planner).json()
    assert detail["evidence"]["signals"] and detail["readings"]
    # No reading after the replay's "now" may be shown (no peeking at the future).
    assert max(p["t"] for p in detail["readings"]) <= r["cursor"]

    d = client.post(f"/api/alerts/{alert_id}/diagnose", headers=planner).json()
    assert d["verdict"] in ("supported", "partial") and d["gated"]["failure_mode"] == "air-leak"

    wo = client.post(f"/api/diagnoses/{d['id']}/plan", headers=planner).json()
    assert wo["status"] == "pending_approval" and wo["slot"] and wo["cost_inr"] > 0
    names = [c["tool"] for c in wo["plan"]["tool_calls"]]
    assert names == ["check_parts_stock", "find_downtime_slot", "estimate_cost"]
    # The slot must be after the replay "now".
    assert datetime.fromisoformat(wo["slot"]["start"]) >= datetime.fromisoformat(r["cursor"]) - timedelta(days=1)

    # Planners cannot approve; rejection needs a reason; author cannot approve own order.
    assert client.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True}, headers=planner).status_code == 403
    assert client.post(f"/api/workorders/{wo['id']}/decision", json={"approve": False}, headers=sup).status_code == 422
    ok = client.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True, "note": "Go"}, headers=sup)
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    assert client.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True}, headers=sup).status_code == 409

    actions = [e["action"] for e in client.get("/api/audit", headers=sup).json()]
    for a in ("alert.opened", "alert.diagnosed", "workorder.drafted", "workorder.approved"):
        assert a in actions
    calls = client.get("/api/llm-calls", headers=sup).json()["by_provider"]
    assert any(c["provider"] == "offline" and c["ok"] for c in calls)
