"""Idempotent database seed module for Member 2 (Database Architecture).

Populates initial development users, insurance policies, and historical claims
into an already-migrated database without calling ``Base.metadata.create_all()``.

Run from ``backend/`` (or with ``PYTHONPATH=backend``) after applying Alembic
migrations:
    ``python -m src.database.seed``

Development credentials:
    - Override default dev passwords via ``SEED_MANAGER_PASSWORD`` and
      ``SEED_CUSTOMER_PASSWORD`` environment variables.
    - Passwords are stored using PBKDF2-HMAC-SHA256 in the self-describing format:
      ``pbkdf2_sha256$<iterations>$<salt_hex>$<digest_hex>``
      so the authentication team can verify hashes later with ``hashlib.pbkdf2_hmac``
      and ``hmac.compare_digest``.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import (
    ClaimDecision,
    ClaimHistory,
    Policy,
    PolicyStatus,
    User,
    UserRole,
)
from .session import dispose_engine, get_session

logger = logging.getLogger(__name__)

# Stable UUIDv5 namespace for deterministic seeded primary keys.
_SEED_NAMESPACE = uuid.UUID("7f3d5a90-2b6c-4a1e-9d12-8c5a0e4b1100")

_PBKDF2_ALGORITHM = "pbkdf2_sha256"
_PBKDF2_ITERATIONS = 600_000
_REQUIRED_TABLES = frozenset({"policies", "users", "claim_history"})

_DEFAULT_MANAGER_PASSWORD = "DevManagerPass!2026"
_DEFAULT_CUSTOMER_PASSWORD = "DevCustomerPass!2026"


@dataclass(frozen=True)
class SeedSummary:
    """Counts of records inserted vs. already present during a seed run."""

    policies_inserted: int = 0
    policies_existing: int = 0
    users_inserted: int = 0
    users_existing: int = 0
    claims_inserted: int = 0
    claims_existing: int = 0


def hash_password(
    password: str,
    *,
    iterations: int = _PBKDF2_ITERATIONS,
) -> str:
    """Hash *password* with PBKDF2-HMAC-SHA256 and a random 16-byte salt.

    Format: ``pbkdf2_sha256$<iterations>$<salt_hex>$<digest_hex>``
    """
    if not password:
        raise ValueError("Password to hash must not be empty.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return f"{_PBKDF2_ALGORITHM}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify *password* against a hash produced by :func:`hash_password`."""
    try:
        scheme, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if scheme != _PBKDF2_ALGORITHM:
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)


def _deterministic_uuid(key: str) -> uuid.UUID:
    """Generate a repeatable UUIDv5 from a stable seed *key*."""
    return uuid.uuid5(_SEED_NAMESPACE, key)


def _utc(year: int, month: int, day: int, hour: int = 12) -> datetime:
    """Construct a UTC timezone-aware datetime for seed fixtures."""
    return datetime(year, month, day, hour, 0, 0, tzinfo=timezone.utc)


def _build_policy_definitions() -> list[dict[str, Any]]:
    """Return 22 realistic, fictional policies covering required scenarios."""
    return [
        {
            "policy_number": "POL-AUTO-1001",
            "holder_name": "Jordan Rivera",
            "holder_email": "customer@insureai.dev",
            "policy_type": "AUTO",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 1, 15),
            "end_date": date(2027, 1, 15),
            "coverage_limit": Decimal("75000.00"),
            "deductible": Decimal("500.00"),
            "waiting_period_days": 14,
            "covered_damages": ["collision", "comprehensive", "theft", "windshield_glass"],
            "exclusions": ["racing", "intentional_damage", "commercial_rideshare"],
        },
        {
            "policy_number": "POL-AUTO-1002",
            "holder_name": "Elena Vance",
            "holder_email": "elena.vance@example.com",
            "policy_type": "AUTO",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 6, 1),
            "end_date": date(2027, 6, 1),
            "coverage_limit": Decimal("50000.00"),
            "deductible": Decimal("1000.00"),
            "waiting_period_days": 0,
            "covered_damages": ["collision", "theft", "hail_damage"],
            "exclusions": ["dui_incident", "wear_and_tear"],
        },
        {
            "policy_number": "POL-AUTO-1003",
            "holder_name": "Devon Brooks",
            "holder_email": "devon.brooks@example.com",
            "policy_type": "AUTO",
            "status": PolicyStatus.EXPIRED,
            "start_date": date(2024, 1, 1),
            "end_date": date(2025, 12, 31),
            "coverage_limit": Decimal("40000.00"),
            "deductible": Decimal("750.00"),
            "waiting_period_days": 15,
            "covered_damages": ["collision", "windshield_glass"],
            "exclusions": ["offroad_use", "racing"],
        },
        {
            "policy_number": "POL-AUTO-1004",
            "holder_name": "Nadia Patel",
            "holder_email": "nadia.patel@example.com",
            "policy_type": "AUTO",
            "status": PolicyStatus.CANCELLED,
            "start_date": date(2025, 3, 1),
            "end_date": date(2026, 3, 1),
            "coverage_limit": Decimal("60000.00"),
            "deductible": Decimal("500.00"),
            "waiting_period_days": 14,
            "covered_damages": ["collision", "theft", "fire"],
            "exclusions": ["unlicensed_driver", "intentional_damage"],
        },
        {
            "policy_number": "POL-AUTO-1005",
            "holder_name": "Tariq Al-Mansoor",
            "holder_email": "tariq.mansoor@example.com",
            "policy_type": "AUTO",
            "status": PolicyStatus.SUSPENDED,
            "start_date": date(2025, 9, 1),
            "end_date": date(2027, 9, 1),
            "coverage_limit": Decimal("100000.00"),
            "deductible": Decimal("2500.00"),
            "waiting_period_days": 30,
            "covered_damages": ["collision", "comprehensive", "theft"],
            "exclusions": ["commercial_delivery", "racing"],
        },
        {
            "policy_number": "POL-HOME-2001",
            "holder_name": "Marcus Chen",
            "holder_email": "marcus.chen@example.com",
            "policy_type": "HOME",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 2, 1),
            "end_date": date(2027, 2, 1),
            "coverage_limit": Decimal("450000.00"),
            "deductible": Decimal("2500.00"),
            "waiting_period_days": 30,
            "covered_damages": ["fire", "smoke", "water_pipe_burst", "windstorm", "theft"],
            "exclusions": ["flood", "earthquake", "neglect"],
        },
        {
            "policy_number": "POL-HOME-2002",
            "holder_name": "Claire Lindqvist",
            "holder_email": "claire.lindqvist@example.com",
            "policy_type": "HOME",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2026, 11, 20),
            "end_date": date(2027, 11, 20),
            "coverage_limit": Decimal("350000.00"),
            "deductible": Decimal("10000.00"),
            "waiting_period_days": 60,
            "covered_damages": ["fire", "hail_damage", "vandalism"],
            "exclusions": ["flood", "mold", "pest_damage"],
        },
        {
            "policy_number": "POL-HOME-2003",
            "holder_name": "Samuel Okafor",
            "holder_email": "samuel.okafor@example.com",
            "policy_type": "HOME",
            "status": PolicyStatus.EXPIRED,
            "start_date": date(2024, 5, 1),
            "end_date": date(2025, 5, 1),
            "coverage_limit": Decimal("275000.00"),
            "deductible": Decimal("1500.00"),
            "waiting_period_days": 30,
            "covered_damages": ["fire", "theft", "water_pipe_burst"],
            "exclusions": ["flood", "war"],
        },
        {
            "policy_number": "POL-HOME-2004",
            "holder_name": "Hannah Gallagher",
            "holder_email": "hannah.gallagher@example.com",
            "policy_type": "HOME",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 7, 10),
            "end_date": date(2027, 7, 10),
            "coverage_limit": Decimal("600000.00"),
            "deductible": Decimal("5000.00"),
            "waiting_period_days": 30,
            "covered_damages": ["fire", "windstorm", "hail_damage", "theft"],
            "exclusions": ["sinkhole", "earthquake"],
        },
        {
            "policy_number": "POL-HOME-2005",
            "holder_name": "Victor Morales",
            "holder_email": "victor.morales@example.com",
            "policy_type": "HOME",
            "status": PolicyStatus.CANCELLED,
            "start_date": date(2025, 4, 1),
            "end_date": date(2026, 4, 1),
            "coverage_limit": Decimal("220000.00"),
            "deductible": Decimal("1000.00"),
            "waiting_period_days": 14,
            "covered_damages": ["fire", "smoke", "theft"],
            "exclusions": ["flood", "vacant_property_over_60d"],
        },
        {
            "policy_number": "POL-HLTH-3001",
            "holder_name": "Priya Nair",
            "holder_email": "priya.nair@example.com",
            "policy_type": "HEALTH",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 1, 1),
            "end_date": date(2027, 1, 1),
            "coverage_limit": Decimal("250000.00"),
            "deductible": Decimal("1500.00"),
            "waiting_period_days": 90,
            "covered_damages": ["hospitalization", "surgery", "diagnostic_imaging"],
            "exclusions": ["cosmetic_surgery", "experimental_treatment"],
        },
        {
            "policy_number": "POL-HLTH-3002",
            "holder_name": "Lucas Moreau",
            "holder_email": "lucas.moreau@example.com",
            "policy_type": "HEALTH",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2026, 10, 15),
            "end_date": date(2027, 10, 15),
            "coverage_limit": Decimal("150000.00"),
            "deductible": Decimal("7500.00"),
            "waiting_period_days": 180,
            "covered_damages": ["hospitalization", "dental_emergency"],
            "exclusions": ["preexisting_within_waiting_period", "elective_dental"],
        },
        {
            "policy_number": "POL-HLTH-3003",
            "holder_name": "Mei-Ling Zhou",
            "holder_email": "meiling.zhou@example.com",
            "policy_type": "HEALTH",
            "status": PolicyStatus.SUSPENDED,
            "start_date": date(2025, 8, 1),
            "end_date": date(2027, 8, 1),
            "coverage_limit": Decimal("180000.00"),
            "deductible": Decimal("2000.00"),
            "waiting_period_days": 60,
            "covered_damages": ["hospitalization", "emergency_transport"],
            "exclusions": ["cosmetic_surgery", "out_of_network_non_emergency"],
        },
        {
            "policy_number": "POL-HLTH-3004",
            "holder_name": "Owen MacLeod",
            "holder_email": "owen.macleod@example.com",
            "policy_type": "HEALTH",
            "status": PolicyStatus.EXPIRED,
            "start_date": date(2024, 2, 1),
            "end_date": date(2025, 2, 1),
            "coverage_limit": Decimal("100000.00"),
            "deductible": Decimal("500.00"),
            "waiting_period_days": 30,
            "covered_damages": ["hospitalization", "prescription_trauma"],
            "exclusions": ["experimental_treatment"],
        },
        {
            "policy_number": "POL-RENT-4001",
            "holder_name": "Sophia Alvarez",
            "holder_email": "sophia.alvarez@example.com",
            "policy_type": "RENTERS",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 5, 15),
            "end_date": date(2027, 5, 15),
            "coverage_limit": Decimal("35000.00"),
            "deductible": Decimal("250.00"),
            "waiting_period_days": 7,
            "covered_damages": ["theft", "fire", "water_pipe_burst", "smoke"],
            "exclusions": ["flood", "roommate_theft"],
        },
        {
            "policy_number": "POL-RENT-4002",
            "holder_name": "Noah Goldstein",
            "holder_email": "noah.goldstein@example.com",
            "policy_type": "RENTERS",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2026, 1, 1),
            "end_date": date(2027, 1, 1),
            "coverage_limit": Decimal("25000.00"),
            "deductible": Decimal("500.00"),
            "waiting_period_days": 14,
            "covered_damages": ["theft", "vandalism", "fire"],
            "exclusions": ["flood", "pet_damage"],
        },
        {
            "policy_number": "POL-COMM-5001",
            "holder_name": "Northstar Logistics LLC",
            "holder_email": "claims@northstar-logistics.example",
            "policy_type": "COMMERCIAL_PROPERTY",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 1, 1),
            "end_date": date(2027, 1, 1),
            "coverage_limit": Decimal("1000000.00"),
            "deductible": Decimal("10000.00"),
            "waiting_period_days": 30,
            "covered_damages": ["fire", "equipment_failure", "theft", "windstorm"],
            "exclusions": ["cyber_ransom", "employee_embezzlement"],
        },
        {
            "policy_number": "POL-COMM-5002",
            "holder_name": "Harborview Roasters Inc.",
            "holder_email": "ops@harborview-roasters.example",
            "policy_type": "COMMERCIAL_PROPERTY",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 10, 1),
            "end_date": date(2027, 10, 1),
            "coverage_limit": Decimal("500000.00"),
            "deductible": Decimal("5000.00"),
            "waiting_period_days": 45,
            "covered_damages": ["fire", "smoke", "equipment_failure"],
            "exclusions": ["flood", "wear_and_tear"],
        },
        {
            "policy_number": "POL-TRVL-6001",
            "holder_name": "Amara Mensah",
            "holder_email": "amara.mensah@example.com",
            "policy_type": "TRAVEL",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2026, 11, 1),
            "end_date": date(2027, 5, 1),
            "coverage_limit": Decimal("15000.00"),
            "deductible": Decimal("100.00"),
            "waiting_period_days": 0,
            "covered_damages": ["trip_cancellation", "baggage_loss", "medical_evacuation"],
            "exclusions": ["extreme_sports", "known_weather_advisory"],
        },
        {
            "policy_number": "POL-TRVL-6002",
            "holder_name": "Liam Kavanagh",
            "holder_email": "liam.kavanagh@example.com",
            "policy_type": "TRAVEL",
            "status": PolicyStatus.CANCELLED,
            "start_date": date(2026, 6, 1),
            "end_date": date(2026, 12, 1),
            "coverage_limit": Decimal("20000.00"),
            "deductible": Decimal("250.00"),
            "waiting_period_days": 0,
            "covered_damages": ["trip_cancellation", "baggage_loss"],
            "exclusions": ["extreme_sports"],
        },
        {
            "policy_number": "POL-CYBR-7001",
            "holder_name": "Crestline Dental Group",
            "holder_email": "security@crestline-dental.example",
            "policy_type": "CYBER",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2025, 11, 1),
            "end_date": date(2027, 11, 1),
            "coverage_limit": Decimal("300000.00"),
            "deductible": Decimal("7500.00"),
            "waiting_period_days": 30,
            "covered_damages": ["ransomware_recovery", "data_breach_response"],
            "exclusions": ["unpatched_known_cve_over_90d", "war"],
        },
        {
            "policy_number": "POL-AUTO-1006",
            "holder_name": "Grace Takahashi",
            "holder_email": "grace.takahashi@example.com",
            "policy_type": "AUTO",
            "status": PolicyStatus.ACTIVE,
            "start_date": date(2026, 11, 25),
            "end_date": date(2027, 11, 25),
            "coverage_limit": Decimal("80000.00"),
            "deductible": Decimal("1000.00"),
            "waiting_period_days": 30,
            "covered_damages": ["collision", "comprehensive", "theft"],
            "exclusions": ["racing", "wear_and_tear"],
        },
    ]


