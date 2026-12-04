import pytest
from src.rules import calculate_fraud_risk, evaluate_policy_rules


@pytest.fixture
def base_policy():
    return {
        "policy_number": "POL-1001",
        "status": "ACTIVE",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "waiting_period_days": 15,
        "covered_damages": ["collision", "hail", "theft"],
        "exclusions": ["hail", "wear_and_tear"],  # 'hail' intentionally in both to test precedence
        "deductible": 500.0,
        "coverage_limit": 10000.0,
    }


@pytest.fixture
def base_claim():
    return {
        "claim_id": "CLM-5001",
        "policy_number": "POL-1001",
        "incident_date": "2026-03-01",
        "filing_date": "2026-03-05",
        "damage_type": "collision",
        "claimed_amount": 3500.0,
        "extraction_confidence": 0.95,
        "line_items": [{"description": "Bumper replacement", "amount": 3500.0}],
        "visual_assessment": {"matches_claimed_type": True, "confidence": 0.92},
    }


@pytest.fixture
def no_duplicate():
    return {"is_exact_duplicate": False, "is_near_duplicate": False}


# --- Rules Engine Tests ---

def test_all_rules_pass(base_claim, base_policy, no_duplicate):
    res = evaluate_policy_rules(base_claim, base_policy, no_duplicate)
    assert res["passed_all_rules"] is True
    assert len(res["passed_rules"]) == 6
    assert len(res["failed_rules"]) == 0
    assert res["payout_breakdown"] == {
        "claimed_amount": 3500.0,
        "deductible": 500.0,
        "coverage_limit": 10000.0,
        "net_payable_estimate": 3000.0,
    }


def test_exclusion_overrides_covered_damage(base_claim, base_policy, no_duplicate):
    base_claim["damage_type"] = "hail"
    res = evaluate_policy_rules(base_claim, base_policy, no_duplicate)
    assert res["passed_all_rules"] is False
    failed_codes = [r["code"] for r in res["failed_rules"]]
    assert "RULE_COVERAGE_ELIGIBLE" in failed_codes


def test_unlisted_damage_fails(base_claim, base_policy, no_duplicate):
    base_claim["damage_type"] = "flood"
    res = evaluate_policy_rules(base_claim, base_policy, no_duplicate)
    assert res["passed_all_rules"] is False
    assert any(r["code"] == "RULE_COVERAGE_ELIGIBLE" for r in res["failed_rules"])


def test_exact_boundary_cutoffs(base_claim, base_policy, no_duplicate):
    # Exact waiting period boundary (15 days after 2026-01-01 = 2026-01-16)
    base_claim["incident_date"] = "2026-01-16"
    # Exact 90-day filing window boundary (2026-01-16 + 90 days = 2026-04-16)
    base_claim["filing_date"] = "2026-04-16"
    # Exact coverage limit boundary
    base_claim["claimed_amount"] = 10000.0

    res = evaluate_policy_rules(base_claim, base_policy, no_duplicate)
    assert res["passed_all_rules"] is True
    assert res["payout_breakdown"]["net_payable_estimate"] == 9500.0


def test_multiple_rule_failures_no_short_circuit(base_claim, base_policy):
    base_policy["status"] = "EXPIRED"
    base_claim["incident_date"] = "2026-01-05"  # Fails waiting period (4 < 15)
    base_claim["filing_date"] = "2026-05-01"    # Fails 90-day filing window
    base_claim["claimed_amount"] = 400.0        # Fails deductible (> 500)
    dup = {"is_exact_duplicate": True, "matched_claim_id": "CLM-0001"}

    res = evaluate_policy_rules(base_claim, base_policy, dup)
    assert res["passed_all_rules"] is False
    failed_codes = {r["code"] for r in res["failed_rules"]}
    assert failed_codes == {
        "RULE_POLICY_ACTIVE",
        "RULE_WAITING_PERIOD",
        "RULE_AMOUNT_VALID",
        "RULE_NO_EXACT_DUPLICATE",
        "RULE_FILING_WINDOW",
    }
    assert res["payout_breakdown"]["net_payable_estimate"] == 0.0


# --- Fraud Scorer Tests ---

def test_low_risk_clean_claim(base_claim, base_policy, no_duplicate):
    res = calculate_fraud_risk(base_claim, base_policy, no_duplicate, prior_claims_12m=0)
    assert res["fraud_score"] == 0
    assert res["risk_level"] == "LOW"
    assert res["triggered_flags"] == []


def test_medium_risk_and_boundary_thresholds(base_claim, base_policy, no_duplicate):
    # Early tenure exact boundary (14 days) -> +30
    base_claim["incident_date"] = "2026-01-15"
    base_claim["filing_date"] = "2026-01-20"  # Within 90-day window
    # Limit maximization exact boundary (0.85 * 10000 = 8500) -> +25
    base_claim["claimed_amount"] = 8500.0
    base_claim["line_items"] = [{"description": "Repair", "amount": 8500.0}]

    res = calculate_fraud_risk(base_claim, base_policy, no_duplicate)
    assert res["fraud_score"] == 55
    assert res["risk_level"] == "MEDIUM"
    assert {f["code"] for f in res["triggered_flags"]} == {
        "FLAG_EARLY_TENURE",
        "FLAG_LIMIT_MAXIMIZATION",
    }


def test_visual_mismatch_and_doc_anomalies(base_claim, base_policy, no_duplicate):
    base_claim["visual_assessment"] = {"matches_claimed_type": False}  # +35
    base_claim["extraction_confidence"] = 0.60                           # +20
    base_claim["line_items"] = [{"description": "Repair", "amount": 100.0}]  # Diverges > $1

    res = calculate_fraud_risk(base_claim, base_policy, no_duplicate)
    assert res["fraud_score"] == 55
    assert {f["code"] for f in res["triggered_flags"]} == {
        "FLAG_VISUAL_MISMATCH",
        "FLAG_DOC_ANOMALY",
    }


def test_score_capped_at_100_and_high_risk(base_claim, base_policy):
    base_claim["incident_date"] = "2026-01-02"  # +30
    base_claim["filing_date"] = "2026-03-10"    # +20 (>30 days)
    base_claim["claimed_amount"] = 9500.0       # +25 (>=85%)
    base_claim["visual_assessment"] = {"matches_claimed_type": False}  # +35
    dup = {"is_exact_duplicate": True, "matched_claim_id": "CLM-999"}  # +50

    res = calculate_fraud_risk(base_claim, base_policy, dup, prior_claims_12m=4)  # +20
    assert res["fraud_score"] == 100
    assert res["risk_level"] == "HIGH"


def test_near_duplicate_flag(base_claim, base_policy):
    dup = {"is_exact_duplicate": False, "is_near_duplicate": True, "matched_claim_id": "CLM-888"}
    res = calculate_fraud_risk(base_claim, base_policy, dup)
    assert res["fraud_score"] == 35
    assert res["risk_level"] == "MEDIUM"
    assert res["triggered_flags"][0]["code"] == "FLAG_NEAR_DUPLICATE"