"""ORM models for ai module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ARRAY, Boolean, Column, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, UUID
from sqlalchemy.orm import relationship

from app.models.base import TenantScopedModel

if TYPE_CHECKING:
    from app.modules.auth.models import User
    from app.modules.tickets.models import Ticket


class AIConversation(TenantScopedModel):
    """AI conversation with a user about a specific ticket."""
    
    __tablename__ = "ai_conversations"
    
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status = Column(
        Enum("active", "resolved", "escalated", "abandoned", name="ai_conversation_status"),
        nullable=False,
        default="active"
    )
    intent = Column(String(100), nullable=True)
    confidence = Column(Numeric(3, 2), nullable=True)
    kb_articles_used = Column(ARRAY(UUID(as_uuid=True)), default=list)
    resolved = Column(Boolean, nullable=False, default=False)
    escalated = Column(Boolean, nullable=False, default=False)
    
    # Relationships
    ticket: Ticket = relationship("Ticket", back_populates="ai_conversations")
    user: User = relationship("User", foreign_keys=[user_id])
    messages: list[AIMessage] = relationship("AIMessage", back_populates="conversation", cascade="all, delete-orphan")
    escalation: AIEscalation = relationship("AIEscalation", back_populates="conversation", uselist=False)


class AIMessage(TenantScopedModel):
    """Individual message in an AI conversation."""
    
    __tablename__ = "ai_messages"
    
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("ai_conversations.id"), nullable=False)
    role = Column(
        Enum("user", "assistant", "system", name="ai_message_role"),
        nullable=False
    )
    content = Column(Text, nullable=False)
    confidence = Column(Numeric(3, 2), nullable=True)
    tokens_used = Column(Integer, nullable=True)
    model = Column(String(100), nullable=True)
    
    # Relationships  
    conversation: AIConversation = relationship("AIConversation", back_populates="messages")


class AIEscalation(TenantScopedModel):
    """AI escalation to human agent."""
    
    __tablename__ = "ai_escalations"
    
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"), nullable=False)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("ai_conversations.id"), nullable=False)
    reason = Column(
        Enum(
            "low_confidence", "customer_request", "complex_issue", 
            "sensitive_topic", "repeated_failure", name="escalation_reason"
        ),
        nullable=False
    )
    ai_summary = Column(Text, nullable=True)
    priority = Column(
        Enum("low", "medium", "high", "critical", name="ticket_priority"),
        nullable=False,
        default="medium"
    )
    assigned_to = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    picked_up_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    ticket: Ticket = relationship("Ticket", foreign_keys=[ticket_id])
    conversation: AIConversation = relationship("AIConversation", back_populates="escalation")
    assigned_agent: User = relationship("User", foreign_keys=[assigned_to])
