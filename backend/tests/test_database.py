"""Isolated in-memory SQLite tests for Member 2 database seeding."""

from __future__ import annotations

import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

# Ensure backend/ is importable whether pytest runs from repo root or backend/.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from src.database import (  # noqa: E402
    AuditLog,
    Base,
    ClaimDecision,
    ClaimHistory,
    Policy,
    PolicyStatus,
    User,
    UserRole,
    check_duplicate_claims,
    create_async_db_engine,
    create_session_factory,
    create_notification,
    dispose_engine,
    get_customer_claims,
    get_dashboard_metrics,
    get_db,
    get_engine,
    get_notifications,
    get_recent_claims,
    get_session,
    get_user_by_email,
    get_user_by_id,
    lookup_policy,
    mark_notification_read,
    save_claim_decision,
)
from src.database.seed import (  # noqa: E402
    _DEFAULT_CUSTOMER_PASSWORD,
    _DEFAULT_MANAGER_PASSWORD,
    seed_database,
    verify_password,
)


@pytest_asyncio.fixture
async def async_engine() -> AsyncEngine:
    """Create an isolated in-memory SQLite engine with schema and FK checks."""
    engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(async_engine: AsyncEngine) -> AsyncSession:
    """Yield an async session bound to the isolated in-memory engine."""
    factory = create_session_factory(async_engine)
    async with get_session(factory) as session:
        yield session


@pytest.mark.asyncio
async def test_first_seed_creates_expected_records(db_session: AsyncSession) -> None:
    """First seed execution inserts all expected policies, users, and claims."""
    summary = await seed_database(db_session)

    assert summary.policies_inserted >= 20
    assert summary.policies_existing == 0
    assert summary.users_inserted >= 2
    assert summary.users_existing == 0
    assert summary.claims_inserted >= 15
    assert summary.claims_existing == 0

    policy_count = (await db_session.execute(select(func.count()).select_from(Policy))).scalar_one()
    user_count = (await db_session.execute(select(func.count()).select_from(User))).scalar_one()
    claim_count = (
        await db_session.execute(select(func.count()).select_from(ClaimHistory))
    ).scalar_one()

    assert policy_count == summary.policies_inserted
    assert user_count == summary.users_inserted
    assert claim_count == summary.claims_inserted


@pytest.mark.asyncio
async def test_second_seed_is_idempotent_and_preserves_existing_records(
    db_session: AsyncSession,
) -> None:
    """Running seed twice does not duplicate rows or overwrite existing records."""
    first = await seed_database(db_session)

    # Simulate an existing custom change on a seeded user/claim that must not be overwritten.
    customer = (
        await db_session.execute(
            select(User).where(User.email == "customer@insureai.dev")
        )
    ).scalar_one()
    customer.full_name = "Custom Name Preserved"
    await db_session.commit()

    second = await seed_database(db_session)

    assert second.policies_inserted == 0
    assert second.policies_existing == first.policies_inserted
    assert second.users_inserted == 0
    assert second.users_existing == first.users_inserted
    assert second.claims_inserted == 0
    assert second.claims_existing == first.claims_inserted

    refreshed_customer = (
        await db_session.execute(
            select(User).where(User.email == "customer@insureai.dev")
        )
    ).scalar_one()
    assert refreshed_customer.full_name == "Custom Name Preserved"


@pytest.mark.asyncio
async def test_manager_profile_role_and_hashed_password(
    db_session: AsyncSession,
) -> None:
    """Manager profile exists with MANAGER role and a securely hashed password."""
    await seed_database(db_session)

    manager = (
        await db_session.execute(
            select(User).where(User.email == "manager@insureai.dev")
        )
    ).scalar_one()

    assert manager.role == UserRole.MANAGER
    assert manager.linked_policy_number is None
    assert manager.password_hash != _DEFAULT_MANAGER_PASSWORD
    assert manager.password_hash.startswith("pbkdf2_sha256$")
    assert verify_password(_DEFAULT_MANAGER_PASSWORD, manager.password_hash)


@pytest.mark.asyncio
async def test_customer_profile_role_linked_active_policy_and_hashed_password(
    db_session: AsyncSession,
) -> None:
    """Customer profile exists with CUSTOMER role, hashed password, and active policy."""
    await seed_database(db_session)

    customer = (
        await db_session.execute(
            select(User).where(User.email == "customer@insureai.dev")
        )
    ).scalar_one()

    assert customer.role == UserRole.CUSTOMER
    assert customer.linked_policy_number is not None
    assert customer.password_hash != _DEFAULT_CUSTOMER_PASSWORD
    assert customer.password_hash.startswith("pbkdf2_sha256$")
    assert verify_password(_DEFAULT_CUSTOMER_PASSWORD, customer.password_hash)

    linked_policy = (
        await db_session.execute(
            select(Policy).where(Policy.policy_number == customer.linked_policy_number)
        )
    ).scalar_one()
    assert linked_policy.status == PolicyStatus.ACTIVE


