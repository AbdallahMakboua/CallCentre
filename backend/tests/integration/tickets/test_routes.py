"""Integration tests for ticket routes."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth.models import UserRole
from app.modules.tickets.exceptions import (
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
from app.modules.tickets.schemas import TicketListResponse


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_get_db():
    """Mock database dependency."""
    with patch("app.modules.tickets.router.get_db") as mock:
        mock.return_value = AsyncMock()
        yield mock


@pytest.fixture
def mock_get_tenant_id():
    """Mock tenant ID dependency."""
    tenant_id = uuid.uuid4()
    with patch("app.modules.tickets.router.get_tenant_id") as mock:
        mock.return_value = tenant_id
        yield mock, tenant_id


@pytest.fixture
def mock_admin_user():
    """Mock admin user dependency."""
    user_data = {
        "id": uuid.uuid4(),
        "email": "admin@test.com",
        "first_name": "Admin",
        "last_name": "User",
        "role": UserRole.admin,
    }
    with patch("app.modules.tickets.router.require_any_authenticated") as mock:
        mock.return_value = type("User", (), user_data)()
        yield mock, user_data


@pytest.fixture
def mock_customer_user():
    """Mock customer user dependency."""
    user_data = {
        "id": uuid.uuid4(),
        "email": "customer@test.com",
        "first_name": "Customer",
        "last_name": "User",
        "role": UserRole.customer,
    }
    with patch("app.modules.tickets.router.require_any_authenticated") as mock:
        mock.return_value = type("User", (), user_data)()
        yield mock, user_data


@pytest.fixture
def mock_agent_user():
    """Mock agent user dependency."""
    user_data = {
        "id": uuid.uuid4(),
        "email": "agent@test.com",
        "first_name": "Agent",
        "last_name": "User",
        "role": UserRole.agent,
    }
    with patch("app.modules.tickets.router.require_agent_or_admin") as mock:
        mock.return_value = type("User", (), user_data)()
        yield mock, user_data


class TestTicketRoutes:
    """Test cases for ticket routes."""

    def test_create_ticket_success(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_admin_user
    ):
        """Test successful ticket creation returns 201."""
        mock_auth, user_data = mock_admin_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        # Mock service method
        ticket = Ticket(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            ticket_number=1,
            title="Test ticket",
            description="Test description",
            status=TicketStatus.open,
            priority=TicketPriority.medium,
            source=TicketSource.web,
            requester_id=user_data["id"],
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.create_ticket.return_value = ticket
            
            response = client.post("/tickets/", json={
                "title": "Test ticket",
                "description": "Test description",
                "priority": "medium",
                "source": "web"
            })
            
            assert response.status_code == status.HTTP_201_CREATED
            data = response.json()
            assert data["title"] == "Test ticket"
            assert data["ticket_number"] == 1

    def test_list_tickets_customer_filtered(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_customer_user
    ):
        """Test that customers only see their own tickets."""
        mock_auth, user_data = mock_customer_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        # Mock service response
        mock_response = TicketListResponse(
            data=[],
            total=0,
            next_cursor=None,
            has_more=False
        )
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.list_tickets.return_value = mock_response
            
            response = client.get("/tickets/")
            
            assert response.status_code == status.HTTP_200_OK
            
            # Verify service was called with customer role
            mock_service.return_value.list_tickets.assert_called_once()
            call_args = mock_service.return_value.list_tickets.call_args
            assert call_args[0][3] == user_data["id"]  # requester_id
            assert call_args[0][4] == UserRole.customer  # requester_role

    def test_get_ticket_not_found(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_admin_user
    ):
        """Test get ticket returns 404 when ticket not found."""
        mock_auth, user_data = mock_admin_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        ticket_id = uuid.uuid4()
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.get_ticket.side_effect = TicketNotFound(str(ticket_id))
            
            response = client.get(f"/tickets/{ticket_id}")
            
            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert "not found" in response.json()["detail"].lower()

    def test_update_ticket_invalid_status_transition(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_admin_user
    ):
        """Test invalid status transition returns 422."""
        mock_auth, user_data = mock_admin_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        ticket_id = uuid.uuid4()
        
        # Mock ticket exists
        ticket = Ticket(
            id=ticket_id,
            tenant_id=tenant_id,
            ticket_number=1,
            title="Test ticket",
            status=TicketStatus.closed,
            requester_id=user_data["id"],
        )
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.get_ticket.return_value = ticket
            mock_service.return_value.update_ticket.side_effect = InvalidStatusTransition(
                "closed", "in_progress"
            )
            
            response = client.patch(f"/tickets/{ticket_id}", json={
                "status": "in_progress"
            })
            
            assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
            assert "Cannot transition from closed to in_progress" in response.json()["detail"]

    def test_assign_ticket_customer_forbidden(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id
    ):
        """Test that customers cannot assign tickets (403)."""
        mock_tenant, tenant_id = mock_get_tenant_id
        
        # Mock customer user trying to access agent-only endpoint
        with patch("app.modules.tickets.router.require_agent_or_admin") as mock_auth:
            from fastapi import HTTPException
            mock_auth.side_effect = HTTPException(status_code=403, detail="Insufficient permissions")
            
            ticket_id = uuid.uuid4()
            assignee_id = uuid.uuid4()
            
            response = client.post(f"/tickets/{ticket_id}/assign", json={
                "assignee_id": str(assignee_id)
            })
            
            assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_add_comment_internal_hidden_from_customer(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_customer_user
    ):
        """Test that internal comments are hidden from customers."""
        mock_auth, user_data = mock_customer_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        ticket_id = uuid.uuid4()
        
        # Mock ticket owned by customer
        ticket = Ticket(
            id=ticket_id,
            tenant_id=tenant_id,
            ticket_number=1,
            title="Test ticket",
            requester_id=user_data["id"],  # Customer owns this ticket
        )
        
        # Mock comments (one internal, one external)
        comments = [
            TicketComment(
                id=uuid.uuid4(),
                ticket_id=ticket_id,
                content="Public comment",
                is_internal=False,
                author_id=user_data["id"],
                created_at=datetime.now(UTC),
            ),
            TicketComment(
                id=uuid.uuid4(),
                ticket_id=ticket_id,
                content="Internal comment",
                is_internal=True,
                author_id=uuid.uuid4(),
                created_at=datetime.now(UTC),
            ),
        ]
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.get_ticket.return_value = ticket
            # Service should only return non-internal comments for customers
            mock_service.return_value.get_comments.return_value = [comments[0]]
            
            response = client.get(f"/tickets/{ticket_id}/comments")
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert len(data) == 1
            assert not data[0]["is_internal"]
            
            # Verify service was called with include_internal=False
            mock_service.return_value.get_comments.assert_called_once_with(
                mock_get_db.return_value, tenant_id, ticket_id, False
            )

    def test_get_activities_customer_forbidden(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id
    ):
        """Test that customers cannot access ticket activities (403)."""
        mock_tenant, tenant_id = mock_get_tenant_id
        
        # Mock customer user trying to access agent-only endpoint
        with patch("app.modules.tickets.router.require_agent_or_admin") as mock_auth:
            from fastapi import HTTPException
            mock_auth.side_effect = HTTPException(status_code=403, detail="Insufficient permissions")
            
            ticket_id = uuid.uuid4()
            
            response = client.get(f"/tickets/{ticket_id}/activities")
            
            assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_customer_ticket_access_control(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_customer_user
    ):
        """Test that customers can only access their own tickets."""
        mock_auth, user_data = mock_customer_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        ticket_id = uuid.uuid4()
        other_customer_id = uuid.uuid4()
        
        # Mock ticket owned by different customer
        ticket = Ticket(
            id=ticket_id,
            tenant_id=tenant_id,
            ticket_number=1,
            title="Other customer's ticket",
            requester_id=other_customer_id,  # Different customer
        )
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.get_ticket.return_value = ticket
            
            response = client.get(f"/tickets/{ticket_id}")
            
            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert "Access to this ticket is denied" in response.json()["detail"]

    def test_customer_update_description_only(
        self, 
        client: TestClient, 
        mock_get_db, 
        mock_get_tenant_id, 
        mock_customer_user
    ):
        """Test that customers can only update ticket description."""
        mock_auth, user_data = mock_customer_user
        mock_tenant, tenant_id = mock_get_tenant_id
        
        ticket_id = uuid.uuid4()
        
        # Mock ticket owned by customer
        ticket = Ticket(
            id=ticket_id,
            tenant_id=tenant_id,
            ticket_number=1,
            title="Customer ticket",
            requester_id=user_data["id"],
            description="Original description",
        )
        
        updated_ticket = Ticket(
            id=ticket_id,
            tenant_id=tenant_id,
            ticket_number=1,
            title="Customer ticket",
            requester_id=user_data["id"],
            description="Updated description",
        )
        
        with patch("app.modules.tickets.router.TicketService") as mock_service:
            mock_service.return_value.get_ticket.return_value = ticket
            mock_service.return_value.update_ticket.return_value = updated_ticket
            
            # Try to update status and description (customer should only be able to update description)
            response = client.patch(f"/tickets/{ticket_id}", json={
                "description": "Updated description",
                "status": "resolved"  # This should be ignored for customers
            })
            
            assert response.status_code == status.HTTP_200_OK
            
            # Verify only description was passed to service
            call_args = mock_service.return_value.update_ticket.call_args
            update_data = call_args[0][2]
            assert update_data.description == "Updated description"
            # Status should be None since we filtered it out for customers
            assert update_data.status is None