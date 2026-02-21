"""API routes for tickets module."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.models import User, UserRole
from app.modules.auth.permissions import (
    require_agent_or_admin,
    require_any_authenticated,
)
from app.modules.tickets.exceptions import TicketAccessDenied
from app.modules.tickets.schemas import (
    ActivityResponse,
    CommentCreate,
    CommentResponse,
    TicketCreate,
    TicketCustomerUpdate,
    TicketFilters,
    TicketListResponse,
    TicketResponse,
    TicketUpdate,
)
from app.modules.tickets.service import TicketService

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=TicketResponse)
async def create_ticket(
    data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Create a new ticket."""
    service = TicketService()
    ticket = await service.create_ticket(db, tenant_id, data, current_user.id)
    return TicketResponse.model_validate(ticket)


@router.get("/", response_model=TicketListResponse)
async def list_tickets(
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    assignee_id: uuid.UUID | None = None,
    requester_id: uuid.UUID | None = None,
    search: str | None = None,
    cursor: str | None = None,
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketListResponse:
    """List tickets with filtering and pagination."""
    filters = TicketFilters(
        status=status_filter,
        priority=priority,
        assignee_id=assignee_id,
        requester_id=requester_id,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    
    service = TicketService()
    return await service.list_tickets(
        db, tenant_id, filters, current_user.id, current_user.role
    )


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Get ticket by ID."""
    service = TicketService()
    ticket = await service.get_ticket(db, tenant_id, ticket_id)
    
    # Customers can only access their own tickets
    if current_user.role == UserRole.customer and ticket.requester_id != current_user.id:
        raise TicketAccessDenied()
    
    return TicketResponse.model_validate(ticket)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: uuid.UUID,
    data: TicketUpdate | TicketCustomerUpdate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Update ticket."""
    service = TicketService()
    ticket = await service.get_ticket(db, tenant_id, ticket_id)
    
    # Customers can only update their own tickets and only description
    if current_user.role == UserRole.customer:
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
        # Convert to limited update schema for customers
        if isinstance(data, TicketUpdate):
            # Only allow description updates for customers
            data = TicketUpdate(description=data.description)
    
    updated_ticket = await service.update_ticket(
        db, tenant_id, ticket_id, data, current_user.id
    )
    return TicketResponse.model_validate(updated_ticket)


@router.post("/{ticket_id}/assign", response_model=TicketResponse)
async def assign_ticket(
    ticket_id: uuid.UUID,
    assignee_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> TicketResponse:
    """Assign or unassign ticket."""
    service = TicketService()
    ticket = await service.assign_ticket(
        db, tenant_id, ticket_id, assignee_id, current_user.id
    )
    return TicketResponse.model_validate(ticket)


@router.post("/{ticket_id}/comments", status_code=status.HTTP_201_CREATED, response_model=CommentResponse)
async def add_comment(
    ticket_id: uuid.UUID,
    data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> CommentResponse:
    """Add comment to ticket."""
    service = TicketService()
    
    # Customers can only comment on their own tickets
    if current_user.role == UserRole.customer:
        ticket = await service.get_ticket(db, tenant_id, ticket_id)
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
    
    comment = await service.add_comment(db, tenant_id, ticket_id, data, current_user.id)
    return CommentResponse.model_validate(comment)


@router.get("/{ticket_id}/comments", response_model=list[CommentResponse])
async def get_comments(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> list[CommentResponse]:
    """Get ticket comments."""
    service = TicketService()
    
    # Customers can only view comments on their own tickets
    if current_user.role == UserRole.customer:
        ticket = await service.get_ticket(db, tenant_id, ticket_id)
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
    
    # Customers cannot see internal comments
    include_internal = current_user.role in [UserRole.agent, UserRole.admin]
    comments = await service.get_comments(db, tenant_id, ticket_id, include_internal)
    
    return [CommentResponse.model_validate(comment) for comment in comments]


@router.get("/{ticket_id}/activities", response_model=list[ActivityResponse])
async def get_activities(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> list[ActivityResponse]:
    """Get ticket activities (agents/admins only)."""
    service = TicketService()
    activities = await service.get_activities(db, tenant_id, ticket_id)
    
    return [ActivityResponse.model_validate(activity) for activity in activities]
