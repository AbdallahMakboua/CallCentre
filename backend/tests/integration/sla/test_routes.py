"""Integration tests for SLA routes."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth.models import UserRole
from app.modules.sla.exceptions import SLAPolicyConflict, SLAPolicyNotFound
from app.modules.sla.models import SLAInstance, SLAPolicy, SLAPriority


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_get_db():
    """Mock database dependency."""
    with patch("app.modules.sla.router.get_db") as mock:
        mock.return_value = AsyncMock()
        yield mock


@pytest.fixture
def mock_get_tenant_id():
    """Mock tenant ID dependency."""
    tenant_id = uuid.uuid4()
    with patch("app.modules.sla.router.get_tenant_id") as mock:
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
    with patch("app.modules.sla.router.require_admin") as mock:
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
    with patch("app.modules.sla.router.require_agent_or_admin") as mock:
        mock.return_value = type("User", (), user_data)()
        yield mock, user_data


@pytest.fixture
def sample_sla_policy():
    """Create sample SLA policy data."""
    return {
        "name": "High Priority SLA",
        "description": "SLA for high priority tickets",
        "priority": "high",
        "response_time_minutes": 240,
        "resolution_time_minutes": 480,
        "business_hours_only": False,
        "is_active": True,
    }


@pytest.fixture
def mock_sla_policy(sample_sla_policy):
    """Create mock SLA policy object."""
    policy = MagicMock(spec=SLAPolicy)
    policy.id = uuid.uuid4()
    policy.tenant_id = uuid.uuid4()
    policy.name = sample_sla_policy["name"]
    policy.description = sample_sla_policy["description"]
    policy.priority = SLAPriority.high
    policy.response_time_minutes = sample_sla_policy["response_time_minutes"]
    policy.resolution_time_minutes = sample_sla_policy["resolution_time_minutes"]
    policy.business_hours_only = sample_sla_policy["business_hours_only"]
    policy.is_active = sample_sla_policy["is_active"]
    policy.created_at = datetime.now(timezone.utc)
    policy.updated_at = datetime.now(timezone.utc)
    return policy


class TestSLAPolicyRoutes:
    """Test cases for SLA policy routes."""

    def test_list_policies_admin_success(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user, mock_sla_policy):
        """Test listing SLA policies as admin."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        # Mock database query
        result = MagicMock()
        result.scalars.return_value.all.return_value = [mock_sla_policy]
        mock_db.execute.return_value = result

        response = client.get("/sla/policies")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["name"] == mock_sla_policy.name
        assert data[0]["priority"] == "high"

    def test_list_policies_non_admin_forbidden(self, client, mock_get_db, mock_get_tenant_id):
        """Test listing SLA policies as non-admin should be forbidden."""
        # Mock agent user instead of admin
        with patch("app.modules.sla.router.require_admin") as mock_auth:
            mock_auth.side_effect = Exception("Forbidden")
            
            response = client.get("/sla/policies")
            
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

    def test_create_policy_admin_success(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user, sample_sla_policy):
        """Test creating SLA policy as admin."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        # Mock database queries - no existing policy
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = existing_result

        # Mock policy creation
        created_policy = MagicMock(spec=SLAPolicy)
        created_policy.id = uuid.uuid4()
        created_policy.tenant_id = tenant_id
        created_policy.name = sample_sla_policy["name"]
        created_policy.priority = SLAPriority.high
        created_policy.response_time_minutes = sample_sla_policy["response_time_minutes"]
        created_policy.resolution_time_minutes = sample_sla_policy["resolution_time_minutes"]
        created_policy.business_hours_only = sample_sla_policy["business_hours_only"]
        created_policy.is_active = sample_sla_policy["is_active"]
        created_policy.created_at = datetime.now(timezone.utc)
        created_policy.updated_at = datetime.now(timezone.utc)

        mock_db.refresh.return_value = None
        mock_db.refresh.side_effect = lambda obj: setattr(obj, 'id', created_policy.id)

        with patch("app.modules.sla.router.SLAPolicy") as mock_policy_class:
            mock_policy_class.return_value = created_policy
            
            response = client.post("/sla/policies", json=sample_sla_policy)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == sample_sla_policy["name"]
        assert data["priority"] == "high"

    def test_create_policy_duplicate_priority_conflict(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user, sample_sla_policy, mock_sla_policy):
        """Test creating SLA policy with duplicate priority."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        # Mock existing policy found
        existing_result = MagicMock()
        existing_result.scalar_one_or_none.return_value = mock_sla_policy
        mock_db.execute.return_value = existing_result

        response = client.post("/sla/policies", json=sample_sla_policy)

        assert response.status_code == status.HTTP_409_CONFLICT
        data = response.json()
        assert "already exists" in data["detail"]

    def test_create_policy_invalid_data(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user):
        """Test creating SLA policy with invalid data."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        invalid_data = {
            "name": "",  # Empty name
            "priority": "invalid_priority",  # Invalid priority
            "response_time_minutes": -1,  # Negative time
        }

        response = client.post("/sla/policies", json=invalid_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_policy_admin_success(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user, mock_sla_policy):
        """Test updating SLA policy as admin."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        policy_id = mock_sla_policy.id

        # Mock finding existing policy
        result = MagicMock()
        result.scalar_one_or_none.return_value = mock_sla_policy
        mock_db.execute.return_value = result

        update_data = {
            "name": "Updated SLA Policy",
            "response_time_minutes": 300,
        }

        response = client.patch(f"/sla/policies/{policy_id}", json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert mock_db.commit.called
        assert mock_db.refresh.called

    def test_update_policy_not_found(self, client, mock_get_db, mock_get_tenant_id, mock_admin_user):
        """Test updating non-existent SLA policy."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, admin_data = mock_admin_user

        policy_id = uuid.uuid4()

        # Mock policy not found
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = result

        update_data = {"name": "Updated Name"}

        response = client.patch(f"/sla/policies/{policy_id}", json=update_data)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestSLAMetricsRoutes:
    """Test cases for SLA metrics routes."""

    def test_get_metrics_agent_success(self, client, mock_get_db, mock_get_tenant_id, mock_agent_user):
        """Test getting SLA metrics as agent."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, agent_data = mock_agent_user

        # Mock SLAService.get_metrics
        metrics_data = {
            "total_slas": 10,
            "response_compliance_rate": 85.0,
            "resolution_compliance_rate": 90.0,
            "avg_response_time_minutes": 120.5,
            "avg_resolution_time_minutes": 240.0,
            "by_priority": {
                "high": {
                    "total": 5,
                    "response_compliance_rate": 80.0,
                    "resolution_compliance_rate": 85.0,
                }
            },
        }

        with patch("app.modules.sla.router.SLAService.get_metrics") as mock_get_metrics:
            mock_get_metrics.return_value = metrics_data
            
            response = client.get(
                "/sla/metrics",
                params={
                    "start_date": "2024-01-01T00:00:00Z",
                    "end_date": "2024-01-31T23:59:59Z",
                }
            )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["total_slas"] == 10
        assert data["response_compliance_rate"] == 85.0
        assert "by_priority" in data

    def test_get_metrics_missing_dates(self, client, mock_get_db, mock_get_tenant_id, mock_agent_user):
        """Test getting SLA metrics without required date parameters."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, agent_data = mock_agent_user

        response = client.get("/sla/metrics")

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestTicketSLARoutes:
    """Test cases for ticket SLA routes."""

    def test_get_ticket_sla_with_instance(self, client, mock_get_db, mock_get_tenant_id, mock_agent_user):
        """Test getting SLA status for ticket with SLA instance."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, agent_data = mock_agent_user

        ticket_id = uuid.uuid4()

        # Mock SLA instance with policy
        mock_policy = MagicMock()
        mock_policy.id = uuid.uuid4()
        mock_policy.name = "High Priority SLA"
        mock_policy.priority = SLAPriority.high
        mock_policy.response_time_minutes = 240
        mock_policy.resolution_time_minutes = 480

        mock_instance = MagicMock(spec=SLAInstance)
        mock_instance.id = uuid.uuid4()
        mock_instance.tenant_id = tenant_id
        mock_instance.ticket_id = ticket_id
        mock_instance.policy_id = mock_policy.id
        mock_instance.response_due_at = datetime.now(timezone.utc)
        mock_instance.resolution_due_at = datetime.now(timezone.utc)
        mock_instance.response_met_at = datetime.now(timezone.utc)
        mock_instance.resolution_met_at = None
        mock_instance.response_breached = False
        mock_instance.resolution_breached = False
        mock_instance.created_at = datetime.now(timezone.utc)
        mock_instance.updated_at = datetime.now(timezone.utc)
        mock_instance.policy = mock_policy

        with patch("app.modules.sla.router.SLAService.get_sla_by_ticket_id") as mock_get_sla:
            mock_get_sla.return_value = mock_instance
            
            response = client.get(f"/sla/tickets/{ticket_id}/sla")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["ticket_id"] == str(ticket_id)
        assert data["status"] == "Active"
        assert data["response_status"] == "Met"
        assert data["resolution_status"] == "Pending"

    def test_get_ticket_sla_no_instance(self, client, mock_get_db, mock_get_tenant_id, mock_agent_user):
        """Test getting SLA status for ticket without SLA instance."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, agent_data = mock_agent_user

        ticket_id = uuid.uuid4()

        with patch("app.modules.sla.router.SLAService.get_sla_by_ticket_id") as mock_get_sla:
            mock_get_sla.return_value = None
            
            response = client.get(f"/sla/tickets/{ticket_id}/sla")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["ticket_id"] == str(ticket_id)
        assert data["status"] == "No SLA attached"
        assert data["sla"] is None

    def test_get_ticket_sla_invalid_ticket_id(self, client, mock_get_db, mock_get_tenant_id, mock_agent_user):
        """Test getting SLA status with invalid ticket ID format."""
        mock_db, _ = mock_get_db
        _, tenant_id = mock_get_tenant_id
        _, agent_data = mock_agent_user

        invalid_ticket_id = "not-a-uuid"

        response = client.get(f"/sla/tickets/{invalid_ticket_id}/sla")

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestSLARoutesRBAC:
    """Test Role-Based Access Control for SLA routes."""

    def test_list_policies_customer_forbidden(self, client, mock_get_db, mock_get_tenant_id):
        """Test that customers cannot list SLA policies."""
        with patch("app.modules.sla.router.require_admin") as mock_auth:
            # Simulate authentication failure for non-admin
            mock_auth.side_effect = Exception("Forbidden")
            
            response = client.get("/sla/policies")
            
            # Should fail at auth level
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

    def test_create_policy_customer_forbidden(self, client, mock_get_db, mock_get_tenant_id, sample_sla_policy):
        """Test that customers cannot create SLA policies."""
        with patch("app.modules.sla.router.require_admin") as mock_auth:
            mock_auth.side_effect = Exception("Forbidden")
            
            response = client.post("/sla/policies", json=sample_sla_policy)
            
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

    def test_update_policy_customer_forbidden(self, client, mock_get_db, mock_get_tenant_id):
        """Test that customers cannot update SLA policies."""
        with patch("app.modules.sla.router.require_admin") as mock_auth:
            mock_auth.side_effect = Exception("Forbidden")
            
            policy_id = uuid.uuid4()
            update_data = {"name": "Updated Name"}
            
            response = client.patch(f"/sla/policies/{policy_id}", json=update_data)
            
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

    def test_get_metrics_customer_forbidden(self, client, mock_get_db, mock_get_tenant_id):
        """Test that customers cannot access SLA metrics."""
        with patch("app.modules.sla.router.require_agent_or_admin") as mock_auth:
            mock_auth.side_effect = Exception("Forbidden")
            
            response = client.get(
                "/sla/metrics",
                params={
                    "start_date": "2024-01-01T00:00:00Z",
                    "end_date": "2024-01-31T23:59:59Z",
                }
            )
            
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

    def test_get_ticket_sla_customer_forbidden(self, client, mock_get_db, mock_get_tenant_id):
        """Test that customers cannot access ticket SLA status."""
        with patch("app.modules.sla.router.require_agent_or_admin") as mock_auth:
            mock_auth.side_effect = Exception("Forbidden")
            
            ticket_id = uuid.uuid4()
            response = client.get(f"/sla/tickets/{ticket_id}/sla")
            
            assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR