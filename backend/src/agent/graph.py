"""Stateful LangGraph claim adjudication orchestrator with SQLite checkpointing."""

from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import date, datetime, timezone
from typing import Any, Literal

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph

from src.database.tools import (
    check_duplicate_claims,
    create_notification,
    get_user_by_id,
    lookup_policy,
    save_claim_decision,
)
from src.ingestion.pipeline import extract_claim_data
from src.rules.fraud_scorer import calculate_fraud_risk
from src.rules.rules_checker import evaluate_policy_rules

from .notifier import send_decision_email
from .state import ClaimAgentState, TraceStep, event_bus

_checkpointer_conn: aiosqlite.Connection | None = None
_checkpointer: AsyncSqliteSaver | None = None
_compiled_graph: Any = None


def _get_checkpoint_db_path() -> str:
    return os.getenv("CHECKPOINT_DB_PATH", "./checkpoints.db").strip() or "./checkpoints.db"


async def init_agent_graph(checkpoint_db_path: str | None = None) -> Any:
    """Initialize the SQLite checkpointer and compile the LangGraph workflow."""
    global _checkpointer_conn, _checkpointer, _compiled_graph

    db_path = checkpoint_db_path or _get_checkpoint_db_path()
    if _checkpointer_conn is not None:
        await close_agent_graph()

    _checkpointer_conn = await aiosqlite.connect(db_path)
    _checkpointer = AsyncSqliteSaver(_checkpointer_conn)
    await _checkpointer.setup()
    _compiled_graph = build_claim_graph().compile(
        checkpointer=_checkpointer,
        interrupt_before=["finalize_node"],
    )
    return _compiled_graph


async def close_agent_graph() -> None:
    """Close the SQLite checkpointer connection cleanly."""
    global _checkpointer_conn, _checkpointer, _compiled_graph

    if _checkpointer_conn is not None:
        await _checkpointer_conn.close()
    _checkpointer_conn = None
    _checkpointer = None
    _compiled_graph = None


async def get_compiled_graph() -> Any:
    """Return the compiled LangGraph instance, initializing it lazily if needed."""
    if _compiled_graph is None:
        return await init_agent_graph()
    return _compiled_graph


def _append_trace(
    state: ClaimAgentState,
    *,
    node: str,
    status: str,
    latency_ms: int,
    summary: str,
) -> list[TraceStep]:
    trace = list(state.get("execution_trace") or [])
    trace.append(
        TraceStep(
            step=len(trace) + 1,
            node=node,
            status=status,
            latency_ms=latency_ms,
            summary=summary,
        )
    )
    return trace


def _apply_field_overrides(
    extracted: dict[str, Any],
    overrides: dict[str, Any] | None,
) -> dict[str, Any]:
    if not overrides:
        return dict(extracted)
    updated = dict(extracted)
    for key, value in overrides.items():
        if value is not None:
            updated[key] = value
    return updated


def _to_rule_claim_input(
    session_id: str,
    extracted: dict[str, Any],
) -> dict[str, Any]:
    today_iso = date.today().isoformat()
    incident_date = extracted.get("incident_date") or today_iso
    filing_date = extracted.get("filing_date") or today_iso
    damage_type = extracted.get("damage_type") or "other"
    claimed_amount = extracted.get("claimed_amount")
    if claimed_amount is None:
        claimed_amount = 0.0

    visual = extracted.get("visual_assessment")
    visual_input = None
    if isinstance(visual, dict):
        visual_input = {
            "matches_claimed_type": bool(visual.get("matches_claimed_type", True)),
            "confidence": float(visual.get("confidence", 1.0)),
        }

    line_items = [
        {"description": item.get("description", ""), "amount": float(item.get("amount", 0.0))}
        for item in (extracted.get("line_items") or [])
        if isinstance(item, dict)
    ]

    return {
        "claim_id": session_id,
        "policy_number": str(extracted.get("policy_number") or ""),
        "incident_date": incident_date,
        "filing_date": filing_date,
        "damage_type": str(damage_type),
        "claimed_amount": float(claimed_amount),
        "extraction_confidence": float(extracted.get("extraction_confidence", 0.0)),
        "line_items": line_items,
        "visual_assessment": visual_input,
    }


