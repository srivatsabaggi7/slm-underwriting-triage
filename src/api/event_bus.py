"""In-process async SSE event bus with replay buffer for live pipeline tracing."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

TERMINAL_EVENTS = frozenset({"STAGE_4_RELEASED", "HITL_EXCEPTION", "PIPELINE_ERROR"})


class SSEEventBus:
    """Thread/async-safe per-submission event bus supporting late subscribers via replay."""

    def __init__(self) -> None:
        self._history: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)

    def publish(self, submission_id: str, event_type: str, payload: dict[str, Any]) -> None:
        event = {
            "submission_id": submission_id,
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": payload,
        }
        self._history[submission_id].append(event)
        for queue in list(self._subscribers.get(submission_id, [])):
            queue.put_nowait(event)

    def get_history(self, submission_id: str) -> list[dict[str, Any]]:
        return list(self._history.get(submission_id, []))

    async def subscribe(self, submission_id: str) -> Any:
        """Yield historical events first, then stream live events until terminal event."""
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        history = self.get_history(submission_id)
        for item in history:
            yield item
            if item["event"] in TERMINAL_EVENTS:
                return

        self._subscribers[submission_id].append(queue)
        seen_count = len(history)
        try:
            # Flush any events emitted between snapshot and registration
            latest = self.get_history(submission_id)
            for item in latest[seen_count:]:
                yield item
                if item["event"] in TERMINAL_EVENTS:
                    return

            while True:
                item = await queue.get()
                yield item
                if item["event"] in TERMINAL_EVENTS:
                    return
        finally:
            if queue in self._subscribers.get(submission_id, []):
                self._subscribers[submission_id].remove(queue)
