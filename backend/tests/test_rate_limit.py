"""A free-tier rate limit (HTTP 429) is waited out once, not treated as a failure."""
import httpx

from app.llm import router


class R:
    def __init__(self, code, body, headers=None):
        self.status_code, self.text, self.headers = code, body, headers or {}

    def json(self):
        return {"choices": [{"message": {"content": '{"ok": 1}'}}], "usage": {}}


def test_429_is_waited_and_retried(monkeypatch):
    calls, slept = [], []
    answers = [R(429, "Please try again in 1.2s."), R(200, "")]
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or answers.pop(0))
    monkeypatch.setattr(router.time, "sleep", slept.append)
    monkeypatch.setattr(router, "_endpoint", lambda p: ("u", "k", "m"))
    data, *_ = router._call_http("groq", "s", "u")
    assert data == {"ok": 1} and len(calls) == 2 and slept == [1.7]


def test_long_wait_is_not_waited():
    assert router._retry_after(R(429, "try again in 3600s")) is None
    assert router._retry_after(R(429, "", {"retry-after": "2"})) == 2.5