def _to_duplicate_input(dup_result: dict[str, Any] | None) -> dict[str, Any]:
    if not dup_result:
        return {
            "is_exact_duplicate": False,
            "is_near_duplicate": False,
            "matched_claim_id": None,
        }
    matched_id = None
    exact = dup_result.get("exact_duplicates") or []
    near = dup_result.get("near_duplicates") or []
    if exact:
        matched_id = exact[0].get("claim_id")
    elif near:
        matched_id = near[0].get("claim_id")
    return {
        "is_exact_duplicate": bool(dup_result.get("has_exact_duplicate", False)),
        "is_near_duplicate": bool(dup_result.get("has_near_duplicate", False)),
        "matched_claim_id": matched_id,
    }


def _deterministic_recommendation(
    *,
    short_circuited: bool,
    short_circuit_reason: str | None,
    extracted_claim: dict[str, Any],
    policy_details: dict[str, Any] | None,
    rules_result: dict[str, Any] | None,
    fraud_result: dict[str, Any] | None,
) -> tuple[Literal["APPROVED", "REJECTED", "HUMAN_REVIEW"], str]:
    """Compute a deterministic recommendation and evidence-backed reasoning."""
    if short_circuited:
        if policy_details is not None and not policy_details.get("found"):
            return (
                "REJECTED",
                f"Policy verification failed: {short_circuit_reason or 'Policy not found.'}",
            )
        return (
            "HUMAN_REVIEW",
            f"Escalated for human review during ingestion: {short_circuit_reason or 'Low confidence or missing policy number.'}",
        )

    passed_all = bool((rules_result or {}).get("passed_all_rules", False))
    failed_rules = (rules_result or {}).get("failed_rules") or []
    risk_level = (fraud_result or {}).get("risk_level", "LOW")
    fraud_score = (fraud_result or {}).get("fraud_score", 0)
    triggered_flags = (fraud_result or {}).get("triggered_flags") or []
    payout = (rules_result or {}).get("payout_breakdown") or {}
    net_payable = payout.get("net_payable_estimate", 0.0)

    if risk_level == "HIGH":
        flag_titles = ", ".join(f["title"] for f in triggered_flags) or "High fraud score"
        return (
            "HUMAN_REVIEW",
            f"Flagged for human review due to HIGH fraud risk (score {fraud_score}/100: {flag_titles}).",
        )

    if not passed_all:
        failed_titles = "; ".join(f["title"] for f in failed_rules)
        return (
            "REJECTED",
            f"Claim rejected due to deterministic policy rule failure(s): {failed_titles}.",
        )

    if risk_level == "MEDIUM":
        flag_titles = ", ".join(f["title"] for f in triggered_flags) or "Moderate risk signals"
        return (
            "HUMAN_REVIEW",
            f"All policy rules passed (net payable ${net_payable:,.2f}), but MEDIUM fraud risk (score {fraud_score}/100: {flag_titles}) warrants adjuster review.",
        )

    return (
        "APPROVED",
        f"All policy rules passed with LOW fraud risk (score {fraud_score}/100). Recommended payout: ${net_payable:,.2f} for {extracted_claim.get('damage_type', 'claim')}.",
    )


