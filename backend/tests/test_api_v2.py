"""Endpoints added for the v2 console: features, library, search, chunks, system.

Same setup style as test_api_flow.py (fixture data, offline provider).
"""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.data.ingest import ingest
from app.data.metropt import load_dataset
from app.knowledge.library import index_library
from app.main import app
from app.replay import start_run
from app.seed import seed_parts, seed_slots, seed_users
from app.watcher.service import train_model
from tests.conftest import truncate_all

PW = "maintainiq-demo"
KEYS = ["duty_cycle", "starts", "rest_drop_rate", "Oil_temperature_mean", "Motor_current_mean", "Reservoirs_mean"]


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


def auth(c, user="planner"):
    r = c.post("/api/auth/login", json={"username": user, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.mark.parametrize("path", ["/api/features", "/api/library", "/api/library/search?q=leak",
                                  "/api/chunks/1", "/api/system"])
def test_new_endpoints_need_sign_in(client, path):
    assert client.get(path).status_code == 401


def test_features_empty_before_any_step(client):
    r = client.get("/api/features?hours=48", headers=auth(client)).json()
    assert r["points"] == [] and r["latest"] is None
    assert [m["key"] for m in r["meta"]] == KEYS


def test_features_shape_band_and_no_future(client):
    h = auth(client)
    step = client.post("/api/replay/step", json={"hours": 72}, headers=h).json()
    r = client.get("/api/features?hours=48", headers=h).json()
    assert r["threshold"] and r["points"]
    assert len(r["points"]) <= 48
    for p in r["points"]:
        assert set(p["band"]) == set(KEYS) and set(p["features"]) == set(KEYS)
        assert all(lo < hi for lo, hi in p["band"].values())
        assert isinstance(p["flagged"], bool)
        # a window is only shown once it is complete: it must end at or before "now"
        assert p["t"] <= step["cursor"]
        assert (datetime.fromisoformat(p["t"]) - datetime.fromisoformat(step["cursor"])).total_seconds() <= -3600
    assert r["latest"]["t"] == r["points"][-1]["t"] and set(r["latest"]["z"]) == set(KEYS)
    # the longer view reaches further back but still not past the cursor
    long = client.get("/api/features?hours=168", headers=h).json()
    assert len(long["points"]) > len(r["points"])
    assert max(p["t"] for p in long["points"]) <= step["cursor"]
    assert client.get("/api/features?hours=0", headers=h).status_code == 422


def test_library_lists_all_notes_with_passage_ids(client):
    notes = client.get("/api/library", headers=auth(client)).json()
    assert len(notes) == 11
    n = next(x for x in notes if x["slug"] == "air-leak")
    assert n["title"] and n["parts"] and n["labour_hours"] > 0
    assert [s["heading"] for s in n["sections"]] == ["Symptoms", "Likely causes", "Checks", "Repair actions"]
    assert all(isinstance(s["chunk_id"], int) for s in n["sections"])
    assert n["sources_todo"] is True
    assert sum(len(x["sections"]) for x in notes) == 44


def test_library_search_returns_ranked_hits_with_both_ranks(client):
    h = auth(client)
    r = client.get("/api/library/search", params={"q": "pressure falls while compressor stopped", "k": 4}, headers=h)
    hits = r.json()["hits"]
    assert r.status_code == 200 and 1 <= len(hits) <= 4
    assert hits == sorted(hits, key=lambda x: x["score"], reverse=True)
    for x in hits:
        assert x["text"] and x["doc_slug"] and ("vector_rank" in x and "keyword_rank" in x)
        assert x["vector_rank"] or x["keyword_rank"]
    assert client.get("/api/library/search?q=a", headers=h).status_code == 422
    assert client.get("/api/library/search?q=leak&k=99", headers=h).status_code == 422


def test_chunk_endpoint(client):
    h = auth(client)
    first = client.get("/api/library", headers=h).json()[0]["sections"][0]["chunk_id"]
    c = client.get(f"/api/chunks/{first}", headers=h).json()
    assert c["id"] == first and c["text"]
    assert client.get("/api/chunks/999999", headers=h).status_code == 404


def test_alert_list_and_detail_carry_what_the_ui_needs(client):
    h = auth(client)
    r = client.post("/api/replay/step", json={"until_alert": True}, headers=h).json()
    aid = r["alerts"][0]["id"]
    row = next(a for a in client.get("/api/alerts", headers=h).json() if a["id"] == aid)
    assert row["verdict"] is None and row["work_order"] is None
    assert client.get("/api/status", headers=h).json()["last_diagnosis"] is None
    d = client.post(f"/api/alerts/{aid}/diagnose", headers=h).json()
    assert client.get("/api/status", headers=h).json()["last_diagnosis"]["provider"] == d["provider"]
    # every passage the model was shown is included, so a citation chip can open it
    assert d["passages"] and set(d["passages"]) == {str(i) for i in d["retrieved"]["passage_ids"]}
    cited = {int(x.split(":")[1]) for k in d["gated"]["kept"] for x in k["refs"] if x.startswith("chunk:")}
    assert cited and cited <= {int(i) for i in d["passages"]}
    detail = client.get(f"/api/alerts/{aid}", headers=h).json()
    assert detail["diagnoses"][0]["passages"] == d["passages"]
    row = next(a for a in client.get("/api/alerts", headers=h).json() if a["id"] == aid)
    assert row["verdict"] == d["verdict"]


def test_system_shape_and_never_leaks_keys(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "groq_api_key", "gsk_SUPER-SECRET-VALUE-123")
    monkeypatch.setattr(s, "gemini_api_key", "")
    res = client.get("/api/system", headers=auth(client))
    assert res.status_code == 200
    assert "SUPER-SECRET" not in res.text and s.jwt_secret not in res.text and "password" not in res.text.lower()
    body = res.json()
    prov = {p["name"]: p for p in body["llm"]["providers"]}
    assert prov["groq"]["configured"] is True and prov["gemini"]["configured"] is False
    assert prov["offline"]["configured"] is True
    assert body["watcher"]["method"] and body["watcher"]["threshold"] > 0 and body["watcher"]["training_windows"]
    assert body["embedder"]["name"] == "hashing"
    ev = body["evaluation"]
    assert ev["gate_stress"]["catch_rate"] == 1.0 and ev["detector_metropt3"]["regime_robust_z"]["of"] == 4
    # The carbon record exists only after scripts/carbon_test_run.py has run on this machine or was committed.
    assert body["carbon"] is None or body["carbon"]["energy_kwh"] > 0
