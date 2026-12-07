"""Text embeddings for RAG, computed locally (documents never leave the server).

FastEmbedder runs BAAI/bge-small-en-v1.5 (384 dims) through ONNX Runtime via
fastembed: no PyTorch, ~130 MB model downloaded once into models/fastembed.
HashEmbedder is a deterministic stand-in for tests.
"""

import hashlib
import math
import re
import threading
from pathlib import Path
from typing import Protocol

DIMS = 384
MODEL_NAME = "BAAI/bge-small-en-v1.5"
# bge models retrieve better when the *query* carries this instruction.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedder:
    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir
        self._model = None
        self._lock = threading.Lock()

    def _get(self):
        with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding  # heavy import, load lazily

                self._cache_dir.mkdir(parents=True, exist_ok=True)
                self._model = TextEmbedding(MODEL_NAME, cache_dir=str(self._cache_dir))
            return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._get().embed(texts, batch_size=32)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._get().embed([QUERY_PREFIX + text]))).tolist()


class HashEmbedder:
    """Bag-of-words hashing into 384 dims, L2-normalised. Similar wording ->
    similar vectors, which is enough to test retrieval plumbing."""

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * DIMS
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            h = int.from_bytes(hashlib.blake2b(word.encode(), digest_size=4).digest(), "big")
            v[h % DIMS] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def to_pgvector(v: list[float]) -> str:
    """pgvector text format, bound as a string and cast in SQL."""
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
