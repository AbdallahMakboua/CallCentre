"""Notification ORM models for email and in-app notifications."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.mixins import TenantMixin

if TYPE_CHECKING:
    from app.modules.auth.models import User


class NotificationType(str, enum.Enum):
    """Enum for different notification types."""
    
    # Ticket lifecycle notifications
    ticket_created = "ticket_created"
    ticket_assigned = "ticket_assigned"
    ticket_updated = "ticket_updated"
    ticket_commented = "ticket_commented"
    ticket_resolved = "ticket_resolved"
    ticket_closed = "ticket_closed"
    
    # SLA notifications
    sla_warning = "sla_warning"
    sla_breached = "sla_breached"
    
    # AI and escalation notifications
    escalation_new = "escalation_new"
    escalation_assigned = "escalation_assigned"
    ai_resolution = "ai_resolution"
    
    # System notifications
    system_announcement = "system_announcement"


class Notification(UUIDMixin, TenantMixin, Base):
    """
    In-app notification with optional email delivery.
    
    Stores notifications for users with metadata for context.
    The email_sent flags track whether email notifications were sent.
    """
    
    __tablename__ = "notifications"
    
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default="'{}'::jsonb",
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    email_sent: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
    email_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )
    
    # Relationships
    user: Mapped[User] = relationship("User", lazy="select")
    
    @property
    def is_read(self) -> bool:
        """Check if notification has been read."""
        return self.read_at is not None
    
    def mark_as_read(self) -> None:
        """Mark notification as read."""
        if not self.is_read:
            self.read_at = datetime.utcnow()


class NotificationPreference(UUIDMixin, TenantMixin, TimestampMixin, Base):
    """
    User preferences for each notification type.
    
    Controls whether notifications are delivered in-app and/or via email.
    Defaults to enabled for both channels if no preference exists.
    """
    
    __tablename__ = "notification_preferences"
    __table_args__ = (
        UniqueConstraint(
            "user_id", 
            "notification_type", 
            name="uq_notification_preferences_user_type"
        ),
    )
    
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"),
        nullable=False,
    )
    in_app: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    email: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    
    # Relationships
    user: Mapped[User] = relationship("User", lazy="select")


class EmailTemplate(UUIDMixin, TenantMixin, TimestampMixin, Base):
    """
    Customizable email templates per tenant.
    
    Allows tenants to customize their notification email templates
    while providing sensible defaults. Templates use Jinja2 syntax.
    """
    
    __tablename__ = "email_templates"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", 
            "notification_type", 
            name="uq_email_templates_tenant_type"
        ),
    )
    
    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"),
        nullable=False,
    )
    subject_template: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    html_template: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    text_template: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    
    @classmethod
    def get_default_templates(cls) -> dict[NotificationType, dict[str, str]]:
        """Get default email templates for all notification types."""
        return {
            NotificationType.ticket_created: {
                "subject": "New Ticket Created: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_created_html(),
                "text": cls._get_ticket_created_text(),
            },
            NotificationType.ticket_assigned: {
                "subject": "Ticket Assigned to You: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_assigned_html(),
                "text": cls._get_ticket_assigned_text(),
            },
            NotificationType.ticket_updated: {
                "subject": "Ticket Updated: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_updated_html(),
                "text": cls._get_ticket_updated_text(),
            },
            NotificationType.ticket_commented: {
                "subject": "New Comment on Ticket: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_commented_html(),
                "text": cls._get_ticket_commented_text(),
            },
            NotificationType.ticket_resolved: {
                "subject": "Ticket Resolved: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_resolved_html(),
                "text": cls._get_ticket_resolved_text(),
            },
            NotificationType.ticket_closed: {
                "subject": "Ticket Closed: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ticket_closed_html(),
                "text": cls._get_ticket_closed_text(),
            },
            NotificationType.sla_warning: {
                "subject": "SLA Warning: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_sla_warning_html(),
                "text": cls._get_sla_warning_text(),
            },
            NotificationType.sla_breached: {
                "subject": "SLA Breached: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_sla_breached_html(),
                "text": cls._get_sla_breached_text(),
            },
            NotificationType.escalation_new: {
                "subject": "New Escalation: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_escalation_new_html(),
                "text": cls._get_escalation_new_text(),
            },
            NotificationType.escalation_assigned: {
                "subject": "Escalation Assigned to You: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_escalation_assigned_html(),
                "text": cls._get_escalation_assigned_text(),
            },
            NotificationType.ai_resolution: {
                "subject": "AI Resolution: {{ ticket.title }} (#{{ ticket.ticket_number }})",
                "html": cls._get_ai_resolution_html(),
                "text": cls._get_ai_resolution_text(),
            },
            NotificationType.system_announcement: {
                "subject": "{{ announcement.title }}",
                "html": cls._get_system_announcement_html(),
                "text": cls._get_system_announcement_text(),
            },
        }
    
    @staticmethod
    def _get_ticket_created_html() -> str:
        """HTML template for ticket created notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #f8f9fa; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #e9ecef; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .button { background-color: #007bff; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>New Support Ticket Created</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>A new support ticket has been created{% if ticket.created_by.id != user.id %} by {{ ticket.created_by.full_name }}{% endif %}.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Created:</strong> {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    {% if ticket.category %}<strong>Category:</strong> {{ ticket.category }}<br>{% endif %}
                </div>
                
                <p><strong>Description:</strong></p>
                <p>{{ ticket.description }}</p>
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}. You can manage your notification preferences in your account settings.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_created_text() -> str:
        """Text template for ticket created notification."""
        return """
        New Support Ticket Created
        
        Hello {{ user.first_name }},
        
        A new support ticket has been created{% if ticket.created_by.id != user.id %} by {{ ticket.created_by.full_name }}{% endif %}.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Created: {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}
        {% if ticket.category %}Category: {{ ticket.category }}{% endif %}
        
        Description:
        {{ ticket.description }}
        
        View ticket: {{ ticket_url }}
        
        ---
        This is an automated notification from {{ tenant.name }}.
        You can manage your notification preferences in your account settings.
        """
    
    @staticmethod
    def _get_ticket_assigned_html() -> str:
        """HTML template for ticket assigned notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #28a745; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #d4edda; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .button { background-color: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>Ticket Assigned to You</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>You have been assigned a new support ticket.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Customer:</strong> {{ ticket.created_by.full_name }} ({{ ticket.created_by.email }})<br>
                    <strong>Created:</strong> {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    {% if ticket.category %}<strong>Category:</strong> {{ ticket.category }}<br>{% endif %}
                </div>
                
                <p><strong>Description:</strong></p>
                <p>{{ ticket.description }}</p>
                
                {% if metadata.sla_due_at %}
                <p><strong>⏰ SLA Due:</strong> {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}</p>
                {% endif %}
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_assigned_text() -> str:
        """Text template for ticket assigned notification."""
        return """
        Ticket Assigned to You
        
        Hello {{ user.first_name }},
        
        You have been assigned a new support ticket.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Customer: {{ ticket.created_by.full_name }} ({{ ticket.created_by.email }})
        Created: {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}
        {% if ticket.category %}Category: {{ ticket.category }}{% endif %}
        
        Description:
        {{ ticket.description }}
        
        {% if metadata.sla_due_at %}SLA Due: {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}{% endif %}
        
        View ticket: {{ ticket_url }}
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_ticket_updated_html() -> str:
        """HTML template for ticket updated notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #ffc107; color: #212529; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #fff3cd; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .changes { background-color: #f8f9fa; padding: 10px; margin: 10px 0; border-left: 4px solid #ffc107; }
                .button { background-color: #ffc107; color: #212529; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>Ticket Updated</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>Ticket #{{ ticket.ticket_number }} has been updated by {{ metadata.changed_by.full_name }}.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Updated:</strong> {{ ticket.updated_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                </div>
                
                {% if metadata.changes %}
                <div class="changes">
                    <strong>Changes Made:</strong>
                    <ul>
                        {% for change in metadata.changes %}
                        <li><strong>{{ change.field }}:</strong> {{ change.old_value }} → {{ change.new_value }}</li>
                        {% endfor %}
                    </ul>
                </div>
                {% endif %}
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_updated_text() -> str:
        """Text template for ticket updated notification."""
        return """
        Ticket Updated
        
        Hello {{ user.first_name }},
        
        Ticket #{{ ticket.ticket_number }} has been updated by {{ metadata.changed_by.full_name }}.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Updated: {{ ticket.updated_at.strftime('%Y-%m-%d %H:%M UTC') }}
        
        {% if metadata.changes %}
        Changes Made:
        {% for change in metadata.changes %}
        - {{ change.field }}: {{ change.old_value }} → {{ change.new_value }}
        {% endfor %}
        {% endif %}
        
        View ticket: {{ ticket_url }}
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_ticket_commented_html() -> str:
        """HTML template for ticket commented notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #17a2b8; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #d1ecf1; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .comment { background-color: #f8f9fa; padding: 15px; margin: 10px 0; border-left: 4px solid #17a2b8; }
                .button { background-color: #17a2b8; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>New Comment on Ticket</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>{{ metadata.comment_author.full_name }} added a new comment to ticket #{{ ticket.ticket_number }}.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                </div>
                
                <div class="comment">
                    <strong>{{ metadata.comment_author.full_name }}</strong> 
                    <small>({{ metadata.comment_created_at.strftime('%Y-%m-%d %H:%M UTC') }})</small>
                    <br><br>
                    {{ metadata.comment_content }}
                </div>
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_commented_text() -> str:
        """Text template for ticket commented notification."""
        return """
        New Comment on Ticket
        
        Hello {{ user.first_name }},
        
        {{ metadata.comment_author.full_name }} added a new comment to ticket #{{ ticket.ticket_number }}.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        
        Comment by {{ metadata.comment_author.full_name }} ({{ metadata.comment_created_at.strftime('%Y-%m-%d %H:%M UTC') }}):
        {{ metadata.comment_content }}
        
        View ticket: {{ ticket_url }}
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_ticket_resolved_html() -> str:
        """HTML template for ticket resolved notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #28a745; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #d4edda; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .button { background-color: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>✅ Ticket Resolved</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>Great news! Ticket #{{ ticket.ticket_number }} has been resolved{% if ticket.assigned_to %} by {{ ticket.assigned_to.full_name }}{% endif %}.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Resolved:</strong> {{ ticket.resolved_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    {% if metadata.resolution_time %}
                    <strong>Resolution Time:</strong> {{ metadata.resolution_time }}<br>
                    {% endif %}
                </div>
                
                {% if metadata.resolution_comment %}
                <p><strong>Resolution Notes:</strong></p>
                <p>{{ metadata.resolution_comment }}</p>
                {% endif %}
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <p>If this resolves your issue, the ticket will be automatically closed in {{ tenant_settings.auto_close_hours }} hours. You can reopen it at any time if needed.</p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_resolved_text() -> str:
        """Text template for ticket resolved notification."""
        return """
        ✅ Ticket Resolved
        
        Hello {{ user.first_name }},
        
        Great news! Ticket #{{ ticket.ticket_number }} has been resolved{% if ticket.assigned_to %} by {{ ticket.assigned_to.full_name }}{% endif %}.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Resolved: {{ ticket.resolved_at.strftime('%Y-%m-%d %H:%M UTC') }}
        {% if metadata.resolution_time %}Resolution Time: {{ metadata.resolution_time }}{% endif %}
        
        {% if metadata.resolution_comment %}
        Resolution Notes:
        {{ metadata.resolution_comment }}
        {% endif %}
        
        View ticket: {{ ticket_url }}
        
        If this resolves your issue, the ticket will be automatically closed in {{ tenant_settings.auto_close_hours }} hours. You can reopen it at any time if needed.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_ticket_closed_html() -> str:
        """HTML template for ticket closed notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #6c757d; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #e2e3e5; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .button { background-color: #6c757d; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>Ticket Closed</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>Ticket #{{ ticket.ticket_number }} has been closed.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Closed:</strong> {{ ticket.closed_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    {% if metadata.total_time %}
                    <strong>Total Time:</strong> {{ metadata.total_time }}<br>
                    {% endif %}
                </div>
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <p>Thank you for using our support system. If you need further assistance, feel free to create a new ticket or reopen this one.</p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ticket_closed_text() -> str:
        """Text template for ticket closed notification."""
        return """
        Ticket Closed
        
        Hello {{ user.first_name }},
        
        Ticket #{{ ticket.ticket_number }} has been closed.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Closed: {{ ticket.closed_at.strftime('%Y-%m-%d %H:%M UTC') }}
        {% if metadata.total_time %}Total Time: {{ metadata.total_time }}{% endif %}
        
        View ticket: {{ ticket_url }}
        
        Thank you for using our support system. If you need further assistance, feel free to create a new ticket or reopen this one.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_sla_warning_html() -> str:
        """HTML template for SLA warning notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #ffc107; color: #212529; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #fff3cd; padding: 15px; margin: 10px 0; border-radius: 5px; border: 2px solid #ffc107; }
                .warning { background-color: #fcf8e3; padding: 15px; margin: 10px 0; border-left: 4px solid #f0ad4e; }
                .button { background-color: #ffc107; color: #212529; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>⚠️ SLA Warning</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>This is a warning that ticket #{{ ticket.ticket_number }} is approaching its SLA deadline.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    {% if ticket.assigned_to %}<strong>Assigned To:</strong> {{ ticket.assigned_to.full_name }}<br>{% endif %}
                    <strong>Created:</strong> {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                </div>
                
                <div class="warning">
                    <strong>⏰ SLA Due:</strong> {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    <strong>Time Remaining:</strong> {{ metadata.time_remaining }}<br>
                    <strong>SLA Type:</strong> {{ metadata.sla_type }} SLA
                </div>
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket</a>
                </p>
                
                <p>Please take immediate action to avoid SLA breach.</p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_sla_warning_text() -> str:
        """Text template for SLA warning notification."""
        return """
        ⚠️ SLA Warning
        
        Hello {{ user.first_name }},
        
        This is a warning that ticket #{{ ticket.ticket_number }} is approaching its SLA deadline.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        {% if ticket.assigned_to %}Assigned To: {{ ticket.assigned_to.full_name }}{% endif %}
        Created: {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}
        
        SLA WARNING:
        SLA Due: {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}
        Time Remaining: {{ metadata.time_remaining }}
        SLA Type: {{ metadata.sla_type }} SLA
        
        View ticket: {{ ticket_url }}
        
        Please take immediate action to avoid SLA breach.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_sla_breached_html() -> str:
        """HTML template for SLA breached notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #dc3545; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #f8d7da; padding: 15px; margin: 10px 0; border-radius: 5px; border: 2px solid #dc3545; }
                .breach { background-color: #f5c6cb; padding: 15px; margin: 10px 0; border-left: 4px solid #dc3545; }
                .button { background-color: #dc3545; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>🚨 SLA BREACHED</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p><strong>URGENT:</strong> Ticket #{{ ticket.ticket_number }} has breached its SLA deadline.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    {% if ticket.assigned_to %}<strong>Assigned To:</strong> {{ ticket.assigned_to.full_name }}<br>{% endif %}
                    <strong>Created:</strong> {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                </div>
                
                <div class="breach">
                    <strong>🚨 SLA BREACH DETAILS:</strong><br>
                    <strong>SLA Deadline:</strong> {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    <strong>Breached By:</strong> {{ metadata.breach_duration }}<br>
                    <strong>SLA Type:</strong> {{ metadata.sla_type }} SLA<br>
                    {% if metadata.escalated %}<strong>Status:</strong> Automatically escalated{% endif %}
                </div>
                
                <p>
                    <a href="{{ ticket_url }}" class="button">View Ticket Immediately</a>
                </p>
                
                <p><strong>This requires immediate attention. The ticket has been automatically escalated.</strong></p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_sla_breached_text() -> str:
        """Text template for SLA breached notification."""
        return """
        🚨 SLA BREACHED
        
        Hello {{ user.first_name }},
        
        URGENT: Ticket #{{ ticket.ticket_number }} has breached its SLA deadline.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        {% if ticket.assigned_to %}Assigned To: {{ ticket.assigned_to.full_name }}{% endif %}
        Created: {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}
        
        SLA BREACH DETAILS:
        SLA Deadline: {{ metadata.sla_due_at.strftime('%Y-%m-%d %H:%M UTC') }}
        Breached By: {{ metadata.breach_duration }}
        SLA Type: {{ metadata.sla_type }} SLA
        {% if metadata.escalated %}Status: Automatically escalated{% endif %}
        
        View ticket: {{ ticket_url }}
        
        This requires immediate attention. The ticket has been automatically escalated.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_escalation_new_html() -> str:
        """HTML template for new escalation notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #fd7e14; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #fff2e6; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .escalation { background-color: #fde2cc; padding: 15px; margin: 10px 0; border-left: 4px solid #fd7e14; }
                .button { background-color: #fd7e14; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>📈 New Escalation</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>A new escalation has been created for ticket #{{ ticket.ticket_number }}.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Customer:</strong> {{ ticket.created_by.full_name }}<br>
                    {% if ticket.assigned_to %}<strong>Previously Assigned:</strong> {{ ticket.assigned_to.full_name }}<br>{% endif %}
                </div>
                
                <div class="escalation">
                    <strong>📈 ESCALATION DETAILS:</strong><br>
                    <strong>Reason:</strong> {{ metadata.escalation_reason.replace('_', ' ').title() }}<br>
                    <strong>Created:</strong> {{ metadata.escalated_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    {% if metadata.ai_summary %}<strong>AI Summary:</strong> {{ metadata.ai_summary }}{% endif %}
                </div>
                
                {% if metadata.context %}
                <p><strong>Additional Context:</strong></p>
                <p>{{ metadata.context }}</p>
                {% endif %}
                
                <p>
                    <a href="{{ escalation_url }}" class="button">View Escalation Queue</a>
                </p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_escalation_new_text() -> str:
        """Text template for new escalation notification."""
        return """
        📈 New Escalation
        
        Hello {{ user.first_name }},
        
        A new escalation has been created for ticket #{{ ticket.ticket_number }}.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Customer: {{ ticket.created_by.full_name }}
        {% if ticket.assigned_to %}Previously Assigned: {{ ticket.assigned_to.full_name }}{% endif %}
        
        ESCALATION DETAILS:
        Reason: {{ metadata.escalation_reason.replace('_', ' ').title() }}
        Created: {{ metadata.escalated_at.strftime('%Y-%m-%d %H:%M UTC') }}
        {% if metadata.ai_summary %}AI Summary: {{ metadata.ai_summary }}{% endif %}
        
        {% if metadata.context %}
        Additional Context:
        {{ metadata.context }}
        {% endif %}
        
        View escalation queue: {{ escalation_url }}
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_escalation_assigned_html() -> str:
        """HTML template for escalation assigned notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #6610f2; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #f3e8ff; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .escalation { background-color: #e6ccff; padding: 15px; margin: 10px 0; border-left: 4px solid #6610f2; }
                .button { background-color: #6610f2; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>📈 Escalation Assigned to You</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>You have been assigned an escalated ticket that requires immediate attention.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }} (ESCALATED)<br>
                    <strong>Status:</strong> {{ ticket.status.replace('_', ' ').title() }}<br>
                    <strong>Customer:</strong> {{ ticket.created_by.full_name }} ({{ ticket.created_by.email }})<br>
                    <strong>Original Created:</strong> {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                </div>
                
                <div class="escalation">
                    <strong>📈 ESCALATION DETAILS:</strong><br>
                    <strong>Escalated:</strong> {{ metadata.escalated_at.strftime('%Y-%m-%d %H:%M UTC') }}<br>
                    <strong>Reason:</strong> {{ metadata.escalation_reason.replace('_', ' ').title() }}<br>
                    {% if metadata.time_elapsed %}<strong>Time Elapsed:</strong> {{ metadata.time_elapsed }}<br>{% endif %}
                    {% if metadata.ai_summary %}<strong>AI Summary:</strong> {{ metadata.ai_summary }}{% endif %}
                </div>
                
                {% if metadata.previous_attempts %}
                <p><strong>Previous Resolution Attempts:</strong></p>
                <ul>
                    {% for attempt in metadata.previous_attempts %}
                    <li>{{ attempt }}</li>
                    {% endfor %}
                </ul>
                {% endif %}
                
                <p>
                    <a href="{{ ticket_url }}" class="button">Handle Escalation</a>
                </p>
                
                <p><strong>This escalation requires priority attention.</strong></p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_escalation_assigned_text() -> str:
        """Text template for escalation assigned notification."""
        return """
        📈 Escalation Assigned to You
        
        Hello {{ user.first_name }},
        
        You have been assigned an escalated ticket that requires immediate attention.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }} (ESCALATED)
        Status: {{ ticket.status.replace('_', ' ').title() }}
        Customer: {{ ticket.created_by.full_name }} ({{ ticket.created_by.email }})
        Original Created: {{ ticket.created_at.strftime('%Y-%m-%d %H:%M UTC') }}
        
        ESCALATION DETAILS:
        Escalated: {{ metadata.escalated_at.strftime('%Y-%m-%d %H:%M UTC') }}
        Reason: {{ metadata.escalation_reason.replace('_', ' ').title() }}
        {% if metadata.time_elapsed %}Time Elapsed: {{ metadata.time_elapsed }}{% endif %}
        {% if metadata.ai_summary %}AI Summary: {{ metadata.ai_summary }}{% endif %}
        
        {% if metadata.previous_attempts %}
        Previous Resolution Attempts:
        {% for attempt in metadata.previous_attempts %}
        - {{ attempt }}
        {% endfor %}
        {% endif %}
        
        Handle escalation: {{ ticket_url }}
        
        This escalation requires priority attention.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_ai_resolution_html() -> str:
        """HTML template for AI resolution notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #20c997; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .ticket-info { background-color: #d1f2eb; padding: 15px; margin: 10px 0; border-radius: 5px; }
                .ai-info { background-color: #ccf2e8; padding: 15px; margin: 10px 0; border-left: 4px solid #20c997; }
                .button { background-color: #20c997; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
                .secondary-button { background-color: #6c757d; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; margin-left: 10px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>🤖 AI Resolved Your Ticket</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <p>Good news! Our AI assistant has successfully resolved your support ticket.</p>
                
                <div class="ticket-info">
                    <strong>Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}</strong><br>
                    <strong>Priority:</strong> {{ ticket.priority.title() }}<br>
                    <strong>Status:</strong> AI Resolved<br>
                    <strong>Resolution Time:</strong> {{ metadata.resolution_time }}<br>
                </div>
                
                <div class="ai-info">
                    <strong>🤖 AI RESOLUTION:</strong><br>
                    <strong>Confidence:</strong> {{ (metadata.confidence * 100)|round }}%<br>
                    <strong>Resolution Method:</strong> {{ metadata.resolution_method }}<br>
                    {% if metadata.kb_articles_used %}
                    <strong>Knowledge Base Articles Used:</strong> {{ metadata.kb_articles_used|length }} article(s)<br>
                    {% endif %}
                </div>
                
                <p><strong>Solution:</strong></p>
                <p>{{ metadata.ai_solution }}</p>
                
                {% if metadata.helpful_links %}
                <p><strong>Helpful Resources:</strong></p>
                <ul>
                    {% for link in metadata.helpful_links %}
                    <li><a href="{{ link.url }}">{{ link.title }}</a></li>
                    {% endfor %}
                </ul>
                {% endif %}
                
                <p>
                    <a href="{{ ticket_url }}" class="button">Mark as Resolved</a>
                    <a href="{{ reopen_url }}" class="secondary-button">Not Resolved? Escalate</a>
                </p>
                
                <p>If this solution worked for you, the ticket will be automatically closed in {{ tenant_settings.auto_close_hours }} hours. If you need further assistance, you can escalate to a human agent at any time.</p>
                
                <hr>
                <p><small>This is an automated notification from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_ai_resolution_text() -> str:
        """Text template for AI resolution notification."""
        return """
        🤖 AI Resolved Your Ticket
        
        Hello {{ user.first_name }},
        
        Good news! Our AI assistant has successfully resolved your support ticket.
        
        Ticket Details:
        ===============
        Ticket #{{ ticket.ticket_number }}: {{ ticket.title }}
        Priority: {{ ticket.priority.title() }}
        Status: AI Resolved
        Resolution Time: {{ metadata.resolution_time }}
        
        AI RESOLUTION:
        Confidence: {{ (metadata.confidence * 100)|round }}%
        Resolution Method: {{ metadata.resolution_method }}
        {% if metadata.kb_articles_used %}Knowledge Base Articles Used: {{ metadata.kb_articles_used|length }} article(s){% endif %}
        
        Solution:
        {{ metadata.ai_solution }}
        
        {% if metadata.helpful_links %}
        Helpful Resources:
        {% for link in metadata.helpful_links %}
        - {{ link.title }}: {{ link.url }}
        {% endfor %}
        {% endif %}
        
        Mark as resolved: {{ ticket_url }}
        Not resolved? Escalate: {{ reopen_url }}
        
        If this solution worked for you, the ticket will be automatically closed in {{ tenant_settings.auto_close_hours }} hours. If you need further assistance, you can escalate to a human agent at any time.
        
        ---
        This is an automated notification from {{ tenant.name }}.
        """
    
    @staticmethod
    def _get_system_announcement_html() -> str:
        """HTML template for system announcement notification."""
        return """
        <html>
        <head>
            <style>
                .header { background-color: #6f42c1; color: white; padding: 20px; text-align: center; }
                .content { padding: 20px; }
                .announcement { background-color: #f8f5ff; padding: 20px; margin: 15px 0; border-radius: 5px; border-left: 4px solid #6f42c1; }
                .button { background-color: #6f42c1; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="header">
                <h2>📢 {{ announcement.title }}</h2>
            </div>
            <div class="content">
                <p>Hello {{ user.first_name }},</p>
                
                <div class="announcement">
                    <strong>{{ announcement.type.replace('_', ' ').title() }}</strong><br><br>
                    {{ announcement.content }}
                    
                    {% if announcement.effective_date %}
                    <br><br>
                    <strong>Effective Date:</strong> {{ announcement.effective_date.strftime('%Y-%m-%d') }}
                    {% endif %}
                </div>
                
                {% if announcement.action_required %}
                <p><strong>⚠️ Action Required:</strong> {{ announcement.action_required }}</p>
                {% endif %}
                
                {% if announcement.learn_more_url %}
                <p>
                    <a href="{{ announcement.learn_more_url }}" class="button">Learn More</a>
                </p>
                {% endif %}
                
                <hr>
                <p><small>This is an official announcement from {{ tenant.name }}.</small></p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _get_system_announcement_text() -> str:
        """Text template for system announcement notification."""
        return """
        📢 {{ announcement.title }}
        
        Hello {{ user.first_name }},
        
        {{ announcement.type.replace('_', ' ').title() }}:
        
        {{ announcement.content }}
        
        {% if announcement.effective_date %}
        Effective Date: {{ announcement.effective_date.strftime('%Y-%m-%d') }}
        {% endif %}
        
        {% if announcement.action_required %}
        ⚠️ Action Required: {{ announcement.action_required }}
        {% endif %}
        
        {% if announcement.learn_more_url %}
        Learn More: {{ announcement.learn_more_url }}
        {% endif %}
        
        ---
        This is an official announcement from {{ tenant.name }}.
        """
