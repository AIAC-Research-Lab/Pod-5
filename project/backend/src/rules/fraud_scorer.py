from typing import Any, Literal
from .schemas import ClaimInput, DuplicateCheckInput, FraudFlag, PolicyInput

DEFAULT_FRAUD_WEIGHTS: dict[str, int] = {
    "FLAG_EARLY_TENURE": 30,
    "FLAG_LIMIT_MAXIMIZATION": 25,
    "FLAG_DELAYED_REPORTING": 20,
    "FLAG_EXACT_DUPLICATE": 50,
    "FLAG_NEAR_DUPLICATE": 35,
    "FLAG_HIGH_CLAIM_FREQUENCY": 20,
    "FLAG_VISUAL_MISMATCH": 35,
    "FLAG_DOC_ANOMALY": 20,
}


def _determine_risk_level(score: int) -> Literal["LOW", "MEDIUM", "HIGH"]:
    if score >= 65:
        return "HIGH"
    if score >= 30:
        return "MEDIUM"
    return "LOW"


def calculate_fraud_risk(
    claim_data: dict[str, Any],
    policy_data: dict[str, Any],
    duplicate_check: dict[str, Any],
    prior_claims_12m: int = 0,
    weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    claim = ClaimInput.model_validate(claim_data)
    policy = PolicyInput.model_validate(policy_data)
    dup = DuplicateCheckInput.model_validate(duplicate_check)
    w = {**DEFAULT_FRAUD_WEIGHTS, **(weights or {})}

    triggered_flags: list[dict[str, Any]] = []

    def add_flag(code: str, title: str, message: str, severity: Literal["info", "warning", "critical"]) -> None:
        pts = w[code]
        triggered_flags.append(
            FraudFlag(
                code=code,
                title=title,
                message=message,
                severity=severity,
                points=pts,
            ).model_dump()
        )

    # 1. FLAG_EARLY_TENURE: Incident within 14 days of start_date
    tenure_days = (claim.incident_date - policy.start_date).days
    if 0 <= tenure_days <= 14:
        add_flag(
            "FLAG_EARLY_TENURE",
            "Early Policy Tenure Incident",
            f"Incident occurred {tenure_days} days after policy inception (threshold: <= 14 days).",
            "warning",
        )

    # 2. FLAG_LIMIT_MAXIMIZATION: claimed_amount >= 0.85 * coverage_limit
    if claim.claimed_amount >= 0.85 * policy.coverage_limit:
        pct = (claim.claimed_amount / policy.coverage_limit) * 100
        add_flag(
            "FLAG_LIMIT_MAXIMIZATION",
            "Policy Limit Maximization",
            f"Claimed amount (${claim.claimed_amount:,.2f}) is {pct:.1f}% of coverage limit (${policy.coverage_limit:,.2f}).",
            "warning",
        )

    # 3. FLAG_DELAYED_REPORTING: Filed > 30 days after incident
    filing_delay = (claim.filing_date - claim.incident_date).days
    if filing_delay > 30:
        add_flag(
            "FLAG_DELAYED_REPORTING",
            "Delayed Claim Reporting",
            f"Claim was filed {filing_delay} days after the incident (threshold: > 30 days).",
            "warning",
        )

    # 4. FLAG_EXACT_DUPLICATE / FLAG_NEAR_DUPLICATE
    if dup.is_exact_duplicate:
        add_flag(
            "FLAG_EXACT_DUPLICATE",
            "Exact Duplicate Claim Detected",
            f"Matches existing claim {dup.matched_claim_id or 'record'} identically.",
            "critical",
        )
    elif dup.is_near_duplicate:
        add_flag(
            "FLAG_NEAR_DUPLICATE",
            "Near-Duplicate Claim Detected",
            f"High similarity to existing claim {dup.matched_claim_id or 'record'}.",
            "warning",
        )

    # 5. FLAG_HIGH_CLAIM_FREQUENCY: prior_claims_12m >= 3
    if prior_claims_12m >= 3:
        add_flag(
            "FLAG_HIGH_CLAIM_FREQUENCY",
            "High Prior Claim Frequency",
            f"Policyholder has {prior_claims_12m} prior claims in the past 12 months (threshold: >= 3).",
            "warning",
        )

    # 6. FLAG_VISUAL_MISMATCH: visual_assessment["matches_claimed_type"] is False
    if claim.visual_assessment is not None and claim.visual_assessment.matches_claimed_type is False:
        add_flag(
            "FLAG_VISUAL_MISMATCH",
            "Visual Damage Evidence Mismatch",
            "Uploaded visual evidence does not match the claimed damage type.",
            "critical",
        )

    # 7. FLAG_DOC_ANOMALY: extraction_confidence < 0.75 OR line_items sum diverges > $1.00
    low_confidence = claim.extraction_confidence < 0.75
    line_item_divergence = False
    if claim.line_items:
        items_total = sum(item.amount for item in claim.line_items)
        if abs(items_total - claim.claimed_amount) > 1.00:
            line_item_divergence = True

    if low_confidence or line_item_divergence:
        reasons = []
        if low_confidence:
            reasons.append(f"low OCR confidence ({claim.extraction_confidence:.2f} < 0.75)")
        if line_item_divergence:
            reasons.append("itemized bill total diverges from claimed amount by > $1.00")
        add_flag(
            "FLAG_DOC_ANOMALY",
            "Document Extraction or Billing Anomaly",
            "Anomaly detected: " + " and ".join(reasons) + ".",
            "warning",
        )

    raw_score = sum(flag["points"] for flag in triggered_flags)
    bounded_score = min(100, max(0, raw_score))

    return {
        "fraud_score": bounded_score,
        "risk_level": _determine_risk_level(bounded_score),
        "triggered_flags": triggered_flags,
    }