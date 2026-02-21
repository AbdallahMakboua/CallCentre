"""Unit tests for duplicate ticket detection."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from app.modules.ai.duplicates import (
    DuplicateDetectionConfig,
    DuplicateDetectionResult,
    PotentialDuplicate,
    TicketDuplicateDetector,
)
from app.modules.ai.embeddings import EmbeddingResult
from app.modules.tickets.models import Ticket


@pytest.fixture
def mock_embedding_service():
    """Fixture for mock embedding service."""
    mock = AsyncMock()
    mock.generate_embedding.return_value = EmbeddingResult(
        embedding=[0.1, 0.2, 0.3],
        text="test",
        model="all-MiniLM-L6-v2",
        model_version="1.0",
    )
    mock.generate_embeddings.return_value = [
        EmbeddingResult(
            embedding=[0.1, 0.2, 0.3],
            text="test1",
            model="all-MiniLM-L6-v2",
            model_version="1.0",
        ),
        EmbeddingResult(
            embedding=[0.15, 0.25, 0.35],
            text="test2",
            model="all-MiniLM-L6-v2",
            model_version="1.0",
        ),
    ]
    mock.compute_similarity.return_value = 0.95
    return mock


@pytest.fixture
def mock_vector_store():
    """Fixture for mock vector store."""
    mock = AsyncMock()
    return mock


@pytest.fixture
def mock_session():
    """Fixture for mock database session."""
    mock = AsyncMock()
    return mock


@pytest.fixture
def test_ticket():
    """Fixture for test ticket."""
    return Ticket(
        id=uuid.uuid4(),
        title="Test Ticket",
        description="Test description",
        status="open",
        created_at=datetime.utcnow(),
        created_by=uuid.uuid4(),
    )


@pytest.fixture
def detector(mock_embedding_service, mock_vector_store):
    """Fixture for ticket duplicate detector with mock services."""
    with patch("app.modules.ai.duplicates.get_embedding_service", return_value=mock_embedding_service), patch(
        "app.modules.ai.duplicates.get_vector_store", return_value=mock_vector_store
    ):
        return TicketDuplicateDetector()


class TestDuplicateDetectionConfig:
    """Tests for DuplicateDetectionConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = DuplicateDetectionConfig()
        assert config.similarity_threshold == 0.92
        assert config.lookback_days == 30
        assert config.max_candidates == 50
        assert config.min_text_length == 10

    def test_validation(self):
        """Test configuration validation."""
        with pytest.raises(ValidationError):
            DuplicateDetectionConfig(similarity_threshold=1.1)

        with pytest.raises(ValidationError):
            DuplicateDetectionConfig(lookback_days=-1)


class TestTicketDuplicateDetector:
    """Tests for TicketDuplicateDetector."""

    async def test_detect_duplicates_short_text(self, detector):
        """Test that short text returns no duplicates."""
        result = await detector.detect_duplicates(
            tenant_id=uuid.uuid4(), title="short", description=""
        )
        assert not result.is_potential_duplicate
        assert len(result.duplicates) == 0
        assert result.total_candidates_checked == 0

    async def test_detect_duplicates_no_candidates(self, detector, mock_session):
        """Test when no candidate tickets are found."""
        with patch("app.modules.ai.duplicates.get_async_session", return_value=mock_session):
            mock_session.execute.return_value.scalars.return_value.all.return_value = []
            result = await detector.detect_duplicates(
                tenant_id=uuid.uuid4(), title="Test", description="Long enough text"
            )
            assert not result.is_potential_duplicate
            assert len(result.duplicates) == 0
            assert result.total_candidates_checked == 0

    async def test_detect_duplicates_with_matches(self, detector, mock_session, test_ticket):
        """Test when potential duplicates are found."""
        with patch("app.modules.ai.duplicates.get_async_session", return_value=mock_session):
            mock_session.execute.return_value.scalars.return_value.all.return_value = [test_ticket]
            result = await detector.detect_duplicates(
                tenant_id=uuid.uuid4(), title="Test", description="Long enough text"
            )
            assert result.is_potential_duplicate
            assert len(result.duplicates) == 1
            assert result.total_candidates_checked == 1
            assert result.duplicates[0].similarity_score >= detector.config.similarity_threshold

    async def test_check_ticket_similarity(self, detector, mock_session, test_ticket):
        """Test similarity comparison between two tickets."""
        ticket2 = Ticket(
            id=uuid.uuid4(),
            title="Test Ticket 2",
            description="Test description 2",
            status="open",
            created_at=datetime.utcnow(),
            created_by=uuid.uuid4(),
        )
        
        with patch("app.modules.ai.duplicates.get_async_session", return_value=mock_session):
            mock_session.execute.return_value.scalars.return_value.all.return_value = [test_ticket, ticket2]
            similarity = await detector.check_ticket_similarity(
                ticket1_id=test_ticket.id,
                ticket2_id=ticket2.id,
                tenant_id=uuid.uuid4()
            )
            assert 0 <= similarity <= 1

    async def test_error_handling(self, detector, mock_embedding_service):
        """Test that errors are caught and handled gracefully."""
        mock_embedding_service.generate_embedding.side_effect = Exception("Test error")
        result = await detector.detect_duplicates(
            tenant_id=uuid.uuid4(), title="Test", description="Long enough text"
        )
        assert not result.is_potential_duplicate
        assert len(result.duplicates) == 0
        assert result.total_candidates_checked == 0


class TestPotentialDuplicate:
    """Tests for PotentialDuplicate model."""

    def test_from_orm(self, test_ticket):
        """Test creating from ORM model."""
        duplicate = PotentialDuplicate.from_orm(
            {
                "ticket": test_ticket,
                "similarity_score": 0.95
            }
        )
        assert duplicate.ticket_id == test_ticket.id
        assert duplicate.title == test_ticket.title
        assert duplicate.similarity_score == 0.95