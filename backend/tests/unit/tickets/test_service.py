"""Unit tests for TicketService."""
from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import func

from app.modules.auth.models import User, UserRole
from app.modules.tickets.exceptions import (
    AssigneeNotEligible,
    InvalidStatusTransition,
    TicketNotFound,
)
from app.modules.tickets.models import (
    ActivityAction,
    Ticket,
    TicketActivity,
    TicketComment,
    TicketPriority,
    TicketSource,
    TicketStatus,
)
from app.modules.tickets.schemas import (
    CommentCreate,
    TicketCreate,
    TicketFilters,
    TicketUpdate,
)
from app.modules.tickets.service import TicketService


@pytest.fixture
def ticket_service():
    """Create TicketService instance."""
    return TicketService()


@pytest.fixture
def mock_db():
    """Create mock database session."""
    db = AsyncMock()
    return db


@pytest.fixture
def sample_tenant_id():
    """Sample tenant ID."""
    return uuid.uuid4()


@pytest.fixture
def sample_user_id():
    """Sample user ID."""
    return uuid.uuid4()


@pytest.fixture
def sample_ticket_data():
    """Sample ticket creation data."""
    return TicketCreate(
        title="Test ticket",
        description="Test description",
        priority=TicketPriority.high,
        category="bug",
        tags=["urgent", "backend"],
        source=TicketSource.web,
    )


