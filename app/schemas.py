"""Pydantic models for maintenance request input and analysis."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MaintenanceCategory = Literal[
    "HVAC",
    "Electrical",
    "Plumbing",
    "Elevators",
    "Fire & Life Safety",
    "Structural",
    "Cleaning & Housekeeping",
    "Security & Access",
    "Other",
]


class MaintenanceRequestInput(BaseModel):
    """Validated raw request text supplied for analysis."""

    model_config = ConfigDict(strict=True, extra="forbid")

    raw_text: str = Field(
        min_length=1,
        max_length=4000,
        description="Untrusted maintenance request text, between 1 and 4000 characters.",
    )

    @field_validator("raw_text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Maintenance request text must not be blank.")
        return value


class MaintenanceRequestAnalysis(BaseModel):
    """Strictly structured maintenance request facts extracted by the model."""

    model_config = ConfigDict(strict=True, extra="forbid")

    property_name: str | None = Field(
        description=(
            "Property or building name, only if stated. Use null if absent or ambiguous; "
            "do not infer it."
        )
    )
    location_detail: str | None = Field(
        description=(
            "Specific floor, zone, suite, or other location, only if stated. Use null "
            "if absent or ambiguous."
        )
    )
    asset: str | None = Field(
        description="Equipment or asset involved, only if stated; do not infer an asset tag."
    )
    category: MaintenanceCategory = Field(
        description="Best-fit maintenance category based only on the stated facts."
    )
    issue_summary: str = Field(
        description="Concise summary of the reported issue; do not add unstated facts."
    )
    impact_summary: str = Field(
        description="Reported impact only; do not infer consequences not stated in the request."
    )
    urgency_indicators: list[str] = Field(
        description="Explicit urgency or safety indicators stated in the request; no speculation."
    )
    missing_information: list[str] = Field(
        description=(
            "Operational details needed to route or resolve the request but not stated, "
            "such as building name, floor/zone, asset tag, or reporter contact."
        )
    )
    needs_clarification: bool = Field(
        description=(
            "True when property/building, location, or issue details are missing or ambiguous "
            "enough to require follow-up; otherwise false."
        )
    )
