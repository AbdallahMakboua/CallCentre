"""Enable Row-Level Security on tenant-scoped tables.

Revision ID: 002
Revises: 001
Create Date: 2026-01-01 00:01:00.000000
"""
from alembic import op

revision = "002_enable_rls"
down_revision = "001_create_tenants"
branch_labels = None
depends_on = None


def _enable_rls(table: str) -> None:
    """Enable RLS and create tenant isolation policy for a table."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY tenant_isolation ON {table}
        USING (
            tenant_id = NULLIF(
                current_setting('app.current_tenant_id', TRUE), ''
            )::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(
                current_setting('app.current_tenant_id', TRUE), ''
            )::uuid
        )
    """)


def upgrade() -> None:
    # Create application role that respects RLS
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                CREATE ROLE app_user NOLOGIN;
            END IF;
        END
        $$
    """)

    # Grant privileges to app_user
    op.execute("GRANT CONNECT ON DATABASE servicedesk TO app_user")
    op.execute("GRANT USAGE ON SCHEMA public TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user")

    # Enable RLS on tenant_settings (tenants table itself is NOT tenant-scoped)
    # tenant_settings is scoped, but uses tenant_id as FK, not as RLS target
    # We apply RLS to all tables that have a tenant_id column (not tenants itself)
    _enable_rls("tenant_settings")

    # Superuser bypasses RLS automatically — migrations run as superuser


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON tenant_settings")
    op.execute("ALTER TABLE tenant_settings DISABLE ROW LEVEL SECURITY")
