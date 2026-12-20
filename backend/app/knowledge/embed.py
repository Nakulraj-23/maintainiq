"""Turn text into vectors for similarity search.

Two embedders share one interface:
- FastEmbedEmbedder: BAAI/bge-small-en-v1.5 (384 numbers per text), runs on
  the CPU through ONNX, free, downloads ~130 MB once.
- HashingEmbedder: no download. Hashes words and word pairs into 384 buckets.
  It only matches shared words, so it is weaker; it keeps tests fast and the
  demo working offline. Which one produced a chunk is stored with the chunk.
"""
from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

from app.config import BACKEND_DIR, get_settings

TOKEN = re.compile(r"[a-z0-9]+")
STOP = frozenset(
    "a an the and or of to in on for with is are be by at as it its this that from while than then into "
    "if not no can may over under more less".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class Embedder(Protocol):
    name: str
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class HashingEmbedder:
    name = "hashing"

    def __init__(self, dim: int = 384):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        toks = tokens(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
        v = [0.0] * self.dim
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
            v[h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class FastEmbedEmbedder:
    name = "bge-small-en-v1.5"
    dim = 384

    def __init__(self):
        from fastembed import TextEmbedding  # imported lazily: heavy

        self.model = TextEmbedding(
            model_name="BAAI/bge-small-en-v1.5", cache_dir=str(BACKEND_DIR / ".models")
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.query_embed(text))).tolist()


@lru_cache
def get_embedder(kind: str | None = None) -> Embedder:
    kind = kind or get_settings().embedder
    if kind == "hashing":
        return HashingEmbedder(get_settings().embed_dim)
    try:
        return FastEmbedEmbedder()
    except Exception as exc:  # no network on first run, missing package, ...
        import logging

        logging.getLogger(__name__).warning("fastembed unavailable (%s); using hashing embedder", exc)
        return HashingEmbedder(get_settings().embed_dim)
