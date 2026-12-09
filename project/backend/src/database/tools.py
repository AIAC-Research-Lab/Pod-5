"""Async database lookup and persistence tools for Member 2.

Provides database-backed functions for:
- User lookup by email or UUID (excluding password hashes)
- Policy lookup with deserialized JSON fields and 12-month claim history count
- Deterministic exact and near-duplicate (±14 days) claim checking
- Atomic claim-decision and audit-log persistence in one transaction
"""

from __future__ import annotations

import math
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import (
    AuditLog,
    ClaimDecision,
    ClaimHistory,
    Notification,
    NotificationSeverity,
    NotificationType,
    Policy,
    User,
    UserRole,
)
from .session import get_session

_NEAR_DUPLICATE_WINDOW_DAYS = 14
_TWELVE_MONTH_DAYS = 365
_REQUIRED_CLAIM_FIELDS = (
    "session_id",
    "policy_number",
    "incident_date",
    "damage_type",
    "claimed_amount",
)
_REQUIRED_NOTIFICATION_FIELDS = (
    "recipient_role",
    "session_id",
    "type",
    "title",
    "message",
)


@asynccontextmanager
async def _resolve_session(
    session: AsyncSession | None,
) -> AsyncIterator[AsyncSession]:
    """Yield caller-provided *session* or open a managed session."""
    if session is not None:
        yield session
        return
    async with get_session() as managed_session:
        yield managed_session


