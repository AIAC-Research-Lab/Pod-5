
from typing import Literal

from pydantic import BaseModel, Field


# Allowed damage categories
DamageType = Literal[
    "collision",
    "water_damage",
    "medical",
    "theft",
    "fire",
    "other",
]


# Information about one invoice item
class LineItem(BaseModel):
    description: str
    amount: float


# Assessment of uploaded damage photographs
class VisualAssessment(BaseModel):
    damage_detected: bool
    severity: str
    matches_claimed_type: bool
    notes: str


# Where an extracted field came from
class FieldProvenance(BaseModel):
    source_file: str
    page_number: int | None = None
    field_confidence: float = Field(ge=0.0, le=1.0)


# Final structured claim information
class ExtractedClaim(BaseModel):
    policy_number: str | None = None
    claimant_name: str | None = None

    incident_date: str | None = None
    filing_date: str | None = None

    damage_type: DamageType | None = None

    claimed_amount: float | None = None

    line_items: list[LineItem] = Field(default_factory=list)

    visual_assessment: VisualAssessment | None = None

    field_provenance: dict[str, FieldProvenance] = Field(
        default_factory=dict
    )

    extraction_confidence: float = Field(
        ge=0.0,
        le=1.0
    )

    extraction_warnings: list[str] = Field(
        default_factory=list
    )
