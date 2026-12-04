"""Integration tests for Member 4: LangGraph Agent, FastAPI RBAC, SSE, HITL, and Re-Evaluation."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import pytest_asyncio

from src.agent.graph import close_agent_graph, init_agent_graph
from src.api.main import app
from src.database.models import Base, Policy, PolicyStatus, User, UserRole
from src.database.seed import hash_password
from src.database.session import dispose_engine, get_session


def _parse_sse_events(body: str) -> list[tuple[str, dict]]:
    """Parse raw text/event-stream payload into ordered (event_name, json_data) tuples."""
    events: list[tuple[str, dict]] = []
    for block in body.strip().split("\n\n"):
        if not block.strip() or block.startswith(":"):
            continue
        event_name = "message"
        data_str = "{}"
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_str = line.split(":", 1)[1].strip()
        events.append((event_name, json.loads(data_str)))
    return events


@pytest_asyncio.fixture
async def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Set up isolated SQLite DB, LangGraph checkpointer, seeded users/policies, and AsyncClient."""
    db_path = tmp_path / "test_claims.db"
    ckpt_path = tmp_path / "test_checkpoints.db"

    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(ckpt_path))
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-key-for-integration-tests")
    monkeypatch.setenv("EMAIL_MODE", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    await dispose_engine()
    await init_agent_graph(str(ckpt_path))

    # Create tables and seed test policies & users
    async with get_session() as session:
        conn = await session.connection()
        await conn.run_sync(Base.metadata.create_all)

        today = date.today()
        policy = Policy(
            policy_number="POL-TEST-1001",
            holder_name="Alice Claimant",
            holder_email="alice@example.com",
            policy_type="AUTO",
            status=PolicyStatus.ACTIVE,
            start_date=today - timedelta(days=120),
            end_date=today + timedelta(days=245),
            coverage_limit=Decimal("25000.00"),
            deductible=Decimal("500.00"),
            waiting_period_days=30,
            covered_damages=["collision", "theft", "fire"],
            exclusions=["flood"],
        )
        session.add(policy)

        customer_1 = User(
            user_id=uuid.uuid4(),
            email="alice@example.com",
            password_hash=hash_password("CustomerPass123!", iterations=1000),
            full_name="Alice Claimant",
            role=UserRole.CUSTOMER,
            linked_policy_number="POL-TEST-1001",
        )
        customer_2 = User(
            user_id=uuid.uuid4(),
            email="bob@example.com",
            password_hash=hash_password("CustomerPass123!", iterations=1000),
            full_name="Bob Other",
            role=UserRole.CUSTOMER,
            linked_policy_number=None,
        )
        manager = User(
            user_id=uuid.uuid4(),
            email="manager@example.com",
            password_hash=hash_password("ManagerPass123!", iterations=1000),
            full_name="Morgan Manager",
            role=UserRole.MANAGER,
            linked_policy_number=None,
        )
        session.add_all([customer_1, customer_2, manager])
        await session.commit()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    await close_agent_graph()
    await dispose_engine()


async def _login(client: httpx.AsyncClient, email: str, password: str) -> str:
    resp = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_auth_and_rbac_isolation(test_env: httpx.AsyncClient) -> None:
    """Verify JWT auth, /me, and strict CUSTOMER vs MANAGER RBAC boundaries."""
    # Unauthenticated access rejected
    me_unauth = await test_env.get("/api/auth/me")
    assert me_unauth.status_code == 401

    # Invalid credentials rejected
    bad_login = await test_env.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    cust_token = await _login(test_env, "alice@example.com", "CustomerPass123!")
    mgr_token = await _login(test_env, "manager@example.com", "ManagerPass123!")

    cust_headers = {"Authorization": f"Bearer {cust_token}"}
    mgr_headers = {"Authorization": f"Bearer {mgr_token}"}

    me_cust = await test_env.get("/api/auth/me", headers=cust_headers)
    assert me_cust.status_code == 200
    assert me_cust.json()["role"] == "CUSTOMER"

    # Customer cannot call manager-only endpoints
    assert (await test_env.get("/api/claims/history", headers=cust_headers)).status_code == 403
    assert (await test_env.get("/api/claims/metrics", headers=cust_headers)).status_code == 403
    assert (await test_env.get("/api/claims/fake-id/stream", headers=cust_headers)).status_code == 403
    assert (
        await test_env.post(
            "/api/claims/fake-id/re-evaluate",
            json={"field_overrides": {}, "adjuster_feedback": ""},
            headers=cust_headers,
        )
    ).status_code == 403
    assert (
        await test_env.post(
            "/api/claims/fake-id/finalize",
            json={"human_decision": "APPROVED", "reviewer_notes": "nope"},
            headers=cust_headers,
        )
    ).status_code == 403

    # Manager cannot call customer-only /my-claims
    assert (await test_env.get("/api/claims/my-claims", headers=mgr_headers)).status_code == 403


@pytest.mark.asyncio
async def test_full_claim_lifecycle_hitl_sse_and_notifications(
    test_env: httpx.AsyncClient,
) -> None:
    """Verify analyze -> HITL interrupt -> SSE ordering -> manager notifications -> finalize -> customer updates."""
    cust_token = await _login(test_env, "alice@example.com", "CustomerPass123!")
    bob_token = await _login(test_env, "bob@example.com", "CustomerPass123!")
    mgr_token = await _login(test_env, "manager@example.com", "ManagerPass123!")

    cust_headers = {"Authorization": f"Bearer {cust_token}"}
    bob_headers = {"Authorization": f"Bearer {bob_token}"}
    mgr_headers = {"Authorization": f"Bearer {mgr_token}"}

    incident_str = (date.today() - timedelta(days=5)).isoformat()
    filing_str = date.today().isoformat()
    notes = (
        f"Policy Number: POL-TEST-1001\n"
        f"Claimant Name: Alice Claimant\n"
        f"Incident Date: {incident_str}\n"
        f"Filing Date: {filing_str}\n"
        f"Damage Type: collision\n"
        f"Claimed Amount: 2500.00\n"
    )

    analyze_resp = await test_env.post(
        "/api/claims/analyze",
        data={"form_notes": notes},
        headers=cust_headers,
    )
    assert analyze_resp.status_code == 200, analyze_resp.text
    analysis = analyze_resp.json()
    session_id = analysis["session_id"]

    assert analysis["status"] == "AWAITING_HUMAN_APPROVAL"
    assert analysis["agent_recommendation"] == "APPROVED"
    assert analysis["rules_result"]["passed_all_rules"] is True
    assert analysis["fraud_result"]["risk_level"] == "LOW"

    trace_nodes = [step["node"] for step in analysis["execution_trace"]]
    assert trace_nodes == [
        "ingest_node",
        "verify_policy_node",
        "adjudicate_node",
        "synthesize_node",
    ]

    # Another customer cannot view Alice's session
    assert (await test_env.get(f"/api/claims/{session_id}", headers=bob_headers)).status_code == 403

    # HITL enforced: claim is NOT yet in claim_history before finalize
    history_before = await test_env.get("/api/claims/history", headers=mgr_headers)
    assert history_before.status_code == 200
    assert len(history_before.json()) == 0

    # SSE stream emits ordered events ending with awaiting_approval
    sse_resp = await test_env.get(f"/api/claims/{session_id}/stream", headers=mgr_headers)
    assert sse_resp.status_code == 200
    sse_events = _parse_sse_events(sse_resp.text)
    event_names = [name for name, _ in sse_events]
    assert event_names[0] == "step_started"
    assert "tool_completed" in event_names
    assert "agent_thought" in event_names
    assert event_names[-1] == "awaiting_approval"

    # Manager receives NEW_CLAIM notification
    mgr_notifs = await test_env.get("/api/notifications", headers=mgr_headers)
    assert mgr_notifs.status_code == 200
    assert any(
        n["session_id"] == session_id and n["type"] == "NEW_CLAIM"
        for n in mgr_notifs.json()
    )

    # Manager finalizes claim
    finalize_resp = await test_env.post(
        f"/api/claims/{session_id}/finalize",
        json={"human_decision": "APPROVED", "reviewer_notes": "Verified and approved."},
        headers=mgr_headers,
    )
    assert finalize_resp.status_code == 200, finalize_resp.text
    final_data = finalize_resp.json()
    assert final_data["status"] == "COMPLETED"
    assert final_data["execution_trace"][-1]["node"] == "finalize_node"

    # Customer sees persisted claim in /my-claims and DECISION_SENT notification
    my_claims = await test_env.get("/api/claims/my-claims", headers=cust_headers)
    assert my_claims.status_code == 200
    assert len(my_claims.json()) == 1
    assert my_claims.json()[0]["final_decision"] == "APPROVED"

    cust_notifs = await test_env.get("/api/notifications", headers=cust_headers)
    assert cust_notifs.status_code == 200
    decision_notifs = [n for n in cust_notifs.json() if n["type"] == "DECISION_SENT"]
    assert len(decision_notifs) == 1
    notif_id = decision_notifs[0]["id"]

    mark_read = await test_env.patch(f"/api/notifications/{notif_id}/read", headers=cust_headers)
    assert mark_read.status_code == 200
    assert mark_read.json()["is_read"] is True

    # Metrics reflect 1 approved claim
    metrics = await test_env.get("/api/claims/metrics", headers=mgr_headers)
    assert metrics.status_code == 200
    assert metrics.json()["approved_claims"] == 1


@pytest.mark.asyncio
async def test_short_circuit_and_re_evaluation(test_env: httpx.AsyncClient) -> None:
    """Verify ingest short-circuit creates FRAUD_FLAG and re-evaluate resumes at verify_policy_node."""
    cust_token = await _login(test_env, "alice@example.com", "CustomerPass123!")
    mgr_token = await _login(test_env, "manager@example.com", "ManagerPass123!")
    cust_headers = {"Authorization": f"Bearer {cust_token}"}
    mgr_headers = {"Authorization": f"Bearer {mgr_token}"}

    # Submit claim with NO policy number -> short-circuits ingest_node -> synthesize_node
    incident_str = (date.today() - timedelta(days=3)).isoformat()
    analyze_resp = await test_env.post(
        "/api/claims/analyze",
        data={
            "form_notes": (
                f"Claimant Name: Alice Claimant\n"
                f"Incident Date: {incident_str}\n"
                f"Damage Type: collision\n"
                f"Claimed Amount: $1,800.00\n"
            )
        },
        headers=cust_headers,
    )
    assert analyze_resp.status_code == 200
    short_data = analyze_resp.json()
    session_id = short_data["session_id"]

    assert short_data["agent_recommendation"] == "HUMAN_REVIEW"
    assert [s["node"] for s in short_data["execution_trace"]] == [
        "ingest_node",
        "synthesize_node",
    ]

    # Manager receives FRAUD_FLAG notification for HUMAN_REVIEW
    mgr_notifs = await test_env.get("/api/notifications", headers=mgr_headers)
    assert any(
        n["session_id"] == session_id and n["type"] == "FRAUD_FLAG"
        for n in mgr_notifs.json()
    )

    # Manager corrects policy_number via /re-evaluate -> re-enters at verify_policy_node
    re_eval_resp = await test_env.post(
        f"/api/claims/{session_id}/re-evaluate",
        json={
            "field_overrides": {
                "policy_number": "POL-TEST-1001",
                "claimed_amount": 1800.0,
                "damage_type": "collision",
            },
            "adjuster_feedback": "Policy number verified from customer account.",
        },
        headers=mgr_headers,
    )
    assert re_eval_resp.status_code == 200, re_eval_resp.text
    re_eval_data = re_eval_resp.json()

    assert re_eval_data["status"] == "AWAITING_HUMAN_APPROVAL"
    assert re_eval_data["policy_details"]["found"] is True
    assert re_eval_data["rules_result"]["passed_all_rules"] is True
    assert re_eval_data["agent_recommendation"] == "APPROVED"

    # Prior trace history is preserved and new nodes are appended
    nodes = [s["node"] for s in re_eval_data["execution_trace"]]
    assert nodes[:2] == ["ingest_node", "synthesize_node"]
    assert "verify_policy_node" in nodes[2:]
    assert "adjudicate_node" in nodes[2:]
    assert nodes[-1] == "synthesize_node"


@pytest.mark.asyncio
async def test_openapi_schema_generation(test_env: httpx.AsyncClient) -> None:
    """Verify FastAPI auto-generates /openapi.json with strict schemas."""
    resp = await test_env.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert "/api/claims/analyze" in spec["paths"]
    assert "/api/claims/{session_id}/finalize" in spec["paths"]
    assert "ClaimAnalysisResponse" in spec["components"]["schemas"]
