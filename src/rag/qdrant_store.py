"""Qdrant hybrid search client with deterministic local fallback."""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from src.core.config import Settings, get_settings
from src.core.logging import get_logger
from src.rag.seed_data import (
    GLOSSARY_TERMS,
    UNDERWRITING_MANUAL_CLAUSES,
    get_manual_clause_by_rule,
    get_naics_catalog,
)

logger = get_logger(__name__)

COLLECTION_NAICS = "naics_occupancies"
COLLECTION_GLOSSARY = "insurance_glossary"
COLLECTION_MANUAL = "underwriting_manual"
DENSE_DIM = 768

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def deterministic_dense_embedding(text: str, dim: int = DENSE_DIM) -> list[float]:
    """Deterministic local feature-hashed L2-normalized embedding for offline/fallback use."""
    vec = [0.0] * dim
    tokens = _tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
        # Add character trigram projection for partial/fuzzy matching
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                tdig = hashlib.blake2b(tri.encode("utf-8"), digest_size=8).digest()
                tidx = int.from_bytes(tdig[:4], "little") % dim
                vec[tidx] += 0.5
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def build_sparse_vector(text: str) -> qmodels.SparseVector:
    """Compute a normalized sparse token-frequency vector for Qdrant hybrid prefetch."""
    counts: dict[int, float] = {}
    for tok in _tokenize(text):
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(digest, "little") % 65536
        counts[idx] = counts.get(idx, 0.0) + 1.0
    if not counts:
        return qmodels.SparseVector(indices=[0], values=[0.0])
    indices = sorted(counts.keys())
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    values = [counts[i] / norm for i in indices]
    return qmodels.SparseVector(indices=indices, values=values)


def _local_overlap_search(
    query: str, items: list[dict[str, Any]], text_fn: Any, top_k: int
) -> list[dict[str, Any]]:
    q_tokens = set(_tokenize(query))
    scored: list[tuple[float, dict[str, Any]]] = []
    for item in items:
        doc_text = text_fn(item)
        d_tokens = set(_tokenize(doc_text))
        overlap = len(q_tokens & d_tokens)
        substr_bonus = 2.0 if query.strip().lower() in doc_text.lower() else 0.0
        score = overlap / (math.sqrt(len(d_tokens) or 1.0)) + substr_bonus
        if score > 0:
            scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return items[:top_k]
    return [pair[1] for pair in scored[:top_k]]


