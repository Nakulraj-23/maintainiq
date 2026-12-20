"""The built-in rules must lose the same statements whichever embedder ranked the library.

The embedder only changes WHICH failure-mode note is picked first. So we force every one of the 11 notes
to be the picked one, for every alert, and count what the fact check removes. If a note loses statements
for a reason unrelated to the embedder, both machines will eventually pick it.
"""
import pytest
from sqlalchemy import select

from app.knowledge.diagnoser import allowed_for, build_context, offline_diagnose
from app.models import Alert, DocChunk
from app.planner.gate import gate
from app.replay import current_run, step_until_alert
from tests.test_llm_eval import seeded  # noqa: F401  (fixture)


@pytest.fixture
def alerts(seeded):  # noqa: F811
    run = current_run(seeded, 1)
    for _ in range(6):
        if seeded.query(Alert).count() >= 3:
            break
        step_until_alert(seeded, run)
    return seeded.query(Alert).all()


def test_every_note_survives_the_gate_when_picked(alerts, seeded):
    slugs = sorted(set(seeded.scalars(select(DocChunk.doc_slug)).all()))
    assert len(slugs) == 11 and alerts
    lost: dict[str, list[str]] = {}
    for a in alerts:
        base = build_context(seeded, a)
        for slug in slugs:
            ctx = dict(base, candidates=[slug],
                       passages=[p for p in seeded_passages(seeded) if p["doc"] == slug])
            out = gate(offline_diagnose(ctx), allowed_for(ctx), {slug})
            for r in out["removed"]:
                lost.setdefault(slug, []).append(f"{r['check']}: {r['text'][:70]}")
    assert not lost, {k: len(v) for k, v in lost.items()}


def seeded_passages(db):
    return [{"id": c.id, "doc": c.doc_slug, "title": c.doc_title, "section": c.section, "text": c.text}
            for c in db.scalars(select(DocChunk).order_by(DocChunk.id))]