@pytest.mark.asyncio
async def test_policies_cover_required_count_and_scenarios(
    db_session: AsyncSession,
) -> None:
    """At least 20 policies are seeded across statuses, deductibles, and waiting periods."""
    await seed_database(db_session)

    policies = list((await db_session.execute(select(Policy))).scalars())
    assert len(policies) >= 20

    statuses = {p.status for p in policies}
    assert statuses == {
        PolicyStatus.ACTIVE,
        PolicyStatus.EXPIRED,
        PolicyStatus.CANCELLED,
        PolicyStatus.SUSPENDED,
    }
    assert any(p.waiting_period_days >= 30 for p in policies)
    assert any(p.deductible >= Decimal("5000.00") for p in policies)
    assert len({p.policy_type for p in policies}) >= 5
    assert all(isinstance(p.covered_damages, list) and p.covered_damages for p in policies)
    assert all(isinstance(p.exclusions, list) and p.exclusions for p in policies)


@pytest.mark.asyncio
async def test_claims_cover_scenarios_fks_and_duplicate_patterns(
    db_session: AsyncSession,
) -> None:
    """At least 15 claims exist with valid FKs, overrides, exact and near duplicates."""
    await seed_database(db_session)

    claims = list((await db_session.execute(select(ClaimHistory))).scalars())
    assert len(claims) >= 15

    # Decisions, overrides, risk levels, amounts
    assert {c.final_decision for c in claims} == {
        ClaimDecision.APPROVED,
        ClaimDecision.REJECTED,
        ClaimDecision.PENDING,
    }
    assert any(c.was_overridden for c in claims)
    assert {"LOW", "MEDIUM", "HIGH", "CRITICAL"}.issubset(
        {c.risk_level for c in claims if c.risk_level}
    )
    assert any(c.net_payable is not None and c.net_payable > Decimal("0.00") for c in claims)
    assert any(c.net_payable is None for c in claims)

    # Foreign key validity
    policy_numbers = set((await db_session.execute(select(Policy.policy_number))).scalars())
    user_ids = set((await db_session.execute(select(User.user_id))).scalars())
    for claim in claims:
        assert claim.policy_number in policy_numbers
        if claim.customer_user_id is not None:
            assert claim.customer_user_id in user_ids

    # Exact duplicate claims: identical (policy_number, incident_date, damage_type, claimed_amount)
    fingerprints: dict[tuple, int] = {}
    for claim in claims:
        key = (
            claim.policy_number,
            claim.incident_date,
            claim.damage_type,
            claim.claimed_amount,
        )
        fingerprints[key] = fingerprints.get(key, 0) + 1
    assert any(count >= 2 for count in fingerprints.values())

    # Near-duplicate claims within 14 days (same policy, distinct dates 1..14 days apart)
    claims_by_policy: dict[str, list[ClaimHistory]] = {}
    for claim in claims:
        claims_by_policy.setdefault(claim.policy_number, []).append(claim)

    found_near_duplicate = False
    for policy_claims in claims_by_policy.values():
        sorted_claims = sorted(policy_claims, key=lambda c: c.incident_date)
        for idx in range(len(sorted_claims) - 1):
            delta_days = (
                sorted_claims[idx + 1].incident_date - sorted_claims[idx].incident_date
            ).days
            if 1 <= delta_days <= 14:
                found_near_duplicate = True
                break
    assert found_near_duplicate


