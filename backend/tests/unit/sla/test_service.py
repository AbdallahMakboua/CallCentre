"""Unit tests for SLAService."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.sla.exceptions import SLAPolicyNotFound
from app.modules.sla.models import SLAInstance, SLAPolicy, SLAPriority
from app.modules.sla.service import SLAService
from app.modules.tenants.models import TenantSettings
from app.modules.tickets.models import Ticket, TicketPriority


@pytest.fixture
def mock_db():
    """Create mock database session."""
    return AsyncMock()


@pytest.fixture
def sample_tenant_id():
    """Create sample tenant ID."""
    return uuid.uuid4()


@pytest.fixture
def sample_ticket(sample_tenant_id):
    """Create sample ticket."""
    ticket = MagicMock(spec=Ticket)
    ticket.id = uuid.uuid4()
    ticket.tenant_id = sample_tenant_id
    ticket.priority = TicketPriority.high
    ticket.created_at = datetime(2024, 1, 15, 9, 0, 0)  # Monday 9 AM
    return ticket


@pytest.fixture
def sample_policy(sample_tenant_id):
    """Create sample SLA policy."""
    policy = MagicMock(spec=SLAPolicy)
    policy.id = uuid.uuid4()
    policy.tenant_id = sample_tenant_id
    policy.priority = SLAPriority.high
    policy.response_time_minutes = 240  # 4 hours
    policy.resolution_time_minutes = 480  # 8 hours
    policy.business_hours_only = False
    policy.is_active = True
    return policy


@pytest.fixture
def business_hours_policy(sample_policy):
    """Create business hours SLA policy."""
    sample_policy.business_hours_only = True
    return sample_policy


@pytest.fixture
def tenant_settings():
    """Create tenant settings with business hours."""
    settings = MagicMock(spec=TenantSettings)
    settings.business_hours = {
        "mon": {"start": "09:00", "end": "17:00"},
        "tue": {"start": "09:00", "end": "17:00"},
        "wed": {"start": "09:00", "end": "17:00"},
        "thu": {"start": "09:00", "end": "17:00"},
        "fri": {"start": "09:00", "end": "17:00"},
    }
    settings.holidays = []
    return settings


@pytest.mark.asyncio
class TestSLAService:
    """Test SLA service functionality."""

    async def test_attach_to_ticket_no_business_hours(self, mock_db, sample_ticket, sample_policy):
        """Test attaching SLA to ticket without business hours calculation."""
        # Mock database queries
        policy_result = MagicMock()
        policy_result.scalar_one_or_none.return_value = sample_policy
        
        settings_result = MagicMock()
        settings_result.scalar_one_or_none.return_value = None
        
        mock_db.execute.side_effect = [policy_result, settings_result]
        
        # Call the service
        sla_instance = await SLAService.attach_to_ticket(mock_db, sample_ticket)
        
        # Verify SLA instance creation
        assert mock_db.add.called
        assert mock_db.commit.called
        assert mock_db.refresh.called
        
        # Verify expected due times (simple calculation)
        expected_response_due = sample_ticket.created_at + timedelta(minutes=240)
        expected_resolution_due = sample_ticket.created_at + timedelta(minutes=480)

    async def test_attach_to_ticket_with_business_hours(self, mock_db, sample_ticket, business_hours_policy, tenant_settings):
        """Test attaching SLA to ticket with business hours calculation."""
        # Mock database queries
        policy_result = MagicMock()
        policy_result.scalar_one_or_none.return_value = business_hours_policy
        
        settings_result = MagicMock()
        settings_result.scalar_one_or_none.return_value = tenant_settings
        
        mock_db.execute.side_effect = [policy_result, settings_result]
        
        # Call the service
        await SLAService.attach_to_ticket(mock_db, sample_ticket)
        
        # Verify database operations
        assert mock_db.add.called
        assert mock_db.commit.called
        assert mock_db.refresh.called

    async def test_attach_to_ticket_no_policy(self, mock_db, sample_ticket):
        """Test attaching SLA when no policy exists."""
        # Mock database query returning no policy
        policy_result = MagicMock()
        policy_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = policy_result
        
        # Should raise exception
        with pytest.raises(SLAPolicyNotFound):
            await SLAService.attach_to_ticket(mock_db, sample_ticket)

    async def test_check_response_met(self, mock_db):
        """Test marking response as met."""
        ticket_id = uuid.uuid4()
        
        # Mock SLA instance
        sla_instance = MagicMock(spec=SLAInstance)
        sla_instance.response_met_at = None
        
        result = MagicMock()
        result.scalar_one_or_none.return_value = sla_instance
        mock_db.execute.return_value = result
        
        # Call the service
        await SLAService.check_response_met(mock_db, ticket_id)
        
        # Verify response_met_at was set
        assert sla_instance.response_met_at is not None
        assert mock_db.commit.called

    async def test_check_resolution_met(self, mock_db):
        """Test marking resolution as met."""
        ticket_id = uuid.uuid4()
        
        # Mock SLA instance
        sla_instance = MagicMock(spec=SLAInstance)
        sla_instance.resolution_met_at = None
        
        result = MagicMock()
        result.scalar_one_or_none.return_value = sla_instance
        mock_db.execute.return_value = result
        
        # Call the service
        await SLAService.check_resolution_met(mock_db, ticket_id)
        
        # Verify resolution_met_at was set
        assert sla_instance.resolution_met_at is not None
        assert mock_db.commit.called

    async def test_check_breaches(self, mock_db):
        """Test checking for SLA breaches."""
        # Mock breached instances
        response_breached = MagicMock(spec=SLAInstance)
        response_breached.response_breached = False
        
        resolution_breached = MagicMock(spec=SLAInstance)
        resolution_breached.resolution_breached = False
        
        # Mock database results
        response_result = MagicMock()
        response_result.scalars.return_value.all.return_value = [response_breached]
        
        resolution_result = MagicMock()
        resolution_result.scalars.return_value.all.return_value = [resolution_breached]
        
        mock_db.execute.side_effect = [response_result, resolution_result]
        
        # Call the service
        breached_instances = await SLAService.check_breaches(mock_db)
        
        # Verify breach flags were set
        assert response_breached.response_breached is True
        assert resolution_breached.resolution_breached is True
        assert len(breached_instances) == 2
        assert mock_db.commit.called

    async def test_get_metrics(self, mock_db, sample_tenant_id):
        """Test getting SLA metrics."""
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 1, 31)
        
        # Mock SLA instances with policy
        mock_policy = MagicMock()
        mock_policy.priority = SLAPriority.high
        
        instance1 = MagicMock(spec=SLAInstance)
        instance1.response_met_at = datetime(2024, 1, 15, 10, 0)
        instance1.resolution_met_at = datetime(2024, 1, 15, 15, 0)
        instance1.created_at = datetime(2024, 1, 15, 9, 0)
        instance1.policy = mock_policy
        
        instance2 = MagicMock(spec=SLAInstance)
        instance2.response_met_at = None
        instance2.resolution_met_at = None
        instance2.created_at = datetime(2024, 1, 16, 9, 0)
        instance2.policy = mock_policy
        
        result = MagicMock()
        result.scalars.return_value.all.return_value = [instance1, instance2]
        mock_db.execute.return_value = result
        
        # Call the service
        metrics = await SLAService.get_metrics(mock_db, sample_tenant_id, start_date, end_date)
        
        # Verify metrics calculation
        assert metrics["total_slas"] == 2
        assert metrics["response_compliance_rate"] == 50.0  # 1 out of 2
        assert metrics["resolution_compliance_rate"] == 50.0  # 1 out of 2
        assert "by_priority" in metrics
        assert "high" in metrics["by_priority"]

    async def test_get_sla_by_ticket_id(self, mock_db):
        """Test getting SLA instance by ticket ID."""
        ticket_id = uuid.uuid4()
        
        # Mock SLA instance
        sla_instance = MagicMock(spec=SLAInstance)
        
        result = MagicMock()
        result.scalar_one_or_none.return_value = sla_instance
        mock_db.execute.return_value = result
        
        # Call the service
        result_instance = await SLAService.get_sla_by_ticket_id(mock_db, ticket_id)
        
        assert result_instance == sla_instance


class TestBusinessHoursCalculation:
    """Test business hours calculation logic."""

    def test_calculate_business_hours_same_day(self, tenant_settings):
        """Test calculation within same business day."""
        start_time = datetime(2024, 1, 15, 10, 0)  # Monday 10 AM
        minutes_to_add = 120  # 2 hours
        
        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )
        
        expected = datetime(2024, 1, 15, 12, 0)  # Monday 12 PM
        assert result == expected

    def test_calculate_business_hours_overnight(self, tenant_settings):
        """Test calculation spanning overnight."""
        start_time = datetime(2024, 1, 15, 16, 0)  # Monday 4 PM
        minutes_to_add = 240  # 4 hours
        
        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )
        
        # Should finish at 12 PM Tuesday (1 hour Monday + 3 hours Tuesday)
        expected = datetime(2024, 1, 16, 12, 0)  # Tuesday 12 PM
        assert result == expected

    def test_calculate_business_hours_weekend_skip(self, tenant_settings):
        """Test calculation skipping weekends."""
        start_time = datetime(2024, 1, 19, 16, 0)  # Friday 4 PM
        minutes_to_add = 120  # 2 hours
        
        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )
        
        # Should finish at 10 AM Monday (1 hour Friday + 1 hour Monday)
        expected = datetime(2024, 1, 22, 10, 0)  # Monday 10 AM
        assert result == expected

    def test_calculate_business_hours_with_holidays(self, tenant_settings):
        """Test calculation with holidays."""
        # Add holiday
        tenant_settings.holidays = ["2024-01-16"]
        
        start_time = datetime(2024, 1, 15, 16, 0)  # Monday 4 PM
        minutes_to_add = 240  # 4 hours
        
        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )
        
        # Tuesday is holiday, should finish Wednesday
        expected = datetime(2024, 1, 17, 12, 0)  # Wednesday 12 PM
        assert result == expected

    def test_calculate_business_hours_before_hours(self, tenant_settings):
        """Test calculation starting before business hours."""
        start_time = datetime(2024, 1, 15, 7, 0)  # Monday 7 AM (before 9 AM)
        minutes_to_add = 120  # 2 hours
        
        result = SLAService._calculate_business_hours_due_time(
            start_time, minutes_to_add, tenant_settings
        )
        
        expected = datetime(2024, 1, 15, 11, 0)  # Monday 11 AM
        assert result == expected