class TestTicketService:
    """Test cases for TicketService."""

    @pytest.mark.asyncio
    async def test_create_ticket(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
        sample_ticket_data: TicketCreate,
    ):
        """Test ticket creation with auto-generated ticket number."""
        # Mock ticket number generation
        mock_result = MagicMock()
        mock_result.scalar.return_value = 5  # Next ticket number
        mock_db.execute.return_value = mock_result

        # Mock created ticket
        created_ticket = Ticket(
            id=uuid.uuid4(),
            tenant_id=sample_tenant_id,
            ticket_number=5,
            title=sample_ticket_data.title,
            description=sample_ticket_data.description,
            priority=sample_ticket_data.priority,
            category=sample_ticket_data.category,
            tags=sample_ticket_data.tags,
            source=sample_ticket_data.source,
            requester_id=sample_user_id,
        )

        # Call service method
        result = await ticket_service.create_ticket(
            mock_db, sample_tenant_id, sample_ticket_data, sample_user_id
        )

        # Verify database operations
        assert mock_db.add.call_count == 2  # Ticket + Activity
        mock_db.flush.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

        # Verify ticket number query was made
        mock_db.execute.assert_called()

    @pytest.mark.asyncio
    async def test_get_ticket_not_found(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
    ):
        """Test get_ticket raises TicketNotFound when ticket doesn't exist."""
        # Mock empty result
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        ticket_id = uuid.uuid4()

        with pytest.raises(TicketNotFound):
            await ticket_service.get_ticket(mock_db, sample_tenant_id, ticket_id)

    @pytest.mark.asyncio
    async def test_invalid_status_transition(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test invalid status transition raises InvalidStatusTransition."""
        # Mock existing ticket
        ticket_id = uuid.uuid4()
        existing_ticket = Ticket(
            id=ticket_id,
            tenant_id=sample_tenant_id,
            ticket_number=1,
            title="Test ticket",
            status=TicketStatus.closed,  # Can only transition to 'open'
            requester_id=sample_user_id,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_ticket
        mock_db.execute.return_value = mock_result

        # Try to transition from closed to in_progress (invalid)
        update_data = TicketUpdate(status=TicketStatus.in_progress)

        with pytest.raises(InvalidStatusTransition) as exc_info:
            await ticket_service.update_ticket(
                mock_db, sample_tenant_id, ticket_id, update_data, sample_user_id
            )

        assert "Cannot transition from closed to in_progress" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_assign_ticket_validates_role(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test assign_ticket validates assignee is agent or admin."""
        # Mock existing ticket
        ticket_id = uuid.uuid4()
        existing_ticket = Ticket(
            id=ticket_id,
            tenant_id=sample_tenant_id,
            ticket_number=1,
            title="Test ticket",
            requester_id=sample_user_id,
        )

        # Mock get_ticket call
        mock_get_result = MagicMock()
        mock_get_result.scalar_one_or_none.return_value = existing_ticket
        
        # Mock assignee validation (customer role - invalid)
        mock_assignee_result = MagicMock()
        mock_assignee_result.scalar_one_or_none.return_value = None  # No valid assignee found

        mock_db.execute.side_effect = [mock_get_result, mock_assignee_result]

        assignee_id = uuid.uuid4()

        with pytest.raises(AssigneeNotEligible):
            await ticket_service.assign_ticket(
                mock_db, sample_tenant_id, ticket_id, assignee_id, sample_user_id
            )

    @pytest.mark.asyncio
    async def test_assign_ticket_success(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test successful ticket assignment."""
        # Mock existing ticket
        ticket_id = uuid.uuid4()
        assignee_id = uuid.uuid4()
        
        existing_ticket = Ticket(
            id=ticket_id,
            tenant_id=sample_tenant_id,
            ticket_number=1,
            title="Test ticket",
            requester_id=sample_user_id,
        )

        # Mock valid assignee (agent)
        assignee = User(
            id=assignee_id,
            tenant_id=sample_tenant_id,
            email="agent@test.com",
            first_name="John",
            last_name="Doe",
            role=UserRole.agent,
            is_active=True,
        )

        # Mock database calls
        mock_get_result = MagicMock()
        mock_get_result.scalar_one_or_none.return_value = existing_ticket
        
        mock_assignee_result = MagicMock()
        mock_assignee_result.scalar_one_or_none.return_value = assignee

        mock_old_assignee_result = MagicMock()
        mock_old_assignee_result.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [
            mock_get_result,        # get_ticket
            mock_assignee_result,   # validate assignee
            mock_old_assignee_result,  # get old assignee
        ]

        result = await ticket_service.assign_ticket(
            mock_db, sample_tenant_id, ticket_id, assignee_id, sample_user_id
        )

        # Verify activity was logged
        mock_db.add.assert_called()
        mock_db.commit.assert_called()
        mock_db.refresh.assert_called()

    @pytest.mark.asyncio
    async def test_add_comment(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test adding comment to ticket."""
        # Mock existing ticket
        ticket_id = uuid.uuid4()
        existing_ticket = Ticket(
            id=ticket_id,
            tenant_id=sample_tenant_id,
            ticket_number=1,
            title="Test ticket",
            requester_id=sample_user_id,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_ticket
        mock_db.execute.return_value = mock_result

        comment_data = CommentCreate(
            content="This is a test comment",
            is_internal=False
        )

        result = await ticket_service.add_comment(
            mock_db, sample_tenant_id, ticket_id, comment_data, sample_user_id
        )

        # Verify comment and activity were added
        assert mock_db.add.call_count == 2  # Comment + Activity
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_cursor_pagination_logic(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test cursor-based pagination logic."""
        # Create mock tickets (limit + 1 to test has_more)
        tickets = []
        for i in range(6):  # limit=5, so this should indicate has_more=True
            ticket = Ticket(
                id=uuid.uuid4(),
                tenant_id=sample_tenant_id,
                ticket_number=i + 1,
                title=f"Test ticket {i+1}",
                requester_id=sample_user_id,
                created_at=datetime.now(UTC),
            )
            tickets.append(ticket)

        # Mock query result
        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value = tickets

        # Mock count result
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 100

        mock_db.execute.side_effect = [mock_result, mock_count_result]

        filters = TicketFilters(limit=5)

        result = await ticket_service.list_tickets(
            mock_db, sample_tenant_id, filters, sample_user_id, UserRole.admin
        )

        # Should have 5 tickets (limit), has_more=True, next_cursor set
        assert len(result.data) == 5
        assert result.has_more is True
        assert result.next_cursor is not None
        assert result.total == 100

    @pytest.mark.asyncio
    async def test_cursor_pagination_decode(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test cursor pagination with cursor decoding."""
        # Create cursor
        cursor_data = {
            "created_at": "2023-01-01T12:00:00+00:00",
            "id": str(uuid.uuid4()),
        }
        cursor = base64.b64encode(json.dumps(cursor_data).encode()).decode()

        # Mock empty result
        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value = []

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_db.execute.side_effect = [mock_result, mock_count_result]

        filters = TicketFilters(cursor=cursor, limit=5)

        result = await ticket_service.list_tickets(
            mock_db, sample_tenant_id, filters, sample_user_id, UserRole.admin
        )

        # Verify cursor was processed without error
        assert len(result.data) == 0
        assert result.has_more is False
        assert result.next_cursor is None

    @pytest.mark.asyncio
    async def test_customer_role_filtering(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test that customer role only sees their own tickets."""
        # Mock empty result
        mock_result = MagicMock()
        mock_result.unique.return_value.scalars.return_value = []

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_db.execute.side_effect = [mock_result, mock_count_result]

        filters = TicketFilters(limit=5)

        result = await ticket_service.list_tickets(
            mock_db, sample_tenant_id, filters, sample_user_id, UserRole.customer
        )

        # Verify the query was executed (customer filtering applied in service)
        assert mock_db.execute.call_count == 2  # Query + count
        assert len(result.data) == 0

    @pytest.mark.asyncio
    async def test_get_comments_exclude_internal(
        self,
        ticket_service: TicketService,
        mock_db: AsyncMock,
        sample_tenant_id: uuid.UUID,
        sample_user_id: uuid.UUID,
    ):
        """Test getting comments with internal comments excluded."""
        # Mock existing ticket
        ticket_id = uuid.uuid4()
        existing_ticket = Ticket(
            id=ticket_id,
            tenant_id=sample_tenant_id,
            ticket_number=1,
            title="Test ticket",
            requester_id=sample_user_id,
        )

        mock_get_result = MagicMock()
        mock_get_result.scalar_one_or_none.return_value = existing_ticket

        mock_comments_result = MagicMock()
        mock_comments_result.scalars.return_value = []

        mock_db.execute.side_effect = [mock_get_result, mock_comments_result]

        result = await ticket_service.get_comments(
            mock_db, sample_tenant_id, ticket_id, include_internal=False
        )

        # Verify both queries were executed
        assert mock_db.execute.call_count == 2
        assert result == []