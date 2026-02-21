"""Pydantic schemas for SLA module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.modules.sla.models import SLAPriority


# ── SLA Policy schemas ───────────────────────────────────────────────────────

class SLAPolicyCreate(BaseModel):
    """Schema for creating a new SLA policy."""

    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(None, max_length=500)
    priority: SLAPriority
    response_time_minutes: int = Field(gt=0)
    resolution_time_minutes: int = Field(gt=0)
    business_hours_only: bool = False
    is_active: bool = True


class SLAPolicyUpdate(BaseModel):
    """Schema for updating an SLA policy (all fields optional)."""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = Field(None, max_length=500)
    response_time_minutes: int | None = Field(None, gt=0)
    resolution_time_minutes: int | None = Field(None, gt=0)
    business_hours_only: bool | None = None
    is_active: bool | None = None


class SLAPolicyResponse(BaseModel):
    """Schema for SLA policy response."""

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    description: str | None
    priority: SLAPriority
    response_time_minutes: int
    resolution_time_minutes: int
    business_hours_only: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── SLA Instance schemas ──────────────────────────────────────────────────────

class SLAInstanceResponse(BaseModel):
    """Schema for SLA instance response."""

    id: uuid.UUID
    tenant_id: uuid.UUID
    ticket_id: uuid.UUID
    policy_id: uuid.UUID
    response_due_at: datetime | None
    resolution_due_at: datetime | None
    response_met_at: datetime | None
    resolution_met_at: datetime | None
    response_breached: bool
    resolution_breached: bool
    created_at: datetime
    updated_at: datetime
    policy: SLAPolicyResponse

    model_config = {"from_attributes": True}


class TicketSLAResponse(BaseModel):
    """Schema for ticket SLA status response."""

    ticket_id: uuid.UUID
    sla: SLAInstanceResponse | None
    status: str
    response_status: str
    resolution_status: str

    @classmethod
    def from_instance(cls, ticket_id: uuid.UUID, sla_instance: SLAInstanceResponse | None) -> TicketSLAResponse:
        """Create response from SLA instance."""
        if not sla_instance:
            return cls(
                ticket_id=ticket_id,
                sla=None,
                status="No SLA attached",
                response_status="No SLA",
                resolution_status="No SLA"
            )

        now = datetime.utcnow()
        
        # Response status
        if sla_instance.response_met_at:
            response_status = "Met"
        elif sla_instance.response_breached:
            response_status = "Breached"
        elif sla_instance.response_due_at and now > sla_instance.response_due_at:
            response_status = "Overdue"
        else:
            response_status = "Pending"

        # Resolution status
        if sla_instance.resolution_met_at:
            resolution_status = "Met"
        elif sla_instance.resolution_breached:
            resolution_status = "Breached"
        elif sla_instance.resolution_due_at and now > sla_instance.resolution_due_at:
            resolution_status = "Overdue"
        else:
            resolution_status = "Pending"

        return cls(
            ticket_id=ticket_id,
            sla=sla_instance,
            status="Active",
            response_status=response_status,
            resolution_status=resolution_status
        )


# ── SLA Metrics schemas ────────────────────────────────────────────────────────

class SLAMetricsResponse(BaseModel):
    """Schema for SLA metrics response."""

    total_slas: int
    response_compliance_rate: float
    resolution_compliance_rate: float
    avg_response_time_minutes: float
    avg_resolution_time_minutes: float
    by_priority: dict[str, dict[str, Any]]

    model_config = {"from_attributes": True}
