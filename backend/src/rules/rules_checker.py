from typing import Any
from .schemas import (
    ClaimInput,
    DuplicateCheckInput,
    PolicyInput,
    RuleResult,
)


def evaluate_policy_rules(
    claim_data: dict[str, Any],
    policy_data: dict[str, Any],
    duplicate_check: dict[str, Any],
) -> dict[str, Any]:
    claim = ClaimInput.model_validate(claim_data)
    policy = PolicyInput.model_validate(policy_data)
    dup = DuplicateCheckInput.model_validate(duplicate_check)

    passed_rules: list[dict[str, Any]] = []
    failed_rules: list[dict[str, Any]] = []

    def record(passed: bool, rule: RuleResult) -> None:
        if passed:
            passed_rules.append(rule.model_dump())
        else:
            failed_rules.append(rule.model_dump())

    # 1. RULE_POLICY_ACTIVE
    is_active = (
        policy.status.upper() == "ACTIVE"
        and policy.start_date <= claim.incident_date <= policy.end_date
    )
    record(
        is_active,
        RuleResult(
            code="RULE_POLICY_ACTIVE",
            title="Policy Active Status & Coverage Window",
            message=(
                f"Policy {policy.policy_number} is active on incident date {claim.incident_date}."
                if is_active
                else f"Policy {policy.policy_number} (status: {policy.status}) was not active on {claim.incident_date}."
            ),
            severity="info" if is_active else "critical",
        ),
    )

    # 2. RULE_WAITING_PERIOD
    days_since_start = (claim.incident_date - policy.start_date).days
    passed_waiting = days_since_start >= policy.waiting_period_days
    record(
        passed_waiting,
        RuleResult(
            code="RULE_WAITING_PERIOD",
            title="Policy Waiting Period Compliance",
            message=(
                f"Incident occurred {days_since_start} days after start date (minimum required: {policy.waiting_period_days} days)."
                if passed_waiting
                else f"Incident occurred {days_since_start} days after start date, within the {policy.waiting_period_days}-day waiting period."
            ),
            severity="info" if passed_waiting else "critical",
        ),
    )

    # 3. RULE_COVERAGE_ELIGIBLE (Exclusions always take precedence)
    damage_norm = claim.damage_type.strip().lower()
    covered_norm = {d.strip().lower() for d in policy.covered_damages}
    exclusions_norm = {e.strip().lower() for e in policy.exclusions}

    is_excluded = damage_norm in exclusions_norm
    is_covered = damage_norm in covered_norm and not is_excluded
    if is_excluded:
        cov_msg = f"Damage type '{claim.damage_type}' is explicitly excluded under the policy."
    elif is_covered:
        cov_msg = f"Damage type '{claim.damage_type}' is covered under the policy."
    else:
        cov_msg = f"Damage type '{claim.damage_type}' is not listed under covered damages."

    record(
        is_covered,
        RuleResult(
            code="RULE_COVERAGE_ELIGIBLE",
            title="Damage Type Coverage & Exclusions",
            message=cov_msg,
            severity="info" if is_covered else "critical",
        ),
    )

    # 4. RULE_AMOUNT_VALID
    amount_valid = (
        claim.claimed_amount > policy.deductible
        and claim.claimed_amount <= policy.coverage_limit
    )
    record(
        amount_valid,
        RuleResult(
            code="RULE_AMOUNT_VALID",
            title="Claimed Amount Within Deductible & Limit Bounds",
            message=(
                f"Claimed amount (${claim.claimed_amount:,.2f}) exceeds deductible (${policy.deductible:,.2f}) and is within limit (${policy.coverage_limit:,.2f})."
                if amount_valid
                else f"Claimed amount (${claim.claimed_amount:,.2f}) must be strictly greater than deductible (${policy.deductible:,.2f}) and at most coverage limit (${policy.coverage_limit:,.2f})."
            ),
            severity="info" if amount_valid else "warning",
        ),
    )

    # 5. RULE_NO_EXACT_DUPLICATE
    no_exact_dup = not dup.is_exact_duplicate
    record(
        no_exact_dup,
        RuleResult(
            code="RULE_NO_EXACT_DUPLICATE",
            title="Duplicate Claim Check",
            message=(
                "No exact duplicate claim found."
                if no_exact_dup
                else f"Exact duplicate of existing claim ({dup.matched_claim_id or 'unknown'})."
            ),
            severity="info" if no_exact_dup else "critical",
        ),
    )

    # 6. RULE_FILING_WINDOW
    days_to_file = (claim.filing_date - claim.incident_date).days
    within_window = 0 <= days_to_file <= 90
    record(
        within_window,
        RuleResult(
            code="RULE_FILING_WINDOW",
            title="90-Day Timely Filing Window",
            message=(
                f"Claim filed {days_to_file} days after incident (within 0–90 day limit)."
                if within_window
                else f"Invalid filing delay of {days_to_file} days (must be between 0 and 90 days after incident)."
            ),
            severity="info" if within_window else "critical",
        ),
    )

    # Payout Breakdown Calculation
    capped_amount = min(claim.claimed_amount, policy.coverage_limit)
    net_payable = max(0.0, round(capped_amount - policy.deductible, 2))

    return {
        "passed_all_rules": len(failed_rules) == 0,
        "payout_breakdown": {
            "claimed_amount": round(claim.claimed_amount, 2),
            "deductible": round(policy.deductible, 2),
            "coverage_limit": round(policy.coverage_limit, 2),
            "net_payable_estimate": net_payable,
        },
        "passed_rules": passed_rules,
        "failed_rules": failed_rules,
    }