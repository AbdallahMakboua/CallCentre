"""API routes for Knowledge Base module."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.models import User, UserRole
from app.modules.auth.permissions import (
    require_admin,
    require_agent_or_admin,
    require_any_authenticated,
)
from app.modules.kb.exceptions import ArticleNotPublished
from app.modules.kb.schemas import (
    ArticleCreate,
    ArticleFeedback,
    ArticleFilters,
    ArticleListResponse,
    ArticleResponse,
    ArticleUpdate,
    ArticleVersionResponse,
    CategoryCreate,
    CategoryFilters,
    CategoryListResponse,
    CategoryResponse,
    CategoryTree,
    CategoryUpdate,
    DocumentUploadResponse,
    SearchRequest,
    SearchResponse,
)
from app.modules.kb.service import KBService

router = APIRouter(prefix="/kb", tags=["knowledge-base"])


# ── Category Endpoints ───────────────────────────────────────────────────────

@router.post("/categories", status_code=status.HTTP_201_CREATED, response_model=CategoryResponse)
async def create_category(
    data: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> CategoryResponse:
    """Create a new KB category (agents/admins only)."""
    service = KBService()
    category = await service.create_category(db, tenant_id, data, current_user.id)
    return CategoryResponse.model_validate(category)


@router.get("/categories", response_model=CategoryListResponse)
async def list_categories(
    parent_id: uuid.UUID | None = None,
    search: str | None = None,
    cursor: str | None = None,
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> CategoryListResponse:
    """List KB categories with filtering and pagination."""
    filters = CategoryFilters(
        parent_id=parent_id,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    
    service = KBService()
    return await service.list_categories(db, tenant_id, filters)


@router.get("/categories/tree", response_model=list[CategoryTree])
async def get_category_tree(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> list[CategoryTree]:
    """Get hierarchical category tree."""
    service = KBService()
    return await service.get_category_tree(db, tenant_id)


@router.get("/categories/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> CategoryResponse:
    """Get category by ID."""
    service = KBService()
    category = await service.get_category(db, tenant_id, category_id)
    return CategoryResponse.model_validate(category)


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: uuid.UUID,
    data: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> CategoryResponse:
    """Update category (agents/admins only)."""
    service = KBService()
    category = await service.update_category(db, tenant_id, category_id, data, current_user.id)
    return CategoryResponse.model_validate(category)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> None:
    """Delete category (agents/admins only)."""
    service = KBService()
    await service.delete_category(db, tenant_id, category_id, current_user.id)


# ── Article Endpoints ─────────────────────────────────────────────────────────

@router.post("/articles", status_code=status.HTTP_201_CREATED, response_model=ArticleResponse)
async def create_article(
    data: ArticleCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> ArticleResponse:
    """Create a new KB article (agents/admins only)."""
    service = KBService()
    article = await service.create_article(db, tenant_id, data, current_user.id)
    return ArticleResponse.model_validate(article)


@router.get("/articles", response_model=ArticleListResponse)
async def list_articles(
    category_id: uuid.UUID | None = None,
    status_filter: str | None = Query(None, alias="status"),
    author_id: uuid.UUID | None = None,
    search: str | None = None,
    tags: list[str] = Query(default=[]),
    cursor: str | None = None,
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> ArticleListResponse:
    """List KB articles with filtering and pagination."""
    filters = ArticleFilters(
        category_id=category_id,
        status=status_filter,
        author_id=author_id,
        search=search,
        tags=tags,
        cursor=cursor,
        limit=limit,
    )
    
    service = KBService()
    return await service.list_articles(db, tenant_id, filters, current_user.role)


@router.get("/articles/{article_id}", response_model=ArticleResponse)
async def get_article(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> ArticleResponse:
    """Get article by ID."""
    service = KBService()
    article = await service.get_article(
        db, tenant_id, article_id, current_user.role, increment_views=True
    )
    return ArticleResponse.model_validate(article)


@router.get("/articles/slug/{slug}", response_model=ArticleResponse)
async def get_article_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> ArticleResponse:
    """Get article by slug."""
    service = KBService()
    article = await service.get_article_by_slug(
        db, tenant_id, slug, current_user.role, increment_views=True
    )
    return ArticleResponse.model_validate(article)


@router.patch("/articles/{article_id}", response_model=ArticleResponse)
async def update_article(
    article_id: uuid.UUID,
    data: ArticleUpdate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> ArticleResponse:
    """Update article (agents/admins only)."""
    service = KBService()
    article = await service.update_article(db, tenant_id, article_id, data, current_user.id)
    return ArticleResponse.model_validate(article)


@router.delete("/articles/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_article(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> None:
    """Delete article (agents/admins only)."""
    service = KBService()
    await service.delete_article(db, tenant_id, article_id, current_user.id)


@router.post("/articles/{article_id}/feedback", response_model=ArticleResponse)
async def submit_article_feedback(
    article_id: uuid.UUID,
    feedback: ArticleFeedback,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> ArticleResponse:
    """Submit helpfulness feedback for article."""
    service = KBService()
    
    # Ensure user can access article (published articles only for customers)
    await service.get_article(db, tenant_id, article_id, current_user.role)
    
    article = await service.submit_article_feedback(
        db, tenant_id, article_id, feedback, current_user.id
    )
    return ArticleResponse.model_validate(article)


@router.get("/articles/{article_id}/versions", response_model=list[ArticleVersionResponse])
async def get_article_versions(
    article_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> list[ArticleVersionResponse]:
    """Get article version history (agents/admins only)."""
    service = KBService()
    article = await service.get_article(db, tenant_id, article_id)
    
    return [
        ArticleVersionResponse.model_validate(version) 
        for version in article.versions
    ]


# ── Search Endpoints ──────────────────────────────────────────────────────────

@router.post("/search", response_model=SearchResponse)
async def search_articles(
    request: SearchRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> SearchResponse:
    """Search KB articles with vector or full-text search."""
    service = KBService()
    return await service.search_articles(db, tenant_id, request, current_user.role)


# ── Upload Endpoints ──────────────────────────────────────────────────────────

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: Annotated[UploadFile, File(description="Document file to upload and process")],
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> DocumentUploadResponse:
    """Upload and process document into KB articles (agents/admins only)."""
    if not file.filename:
        raise ValueError("Filename is required")
        
    # Read file content
    content = await file.read()
    
    service = KBService()
    return await service.upload_document(
        db, tenant_id, content, file.filename, current_user.id
    )


# ── Public Endpoints (no auth required) ──────────────────────────────────────

@router.get("/public/articles", response_model=ArticleListResponse)
async def list_public_articles(
    category_id: uuid.UUID | None = None,
    search: str | None = None,
    tags: list[str] = Query(default=[]),
    cursor: str | None = None,
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
) -> ArticleListResponse:
    """List published KB articles (public access)."""
    from app.modules.kb.models import KBArticleStatus
    
    filters = ArticleFilters(
        category_id=category_id,
        status=KBArticleStatus.published,
        search=search,
        tags=tags,
        cursor=cursor,
        limit=limit,
    )
    
    service = KBService()
    return await service.list_articles(db, tenant_id, filters, UserRole.customer)


@router.get("/public/articles/slug/{slug}", response_model=ArticleResponse)
async def get_public_article_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
) -> ArticleResponse:
    """Get published article by slug (public access)."""
    service = KBService()
    article = await service.get_article_by_slug(
        db, tenant_id, slug, UserRole.customer, increment_views=True
    )
    return ArticleResponse.model_validate(article)


@router.get("/public/categories/tree", response_model=list[CategoryTree])
async def get_public_category_tree(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
) -> list[CategoryTree]:
    """Get category tree (public access)."""
    service = KBService()
    return await service.get_category_tree(db, tenant_id)


@router.post("/public/search", response_model=SearchResponse)
async def search_public_articles(
    request: SearchRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
) -> SearchResponse:
    """Search published articles (public access)."""
    from app.modules.kb.models import KBArticleStatus
    
    # Force published status for public search
    request.status = KBArticleStatus.published
    
    service = KBService()
    return await service.search_articles(db, tenant_id, request, UserRole.customer)
