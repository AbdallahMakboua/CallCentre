"""Duplicate ticket detection using vector similarity."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.modules.ai.embeddings import get_embedding_service
from app.modules.ai.vector_store import get_vector_store
from app.modules.tickets.models import Ticket

logger = logging.getLogger(__name__)


class DuplicateDetectionConfig(BaseModel):
    """Configuration for duplicate detection."""
    
    similarity_threshold: float = Field(0.92, description="Minimum similarity score to flag as duplicate")
    lookback_days: int = Field(30, description="Days to look back for potential duplicates")
    max_candidates: int = Field(50, description="Maximum number of tickets to check")
    min_text_length: int = Field(10, description="Minimum text length to perform detection")


class PotentialDuplicate(BaseModel):
    """Potential duplicate ticket found by similarity search."""
    
    ticket_id: uuid.UUID = Field(..., description="ID of the potentially duplicate ticket")
    ticket_number: int = Field(..., description="Human-readable ticket number")
    title: str = Field(..., description="Title of the potentially duplicate ticket")
    description: str | None = Field(None, description="Description of the potentially duplicate ticket")
    similarity_score: float = Field(..., description="Cosine similarity score (0-1)")
    status: str = Field(..., description="Current status of the potentially duplicate ticket")
    created_at: datetime = Field(..., description="When the ticket was created")
    created_by: uuid.UUID = Field(..., description="User who created the ticket")
    
    class Config:
        from_attributes = True


class DuplicateDetectionResult(BaseModel):
    """Result of duplicate detection analysis."""
    
    is_potential_duplicate: bool = Field(..., description="Whether potential duplicates were found")
    duplicates: list[PotentialDuplicate] = Field(default_factory=list, description="List of potential duplicates")
    search_text: str = Field(..., description="Text used for similarity search")
    similarity_threshold: float = Field(..., description="Threshold used for detection")
    total_candidates_checked: int = Field(0, description="Total number of tickets checked")


class TicketDuplicateDetector:
    """Service for detecting duplicate tickets using vector similarity."""
    
    def __init__(self, config: DuplicateDetectionConfig | None = None) -> None:
        """Initialize the duplicate detector.
        
        Args:
            config: Configuration for duplicate detection
        """
        self.config = config or DuplicateDetectionConfig()
        self.embedding_service = get_embedding_service()
        self.vector_store = get_vector_store()
    
    async def detect_duplicates(
        self,
        tenant_id: uuid.UUID,
        title: str,
        description: str | None = None,
        exclude_ticket_id: uuid.UUID | None = None
    ) -> DuplicateDetectionResult:
        """Detect potential duplicate tickets for new ticket content.
        
        Args:
            tenant_id: Tenant UUID
            title: Ticket title
            description: Optional ticket description
            exclude_ticket_id: Optional ticket ID to exclude from search
            
        Returns:
            DuplicateDetectionResult with potential duplicates
        """
        # Combine title and description for search text
        search_text = self._prepare_search_text(title, description)
        
        # Check if text is long enough for meaningful comparison
        if len(search_text.strip()) < self.config.min_text_length:
            logger.info(f"Text too short for duplicate detection: {len(search_text)} chars")
            return DuplicateDetectionResult(
                is_potential_duplicate=False,
                duplicates=[],
                search_text=search_text,
                similarity_threshold=self.config.similarity_threshold,
                total_candidates_checked=0
            )
        
        try:
            # Generate embedding for the search text
            search_embedding_result = await self.embedding_service.generate_embedding(search_text)
            search_embedding = search_embedding_result.embedding
            
            # Get candidate tickets from database
            candidate_tickets = await self._get_candidate_tickets(tenant_id, exclude_ticket_id)
            
            if not candidate_tickets:
                return DuplicateDetectionResult(
                    is_potential_duplicate=False,
                    duplicates=[],
                    search_text=search_text,
                    similarity_threshold=self.config.similarity_threshold,
                    total_candidates_checked=0
                )
            
            # Generate embeddings for candidate tickets and compute similarities
            potential_duplicates = await self._find_similar_tickets(
                search_embedding,
                candidate_tickets
            )
            
            # Filter by similarity threshold
            filtered_duplicates = [
                dup for dup in potential_duplicates 
                if dup.similarity_score >= self.config.similarity_threshold
            ]
            
            # Sort by similarity score descending
            filtered_duplicates.sort(key=lambda x: x.similarity_score, reverse=True)
            
            return DuplicateDetectionResult(
                is_potential_duplicate=len(filtered_duplicates) > 0,
                duplicates=filtered_duplicates,
                search_text=search_text,
                similarity_threshold=self.config.similarity_threshold,
                total_candidates_checked=len(candidate_tickets)
            )
            
        except Exception as e:
            logger.error(f"Error in duplicate detection for tenant {tenant_id}: {e}")
            # Return empty result on error, don't block ticket creation
            return DuplicateDetectionResult(
                is_potential_duplicate=False,
                duplicates=[],
                search_text=search_text,
                similarity_threshold=self.config.similarity_threshold,
                total_candidates_checked=0
            )
    
    async def check_ticket_similarity(
        self,
        ticket1_id: uuid.UUID,
        ticket2_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> float:
        """Check similarity between two existing tickets.
        
        Args:
            ticket1_id: First ticket ID
            ticket2_id: Second ticket ID
            tenant_id: Tenant UUID
            
        Returns:
            Similarity score between 0 and 1
        """
        async with get_async_session() as session:
            # Get both tickets
            query = select(Ticket).where(
                and_(
                    Ticket.tenant_id == tenant_id,
                    Ticket.id.in_([ticket1_id, ticket2_id]),
                    Ticket.deleted_at.is_(None)
                )
            )
            result = await session.execute(query)
            tickets = result.scalars().all()
            
            if len(tickets) != 2:
                raise ValueError("Could not find both tickets")
            
            ticket1, ticket2 = tickets
            if str(ticket1.id) == str(ticket2_id):
                ticket1, ticket2 = ticket2, ticket1
            
            # Prepare search texts
            text1 = self._prepare_search_text(ticket1.title, ticket1.description)
            text2 = self._prepare_search_text(ticket2.title, ticket2.description)
            
            # Generate embeddings
            embeddings = await self.embedding_service.generate_embeddings([text1, text2])
            
            # Compute similarity
            similarity = await self.embedding_service.compute_similarity(
                embeddings[0].embedding,
                embeddings[1].embedding
            )
            
            return max(0.0, similarity)  # Ensure non-negative similarity
    
    def _prepare_search_text(self, title: str, description: str | None = None) -> str:
        """Prepare text for similarity search by combining title and description.
        
        Args:
            title: Ticket title
            description: Optional ticket description
            
        Returns:
            Combined text for embedding generation
        """
        search_parts = [title.strip()]
        
        if description and description.strip():
            search_parts.append(description.strip())
        
        return " ".join(search_parts)
    
    async def _get_candidate_tickets(
        self,
        tenant_id: uuid.UUID,
        exclude_ticket_id: uuid.UUID | None = None
    ) -> list[Ticket]:
        """Get candidate tickets for duplicate checking.
        
        Args:
            tenant_id: Tenant UUID
            exclude_ticket_id: Optional ticket ID to exclude
            
        Returns:
            List of candidate Ticket objects
        """
        async with get_async_session() as session:
            # Look back a certain number of days for potential duplicates
            cutoff_date = datetime.utcnow() - timedelta(days=self.config.lookback_days)
            
            query = (
                select(Ticket)
                .where(
                    and_(
                        Ticket.tenant_id == tenant_id,
                        Ticket.created_at >= cutoff_date,
                        Ticket.deleted_at.is_(None)
                    )
                )
                .order_by(desc(Ticket.created_at))
                .limit(self.config.max_candidates)
            )
            
            # Exclude specific ticket if provided
            if exclude_ticket_id:
                query = query.where(Ticket.id != exclude_ticket_id)
            
            result = await session.execute(query)
            return result.scalars().all()
    
    async def _find_similar_tickets(
        self,
        search_embedding: list[float],
        candidate_tickets: list[Ticket]
    ) -> list[PotentialDuplicate]:
        """Find similar tickets by computing embeddings and similarities.
        
        Args:
            search_embedding: Embedding vector for the search text
            candidate_tickets: List of candidate tickets to compare
            
        Returns:
            List of PotentialDuplicate objects with similarity scores
        """
        potential_duplicates = []
        
        # Prepare texts for all candidate tickets
        candidate_texts = []
        for ticket in candidate_tickets:
            candidate_text = self._prepare_search_text(ticket.title, ticket.description)
            candidate_texts.append(candidate_text)
        
        if not candidate_texts:
            return potential_duplicates
        
        # Generate embeddings for all candidate texts in batch
        try:
            candidate_embeddings = await self.embedding_service.generate_embeddings(candidate_texts)
            
            # Compute similarities
            for ticket, embedding_result in zip(candidate_tickets, candidate_embeddings):
                similarity = await self.embedding_service.compute_similarity(
                    search_embedding,
                    embedding_result.embedding
                )
                
                # Only include tickets with some similarity
                if similarity > 0.1:  # Very low threshold for initial filtering
                    potential_duplicates.append(PotentialDuplicate(
                        ticket_id=ticket.id,
                        ticket_number=ticket.ticket_number,
                        title=ticket.title,
                        description=ticket.description,
                        similarity_score=similarity,
                        status=ticket.status.value,
                        created_at=ticket.created_at,
                        created_by=ticket.requester_id
                    ))
                    
        except Exception as e:
            logger.error(f"Error computing similarities: {e}")
            # Return empty list on error
            return []
        
        return potential_duplicates
    
    async def get_ticket_duplicates_history(
        self,
        ticket_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> list[PotentialDuplicate]:
        """Get historical duplicate detection results for a ticket.
        
        Args:
            ticket_id: Ticket ID to get duplicates for
            tenant_id: Tenant UUID
            
        Returns:
            List of historical duplicate matches
        """
        async with get_async_session() as session:
            # Get the ticket
            query = select(Ticket).where(
                and_(
                    Ticket.id == ticket_id,
                    Ticket.tenant_id == tenant_id,
                    Ticket.deleted_at.is_(None)
                )
            )
            result = await session.execute(query)
            ticket = result.scalar_one_or_none()
            
            if not ticket:
                return []
            
            # Run duplicate detection for this ticket
            detection_result = await self.detect_duplicates(
                tenant_id=tenant_id,
                title=ticket.title,
                description=ticket.description,
                exclude_ticket_id=ticket_id
            )
            
            return detection_result.duplicates


class TicketEmbeddingManager:
    """Manager for ticket embeddings used in duplicate detection."""
    
    def __init__(self) -> None:
        """Initialize the ticket embedding manager."""
        self.embedding_service = get_embedding_service()
    
    async def generate_ticket_embedding(
        self,
        title: str,
        description: str | None = None
    ) -> list[float]:
        """Generate embedding for ticket content.
        
        Args:
            title: Ticket title
            description: Optional ticket description
            
        Returns:
            Embedding vector as list of floats
        """
        # Combine title and description
        text = title.strip()
        if description and description.strip():
            text += " " + description.strip()
        
        # Generate embedding
        embedding_result = await self.embedding_service.generate_embedding(text)
        return embedding_result.embedding
    
    async def update_ticket_embedding(
        self,
        ticket_id: uuid.UUID,
        tenant_id: uuid.UUID,
        title: str,
        description: str | None = None
    ) -> None:
        """Update stored embedding for a ticket.
        
        Args:
            ticket_id: Ticket UUID
            tenant_id: Tenant UUID
            title: Updated ticket title
            description: Updated ticket description
        """
        # For now, we generate embeddings on-demand during duplicate detection
        # In the future, we could store ticket embeddings in the database
        # similar to how KB article embeddings are stored
        pass


# Global instances
_duplicate_detector: TicketDuplicateDetector | None = None
_embedding_manager: TicketEmbeddingManager | None = None


def get_duplicate_detector() -> TicketDuplicateDetector:
    """Get singleton duplicate detector instance."""
    global _duplicate_detector
    if _duplicate_detector is None:
        _duplicate_detector = TicketDuplicateDetector()
    return _duplicate_detector


def get_ticket_embedding_manager() -> TicketEmbeddingManager:
    """Get singleton ticket embedding manager instance."""
    global _embedding_manager
    if _embedding_manager is None:
        _embedding_manager = TicketEmbeddingManager()
    return _embedding_manager