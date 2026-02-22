"""Dashboard API routes."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.permissions import get_current_user
from app.modules.auth.models import User
from app.modules.dashboard import service
from app.modules.dashboard.schemas import (
    DashboardSummary,
    TrendDataPoint,
    AgentPerformance,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
async def get_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: str = Depends(get_tenant_id),
):
    """Get dashboard summary statistics."""
    return await service.get_dashboard_summary(db, tenant_id)


@router.get("/trends", response_model=list[TrendDataPoint])
async def get_trends(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: str = Depends(get_tenant_id),
):
    """Get ticket volume trends."""
    return await service.get_dashboard_trends(db, tenant_id, days)


@router.get("/agents", response_model=list[AgentPerformance])
async def get_agent_performance(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: str = Depends(get_tenant_id),
):
    """Get agent performance metrics."""
    return await service.get_agent_performance(db, tenant_id)
