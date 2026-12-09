from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, Field


class VisualAssessment(BaseModel):
    matches_claimed_type: bool = True
    confidence: float = 1.0


class LineItem(BaseModel):
    description: str
    amount: float


class ClaimInput(BaseModel):
    claim_id: str
    policy_number: str
    incident_date: date
    filing_date: date
    damage_type: str
    claimed_amount: float
    extraction_confidence: float = 1.0
    line_items: list[LineItem] = Field(default_factory=list)
    visual_assessment: Optional[VisualAssessment] = None


class PolicyInput(BaseModel):
    policy_number: str
    status: str
    start_date: date
    end_date: date
    waiting_period_days: int = 0
    covered_damages: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    deductible: float = 0.0
    coverage_limit: float


class DuplicateCheckInput(BaseModel):
    is_exact_duplicate: bool = False
    is_near_duplicate: bool = False
    matched_claim_id: Optional[str] = None


class RuleResult(BaseModel):
    code: str
    title: str
    message: str
    severity: Literal["info", "warning", "critical"]


class FraudFlag(BaseModel):
    code: str
    title: str
    message: str
    severity: Literal["info", "warning", "critical"]
    points: int