@pytest.mark.asyncio
async def test_failed_seed_transaction_rolls_back(
    async_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If seeding fails mid-transaction, no partial policies, users, or claims remain."""
    factory = create_session_factory(async_engine)

    def _broken_claims():
        raise RuntimeError("Simulated failure after inserting policies and users")

    monkeypatch.setattr("src.database.seed._build_claim_definitions", _broken_claims)

    with pytest.raises(RuntimeError, match="Simulated failure"):
        async with get_session(factory) as session:
            await seed_database(session)

    async with get_session(factory) as verify_session:
        policy_count = (
            await verify_session.execute(select(func.count()).select_from(Policy))
        ).scalar_one()
        user_count = (
            await verify_session.execute(select(func.count()).select_from(User))
        ).scalar_one()
        claim_count = (
            await verify_session.execute(select(func.count()).select_from(ClaimHistory))
        ).scalar_one()

    assert policy_count == 0
    assert user_count == 0
    assert claim_count == 0


@pytest.mark.asyncio
async def test_seed_requires_initialized_schema() -> None:
    """Seed refuses to run on an unmigrated database instead of calling create_all."""
    empty_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    factory = create_session_factory(empty_engine)
    try:
        with pytest.raises(RuntimeError, match="Run Alembic migrations first"):
            async with get_session(factory) as session:
                await seed_database(session)
    finally:
        await empty_engine.dispose()


# ---------------------------------------------------------------------------
# Phase 6: Async Database Policy & Claim-History Tool Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_user_by_email_returns_safe_dict(db_session: AsyncSession) -> None:
    """User lookup by email returns expected fields and excludes password_hash."""
    await seed_database(db_session)

    user = await get_user_by_email("  CUSTOMER@InsureAI.dev ", session=db_session)

    assert user is not None
    assert user["email"] == "customer@insureai.dev"
    assert user["role"] == "CUSTOMER"
    assert user["linked_policy_number"] == "POL-AUTO-1001"
    assert "password_hash" not in user
    assert uuid.UUID(user["user_id"])


@pytest.mark.asyncio
async def test_get_user_by_id_returns_safe_dict(db_session: AsyncSession) -> None:
    """User lookup by UUID returns expected fields and excludes password_hash."""
    await seed_database(db_session)
    by_email = await get_user_by_email("manager@insureai.dev", session=db_session)
    assert by_email is not None

    by_id = await get_user_by_id(by_email["user_id"], session=db_session)

    assert by_id is not None
    assert by_id["user_id"] == by_email["user_id"]
    assert by_id["email"] == "manager@insureai.dev"
    assert by_id["role"] == "MANAGER"
    assert "password_hash" not in by_id


@pytest.mark.asyncio
async def test_missing_user_returns_none(db_session: AsyncSession) -> None:
    """Missing email, missing UUID, and malformed UUID all return None."""
    await seed_database(db_session)

    assert await get_user_by_email("nobody@example.com", session=db_session) is None
    assert await get_user_by_id(str(uuid.uuid4()), session=db_session) is None
    assert await get_user_by_id("not-a-valid-uuid", session=db_session) is None


@pytest.mark.asyncio
async def test_lookup_policy_returns_complete_record_and_handles_missing(
    db_session: AsyncSession,
) -> None:
    """Policy lookup deserializes JSON fields and handles nonexistent policies clearly."""
    await seed_database(db_session)

    found = await lookup_policy("POL-AUTO-1001", session=db_session)
    assert found["found"] is True
    assert found["policy_number"] == "POL-AUTO-1001"
    assert found["status"] == "ACTIVE"
    assert found["coverage_limit"] == 75000.0
    assert found["deductible"] == 500.0
    assert found["waiting_period_days"] == 14
    assert isinstance(found["covered_damages"], list)
    assert "collision" in found["covered_damages"]
    assert isinstance(found["exclusions"], list)
    assert "racing" in found["exclusions"]

    missing = await lookup_policy("POL-DOES-NOT-EXIST", session=db_session)
    assert missing["found"] is False
    assert missing["policy_number"] == "POL-DOES-NOT-EXIST"
    assert "not found" in missing["error"].lower()
    assert missing["historical_claims_last_12_months"] == 0


@pytest.mark.asyncio
async def test_lookup_policy_12_month_historical_claim_count(
    db_session: AsyncSession,
) -> None:
    """12-month claim count includes claims within 365 days and excludes older ones."""
    reference = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
    policy = Policy(
        policy_number="POL-12M-TEST",
        holder_name="Window Tester",
        holder_email="window@example.com",
        policy_type="AUTO",
        status=PolicyStatus.ACTIVE,
        start_date=date(2024, 1, 1),
        end_date=date(2027, 1, 1),
        coverage_limit=Decimal("50000.00"),
        deductible=Decimal("500.00"),
        waiting_period_days=0,
        covered_damages=["collision"],
        exclusions=["racing"],
    )
    db_session.add(policy)
    await db_session.flush()

    db_session.add_all(
        [
            ClaimHistory(
                session_id="12m-old",
                policy_number="POL-12M-TEST",
                incident_date=date(2025, 11, 20),
                filing_date=reference - timedelta(days=366),
                damage_type="collision",
                claimed_amount=Decimal("1000.00"),
            ),
            ClaimHistory(
                session_id="12m-boundary",
                policy_number="POL-12M-TEST",
                incident_date=date(2025, 12, 3),
                filing_date=reference - timedelta(days=365),
                damage_type="collision",
                claimed_amount=Decimal("1200.00"),
            ),
            ClaimHistory(
                session_id="12m-recent",
                policy_number="POL-12M-TEST",
                incident_date=date(2026, 10, 1),
                filing_date=reference - timedelta(days=30),
                damage_type="collision",
                claimed_amount=Decimal("1500.00"),
            ),
        ]
    )
    await db_session.commit()

    result = await lookup_policy("POL-12M-TEST", as_of=reference, session=db_session)
    assert result["found"] is True
    assert result["historical_claims_last_12_months"] == 2


@pytest.mark.asyncio
async def test_check_duplicate_claims_exact_and_boundaries(
    db_session: AsyncSession,
) -> None:
    """Exact duplicates and ±14 day boundaries are detected while ±15 days are excluded."""
    policy = Policy(
        policy_number="POL-DUP-TEST",
        holder_name="Dup Tester",
        holder_email="dup@example.com",
        policy_type="AUTO",
        status=PolicyStatus.ACTIVE,
        start_date=date(2025, 1, 1),
        end_date=date(2027, 1, 1),
        coverage_limit=Decimal("50000.00"),
        deductible=Decimal("500.00"),
        waiting_period_days=0,
        covered_damages=["collision", "theft"],
        exclusions=[],
    )
    other_policy = Policy(
        policy_number="POL-OTHER-TEST",
        holder_name="Other Tester",
        holder_email="other@example.com",
        policy_type="AUTO",
        status=PolicyStatus.ACTIVE,
        start_date=date(2025, 1, 1),
        end_date=date(2027, 1, 1),
        coverage_limit=Decimal("50000.00"),
        deductible=Decimal("500.00"),
        waiting_period_days=0,
        covered_damages=["collision"],
        exclusions=[],
    )
    db_session.add_all([policy, other_policy])
    await db_session.flush()

    target = date(2026, 6, 15)
    db_session.add_all(
        [
            # Exact duplicate
            ClaimHistory(
                session_id="dup-exact",
                policy_number="POL-DUP-TEST",
                incident_date=target,
                damage_type="collision",
                claimed_amount=Decimal("2000.00"),
            ),
            # Near duplicate at -14 day boundary (included)
            ClaimHistory(
                session_id="dup-minus-14",
                policy_number="POL-DUP-TEST",
                incident_date=target - timedelta(days=14),
                damage_type="Collision",
                claimed_amount=Decimal("2100.00"),
            ),
            # Near duplicate at +14 day boundary (included)
            ClaimHistory(
                session_id="dup-plus-14",
                policy_number="POL-DUP-TEST",
                incident_date=target + timedelta(days=14),
                damage_type="collision",
                claimed_amount=Decimal("2200.00"),
            ),
            # Outside window at -15 days (excluded)
            ClaimHistory(
                session_id="dup-minus-15",
                policy_number="POL-DUP-TEST",
                incident_date=target - timedelta(days=15),
                damage_type="collision",
                claimed_amount=Decimal("2300.00"),
            ),
            # Outside window at +15 days (excluded)
            ClaimHistory(
                session_id="dup-plus-15",
                policy_number="POL-DUP-TEST",
                incident_date=target + timedelta(days=15),
                damage_type="collision",
                claimed_amount=Decimal("2400.00"),
            ),
            # Different damage type on same date/policy (excluded)
            ClaimHistory(
                session_id="dup-diff-damage",
                policy_number="POL-DUP-TEST",
                incident_date=target,
                damage_type="theft",
                claimed_amount=Decimal("5000.00"),
            ),
            # Different policy on same date/damage (excluded)
            ClaimHistory(
                session_id="dup-diff-policy",
                policy_number="POL-OTHER-TEST",
                incident_date=target,
                damage_type="collision",
                claimed_amount=Decimal("3000.00"),
            ),
        ]
    )
    await db_session.commit()

    res = await check_duplicate_claims(
        "POL-DUP-TEST",
        target.isoformat(),
        "collision",
        session=db_session,
    )
    assert res["has_exact_duplicate"] is True
    assert res["exact_duplicate_count"] == 1
    assert res["exact_duplicates"][0]["session_id"] == "dup-exact"

    assert res["has_near_duplicate"] is True
    assert res["near_duplicate_count"] == 2
    assert {c["session_id"] for c in res["near_duplicates"]} == {
        "dup-minus-14",
        "dup-plus-14",
    }

    # Verify clean negative case for unrelated damage type
    clean = await check_duplicate_claims(
        "POL-OTHER-TEST",
        target.isoformat(),
        "theft",
        session=db_session,
    )
    assert clean["has_exact_duplicate"] is False
    assert clean["has_near_duplicate"] is False
    assert clean["exact_duplicate_count"] == 0
    assert clean["near_duplicate_count"] == 0


@pytest.mark.asyncio
async def test_save_claim_decision_persists_claim_and_audit_atomically(
    db_session: AsyncSession,
) -> None:
    """save_claim_decision saves both ClaimHistory and AuditLog in one transaction."""
    await seed_database(db_session)
    customer = await get_user_by_email("customer@insureai.dev", session=db_session)
    assert customer is not None

    saved = await save_claim_decision(
        {
            "session_id": "sess-save-001",
            "customer_user_id": customer["user_id"],
            "policy_number": "POL-AUTO-1001",
            "incident_date": "2026-11-10",
            "damage_type": "collision",
            "claimed_amount": "4500.00",
            "net_payable": "4000.00",
            "fraud_score": 0.15,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": "APPROVED",
            "was_overridden": False,
            "reviewer_notes": "Automated approval verified.",
            "resolved_at": "2026-11-11T10:30:00+00:00",
        },
        session=db_session,
    )

    assert uuid.UUID(saved["claim_id"])
    assert uuid.UUID(saved["audit_log_id"])
    assert saved["final_decision"] == "APPROVED"
    assert saved["claimed_amount"] == 4500.0
    assert saved["net_payable"] == 4000.0

    claim_row = (
        await db_session.execute(
            select(ClaimHistory).where(ClaimHistory.session_id == "sess-save-001")
        )
    ).scalar_one()
    audit_row = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.session_id == "sess-save-001")
        )
    ).scalar_one()

    assert str(claim_row.claim_id) == saved["claim_id"]
    assert audit_row.event_type == "CLAIM_DECISION_APPROVED"
    assert audit_row.payload_json["claim_id"] == saved["claim_id"]
    assert audit_row.payload_json["policy_number"] == "POL-AUTO-1001"


@pytest.mark.asyncio
async def test_save_claim_decision_rolls_back_when_audit_insert_fails(
    async_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If AuditLog creation/insert fails, the ClaimHistory insert is rolled back."""
    factory = create_session_factory(async_engine)
    async with get_session(factory) as setup_session:
        await seed_database(setup_session)

    def _broken_audit(*_args, **_kwargs):
        raise RuntimeError("Simulated audit log failure")

    monkeypatch.setattr("src.database.tools.AuditLog", _broken_audit)

    with pytest.raises(RuntimeError, match="Simulated audit log failure"):
        async with get_session(factory) as session:
            await save_claim_decision(
                {
                    "session_id": "sess-audit-fail",
                    "policy_number": "POL-AUTO-1001",
                    "incident_date": "2026-11-12",
                    "damage_type": "collision",
                    "claimed_amount": "2500.00",
                    "final_decision": "PENDING",
                },
                session=session,
            )

    async with get_session(factory) as verify_session:
        claim = (
            await verify_session.execute(
                select(ClaimHistory).where(ClaimHistory.session_id == "sess-audit-fail")
            )
        ).scalar_one_or_none()
        audit = (
            await verify_session.execute(
                select(AuditLog).where(AuditLog.session_id == "sess-audit-fail")
            )
        ).scalar_one_or_none()
        assert claim is None
        assert audit is None


# ---------------------------------------------------------------------------
# Phase 7: Async Notifications & Dashboard Database Tool Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_notification_valid_and_invalid_inputs(
    db_session: AsyncSession,
) -> None:
    """Valid notifications persist and invalid payloads or FKs are rejected."""
    await seed_database(db_session)
    customer = await get_user_by_email("customer@insureai.dev", session=db_session)
    assert customer is not None

    created = await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": customer["user_id"],
            "session_id": "sess-notif-1",
            "type": "DECISION_SENT",
            "severity": "warning",
            "title": "Claim update",
            "message": "Your claim decision is ready.",
        },
        session=db_session,
    )
    assert uuid.UUID(created["id"])
    assert created["recipient_role"] == "CUSTOMER"
    assert created["recipient_user_id"] == customer["user_id"]
    assert created["type"] == "DECISION_SENT"
    assert created["severity"] == "warning"
    assert created["is_read"] is False

    # Missing required field
    with pytest.raises(ValueError, match="Missing required notification fields"):
        await create_notification(
            {
                "recipient_role": "MANAGER",
                "session_id": "sess-bad-1",
                "type": "NEW_CLAIM",
                "title": "Missing message",
            },
            session=db_session,
        )

    # Invalid enum value
    with pytest.raises(ValueError):
        await create_notification(
            {
                "recipient_role": "MANAGER",
                "session_id": "sess-bad-2",
                "type": "INVALID_TYPE",
                "title": "Bad type",
                "message": "Should fail",
            },
            session=db_session,
        )

    # Invalid recipient_user_id FK (enforced via PRAGMA foreign_keys=ON)
    with pytest.raises(IntegrityError):
        await create_notification(
            {
                "recipient_role": "CUSTOMER",
                "recipient_user_id": str(uuid.uuid4()),
                "session_id": "sess-bad-fk",
                "type": "NEW_CLAIM",
                "title": "Bad FK",
                "message": "Should fail FK check",
            },
            session=db_session,
        )


