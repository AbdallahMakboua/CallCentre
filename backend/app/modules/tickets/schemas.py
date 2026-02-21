"""Pydantic schemas for tickets module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, computed_field

from app.modules.auth.models import UserRole
from app.modules.tickets.models import ActivityAction, TicketPriority, TicketSource, TicketStatus

T = TypeVar("T")


# ── User schemas ─────────────────────────────────────────────────────────────

class UserBrief(BaseModel):
    """Brief user information for embedding in ticket responses."""
    
    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    role: UserRole

    @computed_field
    @property
    def full_name(self) -> str:
        """Compute full name from first and last name."""
        return f"{self.first_name} {self.last_name}"

    model_config = {"from_attributes": True}


# ── Ticket request schemas ───────────────────────────────────────────────────

class TicketCreate(BaseModel):
    """Schema for creating a new ticket."""
    
    title: str = Field(min_length=3, max_length=500)
    description: str | None = None
    priority: TicketPriority = TicketPriority.medium
    category: str | None = None
    tags: list[str] = Field(default_factory=list)
    source: TicketSource = TicketSource.web


class TicketUpdate(BaseModel):
    """Schema for updating a ticket (all fields optional)."""
    
    title: str | None = Field(None, min_length=3, max_length=500)
    description: str | None = None
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: str | None = None
    tags: list[str] | None = None
    assignee_id: uuid.UUID | None = None


class TicketCustomerUpdate(BaseModel):
    """Schema for customer ticket updates (description only)."""
    
    description: str | None = None


# ── Ticket response schemas ──────────────────────────────────────────────────

class TicketResponse(BaseModel):
    """Schema for ticket responses."""
    
    id: uuid.UUID
    ticket_number: int
    title: str
    description: str | None
    status: TicketStatus
    priority: TicketPriority
    category: str | None
    tags: list[str]
    source: TicketSource
    requester: UserBrief | None = None
    assignee: UserBrief | None = None
    metadata_: dict = Field(alias="metadata")
    resolved_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    tenant_id: uuid.UUID

    model_config = {"from_attributes": True, "populate_by_name": True}


# ── Pagination schemas ───────────────────────────────────────────────────────

class CursorPage(BaseModel, Generic[T]):
    """Generic cursor-based pagination response."""
    
    data: list[T]
    total: int
    next_cursor: str | None
    has_more: bool


TicketListResponse = CursorPage[TicketResponse]


# ── Comment schemas ──────────────────────────────────────────────────────────

class CommentCreate(BaseModel):
    """Schema for creating a ticket comment."""
    
    content: str = Field(min_length=1, max_length=50000)
    is_internal: bool = False


class CommentResponse(BaseModel):
    """Schema for ticket comment responses."""
    
    id: uuid.UUID
    content: str
    is_internal: bool
    attachments: list
    created_at: datetime
    author: UserBrief

    model_config = {"from_attributes": True}


# ── Activity schemas ─────────────────────────────────────────────────────────

class ActivityResponse(BaseModel):
    """Schema for ticket activity responses."""
    
    id: uuid.UUID
    action: ActivityAction
    old_value: str | None
    new_value: str | None
    created_at: datetime
    actor: UserBrief | None = None

    model_config = {"from_attributes": True}


# ── Filter schemas ───────────────────────────────────────────────────────────

class TicketFilters(BaseModel):
    """Schema for ticket filtering and pagination."""
    
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assignee_id: uuid.UUID | None = None
    requester_id: uuid.UUID | None = None
    search: str | None = Field(None, description="Full-text search in title and description")
    cursor: str | None = Field(None, description="Cursor for pagination")
    limit: int = Field(25, ge=1, le=100, description="Page size (max 100)")
