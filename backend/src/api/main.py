"""FastAPI service layer with RBAC, REST endpoints, and real-time SSE streaming."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from src.agent.graph import (
    close_agent_graph,
    finalize_claim,
    get_claim_state,
    init_agent_graph,
    re_evaluate_claim,
    run_claim_analysis,
)
from src.agent.state import ClaimAgentState, event_bus
from src.database.session import dispose_engine
from src.database.tools import (
    get_customer_claims,
    get_dashboard_metrics,
    get_notifications,
    get_recent_claims,
    mark_notification_read,
)

from .auth import router as auth_router
from .auth import require_authenticated, require_customer, require_manager
from .schemas import (
    ClaimAnalysisResponse,
    ClaimHistoryItem,
    DashboardMetricsResponse,
    ExecutionTraceItem,
    FinalizeRequest,
    MarkNotificationReadResponse,
    NotificationResponse,
    ReEvaluateRequest,
    UserResponse,
)

load_dotenv()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize LangGraph checkpointer on startup and clean up resources on shutdown."""
    await init_agent_graph()
    try:
        yield
    finally:
        await close_agent_graph()
        await dispose_engine()


app = FastAPI(
    title="Insurance Claim Processing Agent API",
    version="1.0.0",
    description="Stateful LangGraph claim adjudication orchestrator with JWT RBAC and SSE.",
    lifespan=lifespan,
)

_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


