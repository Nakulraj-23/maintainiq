"""Functional checks executed against the HTTP API (FastAPI TestClient) on the TEST database.

Sets data up exactly as backend/tests/test_api_flow.py does, then executes the checks
that the pytest suite does not already assert. Results go to docs/results/functional_checks.json.
Run:  cd backend && python ../scripts/functional_checks.py
Refuses to run unless DATABASE_URL points at maintainiq_test.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://maintainiq:maintainiq@localhost:5432/maintainiq_test")
os.environ["EMBEDDER"] = "hashing"
os.environ["LLM_PROVIDERS"] = "offline"
os.environ["JWT_SECRET"] = "test-secret-not-for-production-use-0123456789"
if not os.environ["DATABASE_URL"].endswith("maintainiq_test"):
    sys.exit("Refusing to run: DATABASE_URL must point at the maintainiq_test database")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import models  # noqa: E402,F401
from app.data.ingest import ingest  # noqa: E402
from app.data.metropt import load_dataset  # noqa: E402
from app.db import Base, SessionLocal, ensure_extensions, get_engine  # noqa: E402
from app.knowledge.library import index_library  # noqa: E402
from app.main import app  # noqa: E402
from app.models import DowntimeSlot  # noqa: E402
from app.replay import start_run  # noqa: E402
from app.seed import seed_parts, seed_slots, seed_users  # noqa: E402
from app.watcher.service import train_model  # noqa: E402

PW = "maintainiq-demo"
eng = get_engine()
ensure_extensions(eng)
Base.metadata.drop_all(eng)
Base.metadata.create_all(eng)
db = SessionLocal()
ds = load_dataset(prefer_real=False)
ingest(db, ds)
index_library(db)
seed_users(db)
seed_parts(db)
start, end = ds.frame.index[0].to_pydatetime(), ds.frame.index[-1].to_pydatetime()
seed_slots(db, 1, start, end)
train_model(db, 1, start, datetime(2026, 1, 15))
start_run(db, 1, ds.source, datetime(2026, 1, 15), end, actor="functional-checks")
db.close()
c = TestClient(app)

results = {}


def check(key):
    def deco(fn):
        try:
            actual = fn()
            results[key] = {"status": "Pass", "actual": actual}
        except Exception as exc:  # a failed assertion is recorded honestly
            results[key] = {"status": "Fail", "actual": f"{type(exc).__name__}: {exc}"}
        return fn
    return deco


def login(user, pw=PW):
    r = c.post("/api/auth/login", json={"username": user, "password": pw})
    return r, {"Authorization": f"Bearer {r.json().get('token', '')}"}


r, planner = login("planner")
_, sup = login("supervisor")
_, admin = login("admin")
state = {}


@check("status")
def _():
    st = c.get("/api/status", headers=planner)
    assert st.status_code == 200, st.text
    j = st.json()
    assert j["asset"]["data_source"] == "fixture" and j["library_passages"] == 44, j
    return (f"GET /api/status -> 200; asset={j['asset']['code']} data_source={j['asset']['data_source']}, replay cursor={j['replay']['cursor']}, "
            f"watcher method={j['watcher']['method']} trained {j['watcher']['trained_from']} to {j['watcher']['trained_to']}, library_passages={j['library_passages']}")


@check("login_me")
def _():
    r, h = login("planner")
    assert r.status_code == 200 and r.json()["role"] == "planner" and r.json()["token"]
    me = c.get("/api/auth/me", headers=h)
    assert me.status_code == 200, me.text
    return f"POST /api/auth/login -> 200, role={r.json()['role']}, token issued; GET /api/auth/me -> 200 {json.dumps(me.json())}"


@check("step_hours")
def _():
    before = c.get("/api/status", headers=planner).json()["replay"]["cursor"]
    r = c.post("/api/replay/step", json={"hours": 6}, headers=planner)
    assert r.status_code == 200, r.text
    after = r.json()["cursor"]
    d = datetime.fromisoformat(after) - datetime.fromisoformat(before)
    assert d.total_seconds() == 6 * 3600, d
    return f"POST /api/replay/step hours=6 -> 200; cursor {before} -> {after} (advanced {d}); alerts returned: {len(r.json()['alerts'])}"


@check("step_invalid")
def _():
    codes = [c.post("/api/replay/step", json={"hours": h}, headers=planner).status_code for h in (0, -3, 24 * 30 + 1)]
    assert codes == [422, 422, 422], codes
    return f"hours=0, -3, 721 -> HTTP {codes}; unauthenticated step -> {c.post('/api/replay/step', json={'hours': 1}).status_code}"


@check("readings_scores")
def _():
    cur = datetime.fromisoformat(c.get("/api/status", headers=planner).json()["replay"]["cursor"])
    rd = c.get("/api/readings?hours=24", headers=planner).json()
    sc = c.get("/api/scores?hours=72", headers=planner).json()
    assert rd["points"] and sc["points"]
    assert max(datetime.fromisoformat(p["t"]) for p in rd["points"]) <= cur
    assert max(datetime.fromisoformat(p["t"]) for p in sc["points"]) <= cur
    return (f"GET /api/readings?hours=24 -> {len(rd['points'])} points, GET /api/scores?hours=72 -> {len(sc['points'])} points; "
            f"latest timestamp of each <= replay cursor {cur.isoformat()}")


@check("until_alert")
def _():
    r = c.post("/api/replay/step", json={"until_alert": True}, headers=planner).json()
    assert len(r["alerts"]) == 1
    state["alert"] = r["alerts"][0]["id"]
    state["cursor"] = r["cursor"]
    return f"POST /api/replay/step until_alert=true -> cursor {r['cursor']}, status {r['status']}, 1 alert (id {state['alert']}, top signals {r['alerts'][0]['top_signals']})"


@check("alerts_list_detail")
def _():
    lst = c.get("/api/alerts", headers=planner).json()
    det = c.get(f"/api/alerts/{state['alert']}", headers=planner)
    assert det.status_code == 200 and lst and det.json()["evidence"]["signals"]
    miss = c.get("/api/alerts/999999", headers=planner).status_code
    assert miss == 404
    sig = det.json()["evidence"]["signals"][0]
    return (f"GET /api/alerts -> {len(lst)} alert(s); GET /api/alerts/{state['alert']} -> 200 with {len(det.json()['evidence']['signals'])} evidence signals "
            f"(top: {sig['feature']} observed {sig['observed']} vs normal {sig['normal']}, z={sig['z']}); GET /api/alerts/999999 -> {miss}")


@check("diagnose_plan")
def _():
    d = c.post(f"/api/alerts/{state['alert']}/diagnose", headers=planner).json()
    state["diag"] = d["id"]
    state["verdict"] = d["verdict"]
    kept = {k: len(v) for k, v in d["gated"].items() if isinstance(v, list)}
    msg = (f"POST /api/alerts/{state['alert']}/diagnose -> verdict={d['verdict']}, failure_mode={d['gated'].get('failure_mode')}, "
           f"provider={d['provider']}, lists={kept}")
    assert d["verdict"] in ("supported", "partial") and d["gated"].get("failure_mode") == "air-leak", msg + " (expected air-leak)"
    return f"POST /api/alerts/{state['alert']}/diagnose -> verdict={d['verdict']}, failure_mode={d['gated'].get('failure_mode')}, provider={d['provider']}, lists={kept}"


@check("alert_no_future")
def _():
    det = c.get(f"/api/alerts/{state['alert']}", headers=planner).json()
    cur = state["cursor"]
    last = max(pt["t"] for pt in det["readings"])
    assert det["readings"] and last <= cur
    return f"GET /api/alerts/{state['alert']}: {len(det['readings'])} reading points, latest {last} <= replay cursor {cur}"


@check("plan_draft")
def _():
    wo = c.post(f"/api/diagnoses/{state['diag']}/plan", headers=planner)
    assert wo.status_code == 200, wo.text
    wo = wo.json()
    names = [t["tool"] for t in wo["plan"]["tool_calls"]]
    desc = (f"POST /api/diagnoses/{state['diag']}/plan -> 200, status={wo['status']}, tools called={names}, "
            f"cost_inr={wo['cost_inr']}, slot={wo['slot']}")
    assert wo["status"] == "pending_approval" and wo["slot"] and wo["cost_inr"] > 0, desc
    assert names == ["check_parts_stock", "find_downtime_slot", "estimate_cost"], desc
    return desc


@check("planner_cannot_approve")
def _():
    wo = c.get("/api/workorders", headers=planner).json()[0]
    r = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True, "note": "x"}, headers=planner)
    assert r.status_code == 403, r.text
    return f"planner approve of work order {wo['id']} -> {r.status_code} ('{r.json()['detail']}'); status stays {c.get('/api/workorders', headers=planner).json()[0]['status']}"


@check("not_found_ids")
def _():
    a = c.post("/api/alerts/999999/diagnose", headers=planner).status_code
    b = c.post("/api/diagnoses/999999/plan", headers=planner).status_code
    w = c.post("/api/workorders/999999/decision", json={"approve": True, "note": "x"}, headers=sup).status_code
    assert (a, b, w) == (404, 404, 404), (a, b, w)
    return f"diagnose unknown alert -> {a}; plan unknown diagnosis -> {b}; decide unknown work order -> {w}"


def draft(h):
    r = c.post(f"/api/diagnoses/{state['diag']}/plan", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


@check("reject_path")
def _():
    wo = draft(planner)
    assert wo["status"] == "pending_approval"
    no_reason = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": False, "note": "  "}, headers=sup).status_code
    rej = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": False, "note": "Wait for next shutdown"}, headers=sup)
    assert no_reason == 422 and rej.status_code == 200 and rej.json()["status"] == "rejected"
    return (f"work order {wo['id']} drafted (pending_approval); reject with blank note -> {no_reason}; reject with note -> 200, status={rej.json()['status']}, "
            f"decided_by={rej.json()['decided_by']}, note='{rej.json()['decision_note']}'")


@check("author_cannot_approve")
def _():
    wo = draft(sup)  # a supervisor drafts, then tries to approve their own draft
    r = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True, "note": "self"}, headers=sup)
    assert r.status_code == 403, r.text
    other = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": False, "note": "cleanup"}, headers=admin)
    assert other.status_code == 200
    return f"work order {wo['id']} drafted by supervisor; same supervisor approve -> {r.status_code} ('{r.json()['detail']}'); a different user (admin) can decide -> {other.status_code}"


@check("approve_books_slot")
def _():
    wo = draft(planner)
    ok = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True, "note": "Go"}, headers=sup)
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    s = SessionLocal()
    slots = s.query(DowntimeSlot).filter_by(booked=True).count()
    s.close()
    assert slots >= 1
    again = c.post(f"/api/workorders/{wo['id']}/decision", json={"approve": True}, headers=sup).status_code
    assert again == 409
    return f"work order {wo['id']} approved -> status=approved, booked downtime slots in DB={slots}; second decision -> {again}"


@check("audit_actions")
def _():
    rows = c.get("/api/audit?limit=500", headers=sup).json()
    actions = sorted({e["action"] for e in rows})
    for a in ("user.login", "alert.opened", "alert.diagnosed", "workorder.drafted", "workorder.approved", "workorder.rejected"):
        assert a in actions, a
    post_audit = c.post("/api/audit", headers=sup).status_code
    put_audit = c.put("/api/audit/1", headers=sup).status_code
    assert post_audit in (404, 405) and put_audit in (404, 405)
    return f"GET /api/audit -> {len(rows)} events; actions seen: {actions}; POST/PUT on /api/audit -> {post_audit}/{put_audit} (no write endpoint)"


@check("llm_calls")
def _():
    by = c.get("/api/llm-calls", headers=sup).json()["by_provider"]
    assert any(x["provider"] == "offline" and x["ok"] for x in by), by
    return f"GET /api/llm-calls -> by_provider={by}"


@check("health")
def _():
    r = c.get("/api/health")
    assert r.status_code == 200
    return f"GET /api/health -> {r.status_code} {r.json()}"


out = ROOT / "docs" / "results" / "functional_checks.json"
out.write_text(json.dumps({"run_date": datetime.now().strftime("%Y-%m-%d"), "database": "maintainiq_test",
                           "results": results}, indent=2))
for k, v in results.items():
    print(f"{v['status']:4} {k}: {v['actual'][:160]}")
sys.exit(0 if all(v["status"] == "Pass" for v in results.values()) else 1)
