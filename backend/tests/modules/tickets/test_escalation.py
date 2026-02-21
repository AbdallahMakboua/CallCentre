"""Integration tests for escalation queue management."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.modules.tickets.escalation import (
    AgentAssignmentStrategy,
    AgentWorkload,
    EscalationAssignment,
    EscalationQueueConfig,
    EscalationQueueManager,
    QueuedEscalation,
)
from app.modules.tickets.models import Ticket, TicketPriority
from app.modules.ai.models import AIEscalation
from app.modules.auth.models import User


@pytest.fixture
def test_tenant_id():
    """Fixture for test tenant ID."""
    return uuid.uuid4()


@pytest.fixture
def test_agent():
    """Fixture for test agent."""
    return User(
        id=uuid.uuid4(),
        email="agent@example.com",
        full_name="Test Agent",
        is_agent=True,
    )


@pytest.fixture
def test_ticket(test_tenant_id):
    """Fixture for test ticket."""
    return Ticket(
        id=uuid.uuid4(),
        tenant_id=test_tenant_id,
        title="Test Ticket",
        description="Test description",
        status="open",
        priority=TicketPriority.MEDIUM,
        created_at=datetime.utcnow(),
        created_by=uuid.uuid4(),
    )


@pytest.fixture
def test_escalation(test_tenant_id, test_ticket):
    """Fixture for test escalation."""
    return AIEscalation(
        id=uuid.uuid4(),
        tenant_id=test_tenant_id,
        ticket_id=test_ticket.id,
        conversation_id=uuid.uuid4(),
        reason="Test escalation",
        priority=test_ticket.priority,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def queue_manager():
    """Fixture for escalation queue manager."""
    return EscalationQueueManager()


class TestEscalationQueueConfig:
    """Tests for EscalationQueueConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = EscalationQueueConfig()
        assert config.assignment_strategy == AgentAssignmentStrategy.ROUND_ROBIN
        assert config.max_queue_age_hours == 24
        assert config.priority_boost_hours == 4
        assert config.max_assignments_per_agent == 10
        assert not config.enable_skill_matching

    def test_validation(self):
        """Test configuration validation."""
        with pytest.raises(ValidationError):
            EscalationQueueConfig(max_queue_age_hours=-1)

        with pytest.raises(ValidationError):
            EscalationQueueConfig(max_assignments_per_agent=0)


class TestEscalationQueueManager:
    """Integration tests for EscalationQueueManager."""

    async def test_get_queue_status_empty(self, queue_manager, test_tenant_id, mock_session):
        """Test queue status with empty queue."""
        with patch("app.modules.tickets.escalation.get_async_session", return_value=mock_session):
            mock_session.execute.return_value.scalar.return_value = 0
            status = await queue_manager.get_queue_status(test_tenant_id)
            
            assert status["total_in_queue"] == 0
            assert status["assigned_pending"] == 0
            assert status["average_wait_minutes"] == 0
            assert status["oldest_queue_age_minutes"] == 0
            assert status["queue_health"] == "healthy"

    async def test_get_escalation_queue(self, queue_manager, test_tenant_id, test_escalation, test_ticket, mock_session):
        """Test retrieving escalations from queue."""
        with patch("app.modules.tickets.escalation.get_async_session", return_value=mock_session):
            mock_session.execute.return_value.scalars.return_value.all.return_value = [(test_escalation, test_ticket)]
            queue = await queue_manager.get_escalation_queue(test_tenant_id)
            
            assert len(queue) == 1
            assert isinstance(queue[0], QueuedEscalation)
            assert queue[0].ticket_id == test_ticket.id
            assert queue[0].ticket_title == test_ticket.title

    async def test_assign_next_escalation_round_robin(self, queue_manager, test_tenant_id, test_agent, test_escalation, mock_session):
        """Test round-robin agent assignment."""
        with patch("app.modules.tickets.escalation.get_async_session", return_value=mock_session):
            # Mock available agents
            mock_session.execute.return_value.scalars.return_value.all.return_value = [test_agent]
            
            # Mock escalation to assign
            mock_session.execute.return_value.scalar_one_or_none.return_value = test_escalation
            
            assignment = await queue_manager.assign_next_escalation(test_tenant_id)
            
            assert assignment is not None
            assert isinstance(assignment, EscalationAssignment)
            assert assignment.assigned_agent_id == test_agent.id
            assert assignment.assignment_reason == "round_robin"

    async def test_boost_stale_escalations(self, queue_manager, test_tenant_id, test_escalation, mock_session):
        """Test priority boosting for stale escalations."""
        # Create an old escalation
        old_escalation = AIEscalation(
            id=uuid.uuid4(),
            tenant_id=test_tenant_id,
            ticket_id=uuid.uuid4(),
            conversation_id=uuid.uuid4(),
            reason="Old escalation",
            priority=TicketPriority.MEDIUM,
            created_at=datetime.utcnow() - timedelta(hours=5)
        )
        
        with patch("app.modules.tickets.escalation.get_async_session", return_value=mock_session):
            # Mock finding stale escalations
            mock_session.execute.return_value.scalars.return_value.all.return_value = [old_escalation]
            
            # Mock update result
            mock_session.execute.return_value.rowcount = 1
            
            result = await queue_manager.boost_stale_escalations(test_tenant_id)
            
            assert result["boosted_count"] == 1
            assert result["max_priority_boosted"] == "high"

    async def test_get_agent_workloads(self, queue_manager, test_tenant_id, test_agent, mock_session):
        """Test agent workload calculation."""
        with patch("app.modules.tickets.escalation.get_async_session", return_value=mock_session):
            # Mock agent workload data
            mock_session.execute.return_value.all.return_value = [
                (test_agent, 3, 2, datetime.utcnow() - timedelta(minutes=30))
            ]
            
            workloads = await queue_manager.get_agent_workloads(test_tenant_id)
            
            assert len(workloads) == 1
            assert isinstance(workloads[0], AgentWorkload)
            assert workloads[0].agent_id == test_agent.id
            assert workloads[0].total_workload == 5  # 3 tickets + 2 escalations


class TestQueuedEscalation:
    """Tests for QueuedEscalation model."""

    def test_from_orm(self, test_escalation, test_ticket):
        """Test creating from ORM models."""
        queued = QueuedEscalation.from_orm(
            {
                "escalation": test_escalation,
                "ticket": test_ticket,
                "queue_position": 1,
                "estimated_wait_minutes": 15
            }
        )
        assert queued.escalation_id == test_escalation.id
        assert queued.ticket_id == test_ticket.id
        assert queued.ticket_title == test_ticket.title
        assert queued.queue_position == 1