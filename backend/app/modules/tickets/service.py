"""Service layer for tickets module."""
from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.modules.auth.models import User, UserRole
from app.modules.tickets.exceptions import (
    AssigneeNotEligible,
    InvalidStatusTransition,
    TicketAccessDenied,
    TicketNotFound,
)
from app.modules.tickets.models import (
    ActivityAction,
    Ticket,
    TicketActivity,
    TicketComment,
    TicketStatus,
)
from app.modules.tickets.schemas import (
    CommentCreate,
    TicketCreate,
    TicketFilters,
    TicketListResponse,
    TicketUpdate,
)


class TicketService:
    """Service layer for ticket operations."""

    # Status transition map (from → allowed next statuses)
    TRANSITIONS = {
        TicketStatus.open: {
            TicketStatus.in_progress,
            TicketStatus.pending,
            TicketStatus.resolved,
            TicketStatus.closed,
        },
        TicketStatus.in_progress: {
            TicketStatus.pending,
            TicketStatus.resolved,
            TicketStatus.closed,
        },
        TicketStatus.pending: {
            TicketStatus.in_progress,
            TicketStatus.resolved,
            TicketStatus.closed,
        },
        TicketStatus.resolved: {TicketStatus.closed, TicketStatus.open},
        TicketStatus.closed: {TicketStatus.open},
    }

    async def create_ticket(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        data: TicketCreate,
        requester_id: uuid.UUID,
    ) -> Ticket:
        """Create a new ticket with auto-generated ticket number."""
        # Auto-generate ticket_number
        result = await db.execute(
            select(func.coalesce(func.max(Ticket.ticket_number), 0) + 1).where(
                Ticket.tenant_id == tenant_id
            )
        )
        ticket_number = result.scalar()

        # Create ticket
        ticket = Ticket(
            tenant_id=tenant_id,
            ticket_number=ticket_number,
            title=data.title,
            description=data.description,
            priority=data.priority,
            category=data.category,
            tags=data.tags or [],
            source=data.source,
            requester_id=requester_id,
        )

        db.add(ticket)
        await db.flush()

        # Log creation activity
        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket_id=ticket.id,
            actor_id=requester_id,
            action=ActivityAction.created,
            new_value=f"Ticket #{ticket_number} created",
        )
        db.add(activity)

        await db.commit()
        await db.refresh(ticket)

        return ticket

    async def get_ticket(
        self, db: AsyncSession, tenant_id: uuid.UUID, ticket_id: uuid.UUID
    ) -> Ticket:
        """Get ticket by ID with comments and activities loaded."""
        result = await db.execute(
            select(Ticket)
            .options(
                selectinload(Ticket.comments),
                selectinload(Ticket.activities),
            )
            .where(
                Ticket.id == ticket_id,
                Ticket.tenant_id == tenant_id,
                Ticket.deleted_at.is_(None),
            )
        )
        ticket = result.scalar_one_or_none()

        if not ticket:
            raise TicketNotFound(str(ticket_id))

        return ticket

    async def list_tickets(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        filters: TicketFilters,
        requester_id: uuid.UUID,
        requester_role: UserRole,
    ) -> TicketListResponse:
        """List tickets with filtering and cursor pagination."""
        query = select(Ticket).where(
            Ticket.tenant_id == tenant_id, Ticket.deleted_at.is_(None)
        )

        # Customer role: filter to own tickets only
        if requester_role == UserRole.customer:
            query = query.where(Ticket.requester_id == requester_id)

        # Apply filters
        if filters.status:
            query = query.where(Ticket.status == filters.status)
        if filters.priority:
            query = query.where(Ticket.priority == filters.priority)
        if filters.assignee_id:
            query = query.where(Ticket.assignee_id == filters.assignee_id)
        if filters.requester_id:
            query = query.where(Ticket.requester_id == filters.requester_id)

        # Full-text search
        if filters.search:
            search_query = filters.search.replace(" ", " & ")
            query = query.where(
                text(
                    "to_tsvector('english', title || ' ' || COALESCE(description, '')) "
                    "@@ to_tsquery('english', :search)"
                ).bindparam(search=search_query)
            )

        # Cursor pagination
        if filters.cursor:
            try:
                cursor_data = json.loads(base64.b64decode(filters.cursor).decode())
                cursor_created_at = datetime.fromisoformat(cursor_data["created_at"])
                cursor_id = uuid.UUID(cursor_data["id"])
                query = query.where(
                    (Ticket.created_at < cursor_created_at)
                    | (
                        (Ticket.created_at == cursor_created_at)
                        & (Ticket.id < cursor_id)
                    )
                )
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid cursor format",
                )

        # Order and limit
        query = query.order_by(Ticket.created_at.desc(), Ticket.id.desc()).limit(
            filters.limit + 1
        )

        # Load relationships
        query = query.options(
            joinedload(Ticket.comments), joinedload(Ticket.activities)
        )

        result = await db.execute(query)
        tickets = list(result.unique().scalars())

        # Determine if there are more results
        has_more = len(tickets) > filters.limit
        if has_more:
            tickets = tickets[:-1]

        # Generate next cursor
        next_cursor = None
        if has_more and tickets:
            last_ticket = tickets[-1]
            cursor_data = {
                "created_at": last_ticket.created_at.isoformat(),
                "id": str(last_ticket.id),
            }
            next_cursor = base64.b64encode(
                json.dumps(cursor_data).encode()
            ).decode()

        # Get total count (for this tenant and role)
        count_query = select(func.count(Ticket.id)).where(
            Ticket.tenant_id == tenant_id, Ticket.deleted_at.is_(None)
        )
        if requester_role == UserRole.customer:
            count_query = count_query.where(Ticket.requester_id == requester_id)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        return TicketListResponse(
            data=tickets, total=total, next_cursor=next_cursor, has_more=has_more
        )

    async def update_ticket(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        data: TicketUpdate,
        actor_id: uuid.UUID,
    ) -> Ticket:
        """Update ticket with activity logging."""
        ticket = await self.get_ticket(db, tenant_id, ticket_id)

        activities = []

        # Validate status transition
        if data.status and data.status != ticket.status:
            if data.status not in self.TRANSITIONS.get(ticket.status, set()):
                raise InvalidStatusTransition(
                    ticket.status.value, data.status.value
                )

            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.status_changed,
                    old_value=ticket.status.value,
                    new_value=data.status.value,
                )
            )

            ticket.status = data.status

            # Set resolved_at/closed_at timestamps
            if data.status == TicketStatus.resolved:
                ticket.resolved_at = datetime.now(UTC)
            elif data.status == TicketStatus.closed:
                ticket.closed_at = datetime.now(UTC)
            elif data.status == TicketStatus.open:
                # Reset timestamps when reopening
                ticket.resolved_at = None
                ticket.closed_at = None

        # Update other fields with activity logging
        if data.title and data.title != ticket.title:
            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.title_changed,
                    old_value=ticket.title,
                    new_value=data.title,
                )
            )
            ticket.title = data.title

        if data.description is not None and data.description != ticket.description:
            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.description_changed,
                    old_value=ticket.description or "",
                    new_value=data.description or "",
                )
            )
            ticket.description = data.description

        if data.priority and data.priority != ticket.priority:
            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.priority_changed,
                    old_value=ticket.priority.value,
                    new_value=data.priority.value,
                )
            )
            ticket.priority = data.priority

        if data.category is not None and data.category != ticket.category:
            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.category_changed,
                    old_value=ticket.category or "",
                    new_value=data.category or "",
                )
            )
            ticket.category = data.category

        if data.tags is not None and data.tags != ticket.tags:
            activities.append(
                TicketActivity(
                    tenant_id=tenant_id,
                    ticket_id=ticket.id,
                    actor_id=actor_id,
                    action=ActivityAction.tags_changed,
                    old_value=",".join(ticket.tags or []),
                    new_value=",".join(data.tags or []),
                )
            )
            ticket.tags = data.tags

        # Handle assignee separately via assign_ticket method
        if data.assignee_id is not None:
            await self.assign_ticket(db, tenant_id, ticket_id, data.assignee_id, actor_id)

        # Add activities
        for activity in activities:
            db.add(activity)

        await db.commit()
        await db.refresh(ticket)

        return ticket

    async def assign_ticket(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        assignee_id: uuid.UUID | None,
        actor_id: uuid.UUID,
    ) -> Ticket:
        """Assign or unassign ticket."""
        ticket = await self.get_ticket(db, tenant_id, ticket_id)

        # Validate assignee if provided
        if assignee_id:
            result = await db.execute(
                select(User).where(
                    User.id == assignee_id,
                    User.tenant_id == tenant_id,
                    User.role.in_([UserRole.agent, UserRole.admin]),
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
            )
            assignee = result.scalar_one_or_none()
            if not assignee:
                raise AssigneeNotEligible()

            action = ActivityAction.assigned
            new_value = f"{assignee.full_name} ({assignee.email})"
        else:
            action = ActivityAction.unassigned
            new_value = None

        # Log activity
        old_assignee = None
        if ticket.assignee_id:
            result = await db.execute(
                select(User).where(User.id == ticket.assignee_id)
            )
            old_assignee = result.scalar_one_or_none()

        old_value = (
            f"{old_assignee.full_name} ({old_assignee.email})"
            if old_assignee
            else None
        )

        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket_id=ticket.id,
            actor_id=actor_id,
            action=action,
            old_value=old_value,
            new_value=new_value,
        )

        ticket.assignee_id = assignee_id
        db.add(activity)

        await db.commit()
        await db.refresh(ticket)

        return ticket

    async def add_comment(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        data: CommentCreate,
        author_id: uuid.UUID,
    ) -> TicketComment:
        """Add comment to ticket."""
        # Verify ticket exists
        await self.get_ticket(db, tenant_id, ticket_id)

        comment = TicketComment(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            author_id=author_id,
            content=data.content,
            is_internal=data.is_internal,
        )

        db.add(comment)

        # Log comment activity
        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            actor_id=author_id,
            action=ActivityAction.commented,
            new_value="Comment added",
        )
        db.add(activity)

        await db.commit()
        await db.refresh(comment)

        return comment

    async def get_comments(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        include_internal: bool = True,
    ) -> list[TicketComment]:
        """Get ticket comments."""
        # Verify ticket exists
        await self.get_ticket(db, tenant_id, ticket_id)

        query = select(TicketComment).where(
            TicketComment.ticket_id == ticket_id,
            TicketComment.tenant_id == tenant_id,
        )

        if not include_internal:
            query = query.where(TicketComment.is_internal.is_(False))

        query = query.order_by(TicketComment.created_at.asc())

        result = await db.execute(query)
        return list(result.scalars())

    async def get_activities(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
    ) -> list[TicketActivity]:
        """Get ticket activities."""
        # Verify ticket exists
        await self.get_ticket(db, tenant_id, ticket_id)

        result = await db.execute(
            select(TicketActivity)
            .where(
                TicketActivity.ticket_id == ticket_id,
                TicketActivity.tenant_id == tenant_id,
            )
            .order_by(TicketActivity.created_at.asc())
        )

        return list(result.scalars())