class HybridKnowledgeStore:
    """Qdrant-backed hybrid dense+sparse knowledge store with automatic local fallback."""

    def __init__(self, settings: Settings | None = None, client: QdrantClient | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> QdrantClient:
        if self._client is None:
            self._client = QdrantClient(
                url=self.settings.qdrant_url,
                timeout=2,
                check_compatibility=False,
            )
        return self._client

    def embed_text(self, text: str) -> list[float]:
        """Generate dense embedding via Gemini embedding-001 or deterministic fallback."""
        if self.settings.gemini_api_key:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self.settings.gemini_api_key)
                resp = client.models.embed_content(
                    model=self.settings.embedding_model,
                    contents=text,
                    config=types.EmbedContentConfig(output_dimensionality=DENSE_DIM),
                )
                if resp.embeddings and resp.embeddings[0].values:
                    return list(resp.embeddings[0].values)
            except Exception as exc:
                logger.warning(
                    "Gemini embedding failed; using deterministic local embedding",
                    extra={"error": str(exc)},
                )
        return deterministic_dense_embedding(text, dim=DENSE_DIM)

    def ensure_collections_and_seed(self) -> dict[str, int]:
        """Create Qdrant hybrid collections and upsert NAICS, glossary, and manual clauses."""
        client = self._get_client()
        collections = {
            COLLECTION_NAICS: (
                get_naics_catalog(),
                lambda x: f"{x['code']} {x['title']} {x['hazard_grade']}",
            ),
            COLLECTION_GLOSSARY: (
                GLOSSARY_TERMS,
                lambda x: f"{x['term']} {x['definition']}",
            ),
            COLLECTION_MANUAL: (
                UNDERWRITING_MANUAL_CLAUSES,
                lambda x: f"{x['clause_id']} {x['rule_id']} {x['disposition']} {x['title']} {x['text']}",
            ),
        }

        counts: dict[str, int] = {}
        for name, (items, text_fn) in collections.items():
            if not client.collection_exists(name):
                client.create_collection(
                    collection_name=name,
                    vectors_config={
                        "dense": qmodels.VectorParams(
                            size=DENSE_DIM, distance=qmodels.Distance.COSINE
                        )
                    },
                    sparse_vectors_config={"sparse": qmodels.SparseVectorParams()},
                )
            points: list[qmodels.PointStruct] = []
            for idx, item in enumerate(items, start=1):
                doc_text = text_fn(item)
                points.append(
                    qmodels.PointStruct(
                        id=idx,
                        vector={
                            "dense": deterministic_dense_embedding(doc_text, dim=DENSE_DIM),
                            "sparse": build_sparse_vector(doc_text),
                        },
                        payload=item,
                    )
                )
            client.upsert(collection_name=name, points=points)
            counts[name] = len(points)
        return counts

    def _hybrid_query(
        self, collection: str, query_text: str, top_k: int = 5
    ) -> list[dict[str, Any]]:
        client = self._get_client()
        if not client.collection_exists(collection):
            raise RuntimeError(f"Qdrant collection '{collection}' does not exist.")
        dense_vec = deterministic_dense_embedding(query_text, dim=DENSE_DIM)
        sparse_vec = build_sparse_vector(query_text)
        res = client.query_points(
            collection_name=collection,
            prefetch=[
                qmodels.Prefetch(query=dense_vec, using="dense", limit=top_k * 2),
                qmodels.Prefetch(query=sparse_vec, using="sparse", limit=top_k * 2),
            ],
            query=qmodels.FusionQuery(fusion=qmodels.Fusion.RRF),
            limit=top_k,
        )
        return [dict(pt.payload or {}) for pt in res.points]

    def search_extraction_context(
        self, query_text: str, *, top_k_naics: int = 8, top_k_glossary: int = 5
    ) -> tuple[dict[str, Any], bool]:
        """Return NAICS candidates and glossary terms. Second tuple element is degraded_rag_mode."""
        try:
            naics = self._hybrid_query(COLLECTION_NAICS, query_text, top_k=top_k_naics)
            glossary = self._hybrid_query(COLLECTION_GLOSSARY, query_text, top_k=top_k_glossary)
            return {"naics_candidates": naics, "glossary_terms": glossary}, False
        except Exception as exc:
            logger.warning(
                "Qdrant unavailable; activating degraded local RAG fallback",
                extra={"error": str(exc)},
            )
            naics = _local_overlap_search(
                query_text,
                get_naics_catalog(),
                lambda x: f"{x['code']} {x['title']} {x['hazard_grade']}",
                top_k_naics,
            )
            glossary = _local_overlap_search(
                query_text,
                GLOSSARY_TERMS,
                lambda x: f"{x['term']} {x['definition']}",
                top_k_glossary,
            )
            return {"naics_candidates": naics, "glossary_terms": glossary}, True

    def fetch_manual_citations(self, rule_ids: list[str]) -> tuple[list[str], bool]:
        """Fetch underwriting manual citations for triggered rules via Qdrant or local fallback."""
        if not rule_ids:
            return [], False
        citations: list[str] = []
        degraded = False
        for rule_id in rule_ids:
            try:
                hits = self._hybrid_query(COLLECTION_MANUAL, rule_id, top_k=2)
                matched = next((h for h in hits if h.get("rule_id") == rule_id), None)
                if matched:
                    citations.append(
                        f"[{matched['clause_id']}] {matched['title']}: {matched['text']}"
                    )
                    continue
            except Exception as exc:
                degraded = True
                logger.warning(
                    "Qdrant manual lookup unavailable; using local clause fallback",
                    extra={"rule_id": rule_id, "error": str(exc)},
                )
            fallback = get_manual_clause_by_rule(rule_id)
            if fallback:
                citations.append(
                    f"[{fallback['clause_id']}] {fallback['title']}: {fallback['text']}"
                )
        return citations, degraded


@lru_cache(maxsize=1)
def get_knowledge_store() -> HybridKnowledgeStore:
    """Return cached HybridKnowledgeStore instance."""
    return HybridKnowledgeStore()
