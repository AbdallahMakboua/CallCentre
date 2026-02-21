"""Service layer for Knowledge Base module."""
from __future__ import annotations

import base64
import json
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import markdown
from fastapi import HTTPException, status
from sqlalchemy import func, select, text, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.modules.auth.models import User, UserRole
from app.modules.kb.exceptions import (
    ArticleNotFound,
    ArticleNotPublished,
    ArticleSlugExists,
    CategoryCircularReference,
    CategoryHasChildren,
    CategoryNotFound,
    CategorySlugExists,
    DocumentProcessingFailed,
    EmbeddingGenerationFailed,
    InvalidSearchQuery,
    VectorSearchUnavailable,
)
from app.modules.kb.models import (
    KBArticle,
    KBArticleStatus,
    KBArticleVersion,
    KBCategory,
    KBEmbedding,
)
from app.modules.kb.schemas import (
    ArticleCreate,
    ArticleFilters,
    ArticleFeedback,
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
    SearchResult,
)


class KBService:
    """Service layer for Knowledge Base operations."""

    # ── Category Operations ──────────────────────────────────────────────────

    async def create_category(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        data: CategoryCreate,
        author_id: uuid.UUID,
    ) -> KBCategory:
        """Create a new KB category."""
        # Check for duplicate slug
        result = await db.execute(
            select(KBCategory).where(
                KBCategory.tenant_id == tenant_id,
                KBCategory.slug == data.slug,
                KBCategory.deleted_at.is_(None),
            )
        )
        if result.scalar_one_or_none():
            raise CategorySlugExists(data.slug)

        # Validate parent if provided
        if data.parent_id:
            parent = await self.get_category(db, tenant_id, data.parent_id)
            # Check for circular reference
            if await self._would_create_circular_reference(db, data.parent_id, None):
                raise CategoryCircularReference(str(data.parent_id), str(data.parent_id))

        category = KBCategory(
            tenant_id=tenant_id,
            name=data.name,
            slug=data.slug,
            description=data.description,
            parent_id=data.parent_id,
            sort_order=data.sort_order,
        )

        db.add(category)
        await db.commit()
        await db.refresh(category)

        return category

    async def get_category(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        category_id: uuid.UUID,
    ) -> KBCategory:
        """Get category by ID."""
        result = await db.execute(
            select(KBCategory).where(
                KBCategory.id == category_id,
                KBCategory.tenant_id == tenant_id,
                KBCategory.deleted_at.is_(None),
            )
        )
        category = result.scalar_one_or_none()

        if not category:
            raise CategoryNotFound(str(category_id))

        return category

    async def list_categories(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        filters: CategoryFilters,
    ) -> CategoryListResponse:
        """List categories with filtering and pagination."""
        query = select(KBCategory).where(
            KBCategory.tenant_id == tenant_id,
            KBCategory.deleted_at.is_(None),
        )

        # Apply filters
        if filters.parent_id is not None:
            query = query.where(KBCategory.parent_id == filters.parent_id)
        
        if filters.search:
            search_query = filters.search.replace(" ", " & ")
            query = query.where(
                text(
                    "to_tsvector('english', name || ' ' || COALESCE(description, '')) "
                    "@@ to_tsquery('english', :search)"
                ).bindparam(search=search_query)
            )

        # Cursor pagination
        if filters.cursor:
            try:
                cursor_data = json.loads(base64.b64decode(filters.cursor).decode())
                cursor_sort_order = cursor_data["sort_order"]
                cursor_id = uuid.UUID(cursor_data["id"])
                query = query.where(
                    (KBCategory.sort_order > cursor_sort_order)
                    | (
                        (KBCategory.sort_order == cursor_sort_order)
                        & (KBCategory.id > cursor_id)
                    )
                )
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid cursor format",
                )

        # Order and limit
        query = query.order_by(KBCategory.sort_order.asc(), KBCategory.id.asc()).limit(
            filters.limit + 1
        )

        result = await db.execute(query)
        categories = list(result.scalars())

        # Determine if there are more results
        has_more = len(categories) > filters.limit
        if has_more:
            categories = categories[:-1]

        # Generate next cursor
        next_cursor = None
        if has_more and categories:
            last_category = categories[-1]
            cursor_data = {
                "sort_order": last_category.sort_order,
                "id": str(last_category.id),
            }
            next_cursor = base64.b64encode(
                json.dumps(cursor_data).encode()
            ).decode()

        # Get total count
        count_query = select(func.count(KBCategory.id)).where(
            KBCategory.tenant_id == tenant_id,
            KBCategory.deleted_at.is_(None),
        )
        if filters.parent_id is not None:
            count_query = count_query.where(KBCategory.parent_id == filters.parent_id)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        return CategoryListResponse(
            data=categories, total=total, next_cursor=next_cursor, has_more=has_more
        )

    async def get_category_tree(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
    ) -> list[CategoryTree]:
        """Get hierarchical category tree."""
        # Get all categories
        result = await db.execute(
            select(KBCategory)
            .where(
                KBCategory.tenant_id == tenant_id,
                KBCategory.deleted_at.is_(None),
            )
            .order_by(KBCategory.sort_order.asc())
        )
        categories = list(result.scalars())

        # Build tree structure
        category_map = {cat.id: cat for cat in categories}
        roots = []

        for category in categories:
            category_node = CategoryTree.model_validate(category)
            
            if category.parent_id is None:
                roots.append(category_node)
            else:
                parent = category_map.get(category.parent_id)
                if parent:
                    # Find parent node in tree
                    parent_node = self._find_category_node(roots, parent.id)
                    if parent_node:
                        parent_node.children.append(category_node)

        return roots

    async def update_category(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        category_id: uuid.UUID,
        data: CategoryUpdate,
        author_id: uuid.UUID,
    ) -> KBCategory:
        """Update category."""
        category = await self.get_category(db, tenant_id, category_id)

        # Check for duplicate slug if changing
        if data.name is not None:
            # Generate slug from name if not provided
            new_slug = data.name.lower().replace(" ", "-").replace("_", "-")
            result = await db.execute(
                select(KBCategory).where(
                    KBCategory.tenant_id == tenant_id,
                    KBCategory.slug == new_slug,
                    KBCategory.id != category_id,
                    KBCategory.deleted_at.is_(None),
                )
            )
            if result.scalar_one_or_none():
                raise CategorySlugExists(new_slug)
            category.slug = new_slug

        # Validate parent change
        if data.parent_id is not None and data.parent_id != category.parent_id:
            if data.parent_id:
                await self.get_category(db, tenant_id, data.parent_id)
                if await self._would_create_circular_reference(db, data.parent_id, category_id):
                    raise CategoryCircularReference(str(category_id), str(data.parent_id))
            category.parent_id = data.parent_id

        # Update fields
        if data.name is not None:
            category.name = data.name
        if data.description is not None:
            category.description = data.description
        if data.sort_order is not None:
            category.sort_order = data.sort_order

        await db.commit()
        await db.refresh(category)

        return category

    async def delete_category(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        category_id: uuid.UUID,
        author_id: uuid.UUID,
    ) -> None:
        """Soft delete category."""
        category = await self.get_category(db, tenant_id, category_id)

        # Check if category has children
        result = await db.execute(
            select(func.count(KBCategory.id)).where(
                KBCategory.parent_id == category_id,
                KBCategory.deleted_at.is_(None),
            )
        )
        if result.scalar() > 0:
            raise CategoryHasChildren(str(category_id))

        # Soft delete
        category.deleted_at = datetime.now(UTC)
        await db.commit()

    # ── Article Operations ───────────────────────────────────────────────────

    async def create_article(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        data: ArticleCreate,
        author_id: uuid.UUID,
    ) -> KBArticle:
        """Create a new KB article."""
        # Check for duplicate slug
        result = await db.execute(
            select(KBArticle).where(
                KBArticle.tenant_id == tenant_id,
                KBArticle.slug == data.slug,
                KBArticle.deleted_at.is_(None),
            )
        )
        if result.scalar_one_or_none():
            raise ArticleSlugExists(data.slug)

        # Validate category if provided
        if data.category_id:
            await self.get_category(db, tenant_id, data.category_id)

        # Generate HTML content
        content_html = markdown.markdown(
            data.content, 
            extensions=["codehilite", "fenced_code", "tables"]
        )

        article = KBArticle(
            tenant_id=tenant_id,
            category_id=data.category_id,
            title=data.title,
            slug=data.slug,
            content=data.content,
            content_html=content_html,
            status=data.status,
            author_id=author_id,
            tags=data.tags,
            published_at=datetime.now(UTC) if data.status == KBArticleStatus.published else None,
        )

        db.add(article)
        await db.flush()

        # Create initial version
        version = KBArticleVersion(
            tenant_id=tenant_id,
            article_id=article.id,
            version=1,
            title=data.title,
            content=data.content,
            changed_by=author_id,
            change_summary="Initial version",
        )
        db.add(version)

        await db.commit()
        await db.refresh(article)

        # Generate embeddings asynchronously (stub for now)
        # await self._generate_embeddings(db, article)

        return article

    async def get_article(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        article_id: uuid.UUID,
        requester_role: UserRole | None = None,
        increment_views: bool = False,
    ) -> KBArticle:
        """Get article by ID with access control."""
        result = await db.execute(
            select(KBArticle)
            .options(
                joinedload(KBArticle.category),
                selectinload(KBArticle.versions),
            )
            .where(
                KBArticle.id == article_id,
                KBArticle.tenant_id == tenant_id,
                KBArticle.deleted_at.is_(None),
            )
        )
        article = result.scalar_one_or_none()

        if not article:
            raise ArticleNotFound(str(article_id))

        # Access control: customers can only see published articles
        if requester_role == UserRole.customer and article.status != KBArticleStatus.published:
            raise ArticleNotPublished(str(article_id))

        # Increment view count
        if increment_views:
            article.view_count += 1
            await db.commit()

        return article

    async def get_article_by_slug(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        slug: str,
        requester_role: UserRole | None = None,
        increment_views: bool = False,
    ) -> KBArticle:
        """Get article by slug with access control."""
        result = await db.execute(
            select(KBArticle)
            .options(
                joinedload(KBArticle.category),
                selectinload(KBArticle.versions),
            )
            .where(
                KBArticle.slug == slug,
                KBArticle.tenant_id == tenant_id,
                KBArticle.deleted_at.is_(None),
            )
        )
        article = result.scalar_one_or_none()

        if not article:
            raise ArticleNotFound(slug)

        # Access control: customers can only see published articles
        if requester_role == UserRole.customer and article.status != KBArticleStatus.published:
            raise ArticleNotPublished(slug)

        # Increment view count
        if increment_views:
            article.view_count += 1
            await db.commit()

        return article

    async def list_articles(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        filters: ArticleFilters,
        requester_role: UserRole | None = None,
    ) -> ArticleListResponse:
        """List articles with filtering and pagination."""
        query = select(KBArticle).where(
            KBArticle.tenant_id == tenant_id,
            KBArticle.deleted_at.is_(None),
        )

        # Access control: customers can only see published articles
        if requester_role == UserRole.customer:
            query = query.where(KBArticle.status == KBArticleStatus.published)

        # Apply filters
        if filters.category_id:
            query = query.where(KBArticle.category_id == filters.category_id)
        if filters.status:
            query = query.where(KBArticle.status == filters.status)
        if filters.author_id:
            query = query.where(KBArticle.author_id == filters.author_id)
        if filters.tags:
            # AND logic for tags
            for tag in filters.tags:
                query = query.where(KBArticle.tags.contains([tag]))

        # Full-text search
        if filters.search:
            search_query = filters.search.replace(" ", " & ")
            query = query.where(
                text(
                    "to_tsvector('english', title || ' ' || content) "
                    "@@ to_tsquery('english', :search)"
                ).bindparam(search=search_query)
            )

        # Cursor pagination
        if filters.cursor:
            try:
                cursor_data = json.loads(base64.b64decode(filters.cursor).decode())
                cursor_created_at = datetime.fromisoformat(cursor_data["created_at"])
                cursor_id = uuid.UUID(cursor_data["id"])
                query = query.where(
                    (KBArticle.created_at < cursor_created_at)
                    | (
                        (KBArticle.created_at == cursor_created_at)
                        & (KBArticle.id < cursor_id)
                    )
                )
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid cursor format",
                )

        # Order and limit
        query = query.order_by(KBArticle.created_at.desc(), KBArticle.id.desc()).limit(
            filters.limit + 1
        )

        # Load relationships
        query = query.options(
            joinedload(KBArticle.category),
        )

        result = await db.execute(query)
        articles = list(result.unique().scalars())

        # Determine if there are more results
        has_more = len(articles) > filters.limit
        if has_more:
            articles = articles[:-1]

        # Generate next cursor
        next_cursor = None
        if has_more and articles:
            last_article = articles[-1]
            cursor_data = {
                "created_at": last_article.created_at.isoformat(),
                "id": str(last_article.id),
            }
            next_cursor = base64.b64encode(
                json.dumps(cursor_data).encode()
            ).decode()

        # Get total count
        count_query = select(func.count(KBArticle.id)).where(
            KBArticle.tenant_id == tenant_id,
            KBArticle.deleted_at.is_(None),
        )
        if requester_role == UserRole.customer:
            count_query = count_query.where(KBArticle.status == KBArticleStatus.published)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        return ArticleListResponse(
            data=articles, total=total, next_cursor=next_cursor, has_more=has_more
        )

    async def update_article(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        article_id: uuid.UUID,
        data: ArticleUpdate,
        author_id: uuid.UUID,
    ) -> KBArticle:
        """Update article with versioning."""
        article = await self.get_article(db, tenant_id, article_id)

        # Check for duplicate slug if changing title
        if data.title is not None:
            new_slug = data.title.lower().replace(" ", "-").replace("_", "-")
            result = await db.execute(
                select(KBArticle).where(
                    KBArticle.tenant_id == tenant_id,
                    KBArticle.slug == new_slug,
                    KBArticle.id != article_id,
                    KBArticle.deleted_at.is_(None),
                )
            )
            if result.scalar_one_or_none():
                raise ArticleSlugExists(new_slug)

        # Validate category if changing
        if data.category_id is not None and data.category_id != article.category_id:
            if data.category_id:
                await self.get_category(db, tenant_id, data.category_id)

        # Track if content changed for versioning
        content_changed = (
            (data.title is not None and data.title != article.title)
            or (data.content is not None and data.content != article.content)
        )

        # Update fields
        if data.category_id is not None:
            article.category_id = data.category_id
        if data.title is not None:
            article.title = data.title
            article.slug = data.title.lower().replace(" ", "-").replace("_", "-")
        if data.content is not None:
            article.content = data.content
            article.content_html = markdown.markdown(
                data.content, 
                extensions=["codehilite", "fenced_code", "tables"]
            )
        if data.status is not None:
            article.status = data.status
            if data.status == KBArticleStatus.published and article.published_at is None:
                article.published_at = datetime.now(UTC)
        if data.tags is not None:
            article.tags = data.tags

        # Create version if content changed
        if content_changed:
            article.version += 1
            version = KBArticleVersion(
                tenant_id=tenant_id,
                article_id=article.id,
                version=article.version,
                title=article.title,
                content=article.content,
                changed_by=author_id,
                change_summary=data.change_summary or f"Version {article.version}",
            )
            db.add(version)

            # Regenerate embeddings for content changes (stub)
            # await self._generate_embeddings(db, article)

        await db.commit()
        await db.refresh(article)

        return article

    async def delete_article(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        article_id: uuid.UUID,
        author_id: uuid.UUID,
    ) -> None:
        """Soft delete article."""
        article = await self.get_article(db, tenant_id, article_id)
        article.deleted_at = datetime.now(UTC)
        await db.commit()

    # ── Search Operations ─────────────────────────────────────────────────────

    async def search_articles(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        request: SearchRequest,
        requester_role: UserRole | None = None,
    ) -> SearchResponse:
        """Search articles with vector or full-text search."""
        start_time = time.time()
        
        if not request.query.strip():
            raise InvalidSearchQuery("Query cannot be empty")

        try:
            if request.use_vector_search:
                results = await self._vector_search(db, tenant_id, request, requester_role)
            else:
                results = await self._fulltext_search(db, tenant_id, request, requester_role)
        except VectorSearchUnavailable:
            # Fallback to full-text search
            results = await self._fulltext_search(db, tenant_id, request, requester_role)
            request.use_vector_search = False

        search_time_ms = int((time.time() - start_time) * 1000)

        return SearchResponse(
            query=request.query,
            results=results,
            total_found=len(results),
            search_time_ms=search_time_ms,
            used_vector_search=request.use_vector_search,
        )

    async def submit_article_feedback(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        article_id: uuid.UUID,
        feedback: ArticleFeedback,
        user_id: uuid.UUID,
    ) -> KBArticle:
        """Submit helpfulness feedback for article."""
        article = await self.get_article(db, tenant_id, article_id)

        if feedback.helpful:
            article.helpful_count += 1
        else:
            article.not_helpful_count += 1

        await db.commit()
        await db.refresh(article)

        return article

    # ── Document Processing ──────────────────────────────────────────────────

    async def upload_document(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        file_content: bytes,
        filename: str,
        author_id: uuid.UUID,
    ) -> DocumentUploadResponse:
        """Process uploaded document and create articles (stub implementation)."""
        start_time = time.time()
        
        try:
            # Stub implementation - in real implementation would:
            # 1. Parse document (PDF, DOCX, etc.)
            # 2. Extract text and structure
            # 3. Split into logical sections
            # 4. Create articles for each section
            # 5. Generate embeddings
            
            # For now, create a single article
            content = f"Content extracted from {filename}\n\n[Document processing not yet implemented]"
            
            article_data = ArticleCreate(
                title=f"Document: {filename}",
                slug=f"doc-{filename.lower().replace(' ', '-').replace('.', '-')}",
                content=content,
                status=KBArticleStatus.draft,
                tags=["imported", "document"],
            )
            
            await self.create_article(db, tenant_id, article_data, author_id)
            articles_created = 1

        except Exception as e:
            raise DocumentProcessingFailed(filename, str(e))

        processing_time_ms = int((time.time() - start_time) * 1000)

        return DocumentUploadResponse(
            message=f"Document '{filename}' processed successfully",
            articles_created=articles_created,
            processing_time_ms=processing_time_ms,
        )

    # ── Private Helper Methods ───────────────────────────────────────────────

    async def _would_create_circular_reference(
        self,
        db: AsyncSession,
        proposed_parent_id: uuid.UUID,
        category_id: uuid.UUID | None,
    ) -> bool:
        """Check if setting parent would create circular reference."""
        if not proposed_parent_id or proposed_parent_id == category_id:
            return True

        # Walk up the parent chain
        current_id = proposed_parent_id
        visited = set()

        while current_id:
            if current_id in visited or current_id == category_id:
                return True
            visited.add(current_id)

            result = await db.execute(
                select(KBCategory.parent_id).where(KBCategory.id == current_id)
            )
            current_id = result.scalar_one_or_none()

        return False

    def _find_category_node(
        self, 
        nodes: list[CategoryTree], 
        category_id: uuid.UUID,
    ) -> CategoryTree | None:
        """Find category node in tree by ID."""
        for node in nodes:
            if node.id == category_id:
                return node
            found = self._find_category_node(node.children, category_id)
            if found:
                return found
        return None

    async def _vector_search(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        request: SearchRequest,
        requester_role: UserRole | None = None,
    ) -> list[SearchResult]:
        """Perform FAISS vector search (stub implementation)."""
        # Stub - in real implementation would:
        # 1. Generate embedding for query
        # 2. Load tenant's FAISS index
        # 3. Search for similar vectors
        # 4. Retrieve corresponding articles
        # 5. Return ranked results
        
        raise VectorSearchUnavailable(str(tenant_id))

    async def _fulltext_search(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        request: SearchRequest,
        requester_role: UserRole | None = None,
    ) -> list[SearchResult]:
        """Perform PostgreSQL full-text search."""
        query = select(KBArticle).where(
            KBArticle.tenant_id == tenant_id,
            KBArticle.deleted_at.is_(None),
        )

        # Access control
        if requester_role == UserRole.customer:
            query = query.where(KBArticle.status == KBArticleStatus.published)
        elif request.status:
            query = query.where(KBArticle.status == request.status)

        # Category filter
        if request.category_id:
            query = query.where(KBArticle.category_id == request.category_id)

        # Full-text search with ranking
        search_query = request.query.replace(" ", " & ")
        query = query.where(
            text(
                "to_tsvector('english', title || ' ' || content) "
                "@@ to_tsquery('english', :search)"
            ).bindparam(search=search_query)
        ).order_by(
            text(
                "ts_rank(to_tsvector('english', title || ' ' || content), "
                "to_tsquery('english', :search)) DESC"
            ).bindparam(search=search_query)
        ).limit(request.limit)

        # Load relationships
        query = query.options(joinedload(KBArticle.category))

        result = await db.execute(query)
        articles = list(result.unique().scalars())

        # Convert to search results with mock relevance scores
        results = []
        for i, article in enumerate(articles):
            # Mock relevance score (in real implementation, use ts_rank)
            relevance_score = max(0.5, 1.0 - (i * 0.1))
            if relevance_score >= request.min_relevance:
                results.append(SearchResult(
                    article=article,
                    relevance_score=relevance_score,
                    matched_chunks=[],  # Would be populated in real implementation
                ))

        return results

    async def _generate_embeddings(
        self,
        db: AsyncSession,
        article: KBArticle,
    ) -> None:
        """Generate embeddings for article content (stub implementation)."""
        # Stub - in real implementation would:
        # 1. Split content into chunks
        # 2. Generate embeddings for each chunk
        # 3. Store in kb_embeddings table
        # 4. Update FAISS index
        pass
