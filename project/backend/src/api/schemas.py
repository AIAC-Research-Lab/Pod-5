"""Strict Pydantic v2 request and response schemas for the FastAPI API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

UserRoleLiteral = Literal["CUSTOMER", "MANAGER"]
ClaimStatusLiteral = Literal["PROCESSING", "AWAITING_HUMAN_APPROVAL", "COMPLETED"]
RecommendationLiteral = Literal["APPROVED", "REJECTED", "HUMAN_REVIEW"]
HumanDecisionLiteral = Literal["APPROVED", "REJECTED"]
NotificationTypeLiteral = Literal["NEW_CLAIM", "FRAUD_FLAG", "DECISION_SENT"]
NotificationSeverityLiteral = Literal["info", "warning", "critical"]


class LoginRequest(BaseModel):
    """Credentials payload for ``POST /api/auth/login``."""

    email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    """Public user profile returned by auth endpoints."""

    user_id: str
    email: str
    full_name: str
    role: UserRoleLiteral
    linked_policy_number: str | None = None
    created_at: str | None = None


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ExecutionTraceItem(BaseModel):
    """Single node execution step in the LangGraph trace."""

    step: int
    node: str
    status: str
    latency_ms: int
    summary: str


class ClaimAnalysisResponse(BaseModel):
    """Core claim analysis state payload returned across claim endpoints."""

    session_id: str
    customer_user_id: str | None = None
    status: ClaimStatusLiteral
    extracted_claim: dict[str, Any] = Field(default_factory=dict)
    policy_details: dict[str, Any] | None = None
    rules_result: dict[str, Any] | None = None
    fraud_result: dict[str, Any] | None = None
    agent_recommendation: RecommendationLiteral
    reasoning: str
    execution_trace: list[ExecutionTraceItem] = Field(default_factory=list)


class ReEvaluateRequest(BaseModel):
    """Manager payload to override extracted fields and re-run adjudication."""

    field_overrides: dict[str, Any] = Field(default_factory=dict)
    adjuster_feedback: str = ""


class FinalizeRequest(BaseModel):
    """Manager HITL approval/rejection payload to finalize a claim."""

    human_decision: HumanDecisionLiteral
    reviewer_notes: str = ""


class NotificationResponse(BaseModel):
    """Notification item scoped by role and optional recipient user ID."""

    id: str
    recipient_role: UserRoleLiteral
    recipient_user_id: str | None = None
    session_id: str
    type: NotificationTypeLiteral
    severity: NotificationSeverityLiteral
    title: str
    message: str
    is_read: bool
    created_at: str | None = None


class MarkNotificationReadResponse(BaseModel):
    """Response after marking a notification as read."""

    id: str
    is_read: bool


class ClaimHistoryItem(BaseModel):
    """Serialized historical or active claim record."""

    claim_id: str
    session_id: str
    customer_user_id: str | None = None
    policy_number: str
    incident_date: str
    filing_date: str | None = None
    damage_type: str
    claimed_amount: float
    net_payable: float | None = None
    fraud_score: float | None = None
    risk_level: str | None = None
    agent_recommendation: str | None = None
    final_decision: str
    was_overridden: bool
    reviewer_notes: str | None = None
    resolved_at: str | None = None


class DashboardMetricsResponse(BaseModel):
    """Aggregate claim metrics for manager dashboards."""

    total_claims: int
    approved_claims: int
    rejected_claims: int
    pending_claims: int
    total_claimed_amount: float
    total_net_payable: float
    claims_by_risk_level: dict[str, int] = Field(default_factory=dict)
    claims_by_decision: dict[str, int] = Field(default_factory=dict)
