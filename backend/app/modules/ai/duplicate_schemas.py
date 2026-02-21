"""Pydantic schemas for duplicate detection functionality."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# Request schemas
class DuplicateDetectionRequest(BaseModel):
    """Request to detect duplicate tickets."""
    
    title: str = Field(..., min_length=1, max_length=500, description="Ticket title")
    description: str | None = Field(None, max_length=5000, description="Ticket description")
    exclude_ticket_id: uuid.UUID | None = Field(None, description="Ticket ID to exclude from search")


class TicketSimilarityRequest(BaseModel):
    """Request to check similarity between two tickets."""
    
    ticket1_id: uuid.UUID = Field(..., description="First ticket ID")
    ticket2_id: uuid.UUID = Field(..., description="Second ticket ID")


# Response schemas  
class PotentialDuplicateResponse(BaseModel):
    """Response schema for potential duplicate tickets."""
    
    ticket_id: uuid.UUID = Field(..., description="ID of the potentially duplicate ticket")
    ticket_number: int = Field(..., description="Human-readable ticket number")
    title: str = Field(..., description="Title of the potentially duplicate ticket")
    description: str | None = Field(None, description="Description of the potentially duplicate ticket")
    similarity_score: float = Field(..., description="Cosine similarity score (0-1)", ge=0.0, le=1.0)
    status: str = Field(..., description="Current status of the potentially duplicate ticket")
    created_at: datetime = Field(..., description="When the ticket was created")
    created_by: uuid.UUID = Field(..., description="User who created the ticket")
    
    class Config:
        from_attributes = True


class DuplicateDetectionResponse(BaseModel):
    """Response schema for duplicate detection results."""
    
    is_potential_duplicate: bool = Field(..., description="Whether potential duplicates were found")
    duplicates: list[PotentialDuplicateResponse] = Field(
        default_factory=list, 
        description="List of potential duplicates"
    )
    search_text: str = Field(..., description="Text used for similarity search")
    similarity_threshold: float = Field(..., description="Threshold used for detection", ge=0.0, le=1.0)
    total_candidates_checked: int = Field(..., description="Total number of tickets checked", ge=0)


class TicketSimilarityResponse(BaseModel):
    """Response schema for ticket similarity check."""
    
    ticket1_id: uuid.UUID = Field(..., description="First ticket ID")
    ticket2_id: uuid.UUID = Field(..., description="Second ticket ID")
    similarity_score: float = Field(..., description="Cosine similarity score (0-1)", ge=0.0, le=1.0)
    is_similar: bool = Field(..., description="Whether tickets are considered similar")
    threshold_used: float = Field(..., description="Threshold used for similarity", ge=0.0, le=1.0)


# Configuration schemas
class DuplicateDetectionConfigResponse(BaseModel):
    """Response schema for duplicate detection configuration."""
    
    similarity_threshold: float = Field(..., description="Minimum similarity score to flag as duplicate")
    lookback_days: int = Field(..., description="Days to look back for potential duplicates")
    max_candidates: int = Field(..., description="Maximum number of tickets to check")
    min_text_length: int = Field(..., description="Minimum text length to perform detection")