@pytest.mark.asyncio
async def test_get_notifications_filtering_and_mark_read(
    db_session: AsyncSession,
) -> None:
    """Notifications filter by role, user_id, and unread_only; mark_read updates cleanly."""
    await seed_database(db_session)
    customer = await get_user_by_email("customer@insureai.dev", session=db_session)
    elena = await get_user_by_email("elena.vance@example.com", session=db_session)
    assert customer is not None and elena is not None

    n_mgr = await create_notification(
        {
            "recipient_role": "MANAGER",
            "session_id": "sess-n-mgr",
            "type": "FRAUD_FLAG",
            "severity": "critical",
            "title": "Fraud alert",
            "message": "Duplicate detected.",
            "created_at": "2026-12-01T10:00:00+00:00",
        },
        session=db_session,
    )
    n_cust_old = await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": customer["user_id"],
            "session_id": "sess-n-c1",
            "type": "NEW_CLAIM",
            "title": "Claim received",
            "message": "Oldest customer notification.",
            "created_at": "2026-12-01T11:00:00+00:00",
        },
        session=db_session,
    )
    n_cust_new = await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": customer["user_id"],
            "session_id": "sess-n-c2",
            "type": "DECISION_SENT",
            "title": "Claim approved",
            "message": "Newest customer notification.",
            "created_at": "2026-12-02T11:00:00+00:00",
        },
        session=db_session,
    )
    await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": elena["user_id"],
            "session_id": "sess-n-elena",
            "type": "NEW_CLAIM",
            "title": "Elena claim",
            "message": "For Elena only.",
            "created_at": "2026-12-03T11:00:00+00:00",
        },
        session=db_session,
    )

    # Filter by role
    mgr_list = await get_notifications("MANAGER", session=db_session)
    assert [n["id"] for n in mgr_list] == [n_mgr["id"]]

    # Filter by role + user_id, newest first
    cust_list = await get_notifications(
        "CUSTOMER",
        user_id=customer["user_id"],
        session=db_session,
    )
    assert [n["id"] for n in cust_list] == [n_cust_new["id"], n_cust_old["id"]]

    # Mark one notification as read and check unread_only filtering
    assert await mark_notification_read(n_cust_new["id"], session=db_session) is True
    assert await mark_notification_read(str(uuid.uuid4()), session=db_session) is False

    unread_cust = await get_notifications(
        "CUSTOMER",
        user_id=customer["user_id"],
        unread_only=True,
        session=db_session,
    )
    assert [n["id"] for n in unread_cust] == [n_cust_old["id"]]


