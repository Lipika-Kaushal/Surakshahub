"""Text embedders used for clause retrieval.

* ``HashingEmbedder`` — local and deterministic (no network). Feature-hashes normalised words,
  word bigrams and character 4-grams, with an insurance synonym table so "physio" matches
  "physiotherapy" and "excluded" matches "exclusion". Good enough for dev/tests and small
  corpora; it is lexical, not truly semantic.
* ``VoyageEmbedder`` — semantic vectors from the Voyage AI embeddings API (opt-in via
  ``EMBEDDING_PROVIDER=voyage``). Changing provider requires ``POST /documents/reindex``.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

from suraksha_common.errors import UpstreamUnavailableError

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


_PHRASES = {
    r"pre[\s-]?existing": "preexisting",
    r"not\s+covered": "exclusion",
    r"no\s+claim\s+bonus": "ncb",
    r"sum\s+insured": "suminsured",
    r"day[\s-]?care": "daycare",
    r"co[\s-]?pay(ment)?": "copay",
}
_SYNONYMS = {
    "physio": "physiotherapy",
    "physiotherapi": "physiotherapy",
    "ped": "preexist",
    "hospitalis": "hospitaliz",
    "hospitalisation": "hospitalization",
    "exclud": "exclusion",
    "exclude": "exclusion",
    "excluded": "exclusion",
    "excludes": "exclusion",
    "cover": "cover",
    "coverag": "cover",
    "coverage": "cover",
    "covered": "cover",
    "wait": "wait",
    "waiting": "wait",
    "cost": "premium",
    "price": "premium",
    "pric": "premium",
    "much": "premium",
    "cataracts": "cataract",
    "maternity": "maternity",
    "pregnancy": "maternity",
    "childbirth": "maternity",
    "deliveri": "maternity",
    "surgery": "surgery",
    "surgeri": "surgery",
    "operation": "surgery",
}
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "my",
        "of",
        "on",
        "or",
        "our",
        "the",
        "this",
        "that",
        "to",
        "under",
        "what",
        "when",
        "which",
        "will",
        "with",
        "you",
        "your",
        "me",
        "am",
        "was",
        "were",
        "there",
        "any",
        "after",
        "before",
    ]
)


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    return word


def normalise_tokens(text: str) -> list[str]:
    lowered = text.lower()
    for pattern, replacement in _PHRASES.items():
        lowered = re.sub(pattern, replacement, lowered)
    tokens: list[str] = []
    for raw in re.findall(r"[a-z0-9]+", lowered):
        if raw in _STOP:
            continue
        word = _SYNONYMS.get(raw) or _SYNONYMS.get(_stem(raw)) or _stem(raw)
        tokens.append(word)
    return tokens


def _bucket(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    return value % dim, 1.0 if (value >> 63) & 1 else -1.0


def _normalise(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector))
    return [round(v / norm, 6) for v in vector] if norm else vector


class HashingEmbedder:
    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim
        self.model_name = f"hashing-v1-{dim}"

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        tokens = normalise_tokens(text)
        features: list[tuple[str, float]] = [(f"w:{t}", 1.0) for t in tokens]
        features += [(f"b:{a}_{b}", 0.5) for a, b in itertools.pairwise(tokens)]
        for token in tokens:
            padded = f"^{token}$"
            features += [(f"c:{padded[i : i + 4]}", 0.25) for i in range(len(padded) - 3)]
        for feature, weight in features:
            index, sign = _bucket(feature, self.dim)
            vector[index] += sign * weight
        return _normalise(vector)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class VoyageEmbedder:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model_name = f"voyage:{model}"
        self._model = model
        self._client = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    def _call(self, texts: Sequence[str], input_type: str) -> list[list[float]]:
        try:
            response = self._client.post(
                VOYAGE_URL,
                json={"input": list(texts), "model": self._model, "input_type": input_type},
            )
            response.raise_for_status()
            payload: dict[str, Any] = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamUnavailableError("Embedding provider unavailable") from exc
        rows = sorted(payload["data"], key=lambda row: row["index"])
        return [[float(v) for v in row["embedding"]] for row in rows]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for start in range(0, len(texts), 64):
            out.extend(self._call(texts[start : start + 64], "document"))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self._call([text], "query")[0]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