def _build_user_definitions() -> list[dict[str, Any]]:
    """Return required login profiles plus supporting repeat-claimant users."""
    manager_password = os.getenv("SEED_MANAGER_PASSWORD", _DEFAULT_MANAGER_PASSWORD)
    customer_password = os.getenv("SEED_CUSTOMER_PASSWORD", _DEFAULT_CUSTOMER_PASSWORD)

    return [
        {
            "user_id": _deterministic_uuid("user:manager@insureai.dev"),
            "email": "manager@insureai.dev",
            "password_hash": hash_password(manager_password),
            "full_name": "InsureAI Claims Manager",
            "role": UserRole.MANAGER,
            "linked_policy_number": None,
        },
        {
            "user_id": _deterministic_uuid("user:customer@insureai.dev"),
            "email": "customer@insureai.dev",
            "password_hash": hash_password(customer_password),
            "full_name": "Jordan Rivera",
            "role": UserRole.CUSTOMER,
            "linked_policy_number": "POL-AUTO-1001",
        },
        {
            "user_id": _deterministic_uuid("user:elena.vance@example.com"),
            "email": "elena.vance@example.com",
            "password_hash": hash_password(customer_password),
            "full_name": "Elena Vance",
            "role": UserRole.CUSTOMER,
            "linked_policy_number": "POL-AUTO-1002",
        },
        {
            "user_id": _deterministic_uuid("user:marcus.chen@example.com"),
            "email": "marcus.chen@example.com",
            "password_hash": hash_password(customer_password),
            "full_name": "Marcus Chen",
            "role": UserRole.CUSTOMER,
            "linked_policy_number": "POL-HOME-2001",
        },
    ]