@pytest.mark.asyncio
async def test_get_customer_claims_and_empty_customer(
    db_session: AsyncSession,
) -> None:
    """get_customer_claims returns only that customer's claims newest-first, or []."""
    await seed_database(db_session)
    customer = await get_user_by_email("customer@insureai.dev", session=db_session)
    manager = await get_user_by_email("manager@insureai.dev", session=db_session)
    assert customer is not None and manager is not None

    customer_claims = await get_customer_claims(customer["user_id"], session=db_session)
    assert len(customer_claims) == 3
    assert all(c["customer_user_id"] == customer["user_id"] for c in customer_claims)
    filing_dates = [c["filing_date"] for c in customer_claims]
    assert filing_dates == sorted(filing_dates, reverse=True)

    # Manager has no customer claims
    assert await get_customer_claims(manager["user_id"], session=db_session) == []


@pytest.mark.asyncio
async def test_get_recent_claims_order_limit_and_validation(
    db_session: AsyncSession,
) -> None:
    """get_recent_claims enforces limit, orders newest-first, and rejects invalid limits."""
    await seed_database(db_session)

    recent_5 = await get_recent_claims(limit=5, session=db_session)
    assert len(recent_5) == 5
    dates = [c["filing_date"] for c in recent_5]
    assert dates == sorted(dates, reverse=True)
    # Ensure private user fields like email/password_hash are not exposed
    assert all("password_hash" not in c and "email" not in c for c in recent_5)

    for bad_limit in (0, -1, -50):
        with pytest.raises(ValueError, match="positive integer"):
            await get_recent_claims(limit=bad_limit, session=db_session)


