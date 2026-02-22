"""Create SLA policies and instances tables.

Revision ID: 005_create_sla
Revises: 004_create_tickets
Create Date: 2026-01-01 00:04:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "005_create_sla"
down_revision = "004_create_tickets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create SLA priority ENUM type using DO block for conditional creation
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE sla_priority AS ENUM ('urgent', 'high', 'medium', 'low');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)

    # Create sla_policies table
    op.create_table(
        "sla_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("priority", postgresql.ENUM("urgent", "high", "medium", "low", name="sla_priority", create_type=False), nullable=False),
        sa.Column("response_time_minutes", sa.Integer(), nullable=False),
        sa.Column("resolution_time_minutes", sa.Integer(), nullable=False),
        sa.Column("business_hours_only", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "priority", name="uq_sla_policy_tenant_priority"),
    )

    # Create sla_instances table
    op.create_table(
        "sla_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("response_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("response_met_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_met_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("response_breached", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("resolution_breached", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["policy_id"], ["sla_policies.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes
    op.create_index("ix_sla_policies_tenant_id", "sla_policies", ["tenant_id"])
    op.create_index("ix_sla_instances_tenant_id", "sla_instances", ["tenant_id"])
    op.create_index("ix_sla_instances_ticket", "sla_instances", ["ticket_id"])
    op.create_index("ix_sla_instances_due", "sla_instances", ["response_due_at", "resolution_due_at"])

    # Enable RLS on SLA tables
    op.execute("ALTER TABLE sla_policies ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE sla_policies FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sla_policies_tenant_isolation ON sla_policies
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    op.execute("ALTER TABLE sla_instances ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE sla_instances FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY sla_instances_tenant_isolation ON sla_instances
        USING (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::uuid
        )
    """)

    # Seed default SLA policies for each existing tenant
    # This will be done through a data migration approach
    op.execute("""
        INSERT INTO sla_policies (tenant_id, name, description, priority, response_time_minutes, resolution_time_minutes, business_hours_only)
        SELECT 
            t.id,
            'Urgent Priority SLA',
            'SLA for urgent priority tickets',
            'urgent'::sla_priority,
            60,   -- 1 hour response
            240,  -- 4 hours resolution
            false
        FROM tenants t
        WHERE t.deleted_at IS NULL
        UNION ALL
        SELECT 
            t.id,
            'High Priority SLA',
            'SLA for high priority tickets',
            'high'::sla_priority,
            240,  -- 4 hours response
            480,  -- 8 hours resolution
            false
        FROM tenants t
        WHERE t.deleted_at IS NULL
        UNION ALL
        SELECT 
            t.id,
            'Medium Priority SLA',
            'SLA for medium priority tickets',
            'medium'::sla_priority,
            480,  -- 8 hours response
            1440, -- 24 hours resolution
            false
        FROM tenants t
        WHERE t.deleted_at IS NULL
        UNION ALL
        SELECT 
            t.id,
            'Low Priority SLA',
            'SLA for low priority tickets',
            'low'::sla_priority,
            1440, -- 24 hours response
            4320, -- 72 hours resolution
            false
        FROM tenants t
        WHERE t.deleted_at IS NULL
    """)


def downgrade() -> None:
    # Drop RLS policies
    op.execute("DROP POLICY IF EXISTS sla_instances_tenant_isolation ON sla_instances")
    op.execute("DROP POLICY IF EXISTS sla_policies_tenant_isolation ON sla_policies")
    
    # Drop tables
    op.drop_table("sla_instances")
    op.drop_table("sla_policies")
    
    # Drop ENUM type
    op.execute("DROP TYPE IF EXISTS sla_priority")