def _build_claim_definitions() -> list[dict[str, Any]]:
    """Return 18 historical claims covering duplicates, overrides, and risk levels."""
    customer_uid = _deterministic_uuid("user:customer@insureai.dev")
    elena_uid = _deterministic_uuid("user:elena.vance@example.com")
    marcus_uid = _deterministic_uuid("user:marcus.chen@example.com")

    return [
        # 1-3: Repeat claimant (customer@insureai.dev on POL-AUTO-1001)
        {
            "session_id": "seed-claim-001",
            "customer_user_id": customer_uid,
            "policy_number": "POL-AUTO-1001",
            "incident_date": date(2025, 4, 12),
            "filing_date": _utc(2025, 4, 14),
            "damage_type": "windshield_glass",
            "claimed_amount": Decimal("950.00"),
            "net_payable": Decimal("450.00"),
            "fraud_score": 0.08,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Routine glass replacement verified with repair invoice.",
            "resolved_at": _utc(2025, 4, 15),
        },
        {
            "session_id": "seed-claim-002",
            "customer_user_id": customer_uid,
            "policy_number": "POL-AUTO-1001",
            "incident_date": date(2025, 11, 3),
            "filing_date": _utc(2025, 11, 5),
            "damage_type": "collision",
            "claimed_amount": Decimal("6400.00"),
            "net_payable": Decimal("5900.00"),
            "fraud_score": 0.22,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Police report matched body shop estimate.",
            "resolved_at": _utc(2025, 11, 8),
        },
        {
            "session_id": "seed-claim-003",
            "customer_user_id": customer_uid,
            "policy_number": "POL-AUTO-1001",
            "incident_date": date(2026, 9, 18),
            "filing_date": _utc(2026, 9, 20),
            "damage_type": "theft",
            "claimed_amount": Decimal("18500.00"),
            "net_payable": None,
            "fraud_score": 0.61,
            "risk_level": "MEDIUM",
            "agent_recommendation": "MANUAL_REVIEW",
            "final_decision": ClaimDecision.PENDING,
            "was_overridden": False,
            "reviewer_notes": "Third claim on policy within 18 months; awaiting adjuster call.",
            "resolved_at": None,
        },
        # 4-5: Exact duplicate claim scenario on POL-AUTO-1002
        {
            "session_id": "seed-claim-004",
            "customer_user_id": elena_uid,
            "policy_number": "POL-AUTO-1002",
            "incident_date": date(2026, 2, 10),
            "filing_date": _utc(2026, 2, 11, 10),
            "damage_type": "collision",
            "claimed_amount": Decimal("4200.00"),
            "net_payable": Decimal("3200.00"),
            "fraud_score": 0.14,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Initial claim approved after deductible.",
            "resolved_at": _utc(2026, 2, 13, 15),
        },
        {
            "session_id": "seed-claim-005",
            "customer_user_id": elena_uid,
            "policy_number": "POL-AUTO-1002",
            "incident_date": date(2026, 2, 10),
            "filing_date": _utc(2026, 2, 12, 9),
            "damage_type": "collision",
            "claimed_amount": Decimal("4200.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.96,
            "risk_level": "CRITICAL",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": False,
            "reviewer_notes": "Exact duplicate of seed-claim-004 (same policy, date, type, amount).",
            "resolved_at": _utc(2026, 2, 12, 14),
        },
        # 6-7: Near-duplicate claims within 14 days (6 days apart) on POL-HOME-2001
        {
            "session_id": "seed-claim-006",
            "customer_user_id": marcus_uid,
            "policy_number": "POL-HOME-2001",
            "incident_date": date(2026, 4, 2),
            "filing_date": _utc(2026, 4, 3),
            "damage_type": "water_pipe_burst",
            "claimed_amount": Decimal("11200.00"),
            "net_payable": Decimal("8700.00"),
            "fraud_score": 0.19,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Plumber invoice and moisture inspection confirmed.",
            "resolved_at": _utc(2026, 4, 6),
        },
        {
            "session_id": "seed-claim-007",
            "customer_user_id": marcus_uid,
            "policy_number": "POL-HOME-2001",
            "incident_date": date(2026, 4, 8),
            "filing_date": _utc(2026, 4, 9),
            "damage_type": "water_pipe_burst",
            "claimed_amount": Decimal("10800.00"),
            "net_payable": None,
            "fraud_score": 0.84,
            "risk_level": "HIGH",
            "agent_recommendation": "MANUAL_REVIEW",
            "final_decision": ClaimDecision.PENDING,
            "was_overridden": False,
            "reviewer_notes": "Near-duplicate claim filed within 14 days of seed-claim-006.",
            "resolved_at": None,
        },
        # 8: Overridden decision (Agent recommended REJECT -> Manager APPROVED)
        {
            "session_id": "seed-claim-008",
            "customer_user_id": marcus_uid,
            "policy_number": "POL-HOME-2001",
            "incident_date": date(2025, 8, 19),
            "filing_date": _utc(2025, 8, 21),
            "damage_type": "windstorm",
            "claimed_amount": Decimal("14500.00"),
            "net_payable": Decimal("12000.00"),
            "fraud_score": 0.58,
            "risk_level": "MEDIUM",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": True,
            "reviewer_notes": "Manager overrode initial rejection after meteorological report.",
            "resolved_at": _utc(2025, 8, 25),
        },
        # 9: Overridden decision (Agent recommended APPROVE -> Manager REJECTED)
        {
            "session_id": "seed-claim-009",
            "customer_user_id": None,
            "policy_number": "POL-HOME-2004",
            "incident_date": date(2026, 1, 20),
            "filing_date": _utc(2026, 1, 22),
            "damage_type": "hail_damage",
            "claimed_amount": Decimal("22000.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.72,
            "risk_level": "HIGH",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": True,
            "reviewer_notes": "Manager overrode after drone imagery showed pre-existing roof wear.",
            "resolved_at": _utc(2026, 1, 28),
        },
        # 10: Expired policy rejection
        {
            "session_id": "seed-claim-010",
            "customer_user_id": None,
            "policy_number": "POL-AUTO-1003",
            "incident_date": date(2026, 3, 5),
            "filing_date": _utc(2026, 3, 6),
            "damage_type": "collision",
            "claimed_amount": Decimal("5100.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.45,
            "risk_level": "MEDIUM",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": False,
            "reviewer_notes": "Incident occurred after policy end_date (2025-12-31).",
            "resolved_at": _utc(2026, 3, 7),
        },
        # 11: Cancelled policy rejection
        {
            "session_id": "seed-claim-011",
            "customer_user_id": None,
            "policy_number": "POL-AUTO-1004",
            "incident_date": date(2026, 1, 10),
            "filing_date": _utc(2026, 1, 11),
            "damage_type": "fire",
            "claimed_amount": Decimal("28000.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.89,
            "risk_level": "CRITICAL",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": False,
            "reviewer_notes": "Policy status is CANCELLED.",
            "resolved_at": _utc(2026, 1, 12),
        },
        # 12: Suspended policy pending review
        {
            "session_id": "seed-claim-012",
            "customer_user_id": None,
            "policy_number": "POL-AUTO-1005",
            "incident_date": date(2026, 5, 14),
            "filing_date": _utc(2026, 5, 15),
            "damage_type": "theft",
            "claimed_amount": Decimal("34000.00"),
            "net_payable": None,
            "fraud_score": 0.77,
            "risk_level": "HIGH",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.PENDING,
            "was_overridden": False,
            "reviewer_notes": "Policy is SUSPENDED pending billing verification.",
            "resolved_at": None,
        },
        # 13: Waiting-period violation rejection
        {
            "session_id": "seed-claim-013",
            "customer_user_id": None,
            "policy_number": "POL-AUTO-1006",
            "incident_date": date(2026, 11, 30),
            "filing_date": _utc(2026, 12, 1),
            "damage_type": "collision",
            "claimed_amount": Decimal("3900.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.68,
            "risk_level": "HIGH",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": False,
            "reviewer_notes": "Incident occurred 5 days after start_date; 30-day waiting period active.",
            "resolved_at": _utc(2026, 12, 2),
        },
        # 14: Exclusion rejection (flood on renters policy)
        {
            "session_id": "seed-claim-014",
            "customer_user_id": None,
            "policy_number": "POL-RENT-4001",
            "incident_date": date(2026, 7, 4),
            "filing_date": _utc(2026, 7, 5),
            "damage_type": "flood_damage",
            "claimed_amount": Decimal("7200.00"),
            "net_payable": Decimal("0.00"),
            "fraud_score": 0.31,
            "risk_level": "LOW",
            "agent_recommendation": "REJECT",
            "final_decision": ClaimDecision.REJECTED,
            "was_overridden": False,
            "reviewer_notes": "Flood damage is explicitly listed under policy exclusions.",
            "resolved_at": _utc(2026, 7, 6),
        },
        # 15: High-value commercial equipment failure approved
        {
            "session_id": "seed-claim-015",
            "customer_user_id": None,
            "policy_number": "POL-COMM-5001",
            "incident_date": date(2026, 6, 1),
            "filing_date": _utc(2026, 6, 3),
            "damage_type": "equipment_failure",
            "claimed_amount": Decimal("85000.00"),
            "net_payable": Decimal("75000.00"),
            "fraud_score": 0.16,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Verified industrial compressor failure; $10k deductible applied.",
            "resolved_at": _utc(2026, 6, 10),
        },
        # 16: Health hospitalization approved
        {
            "session_id": "seed-claim-016",
            "customer_user_id": None,
            "policy_number": "POL-HLTH-3001",
            "incident_date": date(2026, 3, 22),
            "filing_date": _utc(2026, 3, 25),
            "damage_type": "hospitalization",
            "claimed_amount": Decimal("19500.00"),
            "net_payable": Decimal("18000.00"),
            "fraud_score": 0.11,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "In-network inpatient procedure verified.",
            "resolved_at": _utc(2026, 3, 30),
        },
        # 17: Travel baggage loss approved
        {
            "session_id": "seed-claim-017",
            "customer_user_id": None,
            "policy_number": "POL-TRVL-6001",
            "incident_date": date(2026, 11, 18),
            "filing_date": _utc(2026, 11, 19),
            "damage_type": "baggage_loss",
            "claimed_amount": Decimal("1450.00"),
            "net_payable": Decimal("1350.00"),
            "fraud_score": 0.09,
            "risk_level": "LOW",
            "agent_recommendation": "APPROVE",
            "final_decision": ClaimDecision.APPROVED,
            "was_overridden": False,
            "reviewer_notes": "Airline lost-baggage PIR documentation confirmed.",
            "resolved_at": _utc(2026, 11, 21),
        },
        # 18: Cyber ransomware pending evaluation
        {
            "session_id": "seed-claim-018",
            "customer_user_id": None,
            "policy_number": "POL-CYBR-7001",
            "incident_date": date(2026, 10, 28),
            "filing_date": _utc(2026, 10, 29),
            "damage_type": "ransomware_recovery",
            "claimed_amount": Decimal("62000.00"),
            "net_payable": None,
            "fraud_score": 0.42,
            "risk_level": "MEDIUM",
            "agent_recommendation": "MANUAL_REVIEW",
            "final_decision": ClaimDecision.PENDING,
            "was_overridden": False,
            "reviewer_notes": "Awaiting forensic patch-timeline report.",
            "resolved_at": None,
        },
    ]


async def _ensure_schema_initialized(session: AsyncSession) -> None:
    """Verify required Alembic-managed tables exist before seeding."""
    conn = await session.connection()
    existing_tables = await conn.run_sync(
        lambda sync_conn: set(inspect(sync_conn).get_table_names())
    )
    missing = sorted(_REQUIRED_TABLES - existing_tables)
    if missing:
        raise RuntimeError(
            "Database schema is not initialized (missing tables: "
            f"{', '.join(missing)}). Run Alembic migrations first: "
            "alembic -c backend/alembic/alembic.ini upgrade head"
        )


async def seed_database(
    session: AsyncSession,
    *,
    commit: bool = True,
) -> SeedSummary:
    """Idempotently seed policies, users, and historical claims in a single transaction.

    Existing records matched by natural/stable identifiers (``policy_number``,
    ``email``, ``claim_id`` / ``session_id``) are preserved untouched.
    If any error occurs, the transaction is rolled back completely.
    """
    try:
        await _ensure_schema_initialized(session)

        # 1. Seed policies first (referenced by users and claim_history).
        policy_defs = _build_policy_definitions()
        policy_numbers = [p["policy_number"] for p in policy_defs]
        existing_policies = set(
            (
                await session.execute(
                    select(Policy.policy_number).where(
                        Policy.policy_number.in_(policy_numbers)
                    )
                )
            ).scalars()
        )
        policies_inserted = 0
        for p_def in policy_defs:
            if p_def["policy_number"] not in existing_policies:
                session.add(Policy(**p_def))
                policies_inserted += 1
        await session.flush()

        # 2. Seed users (lookup by unique email).
        user_defs = _build_user_definitions()
        emails = [u["email"] for u in user_defs]
        existing_users_by_email = {
            row.email: row.user_id
            for row in (
                await session.execute(
                    select(User).where(User.email.in_(emails))
                )
            ).scalars()
        }
        users_inserted = 0
        resolved_user_ids: dict[str, uuid.UUID] = dict(existing_users_by_email)
        for u_def in user_defs:
            email = u_def["email"]
            if email not in existing_users_by_email:
                session.add(User(**u_def))
                resolved_user_ids[email] = u_def["user_id"]
                users_inserted += 1
        await session.flush()

        # Map deterministic seed user UUIDs to actual DB user_ids in case a profile
        # with the same email already existed with a different UUID.
        seed_uid_remapping = {
            _deterministic_uuid("user:customer@insureai.dev"): resolved_user_ids[
                "customer@insureai.dev"
            ],
            _deterministic_uuid("user:elena.vance@example.com"): resolved_user_ids[
                "elena.vance@example.com"
            ],
            _deterministic_uuid("user:marcus.chen@example.com"): resolved_user_ids[
                "marcus.chen@example.com"
            ],
        }

        # 3. Seed historical claims (lookup by deterministic claim_id or session_id).
        claim_defs = _build_claim_definitions()
        claim_records: list[dict[str, Any]] = []
        for c_def in claim_defs:
            claim_id = _deterministic_uuid(f"claim:{c_def['session_id']}")
            mapped_customer_uid = (
                seed_uid_remapping.get(c_def["customer_user_id"], c_def["customer_user_id"])
                if c_def["customer_user_id"] is not None
                else None
            )
            claim_records.append(
                {
                    **c_def,
                    "claim_id": claim_id,
                    "customer_user_id": mapped_customer_uid,
                }
            )

        claim_ids = [c["claim_id"] for c in claim_records]
        session_ids = [c["session_id"] for c in claim_records]
        existing_claim_ids = set(
            (
                await session.execute(
                    select(ClaimHistory.claim_id).where(
                        ClaimHistory.claim_id.in_(claim_ids)
                    )
                )
            ).scalars()
        )
        existing_claim_sessions = set(
            (
                await session.execute(
                    select(ClaimHistory.session_id).where(
                        ClaimHistory.session_id.in_(session_ids)
                    )
                )
            ).scalars()
        )

        claims_inserted = 0
        for c_rec in claim_records:
            if (
                c_rec["claim_id"] not in existing_claim_ids
                and c_rec["session_id"] not in existing_claim_sessions
            ):
                session.add(ClaimHistory(**c_rec))
                claims_inserted += 1

        if commit:
            await session.commit()
        else:
            await session.flush()

        return SeedSummary(
            policies_inserted=policies_inserted,
            policies_existing=len(policy_defs) - policies_inserted,
            users_inserted=users_inserted,
            users_existing=len(user_defs) - users_inserted,
            claims_inserted=claims_inserted,
            claims_existing=len(claim_records) - claims_inserted,
        )
    except Exception:
        await session.rollback()
        raise


async def run_seed() -> SeedSummary:
    """Open an async session from configuration, seed data, and dispose engine."""
    try:
        async with get_session() as session:
            return await seed_database(session, commit=True)
    finally:
        await dispose_engine()


def main() -> None:
    """CLI entry point for ``python -m src.database.seed``."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)-5.5s [%(name)s] %(message)s",
    )
    summary = asyncio.run(run_seed())
    logger.info(
        "Database seed complete: policies(inserted=%d, existing=%d), "
        "users(inserted=%d, existing=%d), claims(inserted=%d, existing=%d)",
        summary.policies_inserted,
        summary.policies_existing,
        summary.users_inserted,
        summary.users_existing,
        summary.claims_inserted,
        summary.claims_existing,
    )


if __name__ == "__main__":
    main()