@pytest.mark.asyncio
async def test_get_dashboard_metrics_populated_and_empty(
    db_session: AsyncSession,
) -> None:
    """Dashboard metrics return accurate SQL aggregates on both empty and populated DBs."""
    empty_metrics = await get_dashboard_metrics(session=db_session)
    assert empty_metrics == {
        "total_claims": 0,
        "approved_claims": 0,
        "rejected_claims": 0,
        "pending_claims": 0,
        "total_claimed_amount": 0.0,
        "total_net_payable": 0.0,
        "claims_by_risk_level": {},
        "claims_by_decision": {},
    }

    policy = Policy(
        policy_number="POL-METRIC-1",
        holder_name="Metric Tester",
        holder_email="metric@example.com",
        policy_type="AUTO",
        status=PolicyStatus.ACTIVE,
        start_date=date(2025, 1, 1),
        end_date=date(2027, 1, 1),
        coverage_limit=Decimal("50000.00"),
        deductible=Decimal("500.00"),
        waiting_period_days=0,
        covered_damages=["collision"],
        exclusions=[],
    )
    db_session.add(policy)
    await db_session.flush()

    db_session.add_all(
        [
            ClaimHistory(
                session_id="m-1",
                policy_number="POL-METRIC-1",
                incident_date=date(2026, 1, 1),
                damage_type="collision",
                claimed_amount=Decimal("1000.00"),
                net_payable=Decimal("500.00"),
                risk_level="LOW",
                final_decision=ClaimDecision.APPROVED,
            ),
            ClaimHistory(
                session_id="m-2",
                policy_number="POL-METRIC-1",
                incident_date=date(2026, 2, 1),
                damage_type="collision",
                claimed_amount=Decimal("2500.50"),
                net_payable=Decimal("0.00"),
                risk_level="CRITICAL",
                final_decision=ClaimDecision.REJECTED,
            ),
            ClaimHistory(
                session_id="m-3",
                policy_number="POL-METRIC-1",
                incident_date=date(2026, 3, 1),
                damage_type="collision",
                claimed_amount=Decimal("3000.25"),
                net_payable=None,
                risk_level="LOW",
                final_decision=ClaimDecision.PENDING,
            ),
            ClaimHistory(
                session_id="m-4",
                policy_number="POL-METRIC-1",
                incident_date=date(2026, 4, 1),
                damage_type="collision",
                claimed_amount=Decimal("400.00"),
                net_payable=None,
                risk_level=None,
                final_decision=ClaimDecision.PENDING,
            ),
        ]
    )
    await db_session.commit()

    metrics = await get_dashboard_metrics(session=db_session)
    assert metrics["total_claims"] == 4
    assert metrics["approved_claims"] == 1
    assert metrics["rejected_claims"] == 1
    assert metrics["pending_claims"] == 2
    assert metrics["total_claimed_amount"] == pytest.approx(6900.75)
    assert metrics["total_net_payable"] == pytest.approx(500.0)
    assert metrics["claims_by_decision"] == {
        "APPROVED": 1,
        "REJECTED": 1,
        "PENDING": 2,
    }
    assert metrics["claims_by_risk_level"] == {
        "LOW": 2,
        "CRITICAL": 1,
        "UNSPECIFIED": 1,
    }