def _serialize_user(user: User) -> dict[str, Any]:
    """Convert a ``User`` ORM row into a safe dictionary without password hashes."""
    return {
        "user_id": str(user.user_id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
        "linked_policy_number": user.linked_policy_number,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def _serialize_claim(claim: ClaimHistory) -> dict[str, Any]:
    """Convert a ``ClaimHistory`` ORM row into a JSON-friendly dictionary."""
    return {
        "claim_id": str(claim.claim_id),
        "session_id": claim.session_id,
        "customer_user_id": (
            str(claim.customer_user_id) if claim.customer_user_id is not None else None
        ),
        "policy_number": claim.policy_number,
        "incident_date": claim.incident_date.isoformat(),
        "filing_date": claim.filing_date.isoformat() if claim.filing_date else None,
        "damage_type": claim.damage_type,
        "claimed_amount": float(claim.claimed_amount),
        "net_payable": float(claim.net_payable) if claim.net_payable is not None else None,
        "fraud_score": claim.fraud_score,
        "risk_level": claim.risk_level,
        "agent_recommendation": claim.agent_recommendation,
        "final_decision": claim.final_decision.value,
        "was_overridden": claim.was_overridden,
        "reviewer_notes": claim.reviewer_notes,
        "resolved_at": claim.resolved_at.isoformat() if claim.resolved_at else None,
    }


def _serialize_notification(notification: Notification) -> dict[str, Any]:
    """Convert a ``Notification`` ORM row into a JSON-friendly dictionary."""
    return {
        "id": str(notification.id),
        "recipient_role": notification.recipient_role.value,
        "recipient_user_id": (
            str(notification.recipient_user_id)
            if notification.recipient_user_id is not None
            else None
        ),
        "session_id": notification.session_id,
        "type": notification.type.value,
        "severity": notification.severity.value,
        "title": notification.title,
        "message": notification.message,
        "is_read": notification.is_read,
        "created_at": (
            notification.created_at.isoformat() if notification.created_at else None
        ),
    }


def _parse_date(value: str | date, *, field_name: str) -> date:
    """Parse an ISO date string or ``date`` instance."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned:
            return date.fromisoformat(cleaned)
    raise ValueError(f"Invalid {field_name}: expected YYYY-MM-DD date string or date.")


def _parse_optional_datetime(
    value: str | datetime | None,
    *,
    field_name: str,
) -> datetime | None:
    """Parse an optional ISO datetime string or ``datetime`` instance."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = datetime.fromisoformat(cleaned)
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
    raise ValueError(f"Invalid {field_name}: expected ISO datetime string or datetime.")


def _parse_decimal(
    value: Decimal | int | float | str,
    *,
    field_name: str,
) -> Decimal:
    """Parse a non-negative monetary amount into a 2-decimal-place ``Decimal``."""
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    if not dec.is_finite() or dec < Decimal("0"):
        raise ValueError(f"{field_name} must be a finite non-negative amount.")
    return dec.quantize(Decimal("0.01"))


def _parse_optional_uuid(
    value: str | uuid.UUID | None,
    *,
    field_name: str,
) -> uuid.UUID | None:
    """Parse an optional UUID value from a string or ``uuid.UUID``."""
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        return uuid.UUID(cleaned)
    raise ValueError(f"Invalid {field_name}: expected UUID string or uuid.UUID.")


async def get_user_by_email(
    email: str,
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any] | None:
    """Look up a user by email address (case-insensitive) without password hash."""
    if not isinstance(email, str) or not email.strip():
        return None
    normalized_email = email.strip().lower()

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(
            select(User).where(func.lower(User.email) == normalized_email)
        )
        user = result.scalar_one_or_none()
        return _serialize_user(user) if user is not None else None


async def get_user_by_id(
    user_id: str | uuid.UUID,
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any] | None:
    """Look up a user by UUID without returning the password hash."""
    try:
        parsed_id = _parse_optional_uuid(user_id, field_name="user_id")
    except ValueError:
        return None
    if parsed_id is None:
        return None

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(
            select(User).where(User.user_id == parsed_id)
        )
        user = result.scalar_one_or_none()
        return _serialize_user(user) if user is not None else None


async def lookup_policy(
    policy_number: str,
    *,
    as_of: datetime | None = None,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Retrieve a policy record and its 12-month historical claim count.

    Date boundary for the 12-month count:
        Counts ``claim_history`` rows for ``policy_number`` whose ``filing_date``
        falls within ``[reference_time - 365 days, reference_time]``, where
        ``reference_time`` defaults to the current UTC timestamp.

    If ``policy_number`` does not exist, returns a structured dictionary with
    ``found=False`` and an explanatory ``error`` message rather than making any
    approval or rejection decision.
    """
    normalized_number = policy_number.strip() if isinstance(policy_number, str) else ""
    if not normalized_number:
        return {
            "found": False,
            "policy_number": normalized_number,
            "error": "Policy number must not be empty.",
            "historical_claims_last_12_months": 0,
        }

    reference_time = as_of or datetime.now(timezone.utc)
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)
    cutoff_time = reference_time - timedelta(days=_TWELVE_MONTH_DAYS)

    async with _resolve_session(session) as active_session:
        policy_result = await active_session.execute(
            select(Policy).where(Policy.policy_number == normalized_number)
        )
        policy = policy_result.scalar_one_or_none()
        if policy is None:
            return {
                "found": False,
                "policy_number": normalized_number,
                "error": f"Policy '{normalized_number}' was not found.",
                "historical_claims_last_12_months": 0,
            }

        count_result = await active_session.execute(
            select(func.count())
            .select_from(ClaimHistory)
            .where(
                ClaimHistory.policy_number == policy.policy_number,
                ClaimHistory.filing_date >= cutoff_time,
                ClaimHistory.filing_date <= reference_time,
            )
        )
        claim_count_12m = int(count_result.scalar_one())

        return {
            "found": True,
            "policy_number": policy.policy_number,
            "holder_name": policy.holder_name,
            "holder_email": policy.holder_email,
            "policy_type": policy.policy_type,
            "status": policy.status.value,
            "start_date": policy.start_date.isoformat(),
            "end_date": policy.end_date.isoformat(),
            "coverage_limit": float(policy.coverage_limit),
            "deductible": float(policy.deductible),
            "waiting_period_days": policy.waiting_period_days,
            "covered_damages": list(policy.covered_damages or []),
            "exclusions": list(policy.exclusions or []),
            "created_at": policy.created_at.isoformat() if policy.created_at else None,
            "historical_claims_last_12_months": claim_count_12m,
        }


async def check_duplicate_claims(
    policy_number: str,
    incident_date: str | date,
    damage_type: str,
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Check ``claim_history`` for exact and near-duplicate claims.

    Date boundary calculation:
        - ``target_date`` is parsed from ``incident_date`` (``YYYY-MM-DD`` or ``date``).
        - ``window_start = target_date - timedelta(days=14)`` (inclusive).
        - ``window_end = target_date + timedelta(days=14)`` (inclusive).
        - **Exact duplicates:** same ``policy_number``, same ``damage_type``
          (case-insensitive), and ``ClaimHistory.incident_date == target_date``.
        - **Near duplicates:** same ``policy_number``, same ``damage_type``
          (case-insensitive), and ``ClaimHistory.incident_date`` in
          ``[window_start, window_end]`` excluding ``target_date``
          (i.e. 1 to 14 days before or after ``target_date``).
    """
    normalized_policy = policy_number.strip()
    normalized_damage = damage_type.strip()
    if not normalized_policy:
        raise ValueError("policy_number is required.")
    if not normalized_damage:
        raise ValueError("damage_type is required.")

    target_date = _parse_date(incident_date, field_name="incident_date")
    window_start = target_date - timedelta(days=_NEAR_DUPLICATE_WINDOW_DAYS)
    window_end = target_date + timedelta(days=_NEAR_DUPLICATE_WINDOW_DAYS)

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(
            select(ClaimHistory)
            .where(
                ClaimHistory.policy_number == normalized_policy,
                func.lower(ClaimHistory.damage_type) == normalized_damage.lower(),
                ClaimHistory.incident_date >= window_start,
                ClaimHistory.incident_date <= window_end,
            )
            .order_by(
                ClaimHistory.incident_date.asc(),
                ClaimHistory.filing_date.asc(),
            )
        )
        matches = list(result.scalars())

    exact_duplicates = [
        _serialize_claim(claim)
        for claim in matches
        if claim.incident_date == target_date
    ]
    near_duplicates = [
        _serialize_claim(claim)
        for claim in matches
        if claim.incident_date != target_date
    ]

    return {
        "policy_number": normalized_policy,
        "incident_date": target_date.isoformat(),
        "damage_type": normalized_damage,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "has_exact_duplicate": len(exact_duplicates) > 0,
        "has_near_duplicate": len(near_duplicates) > 0,
        "exact_duplicate_count": len(exact_duplicates),
        "near_duplicate_count": len(near_duplicates),
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
    }


def _validate_and_build_claim(claim_record: dict[str, Any]) -> ClaimHistory:
    """Validate *claim_record* and return an unsaved ``ClaimHistory`` instance."""
    if not isinstance(claim_record, dict):
        raise ValueError("claim_record must be a dictionary.")

    missing = [
        field
        for field in _REQUIRED_CLAIM_FIELDS
        if field not in claim_record or claim_record[field] is None
    ]
    if missing:
        raise ValueError(f"Missing required claim_record fields: {', '.join(missing)}")

    session_id = str(claim_record["session_id"]).strip()
    policy_number = str(claim_record["policy_number"]).strip()
    damage_type = str(claim_record["damage_type"]).strip()
    if not session_id:
        raise ValueError("session_id must not be empty.")
    if not policy_number:
        raise ValueError("policy_number must not be empty.")
    if not damage_type:
        raise ValueError("damage_type must not be empty.")

    claim_id = (
        _parse_optional_uuid(claim_record.get("claim_id"), field_name="claim_id")
        or uuid.uuid4()
    )
    customer_user_id = _parse_optional_uuid(
        claim_record.get("customer_user_id"),
        field_name="customer_user_id",
    )
    incident_date = _parse_date(
        claim_record["incident_date"],
        field_name="incident_date",
    )
    filing_date = _parse_optional_datetime(
        claim_record.get("filing_date"),
        field_name="filing_date",
    )
    resolved_at = _parse_optional_datetime(
        claim_record.get("resolved_at"),
        field_name="resolved_at",
    )
    claimed_amount = _parse_decimal(
        claim_record["claimed_amount"],
        field_name="claimed_amount",
    )
    net_payable = (
        _parse_decimal(claim_record["net_payable"], field_name="net_payable")
        if claim_record.get("net_payable") is not None
        else None
    )

    raw_decision = claim_record.get("final_decision", ClaimDecision.PENDING)
    final_decision = (
        raw_decision
        if isinstance(raw_decision, ClaimDecision)
        else ClaimDecision(str(raw_decision).strip().upper())
    )

    raw_fraud_score = claim_record.get("fraud_score")
    if raw_fraud_score is None:
        fraud_score = None
    elif isinstance(raw_fraud_score, bool):
        raise ValueError("fraud_score must be a finite number, not a boolean.")
    else:
        try:
            fraud_score = float(raw_fraud_score)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid fraud_score: {raw_fraud_score!r}") from exc
        if not math.isfinite(fraud_score):
            raise ValueError("fraud_score must be a finite number.")

    claim_kwargs: dict[str, Any] = {
        "claim_id": claim_id,
        "session_id": session_id,
        "customer_user_id": customer_user_id,
        "policy_number": policy_number,
        "incident_date": incident_date,
        "damage_type": damage_type,
        "claimed_amount": claimed_amount,
        "net_payable": net_payable,
        "fraud_score": fraud_score,
        "risk_level": claim_record.get("risk_level"),
        "agent_recommendation": claim_record.get("agent_recommendation"),
        "final_decision": final_decision,
        "was_overridden": bool(claim_record.get("was_overridden", False)),
        "reviewer_notes": claim_record.get("reviewer_notes"),
        "resolved_at": resolved_at,
    }
    if filing_date is not None:
        claim_kwargs["filing_date"] = filing_date

    return ClaimHistory(**claim_kwargs)


async def save_claim_decision(
    claim_record: dict[str, Any],
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Atomically persist a claim decision and its corresponding audit-log event.

    Both the ``claim_history`` row and the ``audit_logs`` row are flushed and
    committed in a single database transaction. If either insert fails, the
    transaction is rolled back so neither row is persisted.
    """
    claim = _validate_and_build_claim(claim_record)
    raw_event_type = claim_record.get("audit_event_type")
    if raw_event_type is not None:
        event_type = str(raw_event_type).strip()
        if not event_type:
            raise ValueError("audit_event_type must not be empty or whitespace-only.")
    else:
        event_type = f"CLAIM_DECISION_{claim.final_decision.value}"

    async with _resolve_session(session) as active_session:
        try:
            active_session.add(claim)
            await active_session.flush()

            audit_payload = {
                "claim_id": str(claim.claim_id),
                "session_id": claim.session_id,
                "policy_number": claim.policy_number,
                "customer_user_id": (
                    str(claim.customer_user_id)
                    if claim.customer_user_id is not None
                    else None
                ),
                "incident_date": claim.incident_date.isoformat(),
                "damage_type": claim.damage_type,
                "claimed_amount": float(claim.claimed_amount),
                "net_payable": (
                    float(claim.net_payable) if claim.net_payable is not None else None
                ),
                "fraud_score": claim.fraud_score,
                "risk_level": claim.risk_level,
                "agent_recommendation": claim.agent_recommendation,
                "final_decision": claim.final_decision.value,
                "was_overridden": claim.was_overridden,
                "reviewer_notes": claim.reviewer_notes,
            }
            audit_entry = AuditLog(
                session_id=claim.session_id,
                event_type=event_type,
                payload_json=audit_payload,
            )
            active_session.add(audit_entry)
            await active_session.flush()
            await active_session.commit()

            saved = _serialize_claim(claim)
            saved["audit_log_id"] = str(audit_entry.id)
            return saved
        except Exception:
            await active_session.rollback()
            raise


def _parse_user_role(value: str | UserRole) -> UserRole:
    """Parse and validate a ``UserRole`` enum value."""
    if isinstance(value, UserRole):
        return value
    if isinstance(value, str) and value.strip():
        return UserRole(value.strip().upper())
    raise ValueError(f"Invalid recipient_role: {value!r}")


def _parse_notification_type(value: str | NotificationType) -> NotificationType:
    """Parse and validate a ``NotificationType`` enum value."""
    if isinstance(value, NotificationType):
        return value
    if isinstance(value, str) and value.strip():
        return NotificationType(value.strip().upper())
    raise ValueError(f"Invalid notification type: {value!r}")


def _parse_notification_severity(
    value: str | NotificationSeverity | None,
) -> NotificationSeverity:
    """Parse and validate a ``NotificationSeverity`` enum value."""
    if value is None:
        return NotificationSeverity.INFO
    if isinstance(value, NotificationSeverity):
        return value
    if isinstance(value, str) and value.strip():
        return NotificationSeverity(value.strip().lower())
    raise ValueError(f"Invalid notification severity: {value!r}")


async def create_notification(
    notification: dict[str, Any],
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Validate and persist a notification record in ``notifications``."""
    if not isinstance(notification, dict):
        raise ValueError("notification must be a dictionary.")

    missing = [
        field
        for field in _REQUIRED_NOTIFICATION_FIELDS
        if field not in notification or notification[field] is None
    ]
    if missing:
        raise ValueError(f"Missing required notification fields: {', '.join(missing)}")

    session_id = str(notification["session_id"]).strip()
    title = str(notification["title"]).strip()
    message = str(notification["message"]).strip()
    if not session_id:
        raise ValueError("session_id must not be empty.")
    if not title:
        raise ValueError("title must not be empty.")
    if not message:
        raise ValueError("message must not be empty.")

    notification_id = (
        _parse_optional_uuid(notification.get("id"), field_name="id") or uuid.uuid4()
    )
    recipient_role = _parse_user_role(notification["recipient_role"])
    recipient_user_id = _parse_optional_uuid(
        notification.get("recipient_user_id"),
        field_name="recipient_user_id",
    )
    notif_type = _parse_notification_type(notification["type"])
    severity = _parse_notification_severity(notification.get("severity"))
    created_at = _parse_optional_datetime(
        notification.get("created_at"),
        field_name="created_at",
    )

    notif_kwargs: dict[str, Any] = {
        "id": notification_id,
        "recipient_role": recipient_role,
        "recipient_user_id": recipient_user_id,
        "session_id": session_id,
        "type": notif_type,
        "severity": severity,
        "title": title,
        "message": message,
        "is_read": bool(notification.get("is_read", False)),
    }
    if created_at is not None:
        notif_kwargs["created_at"] = created_at

    record = Notification(**notif_kwargs)

    async with _resolve_session(session) as active_session:
        try:
            active_session.add(record)
            await active_session.flush()
            await active_session.commit()
            return _serialize_notification(record)
        except Exception:
            await active_session.rollback()
            raise


async def get_notifications(
    role: str | UserRole,
    user_id: str | uuid.UUID | None = None,
    unread_only: bool = False,
    *,
    session: AsyncSession | None = None,
) -> list[dict[str, Any]]:
    """Retrieve notifications filtered by role, optional user_id, and unread status."""
    parsed_role = _parse_user_role(role)
    parsed_user_id = (
        _parse_optional_uuid(user_id, field_name="user_id")
        if user_id is not None
        else None
    )

    stmt = select(Notification).where(Notification.recipient_role == parsed_role)
    if parsed_user_id is not None:
        stmt = stmt.where(Notification.recipient_user_id == parsed_user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))

    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc())

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(stmt)
        return [_serialize_notification(row) for row in result.scalars()]


async def mark_notification_read(
    notification_id: str | uuid.UUID,
    *,
    session: AsyncSession | None = None,
) -> bool:
    """Mark a notification as read by ID. Return False if not found."""
    try:
        parsed_id = _parse_optional_uuid(
            notification_id,
            field_name="notification_id",
        )
    except ValueError:
        return False
    if parsed_id is None:
        return False

    async with _resolve_session(session) as active_session:
        try:
            result = await active_session.execute(
                select(Notification).where(Notification.id == parsed_id)
            )
            record = result.scalar_one_or_none()
            if record is None:
                return False
            record.is_read = True
            await active_session.commit()
            return True
        except Exception:
            await active_session.rollback()
            raise


async def get_customer_claims(
    user_id: str | uuid.UUID,
    *,
    session: AsyncSession | None = None,
) -> list[dict[str, Any]]:
    """Return all claims for *user_id*, ordered newest-first by filing date."""
    parsed_user_id = _parse_optional_uuid(user_id, field_name="user_id")
    if parsed_user_id is None:
        raise ValueError("user_id is required.")

    stmt = (
        select(ClaimHistory)
        .where(ClaimHistory.customer_user_id == parsed_user_id)
        .order_by(ClaimHistory.filing_date.desc(), ClaimHistory.claim_id.desc())
    )

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(stmt)
        return [_serialize_claim(row) for row in result.scalars()]


async def get_recent_claims(
    limit: int = 20,
    *,
    session: AsyncSession | None = None,
) -> list[dict[str, Any]]:
    """Return up to *limit* most recent claims ordered newest-first."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive integer.")

    stmt = (
        select(ClaimHistory)
        .order_by(ClaimHistory.filing_date.desc(), ClaimHistory.claim_id.desc())
        .limit(limit)
    )

    async with _resolve_session(session) as active_session:
        result = await active_session.execute(stmt)
        return [_serialize_claim(row) for row in result.scalars()]


async def get_dashboard_metrics(
    *,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Compute database-derived aggregate claim metrics for dashboards.

    Metrics returned:
    - ``total_claims``: total row count in ``claim_history`` (0 when empty).
    - ``approved_claims``: count where ``final_decision == APPROVED``.
    - ``rejected_claims``: count where ``final_decision == REJECTED``.
    - ``pending_claims``: count where ``final_decision == PENDING``.
    - ``total_claimed_amount``: ``COALESCE(SUM(claimed_amount), 0)`` as ``float``.
    - ``total_net_payable``: ``COALESCE(SUM(net_payable), 0)`` as ``float`` (NULLs ignored).
    - ``claims_by_risk_level``: ``{risk_level: count}`` (NULL mapped to ``"UNSPECIFIED"``).
    - ``claims_by_decision``: ``{final_decision: count}`` (empty dict when no claims exist).
    """
    totals_stmt = select(
        func.count(ClaimHistory.claim_id).label("total_claims"),
        func.coalesce(
            func.sum(
                case((ClaimHistory.final_decision == ClaimDecision.APPROVED, 1), else_=0)
            ),
            0,
        ).label("approved_claims"),
        func.coalesce(
            func.sum(
                case((ClaimHistory.final_decision == ClaimDecision.REJECTED, 1), else_=0)
            ),
            0,
        ).label("rejected_claims"),
        func.coalesce(
            func.sum(
                case((ClaimHistory.final_decision == ClaimDecision.PENDING, 1), else_=0)
            ),
            0,
        ).label("pending_claims"),
        func.coalesce(func.sum(ClaimHistory.claimed_amount), 0).label(
            "total_claimed_amount"
        ),
        func.coalesce(func.sum(ClaimHistory.net_payable), 0).label(
            "total_net_payable"
        ),
    )

    risk_stmt = select(
        ClaimHistory.risk_level,
        func.count(ClaimHistory.claim_id),
    ).group_by(ClaimHistory.risk_level)

    decision_stmt = select(
        ClaimHistory.final_decision,
        func.count(ClaimHistory.claim_id),
    ).group_by(ClaimHistory.final_decision)

    async with _resolve_session(session) as active_session:
        totals_row = (await active_session.execute(totals_stmt)).one()
        risk_rows = (await active_session.execute(risk_stmt)).all()
        decision_rows = (await active_session.execute(decision_stmt)).all()

    claims_by_risk_level = {
        (risk_level if risk_level is not None else "UNSPECIFIED"): int(count)
        for risk_level, count in risk_rows
    }
    claims_by_decision = {
        (decision.value if isinstance(decision, ClaimDecision) else str(decision)): int(
            count
        )
        for decision, count in decision_rows
    }

    return {
        "total_claims": int(totals_row.total_claims),
        "approved_claims": int(totals_row.approved_claims),
        "rejected_claims": int(totals_row.rejected_claims),
        "pending_claims": int(totals_row.pending_claims),
        "total_claimed_amount": float(totals_row.total_claimed_amount),
        "total_net_payable": float(totals_row.total_net_payable),
        "claims_by_risk_level": claims_by_risk_level,
        "claims_by_decision": claims_by_decision,
    }
