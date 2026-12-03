"""SQLAlchemy 2.0 declarative models for the Insurance Claim Processing Agent.

Defines the shared ``Base`` metadata and the five core tables:
- ``users`` (``User``)
- ``policies`` (``Policy``)
- ``claim_history`` (``ClaimHistory``)
- ``notifications`` (``Notification``)
- ``audit_logs`` (``AuditLog``, append-only records)

All column types, enums, UUID primary keys, JSON fields, and indexes are
configured for compatibility with both SQLite (``aiosqlite``) and PostgreSQL
(``asyncpg``).
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _enum_type(enum_cls: type[enum.Enum], *, name: str) -> SAEnum:
    """Create a cross-database SQLAlchemy Enum persisting string values."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        values_callable=lambda cls: [member.value for member in cls],
    )


class Base(DeclarativeBase):
    """Shared SQLAlchemy 2.0 declarative base for all database models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UserRole(str, enum.Enum):
    """Supported user and notification recipient roles."""

    CUSTOMER = "CUSTOMER"
    MANAGER = "MANAGER"


class PolicyStatus(str, enum.Enum):
    """Lifecycle status of an insurance policy."""

    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    SUSPENDED = "SUSPENDED"


class ClaimDecision(str, enum.Enum):
    """Final adjudication decision for a claim."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"


class NotificationType(str, enum.Enum):
    """Supported notification event types."""

    NEW_CLAIM = "NEW_CLAIM"
    FRAUD_FLAG = "FRAUD_FLAG"
    DECISION_SENT = "DECISION_SENT"


class NotificationSeverity(str, enum.Enum):
    """Severity level for user notifications."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Policy(Base):
    """Insurance policy master record."""

    __tablename__ = "policies"

    policy_number: Mapped[str] = mapped_column(String(64), primary_key=True)
    holder_name: Mapped[str] = mapped_column(String(255), nullable=False)
    holder_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    policy_type: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[PolicyStatus] = mapped_column(
        _enum_type(PolicyStatus, name="policy_status"),
        nullable=False,
        default=PolicyStatus.ACTIVE,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    coverage_limit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    deductible: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    waiting_period_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    covered_damages: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    exclusions: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )


class User(Base):
    """Registered customer or claims manager user."""

    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        _enum_type(UserRole, name="user_role"),
        nullable=False,
        default=UserRole.CUSTOMER,
    )
    linked_policy_number: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("policies.policy_number", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )


class ClaimHistory(Base):
    """Historical and active insurance claim records."""

    __tablename__ = "claim_history"
    __table_args__ = (
        Index(
            "ix_claim_history_policy_number_incident_date",
            "policy_number",
            "incident_date",
        ),
    )

    claim_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    session_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    customer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_number: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("policies.policy_number", ondelete="RESTRICT"),
        nullable=False,
    )
    incident_date: Mapped[date] = mapped_column(Date, nullable=False)
    filing_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    damage_type: Mapped[str] = mapped_column(String(100), nullable=False)
    claimed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    net_payable: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    fraud_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    agent_recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_decision: Mapped[ClaimDecision] = mapped_column(
        _enum_type(ClaimDecision, name="claim_decision"),
        nullable=False,
        default=ClaimDecision.PENDING,
    )
    was_overridden: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class Notification(Base):
    """Customer and manager notifications linked to claim sessions."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_recipient_role_is_read",
            "recipient_role",
            "is_read",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    recipient_role: Mapped[UserRole] = mapped_column(
        _enum_type(UserRole, name="notification_recipient_role"),
        nullable=False,
    )
    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    session_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    type: Mapped[NotificationType] = mapped_column(
        _enum_type(NotificationType, name="notification_type"),
        nullable=False,
    )
    severity: Mapped[NotificationSeverity] = mapped_column(
        _enum_type(NotificationSeverity, name="notification_severity"),
        nullable=False,
        default=NotificationSeverity.INFO,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )


class AuditLog(Base):
    """Audit trail event record (append-only by design; not DB-enforced here)."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    session_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        index=True,
    )
