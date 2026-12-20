"""LLM router fallback/replay, and library retrieval."""
import httpx
import pytest

from app.config import get_settings
from app.knowledge.library import index_library, load_library, search
from app.llm import router
from app.models import LLMCall


def test_library_is_well_formed():
    docs = load_library()
    assert len(docs) >= 10
    for d in docs:
        assert {"Symptoms", "Likely causes", "Checks", "Repair actions"} <= {h for h, _ in d.sections}, d.slug


def test_hybrid_search_finds_leak(db):
    index_library(db)
    hits = search(db, "pressure falls quickly while compressor is stopped, hissing, compressor starts often", k=3)
    assert hits[0].doc_slug in {"air-leak", "check-valve-leak"}
    assert {"air-leak"} <= {h.doc_slug for h in hits}


def test_fallback_to_next_provider(db, monkeypatch):
    @router.register_offline("echo")
    def _echo(ctx):
        return {"answer": ctx["x"]}

    def boom(provider, system, user):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(router, "_call_http", boom)
    monkeypatch.setattr(router, "_endpoint", lambda p: ("u", "k", "m"))
    r = router.complete_json(db, "echo", "s", "u", {"x": 1}, providers=["groq", "gemini"])
    assert r.provider == "offline" and r.data == {"answer": 1}
    failed = db.query(LLMCall).filter_by(purpose="echo", ok=False).count()
    assert failed == 2


def test_invalid_json_is_a_failure():
    with pytest.raises(router.LLMError):
        router._parse_json("no json here")
    assert router._parse_json("<think>hmm</think>\n{\"a\": 1}") == {"a": 1}


def test_record_then_replay(db, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(router, "_call_http", lambda p, sy, u: ({"v": 42}, "m1", 10, 5))
    monkeypatch.setattr(router, "_endpoint", lambda p: ("u", "k", "m1"))
    monkeypatch.setattr(s, "llm_mode", "record")
    r1 = router.complete_json(db, "rec", "s", "same prompt", {}, providers=["groq"])
    db.flush()
    monkeypatch.setattr(s, "llm_mode", "replay")
    monkeypatch.setattr(router, "_call_http", lambda *a: (_ for _ in ()).throw(AssertionError("network used")))
    r2 = router.complete_json(db, "rec", "s", "same prompt", {}, providers=["groq"])
    assert r1.data == r2.data == {"v": 42} and r2.cached
