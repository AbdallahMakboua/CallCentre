"""Pydantic schemas for dashboard module."""
from pydantic import BaseModel


class DashboardSummary(BaseModel):
    """Dashboard summary statistics."""
    open_tickets: int
    avg_response_time: int  # in minutes
    sla_compliance: int  # percentage
    unassigned_count: int


class TrendDataPoint(BaseModel):
    """Single data point for trend chart."""
    date: str  # ISO format date
    count: int


class AgentPerformance(BaseModel):
    """Agent performance metrics."""
    agent_id: str
    name: str
    assigned: int
    resolved: int
    avg_time: int  # in minutes
