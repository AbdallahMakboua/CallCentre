"""Create notifications tables

Revision ID: 006_create_notifications
Revises: 005_create_sla
Create Date: 2026-02-21 15:40:38.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '006_create_notifications'
down_revision = '005_create_sla'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create notification_type enum using DO block for conditional creation
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE notification_type AS ENUM ('ticket_created', 'ticket_assigned', 'ticket_updated', 'ticket_commented', 'ticket_resolved', 'ticket_closed', 'sla_warning', 'sla_breached', 'escalation_new', 'escalation_assigned', 'ai_resolution', 'system_announcement');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)

    # Create notifications table
    op.create_table(
        'notifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', postgresql.ENUM('ticket_created', 'ticket_assigned', 'ticket_updated', 'ticket_commented', 'ticket_resolved', 'ticket_closed', 'sla_warning', 'sla_breached', 'escalation_new', 'escalation_assigned', 'ai_resolution', 'system_announcement', name='notification_type', create_type=False), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('metadata', postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('email_sent', sa.Boolean(), nullable=False, default=False),
        sa.Column('email_sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    )
    
    # Create notification_preferences table
    op.create_table(
        'notification_preferences',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('notification_type', postgresql.ENUM('ticket_created', 'ticket_assigned', 'ticket_updated', 'ticket_commented', 'ticket_resolved', 'ticket_closed', 'sla_warning', 'sla_breached', 'escalation_new', 'escalation_assigned', 'ai_resolution', 'system_announcement', name='notification_type', create_type=False), nullable=False),
        sa.Column('in_app', sa.Boolean(), nullable=False, default=True),
        sa.Column('email', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('user_id', 'notification_type', name='uq_notification_preferences_user_type'),
    )
    
    # Create email_templates table
    op.create_table(
        'email_templates',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=sa.text('uuid_generate_v4()')),
        sa.Column('tenant_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('notification_type', postgresql.ENUM('ticket_created', 'ticket_assigned', 'ticket_updated', 'ticket_commented', 'ticket_resolved', 'ticket_closed', 'sla_warning', 'sla_breached', 'escalation_new', 'escalation_assigned', 'ai_resolution', 'system_announcement', name='notification_type', create_type=False), nullable=False),
        sa.Column('subject_template', sa.String(255), nullable=False),
        sa.Column('html_template', sa.Text(), nullable=False),
        sa.Column('text_template', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('tenant_id', 'notification_type', name='uq_email_templates_tenant_type'),
    )
    
    # Create indexes for better query performance
    op.create_index('ix_notifications_tenant_id', 'notifications', ['tenant_id'])
    op.create_index('ix_notifications_user_id', 'notifications', ['user_id'])
    op.create_index('ix_notifications_type', 'notifications', ['type'])
    op.create_index('ix_notifications_user_unread', 'notifications', ['user_id', 'created_at'], 
                   postgresql_where=sa.text('read_at IS NULL'))
    op.create_index('ix_notifications_tenant_user', 'notifications', ['tenant_id', 'user_id', 'created_at'])
    
    op.create_index('ix_notification_preferences_tenant_id', 'notification_preferences', ['tenant_id'])
    op.create_index('ix_notification_preferences_user_id', 'notification_preferences', ['user_id'])
    
    op.create_index('ix_email_templates_tenant_id', 'email_templates', ['tenant_id'])
    op.create_index('ix_email_templates_tenant_type', 'email_templates', ['tenant_id', 'notification_type'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('ix_email_templates_tenant_type', 'email_templates')
    op.drop_index('ix_email_templates_tenant_id', 'email_templates')
    
    op.drop_index('ix_notification_preferences_user_id', 'notification_preferences')
    op.drop_index('ix_notification_preferences_tenant_id', 'notification_preferences')
    
    op.drop_index('ix_notifications_tenant_user', 'notifications')
    op.drop_index('ix_notifications_user_unread', 'notifications')
    op.drop_index('ix_notifications_type', 'notifications')
    op.drop_index('ix_notifications_user_id', 'notifications')
    op.drop_index('ix_notifications_tenant_id', 'notifications')
    
    # Drop tables
    op.drop_table('email_templates')
    op.drop_table('notification_preferences')
    op.drop_table('notifications')
    
    # Drop enum
    sa.Enum(name='notification_type').drop(op.get_bind())