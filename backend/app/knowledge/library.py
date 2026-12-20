"""Load the failure-mode notes, split them into passages, index and search them.

Search is hybrid: a passage scores well if its meaning is close to the query
(vector similarity from pgvector) OR it shares rare words with it (BM25).
The two rankings are merged with Reciprocal Rank Fusion, a standard method
that needs no tuning of score scales. Vector search alone misses exact
technical words; keyword search alone misses paraphrases.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.knowledge.embed import Embedder, get_embedder, tokens
from app.models import DocChunk

LIBRARY_DIR = Path(__file__).parent / "library"
RRF_K = 60  # standard constant for Reciprocal Rank Fusion


@dataclass
class Doc:
    slug: str
    title: str
    parts: list[str]
    labour_hours: float
    sources: str
    sections: list[tuple[str, str]]  # (heading, text)


def parse_doc(path: Path) -> Doc:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"{path.name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    sections = [(h.strip(), body.strip()) for h, body in re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", m.group(2), re.S | re.M)]
    return Doc(
        slug=meta["slug"], title=meta["title"],
        parts=[p.strip() for p in meta.get("parts", "").split(",") if p.strip()],
        labour_hours=float(meta.get("labour_hours") or 0), sources=meta.get("sources", ""),
        sections=sections,
    )


def load_library(directory: Path = LIBRARY_DIR) -> list[Doc]:
    return [parse_doc(p) for p in sorted(directory.glob("*.md")) if p.name != "README.md"]


def index_library(db: Session, embedder: Embedder | None = None) -> int:
    """Rebuild the passage index. Each `##` section is one passage."""
    embedder = embedder or get_embedder()
    docs = load_library()
    rows = [(d, h, t) for d in docs for h, t in d.sections]
    # The title and heading go into the embedded text so a passage keeps its context.
    vecs = embedder.embed_documents([f"{d.title}. {h}. {t}" for d, h, t in rows])
    db.execute(delete(DocChunk))
    for (d, h, t), v in zip(rows, vecs, strict=True):
        db.add(DocChunk(doc_slug=d.slug, doc_title=d.title, section=h, text=t,
                        source=d.sources, embedder=embedder.name, embedding=v))
    db.commit()
    return len(rows)


@dataclass
class Hit:
    chunk_id: int
    doc_slug: str
    doc_title: str
    section: str
    text: str
    score: float
    vector_rank: int | None
    keyword_rank: int | None


def search(db: Session, query: str, k: int = 4, embedder: Embedder | None = None,
           mode: str = "hybrid") -> list[Hit]:
    """mode: hybrid | vector | keyword (the last two exist for evaluation)."""
    embedder = embedder or get_embedder()
    chunks = db.scalars(select(DocChunk).order_by(DocChunk.id)).all()
    if not chunks:
        return []
    by_id = {c.id: c for c in chunks}
    pool = max(k * 4, 20)

    vec_rank: dict[int, int] = {}
    if mode in ("hybrid", "vector"):
        qv = embedder.embed_query(query)
        ids = db.scalars(
            select(DocChunk.id).order_by(DocChunk.embedding.cosine_distance(qv)).limit(pool)
        ).all()
        vec_rank = {cid: r for r, cid in enumerate(ids, 1)}

    kw_rank: dict[int, int] = {}
    if mode in ("hybrid", "keyword"):
        bm = BM25Okapi([tokens(f"{c.doc_title} {c.section} {c.text}") for c in chunks])
        scores = bm.get_scores(tokens(query))
        order = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:pool]
        kw_rank = {chunks[i].id: r for r, i in enumerate(order, 1) if scores[i] > 0}

    fused = {
        cid: sum(1.0 / (RRF_K + rk[cid]) for rk in (vec_rank, kw_rank) if cid in rk)
        for cid in set(vec_rank) | set(kw_rank)
    }
    top = sorted(fused, key=fused.get, reverse=True)[:k]
    return [
        Hit(cid, by_id[cid].doc_slug, by_id[cid].doc_title, by_id[cid].section, by_id[cid].text,
            round(fused[cid], 5), vec_rank.get(cid), kw_rank.get(cid))
        for cid in top
    ]


def alert_query(evidence: dict) -> str:
    """Describe an alert in words, so it can be matched against the notes."""
    parts = []
    for e in evidence.get("signals", []):
        parts.append(f"{e['label']} {e['direction']} than normal")
    return "Symptoms: " + "; ".join(parts) + ". " + " ".join(behaviour(evidence)) + \
        " Likely causes, checks and repair actions."


def behaviour(evidence: dict) -> list[str]:
    """Say in words what the readings mean together, in the way the notes describe faults.

    The notes describe behaviour ("runs continuously without cycling"), while the readings are numbers per signal.
    Without this the search matched words like "motor" and "pressure" and missed the right note.
    """
    d = {e["feature"]: e["direction"] for e in evidence.get("signals", [])}
    out = []
    if d.get("duty_cycle") == "higher" and d.get("starts") == "lower":
        out.append("The compressor runs continuously without cycling on and off, loaded for hours, "
                   "running for a larger share of the time.")
    elif d.get("duty_cycle") == "higher" and d.get("starts") == "higher":
        out.append("The compressor starts more often and runs for a larger share of the time.")
    if d.get("rest_drop_rate") == "higher":
        out.append("Pressure falls faster than normal while the compressor rests.")
    return out
