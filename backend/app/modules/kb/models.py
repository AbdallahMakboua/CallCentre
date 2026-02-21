"""ORM models for Knowledge Base module."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.mixins import TenantMixin


class KBArticleStatus(str, enum.Enum):
    """Knowledge base article status enum."""

    draft = "draft"
    published = "published" 
    archived = "archived"


class KBCategory(UUIDMixin, TenantMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Knowledge base category model."""

    __tablename__ = "kb_categories"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slug", name="uq_kb_categories_tenant_slug"),
        Index("ix_kb_categories_tenant_parent", "tenant_id", "parent_id"),
        Index("ix_kb_categories_tenant_sort", "tenant_id", "sort_order"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationships
    parent: Mapped[KBCategory | None] = relationship(
        "KBCategory", remote_side="KBCategory.id", back_populates="children"
    )
    children: Mapped[list[KBCategory]] = relationship(
        "KBCategory", back_populates="parent"
    )
    articles: Mapped[list[KBArticle]] = relationship(
        "KBArticle", back_populates="category", cascade="all, delete-orphan"
    )


class KBArticle(UUIDMixin, TenantMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Knowledge base article model."""

    __tablename__ = "kb_articles"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slug", name="uq_kb_articles_tenant_slug"),
        Index("ix_kb_articles_tenant_status", "tenant_id", "status"),
        Index("ix_kb_articles_tenant_category", "tenant_id", "category_id"),
        Index("ix_kb_articles_tenant_author", "tenant_id", "author_id"),
        Index("ix_kb_articles_tenant_published", "tenant_id", "published_at"),
        # Full-text search index
        Index(
            "ix_kb_articles_search",
            func.to_tsvector("english", "title || ' ' || content").label("search_vector"),
            postgresql_using="gin",
        ),
    )

    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    slug: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[KBArticleStatus] = mapped_column(
        Enum(KBArticleStatus, name="kb_article_status"),
        nullable=False,
        default=KBArticleStatus.draft,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    tags: Mapped[list] = mapped_column(
        ARRAY(String), nullable=False, default=list, server_default="{}"
    )
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    helpful_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    not_helpful_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    category: Mapped[KBCategory | None] = relationship(
        "KBCategory", back_populates="articles"
    )
    versions: Mapped[list[KBArticleVersion]] = relationship(
        "KBArticleVersion", back_populates="article", cascade="all, delete-orphan"
    )
    embeddings: Mapped[list[KBEmbedding]] = relationship(
        "KBEmbedding", back_populates="article", cascade="all, delete-orphan"
    )


class KBArticleVersion(UUIDMixin, TenantMixin, Base):
    """Knowledge base article version history model."""

    __tablename__ = "kb_article_versions"
    __table_args__ = (
        UniqueConstraint("article_id", "version", name="uq_kb_article_versions_version"),
        Index("ix_kb_article_versions_article", "article_id", "version"),
    )

    article_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb_articles.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    article: Mapped[KBArticle] = relationship("KBArticle", back_populates="versions")


class KBEmbedding(UUIDMixin, TenantMixin, Base):
    """Knowledge base embedding model for FAISS vector search."""

    __tablename__ = "kb_embeddings"
    __table_args__ = (
        UniqueConstraint(
            "article_id", "chunk_index", name="uq_kb_embeddings_article_chunk"
        ),
        Index("ix_kb_embeddings_article", "article_id"),
        Index("ix_kb_embeddings_tenant", "tenant_id"),
    )

    article_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb_articles.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    model: Mapped[str] = mapped_column(
        String(100), nullable=False, default="all-MiniLM-L6-v2"
    )
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    article: Mapped[KBArticle] = relationship("KBArticle", back_populates="embeddings")
