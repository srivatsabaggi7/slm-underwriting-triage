"""Seed Qdrant hybrid collections and materialize the local top-500 NAICS fallback JSON."""

from __future__ import annotations

from src.core.logging import get_logger
from src.rag.qdrant_store import get_knowledge_store
from src.rag.seed_data import write_local_naics_cache

logger = get_logger(__name__)


def main() -> None:
    cache_path = write_local_naics_cache()
    logger.info("Materialized local NAICS top-500 cache", extra={"path": str(cache_path)})

    store = get_knowledge_store()
    try:
        counts = store.ensure_collections_and_seed()
        logger.info("Seeded Qdrant hybrid collections", extra={"counts": counts})
    except Exception as exc:
        logger.warning(
            "Qdrant not reachable during seed; local fallback JSON remains ready",
            extra={"error": str(exc)},
        )


if __name__ == "__main__":
    main()
