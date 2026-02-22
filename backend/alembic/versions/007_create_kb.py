"""Create knowledge base tables with categories, articles, versions, and embeddings.

Revision ID: 007_create_kb
Revises: 006_create_notifications
Create Date: 2026-01-01 00:06:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "007_create_kb"
down_revision = "006_create_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create ENUM type using DO block for conditional creation
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE kb_article_status AS ENUM ('draft', 'published', 'archived');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)

    # Create kb_categories table
    op.create_table(
        "kb_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["kb_categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "slug", name="uq_kb_categories_tenant_slug"),
    )

    # Create kb_articles table
    op.create_table(
        "kb_articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("slug", sa.String(500), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_html", sa.Text(), nullable=True),
        sa.Column("status", postgresql.ENUM("draft", "published", "archived", name="kb_article_status", create_type=False), nullable=False, server_default="draft"),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tags", sa.ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("helpful_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("not_helpful_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["kb_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "slug", name="uq_kb_articles_tenant_slug"),
    )

    # Create kb_article_versions table
    op.create_table(
        "kb_article_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("article_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("change_summary", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["article_id"], ["kb_articles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_id", "version", name="uq_kb_article_versions_version"),
    )

    # Create kb_embeddings table
    op.create_table(
        "kb_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("article_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False, server_default="all-MiniLM-L6-v2"),
        sa.Column("dimensions", sa.Integer(), nullable=False, server_default="384"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["article_id"], ["kb_articles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_id", "chunk_index", name="uq_kb_embeddings_article_chunk"),
    )

    # Create indexes for kb_categories
    op.create_index("ix_kb_categories_tenant_id", "kb_categories", ["tenant_id"])
    op.create_index("ix_kb_categories_tenant_parent", "kb_categories", ["tenant_id", "parent_id"])
    op.create_index("ix_kb_categories_tenant_sort", "kb_categories", ["tenant_id", "sort_order"])

    # Create indexes for kb_articles
    op.create_index("ix_kb_articles_tenant_id", "kb_articles", ["tenant_id"])
    op.create_index("ix_kb_articles_tenant_status", "kb_articles", ["tenant_id", "status"])
    op.create_index("ix_kb_articles_tenant_category", "kb_articles", ["tenant_id", "category_id"])
    op.create_index("ix_kb_articles_tenant_author", "kb_articles", ["tenant_id", "author_id"])
    op.create_index("ix_kb_articles_tenant_published", "kb_articles", ["tenant_id", "published_at"])
    
    # Create GIN full-text search index
    op.execute("""
        CREATE INDEX ix_kb_articles_search ON kb_articles 
        USING GIN (to_tsvector('english', title || ' ' || content))
        WHERE deleted_at IS NULL
    """)

    # Create indexes for kb_article_versions
    op.create_index("ix_kb_article_versions_tenant_id", "kb_article_versions", ["tenant_id"])
    op.create_index("ix_kb_article_versions_article", "kb_article_versions", ["article_id", "version"])

    # Create indexes for kb_embeddings
    op.create_index("ix_kb_embeddings_tenant_id", "kb_embeddings", ["tenant_id"])
    op.create_index("ix_kb_embeddings_article", "kb_embeddings", ["article_id"])

    # Enable RLS on all tables
    op.execute("ALTER TABLE kb_categories ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_categories FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY kb_categories_tenant_isolation ON kb_categories
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE kb_articles ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_articles FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY kb_articles_tenant_isolation ON kb_articles
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE kb_article_versions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_article_versions FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY kb_article_versions_tenant_isolation ON kb_article_versions
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE kb_embeddings ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE kb_embeddings FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY kb_embeddings_tenant_isolation ON kb_embeddings
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)


def downgrade() -> None:
    # Drop RLS policies
    op.execute("DROP POLICY IF EXISTS kb_embeddings_tenant_isolation ON kb_embeddings")
    op.execute("DROP POLICY IF EXISTS kb_article_versions_tenant_isolation ON kb_article_versions")
    op.execute("DROP POLICY IF EXISTS kb_articles_tenant_isolation ON kb_articles")
    op.execute("DROP POLICY IF EXISTS kb_categories_tenant_isolation ON kb_categories")
    
    # Drop tables
    op.drop_table("kb_embeddings")
    op.drop_table("kb_article_versions")
    op.drop_table("kb_articles")
    op.drop_table("kb_categories")
    
    # Drop ENUM type
    op.execute("DROP TYPE IF EXISTS kb_article_status")