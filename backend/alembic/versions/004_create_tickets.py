"""Create tickets table with status state machine.

Revision ID: 004_create_tickets
Revises: 003_create_users
Create Date: 2026-01-01 00:03:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "004_create_tickets"
down_revision = "003_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create ENUM types using DO blocks for conditional creation
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE ticket_status AS ENUM ('open', 'in_progress', 'pending', 'resolved', 'closed');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE ticket_priority AS ENUM ('low', 'medium', 'high', 'urgent');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE ticket_source AS ENUM ('web', 'email', 'api', 'ai');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE activity_action AS ENUM ('created', 'status_changed', 'priority_changed', 'assigned', 'unassigned', 'commented', 'title_changed', 'description_changed', 'category_changed', 'tags_changed');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)

    # Create tickets table
    op.create_table(
        "tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", postgresql.ENUM("open", "in_progress", "pending", "resolved", "closed", name="ticket_status", create_type=False), nullable=False, server_default="open"),
        sa.Column("priority", postgresql.ENUM("low", "medium", "high", "urgent", name="ticket_priority", create_type=False), nullable=False, server_default="medium"),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("tags", sa.ARRAY(sa.String()), nullable=False, server_default="{}"),
        sa.Column("source", postgresql.ENUM("web", "email", "api", "ai", name="ticket_source", create_type=False), nullable=False, server_default="web"),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assignee_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requester_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assignee_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "ticket_number", name="uq_tickets_tenant_number"),
    )
    
    # Create ticket_comments table
    op.create_table(
        "ticket_comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("attachments", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create ticket_activities table
    op.create_table(
        "ticket_activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", postgresql.ENUM("created", "status_changed", "priority_changed", "assigned", "unassigned", "commented", "title_changed", "description_changed", "category_changed", "tags_changed", name="activity_action", create_type=False), nullable=False),
        sa.Column("old_value", sa.String(500), nullable=True),
        sa.Column("new_value", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for tickets
    op.create_index("ix_tickets_tenant_id", "tickets", ["tenant_id"])
    op.create_index("ix_tickets_tenant_status", "tickets", ["tenant_id", "status"])
    op.create_index("ix_tickets_tenant_assignee", "tickets", ["tenant_id", "assignee_id"])
    op.create_index("ix_tickets_tenant_requester", "tickets", ["tenant_id", "requester_id"])
    op.create_index("ix_tickets_tenant_created", "tickets", ["tenant_id", "created_at"])
    
    # Create GIN full-text search index
    op.execute("""
        CREATE INDEX ix_tickets_fulltext ON tickets 
        USING GIN (to_tsvector('english', coalesce(title,'') || ' ' || coalesce(description,'')))
    """)

    # Create indexes for ticket_comments
    op.create_index("ix_ticket_comments_tenant_id", "ticket_comments", ["tenant_id"])
    
    # Create indexes for ticket_activities
    op.create_index("ix_ticket_activities_tenant_id", "ticket_activities", ["tenant_id"])

    # Enable RLS on all tables
    op.execute("ALTER TABLE tickets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tickets FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY ticket_tenant_isolation ON tickets
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE ticket_comments ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE ticket_comments FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY ticket_tenant_isolation ON ticket_comments
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE ticket_activities ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE ticket_activities FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY ticket_tenant_isolation ON ticket_activities
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)


def downgrade() -> None:
    # Drop RLS policies
    op.execute("DROP POLICY IF EXISTS ticket_tenant_isolation ON ticket_activities")
    op.execute("DROP POLICY IF EXISTS ticket_tenant_isolation ON ticket_comments") 
    op.execute("DROP POLICY IF EXISTS ticket_tenant_isolation ON tickets")
    
    # Drop tables
    op.drop_table("ticket_activities")
    op.drop_table("ticket_comments")
    op.drop_table("tickets")
    
    # Drop ENUM types
    op.execute("DROP TYPE IF EXISTS activity_action")
    op.execute("DROP TYPE IF EXISTS ticket_source")
    op.execute("DROP TYPE IF EXISTS ticket_priority")
    op.execute("DROP TYPE IF EXISTS ticket_status")