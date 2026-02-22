"""Service layer for dashboard module."""
from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tickets.models import Ticket
from app.modules.auth.models import User
from app.modules.dashboard.schemas import (
    DashboardSummary,
    TrendDataPoint,
    AgentPerformance,
)


async def get_dashboard_summary(db: AsyncSession, tenant_id: str) -> DashboardSummary:
    """Get dashboard summary statistics."""
    # Count open tickets
    open_tickets_query = select(func.count(Ticket.id)).where(
        Ticket.tenant_id == tenant_id,
        Ticket.status.in_(["open", "in_progress"])
    )
    open_tickets_result = await db.execute(open_tickets_query)
    open_tickets = open_tickets_result.scalar() or 0

    # Count unassigned tickets
    unassigned_query = select(func.count(Ticket.id)).where(
        Ticket.tenant_id == tenant_id,
        Ticket.assignee_id.is_(None),
        Ticket.status.in_(["open", "in_progress"])
    )
    unassigned_result = await db.execute(unassigned_query)
    unassigned_count = unassigned_result.scalar() or 0

    # For now, return mock data for avg_response_time and sla_compliance
    # TODO: Implement actual calculations based on ticket timestamps
    avg_response_time = 45  # minutes
    sla_compliance = 92  # percentage

    return DashboardSummary(
        open_tickets=open_tickets,
        avg_response_time=avg_response_time,
        sla_compliance=sla_compliance,
        unassigned_count=unassigned_count,
    )


async def get_dashboard_trends(db: AsyncSession, tenant_id: str, days: int = 30) -> list[TrendDataPoint]:
    """Get ticket volume trends for the last N days."""
    trends = []
    today = datetime.utcnow().date()
    
    for i in range(days):
        date = today - timedelta(days=days - i - 1)
        date_start = datetime.combine(date, datetime.min.time())
        date_end = datetime.combine(date, datetime.max.time())
        
        count_query = select(func.count(Ticket.id)).where(
            Ticket.tenant_id == tenant_id,
            Ticket.created_at >= date_start,
            Ticket.created_at <= date_end
        )
        result = await db.execute(count_query)
        count = result.scalar() or 0
        
        trends.append(TrendDataPoint(
            date=date.isoformat(),
            count=count
        ))
    
    return trends


async def get_agent_performance(db: AsyncSession, tenant_id: str) -> list[AgentPerformance]:
    """Get agent performance metrics."""
    # Get all agents (users with role 'agent')
    agents_query = select(User).where(
        User.tenant_id == tenant_id,
        User.role == "agent",
        User.is_active == True
    )
    agents_result = await db.execute(agents_query)
    agents = agents_result.scalars().all()
    
    performance = []
    for agent in agents:
        # Count assigned tickets
        assigned_query = select(func.count(Ticket.id)).where(
            Ticket.tenant_id == tenant_id,
            Ticket.assignee_id == agent.id
        )
        assigned_result = await db.execute(assigned_query)
        assigned = assigned_result.scalar() or 0
        
        # Count resolved tickets
        resolved_query = select(func.count(Ticket.id)).where(
            Ticket.tenant_id == tenant_id,
            Ticket.assignee_id == agent.id,
            Ticket.status == "resolved"
        )
        resolved_result = await db.execute(resolved_query)
        resolved = resolved_result.scalar() or 0
        
        # Mock avg_time for now
        # TODO: Calculate actual average resolution time
        avg_time = 120  # minutes
        
        performance.append(AgentPerformance(
            agent_id=str(agent.id),
            name=agent.full_name,
            assigned=assigned,
            resolved=resolved,
            avg_time=avg_time
        ))
    
    return performance
