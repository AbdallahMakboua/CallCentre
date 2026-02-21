"""Pydantic schemas for Knowledge Base module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, computed_field

from app.modules.kb.models import KBArticleStatus

T = TypeVar("T")


# ── User schemas ─────────────────────────────────────────────────────────────

class AuthorBrief(BaseModel):
    """Brief user information for KB article authors."""
    
    id: uuid.UUID
    email: str
    first_name: str
    last_name: str

    @computed_field
    @property
    def full_name(self) -> str:
        """Compute full name from first and last name."""
        return f"{self.first_name} {self.last_name}"

    model_config = {"from_attributes": True}


# ── Category schemas ─────────────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    """Schema for creating a new KB category."""
    
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=255, pattern=r"^[a-z0-9-]+$")
    description: str | None = None
    parent_id: uuid.UUID | None = None
    sort_order: int = 0


class CategoryUpdate(BaseModel):
    """Schema for updating a KB category."""
    
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    parent_id: uuid.UUID | None = None
    sort_order: int | None = None


class CategoryResponse(BaseModel):
    """Schema for KB category responses."""
    
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    parent_id: uuid.UUID | None
    sort_order: int
    article_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CategoryTree(BaseModel):
    """Schema for hierarchical category tree."""
    
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    sort_order: int
    article_count: int = 0
    children: list[CategoryTree] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# ── Article schemas ──────────────────────────────────────────────────────────

class ArticleCreate(BaseModel):
    """Schema for creating a new KB article."""
    
    category_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=500)
    slug: str = Field(min_length=1, max_length=500, pattern=r"^[a-z0-9-]+$")
    content: str = Field(min_length=1)
    status: KBArticleStatus = KBArticleStatus.draft
    tags: list[str] = Field(default_factory=list)


class ArticleUpdate(BaseModel):
    """Schema for updating a KB article."""
    
    category_id: uuid.UUID | None = None
    title: str | None = Field(None, min_length=1, max_length=500)
    content: str | None = Field(None, min_length=1)
    status: KBArticleStatus | None = None
    tags: list[str] | None = None
    change_summary: str | None = Field(None, max_length=500)


class ArticleResponse(BaseModel):
    """Schema for KB article responses."""
    
    id: uuid.UUID
    category_id: uuid.UUID | None
    title: str
    slug: str
    content: str
    content_html: str | None
    status: KBArticleStatus
    tags: list[str]
    view_count: int
    helpful_count: int
    not_helpful_count: int
    version: int
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    author: AuthorBrief
    category: CategoryResponse | None = None

    @computed_field
    @property
    def helpfulness_score(self) -> float:
        """Calculate helpfulness score (0-1)."""
        total_votes = self.helpful_count + self.not_helpful_count
        if total_votes == 0:
            return 0.0
        return self.helpful_count / total_votes

    model_config = {"from_attributes": True}


class ArticleBrief(BaseModel):
    """Brief article information for search results."""
    
    id: uuid.UUID
    title: str
    slug: str
    content_excerpt: str = ""
    status: KBArticleStatus
    view_count: int
    helpful_count: int
    not_helpful_count: int
    published_at: datetime | None
    author: AuthorBrief
    category: CategoryResponse | None = None

    @computed_field
    @property
    def helpfulness_score(self) -> float:
        """Calculate helpfulness score (0-1)."""
        total_votes = self.helpful_count + self.not_helpful_count
        if total_votes == 0:
            return 0.0
        return self.helpful_count / total_votes

    model_config = {"from_attributes": True}


class ArticleVersionResponse(BaseModel):
    """Schema for article version history."""
    
    id: uuid.UUID
    version: int
    title: str
    content: str
    change_summary: str | None
    created_at: datetime
    changed_by: AuthorBrief

    model_config = {"from_attributes": True}


# ── Search schemas ───────────────────────────────────────────────────────────

class SearchResult(BaseModel):
    """Schema for KB search results with relevance score."""
    
    article: ArticleBrief
    relevance_score: float = Field(ge=0.0, le=1.0)
    matched_chunks: list[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    """Schema for KB search requests."""
    
    query: str = Field(min_length=1, max_length=500)
    category_id: uuid.UUID | None = None
    status: KBArticleStatus | None = KBArticleStatus.published
    limit: int = Field(10, ge=1, le=50)
    min_relevance: float = Field(0.5, ge=0.0, le=1.0)
    use_vector_search: bool = True


class SearchResponse(BaseModel):
    """Schema for KB search responses."""
    
    query: str
    results: list[SearchResult]
    total_found: int
    search_time_ms: int
    used_vector_search: bool


# ── Feedback schemas ─────────────────────────────────────────────────────────

class ArticleFeedback(BaseModel):
    """Schema for article helpfulness feedback."""
    
    helpful: bool


# ── Pagination schemas ───────────────────────────────────────────────────────

class CursorPage(BaseModel, Generic[T]):
    """Generic cursor-based pagination response."""
    
    data: list[T]
    total: int
    next_cursor: str | None
    has_more: bool


ArticleListResponse = CursorPage[ArticleResponse]
CategoryListResponse = CursorPage[CategoryResponse]


# ── Filter schemas ───────────────────────────────────────────────────────────

class ArticleFilters(BaseModel):
    """Schema for article filtering and pagination."""
    
    category_id: uuid.UUID | None = None
    status: KBArticleStatus | None = None
    author_id: uuid.UUID | None = None
    search: str | None = Field(None, description="Full-text search in title and content")
    tags: list[str] = Field(default_factory=list, description="Filter by tags (AND logic)")
    cursor: str | None = Field(None, description="Cursor for pagination")
    limit: int = Field(25, ge=1, le=100, description="Page size (max 100)")


class CategoryFilters(BaseModel):
    """Schema for category filtering and pagination."""
    
    parent_id: uuid.UUID | None = None
    search: str | None = Field(None, description="Search in name and description")
    cursor: str | None = Field(None, description="Cursor for pagination")
    limit: int = Field(25, ge=1, le=100, description="Page size (max 100)")


# ── Upload schemas ───────────────────────────────────────────────────────────

class DocumentUploadResponse(BaseModel):
    """Schema for document upload responses."""
    
    message: str
    articles_created: int
    processing_time_ms: int
