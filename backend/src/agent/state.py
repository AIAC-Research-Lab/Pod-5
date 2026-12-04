"""Typed LangGraph state definition and per-session SSE event bus."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Literal, TypedDict


class TraceStep(TypedDict):
    """Execution trace item recorded for each graph node."""

    step: int
    node: str
    status: str
    latency_ms: int
    summary: str


class ClaimAgentState(TypedDict, total=False):
    """Stateful payload persisted across LangGraph checkpoints by ``session_id``."""

    session_id: str
    customer_user_id: str | None
    file_paths: list[str]
    form_notes: str

    extracted_claim: dict[str, Any]
    policy_details: dict[str, Any] | None
    duplicate_check: dict[str, Any] | None
    rules_result: dict[str, Any] | None
    fraud_result: dict[str, Any] | None

    agent_recommendation: Literal["APPROVED", "REJECTED", "HUMAN_REVIEW"]
    reasoning: str
    status: Literal["PROCESSING", "AWAITING_HUMAN_APPROVAL", "COMPLETED"]
    execution_trace: list[TraceStep]

    short_circuited: bool
    short_circuit_reason: str | None

    field_overrides: dict[str, Any] | None
    adjuster_feedback: str | None
    human_decision: Literal["APPROVED", "REJECTED"] | None
    reviewer_notes: str | None

    notification_ids: list[str]
    email_dispatch: dict[str, Any] | None


class SessionEventBus:
    """In-memory per-session SSE event history and live subscriber queues."""

    def __init__(self) -> None:
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._subscribers: dict[str, list[asyncio.Queue[dict[str, Any] | None]]] = {}

    def reset(self, session_id: str) -> None:
        """Clear buffered events for a fresh run of *session_id*."""
        self._events[session_id] = []

    def publish(
        self,
        session_id: str,
        event: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        """Record an SSE event and push it to all active subscribers."""
        envelope = {
            "event": event,
            "data": {
                **data,
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }
        self._events.setdefault(session_id, []).append(envelope)
        for queue in list(self._subscribers.get(session_id, [])):
            queue.put_nowait(envelope)
        return envelope

    def close_stream(self, session_id: str) -> None:
        """Signal active subscribers that the current stream has reached a terminal/pause state."""
        for queue in list(self._subscribers.get(session_id, [])):
            queue.put_nowait(None)

    def get_history(self, session_id: str) -> list[dict[str, Any]]:
        """Return buffered events for *session_id*."""
        return list(self._events.get(session_id, []))

    def subscribe(self, session_id: str) -> asyncio.Queue[dict[str, Any] | None]:
        """Register a live subscriber queue for *session_id*."""
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self._subscribers.setdefault(session_id, []).append(queue)
        return queue

    def unsubscribe(
        self,
        session_id: str,
        queue: asyncio.Queue[dict[str, Any] | None],
    ) -> None:
        """Remove a subscriber queue."""
        subs = self._subscribers.get(session_id)
        if subs and queue in subs:
            subs.remove(queue)


event_bus = SessionEventBus()