async def _llm_synthesize(
    *,
    base_rec: Literal["APPROVED", "REJECTED", "HUMAN_REVIEW"],
    base_reasoning: str,
    extracted_claim: dict[str, Any],
    policy_details: dict[str, Any] | None,
    rules_result: dict[str, Any] | None,
    fraud_result: dict[str, Any] | None,
    adjuster_feedback: str | None,
) -> tuple[Literal["APPROVED", "REJECTED", "HUMAN_REVIEW"], str]:
    """Use an LLM when configured to polish reasoning, enforcing deterministic guardrails."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()

    prompt = (
        "You are an insurance claims adjudication assistant. Synthesize the deterministic "
        "evidence below into a concise 2-3 sentence explanation. Do NOT contradict any failed "
        "policy rule or HIGH fraud risk.\n\n"
        f"Base Recommendation: {base_rec}\n"
        f"Extracted Claim: {json.dumps(extracted_claim, default=str)}\n"
        f"Policy Details: {json.dumps(policy_details, default=str)}\n"
        f"Rules Result: {json.dumps(rules_result, default=str)}\n"
        f"Fraud Result: {json.dumps(fraud_result, default=str)}\n"
        f"Adjuster Feedback: {adjuster_feedback or 'None'}\n"
    )

    synthesized_text: str | None = None
    try:
        if provider == "anthropic" and anthropic_key:
            from anthropic import AsyncAnthropic

            client = AsyncAnthropic(api_key=anthropic_key)
            resp = await client.messages.create(
                model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}],
            )
            synthesized_text = resp.content[0].text.strip()
        elif openai_key:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=openai_key)
            resp = await client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}],
            )
            synthesized_text = (resp.choices[0].message.content or "").strip()
    except Exception:
        synthesized_text = None

    reasoning = synthesized_text or base_reasoning
    if adjuster_feedback:
        reasoning = f"{reasoning} (Adjuster note incorporated: {adjuster_feedback})"
    return base_rec, reasoning


async def ingest_node(state: ClaimAgentState) -> dict[str, Any]:
    """Node 1: Extract structured claim data from uploaded documents and notes."""
    session_id = state["session_id"]
    t0 = time.perf_counter()
    event_bus.publish(
        session_id,
        "step_started",
        {"node": "ingest_node", "message": "Extracting claim data from documents."},
    )

    try:
        extracted_model = await extract_claim_data(
            state.get("file_paths") or [],
            state.get("form_notes") or "",
        )
        extracted = extracted_model.model_dump()
        extracted = _apply_field_overrides(extracted, state.get("field_overrides"))
    except Exception as exc:
        event_bus.publish(session_id, "error", {"node": "ingest_node", "error": str(exc)})
        raise

    latency_ms = int((time.perf_counter() - t0) * 1000)
    policy_num = extracted.get("policy_number")
    confidence = float(extracted.get("extraction_confidence", 0.0))

    short_circuited = policy_num is None or confidence < 0.5
    short_reason = None
    if policy_num is None:
        short_reason = "Policy number could not be extracted from the submitted documents."
    elif confidence < 0.5:
        short_reason = f"Extraction confidence ({confidence:.2f}) is below the 0.50 threshold."

    event_bus.publish(
        session_id,
        "tool_completed",
        {
            "node": "ingest_node",
            "tool": "extract_claim_data",
            "policy_number": policy_num,
            "extraction_confidence": confidence,
            "short_circuited": short_circuited,
        },
    )

    trace = _append_trace(
        state,
        node="ingest_node",
        status="SHORT_CIRCUITED" if short_circuited else "COMPLETED",
        latency_ms=latency_ms,
        summary=short_reason or f"Extracted policy {policy_num} (confidence {confidence:.2f}).",
    )

    return {
        "extracted_claim": extracted,
        "short_circuited": short_circuited,
        "short_circuit_reason": short_reason,
        "status": "PROCESSING",
        "execution_trace": trace,
    }


def route_after_ingest(state: ClaimAgentState) -> str:
    """Short-circuit to synthesize_node when policy_number is missing or confidence < 0.5."""
    extracted = state.get("extracted_claim") or {}
    if extracted.get("policy_number") is None or float(extracted.get("extraction_confidence", 0.0)) < 0.5:
        return "synthesize_node"
    return "verify_policy_node"


async def verify_policy_node(state: ClaimAgentState) -> dict[str, Any]:
    """Node 2: Concurrently look up policy details and check duplicate claims."""
    session_id = state["session_id"]
    t0 = time.perf_counter()
    event_bus.publish(
        session_id,
        "step_started",
        {"node": "verify_policy_node", "message": "Verifying policy and checking duplicates."},
    )

    extracted = _apply_field_overrides(
        state.get("extracted_claim") or {},
        state.get("field_overrides"),
    )
    policy_number = str(extracted.get("policy_number") or "").strip()
    incident_date = extracted.get("incident_date") or date.today().isoformat()
    damage_type = extracted.get("damage_type") or "other"

    try:
        policy_details, duplicate_check = await asyncio.gather(
            lookup_policy(policy_number),
            check_duplicate_claims(policy_number, incident_date, damage_type),
        )
    except Exception as exc:
        event_bus.publish(session_id, "error", {"node": "verify_policy_node", "error": str(exc)})
        raise

    latency_ms = int((time.perf_counter() - t0) * 1000)
    found = bool(policy_details.get("found", False))
    short_circuited = not found
    short_reason = policy_details.get("error") if not found else None

    event_bus.publish(
        session_id,
        "tool_completed",
        {
            "node": "verify_policy_node",
            "tools": ["lookup_policy", "check_duplicate_claims"],
            "policy_found": found,
            "has_exact_duplicate": duplicate_check.get("has_exact_duplicate", False),
        },
    )

    trace = _append_trace(
        state,
        node="verify_policy_node",
        status="SHORT_CIRCUITED" if short_circuited else "COMPLETED",
        latency_ms=latency_ms,
        summary=(
            short_reason
            if short_circuited
            else f"Policy {policy_number} verified ({policy_details.get('status')})."
        ),
    )

    return {
        "extracted_claim": extracted,
        "policy_details": policy_details,
        "duplicate_check": duplicate_check,
        "short_circuited": short_circuited,
        "short_circuit_reason": short_reason,
        "execution_trace": trace,
    }


def route_after_verify(state: ClaimAgentState) -> str:
    """Short-circuit to synthesize_node if the policy was not found."""
    policy_details = state.get("policy_details") or {}
    if not policy_details.get("found", False):
        return "synthesize_node"
    return "adjudicate_node"


async def adjudicate_node(state: ClaimAgentState) -> dict[str, Any]:
    """Node 3: Run deterministic policy rules and multi-signal fraud scoring."""
    session_id = state["session_id"]
    t0 = time.perf_counter()
    event_bus.publish(
        session_id,
        "step_started",
        {"node": "adjudicate_node", "message": "Evaluating policy rules and fraud risk."},
    )

    extracted = state.get("extracted_claim") or {}
    policy_details = state.get("policy_details") or {}
    dup_input = _to_duplicate_input(state.get("duplicate_check"))
    claim_input = _to_rule_claim_input(session_id, extracted)
    prior_claims_12m = int(policy_details.get("historical_claims_last_12_months", 0))

    rules_result = evaluate_policy_rules(claim_input, policy_details, dup_input)
    fraud_result = calculate_fraud_risk(
        claim_input,
        policy_details,
        dup_input,
        prior_claims_12m=prior_claims_12m,
    )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    event_bus.publish(
        session_id,
        "tool_completed",
        {
            "node": "adjudicate_node",
            "tools": ["evaluate_policy_rules", "calculate_fraud_risk"],
            "passed_all_rules": rules_result["passed_all_rules"],
            "fraud_score": fraud_result["fraud_score"],
            "risk_level": fraud_result["risk_level"],
        },
    )

    trace = _append_trace(
        state,
        node="adjudicate_node",
        status="COMPLETED",
        latency_ms=latency_ms,
        summary=(
            f"Rules passed={rules_result['passed_all_rules']}; "
            f"fraud={fraud_result['risk_level']} ({fraud_result['fraud_score']}/100)."
        ),
    )

    return {
        "rules_result": rules_result,
        "fraud_result": fraud_result,
        "execution_trace": trace,
    }


async def synthesize_node(state: ClaimAgentState) -> dict[str, Any]:
    """Node 4: Synthesize evidence, enforce guardrails, and emit manager notifications."""
    session_id = state["session_id"]
    t0 = time.perf_counter()
    event_bus.publish(
        session_id,
        "step_started",
        {"node": "synthesize_node", "message": "Synthesizing recommendation and notifications."},
    )

    extracted = state.get("extracted_claim") or {}
    policy_details = state.get("policy_details")
    rules_result = state.get("rules_result")
    fraud_result = state.get("fraud_result")
    short_circuited = bool(state.get("short_circuited", False))
    short_reason = state.get("short_circuit_reason")

    base_rec, base_reasoning = _deterministic_recommendation(
        short_circuited=short_circuited,
        short_circuit_reason=short_reason,
        extracted_claim=extracted,
        policy_details=policy_details,
        rules_result=rules_result,
        fraud_result=fraud_result,
    )

    recommendation, reasoning = await _llm_synthesize(
        base_rec=base_rec,
        base_reasoning=base_reasoning,
        extracted_claim=extracted,
        policy_details=policy_details,
        rules_result=rules_result,
        fraud_result=fraud_result,
        adjuster_feedback=state.get("adjuster_feedback"),
    )

    event_bus.publish(
        session_id,
        "agent_thought",
        {
            "node": "synthesize_node",
            "agent_recommendation": recommendation,
            "reasoning": reasoning,
        },
    )

    notification_ids = list(state.get("notification_ids") or [])
    policy_label = extracted.get("policy_number") or "UNKNOWN"
    new_claim_notif = await create_notification(
        {
            "recipient_role": "MANAGER",
            "session_id": session_id,
            "type": "NEW_CLAIM",
            "severity": "info",
            "title": f"New Claim Ready for Review ({policy_label})",
            "message": f"Recommendation: {recommendation}. {reasoning}",
        }
    )
    notification_ids.append(new_claim_notif["id"])

    risk_level = (fraud_result or {}).get("risk_level", "LOW")
    if risk_level == "HIGH" or recommendation == "HUMAN_REVIEW":
        flag_notif = await create_notification(
            {
                "recipient_role": "MANAGER",
                "session_id": session_id,
                "type": "FRAUD_FLAG",
                "severity": "critical" if risk_level == "HIGH" else "warning",
                "title": f"Manager Attention Required ({policy_label})",
                "message": f"Risk level: {risk_level}. {reasoning}",
            }
        )
        notification_ids.append(flag_notif["id"])

    latency_ms = int((time.perf_counter() - t0) * 1000)
    trace = _append_trace(
        state,
        node="synthesize_node",
        status="COMPLETED",
        latency_ms=latency_ms,
        summary=f"Recommendation={recommendation}; status=AWAITING_HUMAN_APPROVAL.",
    )

    event_bus.publish(
        session_id,
        "awaiting_approval",
        {
            "node": "synthesize_node",
            "agent_recommendation": recommendation,
            "status": "AWAITING_HUMAN_APPROVAL",
        },
    )
    event_bus.close_stream(session_id)

    return {
        "agent_recommendation": recommendation,
        "reasoning": reasoning,
        "status": "AWAITING_HUMAN_APPROVAL",
        "notification_ids": notification_ids,
        "execution_trace": trace,
    }


async def finalize_node(state: ClaimAgentState) -> dict[str, Any]:
    """Node 5: Persist final decision, notify customer, and dispatch email."""
    session_id = state["session_id"]
    t0 = time.perf_counter()
    event_bus.publish(
        session_id,
        "step_started",
        {"node": "finalize_node", "message": "Finalizing claim decision and notifying customer."},
    )

    extracted = state.get("extracted_claim") or {}
    policy_details = state.get("policy_details") or {}
    rules_result = state.get("rules_result") or {}
    fraud_result = state.get("fraud_result") or {}
    human_decision = state.get("human_decision") or "REJECTED"
    reviewer_notes = state.get("reviewer_notes") or ""
    agent_rec = state.get("agent_recommendation") or "HUMAN_REVIEW"
    customer_user_id = state.get("customer_user_id")

    payout = rules_result.get("payout_breakdown") or {}
    net_payable = (
        float(payout.get("net_payable_estimate", 0.0))
        if human_decision == "APPROVED"
        else 0.0
    )

    if policy_details.get("found"):
        claim_record = {
            "session_id": session_id,
            "customer_user_id": customer_user_id,
            "policy_number": policy_details["policy_number"],
            "incident_date": extracted.get("incident_date") or date.today().isoformat(),
            "damage_type": extracted.get("damage_type") or "other",
            "claimed_amount": float(extracted.get("claimed_amount") or 0.0),
            "net_payable": net_payable,
            "fraud_score": fraud_result.get("fraud_score"),
            "risk_level": fraud_result.get("risk_level"),
            "agent_recommendation": agent_rec,
            "final_decision": human_decision,
            "was_overridden": human_decision != agent_rec,
            "reviewer_notes": reviewer_notes,
            "resolved_at": datetime.now(timezone.utc).isoformat(),
        }
        await save_claim_decision(claim_record)

    notification_ids = list(state.get("notification_ids") or [])
    if customer_user_id:
        cust_notif = await create_notification(
            {
                "recipient_role": "CUSTOMER",
                "recipient_user_id": customer_user_id,
                "session_id": session_id,
                "type": "DECISION_SENT",
                "severity": "info" if human_decision == "APPROVED" else "warning",
                "title": f"Claim {human_decision}",
                "message": (
                    f"Your claim (session {session_id[:8]}) has been {human_decision}. "
                    f"{reviewer_notes}".strip()
                ),
            }
        )
        notification_ids.append(cust_notif["id"])

    holder_email = policy_details.get("holder_email")
    holder_name = policy_details.get("holder_name") or extracted.get("claimant_name") or "Valued Policyholder"
    if not holder_email and customer_user_id:
        user_rec = await get_user_by_id(customer_user_id)
        if user_rec:
            holder_email = user_rec.get("email")
            holder_name = user_rec.get("full_name") or holder_name

    email_dispatch = None
    if holder_email:
        email_dispatch = await send_decision_email(
            holder_email=holder_email,
            holder_name=holder_name,
            policy_number=str(extracted.get("policy_number") or "N/A"),
            session_id=session_id,
            final_decision=human_decision,
            payout_breakdown=payout,
            reviewer_notes=reviewer_notes,
            reasoning=state.get("reasoning"),
        )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    trace = _append_trace(
        state,
        node="finalize_node",
        status="COMPLETED",
        latency_ms=latency_ms,
        summary=f"Final decision {human_decision} committed; email_dispatched={email_dispatch is not None}.",
    )

    return {
        "status": "COMPLETED",
        "notification_ids": notification_ids,
        "email_dispatch": email_dispatch,
        "execution_trace": trace,
    }


def build_claim_graph() -> StateGraph:
    """Build the uncompiled LangGraph StateGraph for claim adjudication."""
    workflow = StateGraph(ClaimAgentState)
    workflow.add_node("ingest_node", ingest_node)
    workflow.add_node("verify_policy_node", verify_policy_node)
    workflow.add_node("adjudicate_node", adjudicate_node)
    workflow.add_node("synthesize_node", synthesize_node)
    workflow.add_node("finalize_node", finalize_node)

    workflow.add_edge(START, "ingest_node")
    workflow.add_conditional_edges(
        "ingest_node",
        route_after_ingest,
        {
            "verify_policy_node": "verify_policy_node",
            "synthesize_node": "synthesize_node",
        },
    )
    workflow.add_conditional_edges(
        "verify_policy_node",
        route_after_verify,
        {
            "adjudicate_node": "adjudicate_node",
            "synthesize_node": "synthesize_node",
        },
    )
    workflow.add_edge("adjudicate_node", "synthesize_node")
    workflow.add_edge("synthesize_node", "finalize_node")
    workflow.add_edge("finalize_node", END)
    return workflow


async def run_claim_analysis(
    *,
    session_id: str,
    customer_user_id: str | None,
    file_paths: list[str],
    form_notes: str = "",
) -> ClaimAgentState:
    """Run the claim graph from START until the HITL interrupt before finalize_node."""
    graph = await get_compiled_graph()
    event_bus.reset(session_id)
    config = {"configurable": {"thread_id": session_id}}
    initial_state: ClaimAgentState = {
        "session_id": session_id,
        "customer_user_id": customer_user_id,
        "file_paths": file_paths,
        "form_notes": form_notes,
        "execution_trace": [],
        "notification_ids": [],
        "status": "PROCESSING",
    }
    await graph.ainvoke(initial_state, config=config)
    snapshot = await graph.aget_state(config)
    return dict(snapshot.values)


async def re_evaluate_claim(
    *,
    session_id: str,
    field_overrides: dict[str, Any],
    adjuster_feedback: str = "",
) -> ClaimAgentState:
    """Mutate checkpointed state with overrides and re-enter at verify_policy_node."""
    graph = await get_compiled_graph()
    config = {"configurable": {"thread_id": session_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        raise KeyError(f"Session '{session_id}' not found.")

    current_values = dict(snapshot.values)
    updated_extracted = _apply_field_overrides(
        current_values.get("extracted_claim") or {},
        field_overrides,
    )
    event_bus.reset(session_id)

    # Update state as if emitted by ingest_node so execution resumes at verify_policy_node.
    await graph.aupdate_state(
        config,
        values={
            "extracted_claim": updated_extracted,
            "field_overrides": field_overrides,
            "adjuster_feedback": adjuster_feedback,
            "short_circuited": False,
            "short_circuit_reason": None,
            "status": "PROCESSING",
        },
        as_node="ingest_node",
    )
    await graph.ainvoke(None, config=config)
    new_snapshot = await graph.aget_state(config)
    return dict(new_snapshot.values)


async def finalize_claim(
    *,
    session_id: str,
    human_decision: Literal["APPROVED", "REJECTED"],
    reviewer_notes: str = "",
) -> ClaimAgentState:
    """Resume the interrupted graph at finalize_node with the manager's decision."""
    graph = await get_compiled_graph()
    config = {"configurable": {"thread_id": session_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        raise KeyError(f"Session '{session_id}' not found.")
    if "finalize_node" not in (snapshot.next or ()):
        raise ValueError(
            f"Session '{session_id}' is not awaiting human approval (next={snapshot.next})."
        )

    await graph.aupdate_state(
        config,
        values={
            "human_decision": human_decision,
            "reviewer_notes": reviewer_notes,
        },
    )
    await graph.ainvoke(None, config=config)
    final_snapshot = await graph.aget_state(config)
    return dict(final_snapshot.values)


async def get_claim_state(session_id: str) -> ClaimAgentState | None:
    """Fetch the persisted LangGraph state for *session_id*."""
    graph = await get_compiled_graph()
    config = {"configurable": {"thread_id": session_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        return None
    return dict(snapshot.values)
