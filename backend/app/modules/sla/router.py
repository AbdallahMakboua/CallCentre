"""API routes for SLA module."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.models import User
from app.modules.auth.permissions import require_admin, require_agent_or_admin
from app.modules.sla.exceptions import SLAPolicyConflict, SLAPolicyNotFound
from app.modules.sla.models import SLAPolicy
from app.modules.sla.schemas import (
    SLAMetricsResponse,
    SLAPolicyCreate,
    SLAPolicyResponse,
    SLAPolicyUpdate,
    SLAInstanceResponse,
    TicketSLAResponse,
)
from app.modules.sla.service import SLAService

router = APIRouter(prefix="/sla", tags=["sla"])


@router.get("/policies", response_model=list[SLAPolicyResponse])
async def list_policies(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    _: User = Depends(require_admin),
) -> list[SLAPolicyResponse]:
    """List all SLA policies for the tenant (admin only)."""
    stmt = select(SLAPolicy).where(SLAPolicy.tenant_id == tenant_id)
    result = await db.execute(stmt)
    policies = result.scalars().all()
    
    return [SLAPolicyResponse.model_validate(policy) for policy in policies]


@router.post("/policies", status_code=status.HTTP_201_CREATED, response_model=SLAPolicyResponse)
async def create_policy(
    data: SLAPolicyCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    _: User = Depends(require_admin),
) -> SLAPolicyResponse:
    """Create a new SLA policy (admin only)."""
    # Check if policy already exists for this priority
    existing_stmt = select(SLAPolicy).where(
        and_(
            SLAPolicy.tenant_id == tenant_id,
            SLAPolicy.priority == data.priority
        )
    )
    existing_result = await db.execute(existing_stmt)
    existing_policy = existing_result.scalar_one_or_none()
    
    if existing_policy:
        raise SLAPolicyConflict(f"SLA policy already exists for priority {data.priority}")
    
    # Create new policy
    policy = SLAPolicy(
        tenant_id=tenant_id,
        **data.model_dump()
    )
    
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    
    return SLAPolicyResponse.model_validate(policy)


@router.patch("/policies/{policy_id}", response_model=SLAPolicyResponse)
async def update_policy(
    policy_id: uuid.UUID,
    data: SLAPolicyUpdate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    _: User = Depends(require_admin),
) -> SLAPolicyResponse:
    """Update an SLA policy (admin only)."""
    # Get existing policy
    stmt = select(SLAPolicy).where(
        and_(
            SLAPolicy.id == policy_id,
            SLAPolicy.tenant_id == tenant_id
        )
    )
    result = await db.execute(stmt)
    policy = result.scalar_one_or_none()
    
    if not policy:
        raise SLAPolicyNotFound("SLA policy not found")
    
    # Update fields
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(policy, field, value)
    
    policy.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(policy)
    
    return SLAPolicyResponse.model_validate(policy)


@router.get("/metrics", response_model=SLAMetricsResponse)
async def get_metrics(
    start_date: datetime = Query(..., description="Start date for metrics calculation"),
    end_date: datetime = Query(..., description="End date for metrics calculation"),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    _: User = Depends(require_agent_or_admin),
) -> SLAMetricsResponse:
    """Get SLA compliance metrics (admin/agent only)."""
    metrics = await SLAService.get_metrics(db, tenant_id, start_date, end_date)
    return SLAMetricsResponse.model_validate(metrics)


@router.get("/tickets/{ticket_id}/sla", response_model=TicketSLAResponse)
async def get_ticket_sla(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    _: User = Depends(require_agent_or_admin),
) -> TicketSLAResponse:
    """Get SLA status for a specific ticket."""
    sla_instance = await SLAService.get_sla_by_ticket_id(db, ticket_id)
    
    if sla_instance:
        sla_response = SLAInstanceResponse.model_validate(sla_instance)
        return TicketSLAResponse.from_instance(ticket_id, sla_response)
    else:
        return TicketSLAResponse.from_instance(ticket_id, None)
