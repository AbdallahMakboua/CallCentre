"""Pydantic schemas for escalation queue management."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.tickets.models import TicketPriority


# Request schemas
class EscalationAssignmentRequest(BaseModel):
    """Request to assign escalation to an agent."""
    
    agent_id: uuid.UUID = Field(..., description="Agent user ID to assign to")
    reason: str | None = Field(None, description="Optional reason for assignment")


class EscalationReassignmentRequest(BaseModel):
    """Request to reassign escalation to different agent."""
    
    new_agent_id: uuid.UUID = Field(..., description="New agent user ID")
    reason: str | None = Field(None, description="Optional reason for reassignment")


class BulkEscalationAssignmentRequest(BaseModel):
    """Request to bulk assign multiple escalations."""
    
    escalation_ids: list[uuid.UUID] = Field(..., description="List of escalation IDs to assign")
    agent_id: uuid.UUID = Field(..., description="Agent user ID to assign to")
    reason: str | None = Field(None, description="Optional reason for bulk assignment")


class AutoAssignmentRequest(BaseModel):
    """Request to auto-assign escalations using strategy."""
    
    strategy: str | None = Field(None, description="Assignment strategy: round_robin, least_loaded, skill_based")
    max_assignments: int = Field(10, description="Maximum number of escalations to assign", ge=1, le=50)


# Response schemas
class QueuedEscalationResponse(BaseModel):
    """Response schema for escalations in queue."""
    
    escalation_id: uuid.UUID = Field(..., description="Escalation ID")
    ticket_id: uuid.UUID = Field(..., description="Associated ticket ID")
    ticket_number: int = Field(..., description="Human-readable ticket number")
    ticket_title: str = Field(..., description="Ticket title")
    conversation_id: uuid.UUID = Field(..., description="AI conversation ID")
    reason: str = Field(..., description="Escalation reason")
    priority: TicketPriority = Field(..., description="Current priority")
    ai_summary: str | None = Field(None, description="AI-generated summary")
    created_at: datetime = Field(..., description="When escalation was created")
    queue_position: int = Field(..., description="Position in queue (1-based)", ge=1)
    estimated_wait_minutes: int | None = Field(None, description="Estimated wait time")
    
    class Config:
        from_attributes = True


class AgentWorkloadResponse(BaseModel):
    """Response schema for agent workload information."""
    
    agent_id: uuid.UUID = Field(..., description="Agent user ID")
    agent_name: str = Field(..., description="Agent full name")
    agent_email: str = Field(..., description="Agent email")
    active_tickets: int = Field(..., description="Number of active tickets assigned", ge=0)
    escalations_assigned: int = Field(..., description="Number of active escalations", ge=0)
    total_workload: int = Field(..., description="Total active items (tickets + escalations)", ge=0)
    last_assignment: datetime | None = Field(None, description="Last assignment timestamp")
    is_available: bool = Field(..., description="Whether agent is available for new assignments")
    skills: list[str] = Field(default_factory=list, description="Agent skills/categories")
    
    class Config:
        from_attributes = True


class EscalationAssignmentResponse(BaseModel):
    """Response schema for escalation assignment result."""
    
    escalation_id: uuid.UUID = Field(..., description="Escalation ID")
    assigned_agent_id: uuid.UUID = Field(..., description="Assigned agent ID")
    assigned_agent_name: str = Field(..., description="Assigned agent name")
    assignment_reason: str = Field(..., description="Why this agent was selected")
    assigned_at: datetime = Field(..., description="Assignment timestamp")
    
    class Config:
        from_attributes = True


class EscalationQueueStatsResponse(BaseModel):
    """Response schema for escalation queue statistics."""
    
    total_in_queue: int = Field(..., description="Total escalations waiting for assignment", ge=0)
    assigned_pending: int = Field(..., description="Escalations assigned but not picked up", ge=0)
    average_wait_minutes: float = Field(..., description="Average wait time in minutes", ge=0.0)
    oldest_queue_age_minutes: int = Field(..., description="Age of oldest item in queue", ge=0)
    queue_health: str = Field(..., description="Queue health status: good, warning, critical")


# Bulk operation responses
class BulkAssignmentResponse(BaseModel):
    """Response schema for bulk assignment operations."""
    
    successful_assignments: list[EscalationAssignmentResponse] = Field(
        default_factory=list,
        description="Successfully assigned escalations"
    )
    failed_assignments: list[dict] = Field(
        default_factory=list,
        description="Failed assignments with reasons"
    )
    total_requested: int = Field(..., description="Total escalations requested for assignment", ge=0)
    total_successful: int = Field(..., description="Total successful assignments", ge=0)
    total_failed: int = Field(..., description="Total failed assignments", ge=0)


class AutoAssignmentResponse(BaseModel):
    """Response schema for auto-assignment operations."""
    
    assignments: list[EscalationAssignmentResponse] = Field(
        default_factory=list,
        description="List of successful assignments"
    )
    strategy_used: str = Field(..., description="Assignment strategy that was used")
    total_assigned: int = Field(..., description="Total number of escalations assigned", ge=0)
    remaining_in_queue: int = Field(..., description="Escalations still in queue", ge=0)


class EscalationPickupResponse(BaseModel):
    """Response schema for escalation pickup operation."""
    
    escalation_id: uuid.UUID = Field(..., description="Escalation ID")
    agent_id: uuid.UUID = Field(..., description="Agent who picked up the escalation")
    picked_up_at: datetime = Field(..., description="When the escalation was picked up")
    wait_time_minutes: int | None = Field(None, description="How long the escalation waited")
    
    class Config:
        from_attributes = True


# Configuration schemas
class EscalationConfigResponse(BaseModel):
    """Response schema for escalation configuration."""
    
    assignment_strategy: str = Field(..., description="Default agent assignment strategy")
    max_queue_age_hours: int = Field(..., description="Maximum hours an escalation can sit in queue")
    priority_boost_hours: int = Field(..., description="Hours after which to boost escalation priority")
    max_assignments_per_agent: int = Field(..., description="Maximum active assignments per agent")
    enable_skill_matching: bool = Field(..., description="Enable skill-based assignment")