def _state_to_response(state: ClaimAgentState) -> ClaimAnalysisResponse:
    trace_items = [
        ExecutionTraceItem(**item)
        for item in (state.get("execution_trace") or [])
    ]
    return ClaimAnalysisResponse(
        session_id=state["session_id"],
        customer_user_id=state.get("customer_user_id"),
        status=state.get("status", "PROCESSING"),
        extracted_claim=state.get("extracted_claim") or {},
        policy_details=state.get("policy_details"),
        rules_result=state.get("rules_result"),
        fraud_result=state.get("fraud_result"),
        agent_recommendation=state.get("agent_recommendation", "HUMAN_REVIEW"),
        reasoning=state.get("reasoning", ""),
        execution_trace=trace_items,
    )


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Basic liveness probe."""
    return {"status": "ok"}


@app.post("/api/claims/analyze", response_model=ClaimAnalysisResponse)
async def analyze_claim(
    files: list[UploadFile] = File(default_factory=list),
    form_notes: str = Form(default=""),
    current_user: UserResponse = Depends(require_authenticated),
) -> ClaimAnalysisResponse:
    """Ingest uploaded claim documents and run the LangGraph workflow up to the HITL gate."""
    session_id = str(uuid.uuid4())
    temp_dir = Path(tempfile.mkdtemp(prefix=f"claim_{session_id[:8]}_"))
    saved_paths: list[str] = []

    try:
        for upload in files:
            filename = Path(upload.filename or "document.pdf").name
            dest = temp_dir / filename
            content = await upload.read()
            dest.write_bytes(content)
            saved_paths.append(str(dest))

        customer_user_id = (
            current_user.user_id if current_user.role == "CUSTOMER" else None
        )
        state = await run_claim_analysis(
            session_id=session_id,
            customer_user_id=customer_user_id,
            file_paths=saved_paths,
            form_notes=form_notes,
        )
        return _state_to_response(state)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


@app.get("/api/claims/my-claims", response_model=list[ClaimHistoryItem])
async def list_my_claims(
    current_user: UserResponse = Depends(require_customer),
) -> list[ClaimHistoryItem]:
    """Return claims belonging to the authenticated customer."""
    rows = await get_customer_claims(current_user.user_id)
    return [ClaimHistoryItem(**row) for row in rows]


@app.get("/api/claims/history", response_model=list[ClaimHistoryItem])
async def list_claim_history(
    limit: int = Query(default=20, ge=1, le=200),
    _manager: UserResponse = Depends(require_manager),
) -> list[ClaimHistoryItem]:
    """Return recent claims for manager dashboards."""
    rows = await get_recent_claims(limit=limit)
    return [ClaimHistoryItem(**row) for row in rows]


@app.get("/api/claims/metrics", response_model=DashboardMetricsResponse)
async def get_metrics(
    _manager: UserResponse = Depends(require_manager),
) -> DashboardMetricsResponse:
    """Return aggregate claim metrics for manager dashboards."""
    metrics = await get_dashboard_metrics()
    return DashboardMetricsResponse(**metrics)


@app.get("/api/claims/{session_id}", response_model=ClaimAnalysisResponse)
async def get_claim_session(
    session_id: str,
    current_user: UserResponse = Depends(require_authenticated),
) -> ClaimAnalysisResponse:
    """Retrieve the current LangGraph state for a claim session."""
    state = await get_claim_state(session_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim session '{session_id}' not found.",
        )
    if (
        current_user.role == "CUSTOMER"
        and state.get("customer_user_id") != current_user.user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customers can only view their own claim sessions.",
        )
    return _state_to_response(state)


@app.get("/api/claims/{session_id}/stream")
async def stream_claim_events(
    session_id: str,
    _manager: UserResponse = Depends(require_manager),
) -> StreamingResponse:
    """Stream SSE events (`step_started`, `tool_completed`, `agent_thought`, `awaiting_approval`, `error`)."""
    history = event_bus.get_history(session_id)
    state = await get_claim_state(session_id)
    if not history and state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim session '{session_id}' not found.",
        )

    async def event_generator() -> AsyncIterator[str]:
        seen_count = 0
        for item in history:
            seen_count += 1
            yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"
            if item["event"] in {"awaiting_approval", "error"}:
                return

        queue = event_bus.subscribe(session_id)
        try:
            # Re-check history in case events arrived between initial read and subscribe.
            latest = event_bus.get_history(session_id)
            for item in latest[seen_count:]:
                yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"
                if item["event"] in {"awaiting_approval", "error"}:
                    return

            while True:
                item = await asyncio.wait_for(queue.get(), timeout=30.0)
                if item is None:
                    break
                yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"
                if item["event"] in {"awaiting_approval", "error"}:
                    break
        except asyncio.TimeoutError:
            yield ": keep-alive\n\n"
        finally:
            event_bus.unsubscribe(session_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@app.post("/api/claims/{session_id}/re-evaluate", response_model=ClaimAnalysisResponse)
async def re_evaluate_claim_endpoint(
    session_id: str,
    payload: ReEvaluateRequest,
    _manager: UserResponse = Depends(require_manager),
) -> ClaimAnalysisResponse:
    """Override extracted fields or add adjuster feedback and re-enter at verify_policy_node."""
    try:
        state = await re_evaluate_claim(
            session_id=session_id,
            field_overrides=payload.field_overrides,
            adjuster_feedback=payload.adjuster_feedback,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return _state_to_response(state)


@app.post("/api/claims/{session_id}/finalize", response_model=ClaimAnalysisResponse)
async def finalize_claim_endpoint(
    session_id: str,
    payload: FinalizeRequest,
    _manager: UserResponse = Depends(require_manager),
) -> ClaimAnalysisResponse:
    """Resume the HITL-interrupted graph to commit the manager's final decision."""
    try:
        state = await finalize_claim(
            session_id=session_id,
            human_decision=payload.human_decision,
            reviewer_notes=payload.reviewer_notes,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return _state_to_response(state)


@app.get("/api/notifications", response_model=list[NotificationResponse])
async def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: UserResponse = Depends(require_authenticated),
) -> list[NotificationResponse]:
    """Return role-scoped notifications for the authenticated user."""
    user_id = current_user.user_id if current_user.role == "CUSTOMER" else None
    rows = await get_notifications(
        role=current_user.role,
        user_id=user_id,
        unread_only=unread_only,
    )
    return [NotificationResponse(**row) for row in rows]


@app.patch(
    "/api/notifications/{notification_id}/read",
    response_model=MarkNotificationReadResponse,
)
async def mark_read_endpoint(
    notification_id: str,
    _current_user: UserResponse = Depends(require_authenticated),
) -> MarkNotificationReadResponse:
    """Mark a notification as read."""
    updated = await mark_notification_read(notification_id)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification '{notification_id}' not found.",
        )
    return MarkNotificationReadResponse(id=notification_id, is_read=True)