# ---------------------------------------------------------------------------
# Phase 9: Final Database Corrections & Integration Coverage Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_async_db_engine_enforces_sqlite_foreign_keys_and_leaves_pg_unaffected() -> None:
    """Production create_async_db_engine enables PRAGMA foreign_keys for SQLite only."""
    sqlite_engine = create_async_db_engine("sqlite+aiosqlite:///:memory:")
    pg_engine = create_async_db_engine("postgresql://user:pass@localhost:5432/claims")
    try:
        async with sqlite_engine.begin() as conn:
            pragma_value = (await conn.execute(text("PRAGMA foreign_keys"))).scalar_one()
            assert pragma_value == 1
            await conn.run_sync(Base.metadata.create_all)

        factory = create_session_factory(sqlite_engine)
        with pytest.raises(IntegrityError):
            async with get_session(factory) as session:
                session.add(
                    ClaimHistory(
                        session_id="sess-runtime-fk",
                        policy_number="POL-DOES-NOT-EXIST",
                        incident_date=date(2026, 12, 1),
                        damage_type="collision",
                        claimed_amount=Decimal("100.00"),
                    )
                )
                await session.commit()

        sqlite_connect_listeners = [
            getattr(fn, "__name__", repr(fn))
            for fn in sqlite_engine.sync_engine.pool.dispatch.connect
        ]
        pg_connect_listeners = [
            getattr(fn, "__name__", repr(fn))
            for fn in pg_engine.sync_engine.pool.dispatch.connect
        ]
        assert "_enable_sqlite_foreign_keys" in sqlite_connect_listeners
        assert "_enable_sqlite_foreign_keys" not in pg_connect_listeners
        assert pg_engine.dialect.name == "postgresql"
        assert pg_engine.pool._pre_ping is True
    finally:
        await sqlite_engine.dispose()
        await pg_engine.dispose()


@pytest.mark.asyncio
async def test_save_claim_decision_fraud_score_validation(
    db_session: AsyncSession,
) -> None:
    """fraud_score accepts finite floats and rejects NaN, inf, -inf, and booleans."""
    await seed_database(db_session)

    for idx, valid_score in enumerate((0.0, 0.42, 1.0)):
        saved = await save_claim_decision(
            {
                "session_id": f"sess-fs-ok-{idx}",
                "policy_number": "POL-AUTO-1001",
                "incident_date": "2026-11-15",
                "damage_type": "collision",
                "claimed_amount": "1200.00",
                "fraud_score": valid_score,
            },
            session=db_session,
        )
        assert saved["fraud_score"] == valid_score

    for bad_score in (float("nan"), float("inf"), float("-inf"), "nan", "inf", True):
        with pytest.raises(ValueError, match="fraud_score"):
            await save_claim_decision(
                {
                    "session_id": "sess-fs-bad",
                    "policy_number": "POL-AUTO-1001",
                    "incident_date": "2026-11-15",
                    "damage_type": "collision",
                    "claimed_amount": "1200.00",
                    "fraud_score": bad_score,
                },
                session=db_session,
            )


@pytest.mark.asyncio
async def test_save_claim_decision_audit_event_type_validation(
    db_session: AsyncSession,
) -> None:
    """audit_event_type defaults when omitted, trims valid strings, and rejects blanks."""
    await seed_database(db_session)

    default_saved = await save_claim_decision(
        {
            "session_id": "sess-evt-default",
            "policy_number": "POL-AUTO-1001",
            "incident_date": "2026-11-16",
            "damage_type": "collision",
            "claimed_amount": "500.00",
            "final_decision": "APPROVED",
        },
        session=db_session,
    )
    default_audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.session_id == "sess-evt-default")
        )
    ).scalar_one()
    assert default_audit.event_type == "CLAIM_DECISION_APPROVED"
    assert str(default_audit.id) == default_saved["audit_log_id"]

    custom_saved = await save_claim_decision(
        {
            "session_id": "sess-evt-custom",
            "policy_number": "POL-AUTO-1001",
            "incident_date": "2026-11-17",
            "damage_type": "collision",
            "claimed_amount": "600.00",
            "final_decision": "PENDING",
            "audit_event_type": "  CUSTOM_MANUAL_OVERRIDE  ",
        },
        session=db_session,
    )
    custom_audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.session_id == "sess-evt-custom")
        )
    ).scalar_one()
    assert custom_audit.event_type == "CUSTOM_MANUAL_OVERRIDE"
    assert str(custom_audit.id) == custom_saved["audit_log_id"]

    for blank_event in ("", "   ", "\t\n"):
        with pytest.raises(ValueError, match="audit_event_type"):
            await save_claim_decision(
                {
                    "session_id": "sess-evt-blank",
                    "policy_number": "POL-AUTO-1001",
                    "incident_date": "2026-11-18",
                    "damage_type": "collision",
                    "claimed_amount": "700.00",
                    "audit_event_type": blank_event,
                },
                session=db_session,
            )


