"""Pydantic schemas for ai module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# Request schemas
class ChatRequest(BaseModel):
    """Request to start or continue AI chat."""
    
    message: str = Field(..., min_length=1, max_length=5000, description="User message")
    ticket_id: uuid.UUID = Field(..., description="Associated ticket ID")
    user_id: uuid.UUID = Field(..., description="User ID")
    conversation_id: uuid.UUID | None = Field(None, description="Existing conversation ID")
    priority: str | None = Field(None, description="Ticket priority")
    escalate_requested: bool = Field(False, description="User explicitly requested human agent")


class AIMessageCreate(BaseModel):
    """Schema for creating AI messages."""
    
    role: str = Field(..., description="Message role: user, assistant, system")
    content: str = Field(..., description="Message content")
    confidence: float | None = Field(None, ge=0.0, le=1.0, description="Confidence score")
    tokens_used: int | None = Field(None, description="Token count for billing")
    model: str | None = Field(None, description="AI model used")


class EscalationCreate(BaseModel):
    """Schema for creating escalations."""
    
    reason: str = Field(..., description="Escalation reason")
    priority: str = Field("medium", description="Escalation priority")
    assigned_to: uuid.UUID | None = Field(None, description="Agent to assign to")


# Response schemas
class AIMessageResponse(BaseModel):
    """Response schema for AI messages."""
    
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    confidence: float | None = None
    tokens_used: int | None = None
    model: str | None = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class AIConversationResponse(BaseModel):
    """Response schema for AI conversations."""
    
    id: uuid.UUID
    tenant_id: uuid.UUID
    ticket_id: uuid.UUID
    user_id: uuid.UUID
    status: str
    intent: str | None = None
    confidence: float | None = None
    kb_articles_used: list[uuid.UUID] = Field(default_factory=list)
    resolved: bool = False
    escalated: bool = False
    created_at: datetime
    updated_at: datetime
    messages: list[AIMessageResponse] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class EscalationResponse(BaseModel):
    """Response schema for escalations."""
    
    id: uuid.UUID
    tenant_id: uuid.UUID
    ticket_id: uuid.UUID
    conversation_id: uuid.UUID
    reason: str
    ai_summary: str | None = None
    priority: str
    assigned_to: uuid.UUID | None = None
    picked_up_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class IntentClassificationResponse(BaseModel):
    """Response for intent classification."""
    
    intent: str = Field(..., description="Classified intent category")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence")
    raw_response: str = Field(..., description="Raw AI response")


class ChatStreamResponse(BaseModel):
    """Streaming chat response chunk."""
    
    chunk: str = Field(..., description="Response text chunk")
    complete: bool = Field(False, description="Whether response is complete")
    confidence: float | None = Field(None, description="Final confidence score")
    error: str | None = Field(None, description="Error message if any")


class ConversationHistoryResponse(BaseModel):
    """Response for conversation history."""
    
    conversation: AIConversationResponse
    messages: list[AIMessageResponse]


class EscalationQueueResponse(BaseModel):
    """Response for escalation queue items."""
    
    escalation: EscalationResponse
    ticket_title: str | None = None
    ticket_priority: str | None = None
    customer_name: str | None = None
    wait_time_minutes: int | None = None


# Update request schemas
class ConversationUpdateRequest(BaseModel):
    """Request to update conversation status."""
    
    status: str = Field(..., description="New conversation status")
    resolved: bool | None = Field(None, description="Mark as resolved")


class EscalationAssignRequest(BaseModel):
    """Request to assign escalation to agent."""
    
    assigned_to: uuid.UUID = Field(..., description="Agent to assign escalation to")


class EscalationPickupRequest(BaseModel):
    """Request for agent to pick up escalation."""
    
    agent_id: uuid.UUID = Field(..., description="Agent picking up the escalation")


# Statistics schemas
class AIStatsResponse(BaseModel):
    """AI module statistics."""
    
    total_conversations: int
    active_conversations: int
    resolved_conversations: int
    escalated_conversations: int
    total_messages: int
    average_confidence: float | None = None
    escalation_rate: float | None = None
    resolution_rate: float | None = None
    most_common_intents: list[dict[str, Any]] = Field(default_factory=list)


class ConversationStatsResponse(BaseModel):
    """Individual conversation statistics."""
    
    conversation_id: uuid.UUID
    message_count: int
    duration_minutes: int | None = None
    intent: str | None = None
    final_confidence: float | None = None
    kb_articles_count: int = 0
    escalated: bool = False
    resolved: bool = False


# Bulk operations
class BulkEscalationRequest(BaseModel):
    """Request to bulk assign escalations."""
    
    escalation_ids: list[uuid.UUID] = Field(..., description="List of escalation IDs")
    assigned_to: uuid.UUID = Field(..., description="Agent to assign all escalations to")


class BulkConversationUpdateRequest(BaseModel):
    """Request to bulk update conversations."""
    
    conversation_ids: list[uuid.UUID] = Field(..., description="List of conversation IDs")
    status: str = Field(..., description="New status for all conversations")
    resolved: bool | None = Field(None, description="Mark all as resolved")