@pytest.mark.asyncio
async def test_create_notification_broadcast_and_role_filtering(
    db_session: AsyncSession,
) -> None:
    """Notifications with recipient_user_id=None persist and filter properly by role."""
    await seed_database(db_session)
    customer = await get_user_by_email("customer@insureai.dev", session=db_session)
    assert customer is not None

    broadcast = await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": None,
            "session_id": "sess-bcast",
            "type": "NEW_CLAIM",
            "title": "System maintenance",
            "message": "Scheduled window tonight.",
        },
        session=db_session,
    )
    targeted = await create_notification(
        {
            "recipient_role": "CUSTOMER",
            "recipient_user_id": customer["user_id"],
            "session_id": "sess-target",
            "type": "DECISION_SENT",
            "title": "Personal update",
            "message": "Your claim was updated.",
        },
        session=db_session,
    )

    assert broadcast["recipient_user_id"] is None
    all_customer_notifs = await get_notifications("CUSTOMER", session=db_session)
    assert {n["id"] for n in all_customer_notifs} == {broadcast["id"], targeted["id"]}

    user_only = await get_notifications(
        "CUSTOMER",
        user_id=customer["user_id"],
        session=db_session,
    )
    assert [n["id"] for n in user_only] == [targeted["id"]]


@pytest.mark.asyncio
async def test_save_claim_decision_rejects_invalid_inputs(
    db_session: AsyncSession,
) -> None:
    """Invalid required fields, amounts, dates, and decisions raise ValueError."""
    with pytest.raises(ValueError, match="Missing required claim_record fields"):
        await save_claim_decision({"session_id": "s1"}, session=db_session)

    with pytest.raises(ValueError, match="non-negative"):
        await save_claim_decision(
            {
                "session_id": "s2",
                "policy_number": "POL-AUTO-1001",
                "incident_date": "2026-11-15",
                "damage_type": "collision",
                "claimed_amount": "-50.00",
            },
            session=db_session,
        )

    with pytest.raises(ValueError):
        await save_claim_decision(
            {
                "session_id": "s3",
                "policy_number": "POL-AUTO-1001",
                "incident_date": "not-a-date",
                "damage_type": "collision",
                "claimed_amount": "100.00",
            },
            session=db_session,
        )

    with pytest.raises(ValueError):
        await save_claim_decision(
            {
                "session_id": "s4",
                "policy_number": "POL-AUTO-1001",
                "incident_date": "2026-11-15",
                "damage_type": "collision",
                "claimed_amount": "100.00",
                "final_decision": "INVALID_DECISION",
            },
            session=db_session,
        )


@pytest.mark.asyncio
async def test_singleton_engine_get_db_and_default_session_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Singleton get_engine, get_db, dispose_engine, and session=None tools work cleanly."""
    db_path = tmp_path / "singleton_lifecycle.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await dispose_engine()

    try:
        engine_1 = get_engine()
        engine_2 = get_engine()
        assert engine_1 is engine_2

        async with engine_1.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        db_gen = get_db()
        dep_session = await anext(db_gen)
        assert isinstance(dep_session, AsyncSession)
        assert (await dep_session.execute(text("SELECT 1"))).scalar_one() == 1
        await db_gen.aclose()

        # Verify tools work with session=None (default managed session path)
        missing_policy = await lookup_policy("POL-NONE")
        assert missing_policy["found"] is False

        created_notif = await create_notification(
            {
                "recipient_role": "MANAGER",
                "session_id": "sess-default-path",
                "type": "NEW_CLAIM",
                "title": "Default session test",
                "message": "Created via default session.",
            }
        )
        assert uuid.UUID(created_notif["id"])

        metrics = await get_dashboard_metrics()
        assert metrics["total_claims"] == 0

        await dispose_engine()
        engine_3 = get_engine()
        assert engine_3 is not engine_1
    finally:
        await dispose_engine()


@pytest.mark.asyncio
async def test_save_claim_decision_rolls_back_when_claim_insert_fails(
    async_engine: AsyncEngine,
) -> None:
    """If ClaimHistory insert fails (FK violation), neither claim nor audit log is saved."""
    factory = create_session_factory(async_engine)

    with pytest.raises(IntegrityError):
        async with get_session(factory) as session:
            await save_claim_decision(
                {
                    "session_id": "sess-fk-fail",
                    "policy_number": "POL-NONEXISTENT-999",
                    "incident_date": "2026-11-12",
                    "damage_type": "collision",
                    "claimed_amount": "2500.00",
                    "final_decision": "REJECTED",
                },
                session=session,
            )

    async with get_session(factory) as verify_session:
        claim = (
            await verify_session.execute(
                select(ClaimHistory).where(ClaimHistory.session_id == "sess-fk-fail")
            )
        ).scalar_one_or_none()
        audit = (
            await verify_session.execute(
                select(AuditLog).where(AuditLog.session_id == "sess-fk-fail")
            )
        ).scalar_one_or_none()
        assert claim is None
        assert audit is None
