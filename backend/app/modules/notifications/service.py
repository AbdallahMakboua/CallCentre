"""Notification service layer for managing notifications and email templates."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Optional, Sequence

from jinja2 import Environment, BaseLoader, Template, TemplateError
from sqlalchemy import and_, desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.modules.auth.models import User
from app.modules.notifications.exceptions import NotificationError, TemplateError
from app.modules.notifications.models import (
    EmailTemplate,
    Notification,
    NotificationPreference,
    NotificationType,
)
from app.modules.notifications.schemas import (
    EmailTemplateResponse,
    NotificationCreate,
    NotificationListResponse,
    NotificationPreferenceCreate,
    NotificationPreferenceResponse,
    NotificationResponse,
    NotificationStatsResponse,
)
from app.modules.tenants.models import Tenant


class TemplateRenderer:
    """Jinja2 template renderer for email templates."""
    
    def __init__(self) -> None:
        """Initialize template renderer."""
        self.env = Environment(
            loader=BaseLoader(),
            autoescape=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        # Add custom filters
        self.env.filters['title'] = str.title
        self.env.filters['round'] = round
    
    def render(self, template_str: str, context: dict[str, Any]) -> str:
        """
        Render a template string with the given context.
        
        Args:
            template_str: Template string with Jinja2 syntax
            context: Variables to use in template rendering
            
        Returns:
            Rendered template string
            
        Raises:
            TemplateError: If template rendering fails
        """
        try:
            template = self.env.from_string(template_str)
            return template.render(context)
        except TemplateError as e:
            raise TemplateError(f"Template rendering failed: {str(e)}") from e
        except Exception as e:
            raise TemplateError(f"Unexpected template error: {str(e)}") from e


class NotificationService:
    """Service for managing notifications, preferences, and templates."""
    
    def __init__(self, db: AsyncSession) -> None:
        """Initialize notification service."""
        self.db = db
        self.renderer = TemplateRenderer()
    
    async def create_notification(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        notification_type: NotificationType,
        title: str,
        message: str,
        metadata: Optional[dict[str, Any]] = None,
        send_email: bool = True,
    ) -> NotificationResponse:
        """
        Create a new notification.
        
        Args:
            user_id: ID of user to notify
            tenant_id: ID of tenant
            notification_type: Type of notification
            title: Notification title
            message: Notification message
            metadata: Additional context data
            send_email: Whether to send email notification
            
        Returns:
            Created notification
            
        Raises:
            NotificationError: If notification creation fails
        """
        try:
            # Check user preferences
            preferences = await self.get_user_preferences(user_id, tenant_id)
            user_pref = preferences.get_preference(notification_type)
            
            # Create notification if in-app is enabled
            if user_pref.in_app:
                notification = Notification(
                    user_id=user_id,
                    tenant_id=tenant_id,
                    type=notification_type,
                    title=title,
                    message=message,
                    metadata_=metadata or {},
                )
                self.db.add(notification)
                await self.db.flush()
                await self.db.refresh(notification)
                
                # Queue email if enabled and requested
                if send_email and user_pref.email:
                    from app.modules.notifications.tasks import send_notification_email
                    send_notification_email.delay(str(notification.id))
                
                return NotificationResponse.model_validate(notification)
            else:
                # Even if in-app is disabled, send email if enabled
                if send_email and user_pref.email:
                    # Create a minimal notification record for email tracking
                    notification = Notification(
                        user_id=user_id,
                        tenant_id=tenant_id,
                        type=notification_type,
                        title=title,
                        message=message,
                        metadata_=metadata or {},
                        read_at=datetime.utcnow(),  # Mark as read since not showing in-app
                    )
                    self.db.add(notification)
                    await self.db.flush()
                    await self.db.refresh(notification)
                    
                    from app.modules.notifications.tasks import send_notification_email
                    send_notification_email.delay(str(notification.id))
                    
                    return NotificationResponse.model_validate(notification)
                else:
                    raise NotificationError("Notification not sent - disabled in preferences")
                
        except Exception as e:
            await self.db.rollback()
            raise NotificationError(f"Failed to create notification: {str(e)}") from e
    
    async def get_user_notifications(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        limit: int = 50,
        cursor: Optional[str] = None,
        unread_only: bool = False,
    ) -> NotificationListResponse:
        """
        Get paginated notifications for a user.
        
        Args:
            user_id: ID of user
            tenant_id: ID of tenant
            limit: Maximum number of notifications to return
            cursor: Pagination cursor (timestamp)
            unread_only: Only return unread notifications
            
        Returns:
            Paginated notification list
        """
        query = (
            select(Notification)
            .where(
                and_(
                    Notification.user_id == user_id,
                    Notification.tenant_id == tenant_id,
                )
            )
            .order_by(desc(Notification.created_at))
            .limit(limit + 1)
        )
        
        if unread_only:
            query = query.where(Notification.read_at.is_(None))
        
        if cursor:
            try:
                cursor_time = datetime.fromisoformat(cursor.replace('Z', '+00:00'))
                query = query.where(Notification.created_at < cursor_time)
            except ValueError:
                pass  # Invalid cursor, ignore
        
        result = await self.db.execute(query)
        notifications = result.scalars().all()
        
        # Check if there are more results
        has_next = len(notifications) > limit
        if has_next:
            notifications = notifications[:-1]
        
        # Get total count and unread count
        total_query = select(func.count(Notification.id)).where(
            and_(
                Notification.user_id == user_id,
                Notification.tenant_id == tenant_id,
            )
        )
        if unread_only:
            total_query = total_query.where(Notification.read_at.is_(None))
        
        unread_query = select(func.count(Notification.id)).where(
            and_(
                Notification.user_id == user_id,
                Notification.tenant_id == tenant_id,
                Notification.read_at.is_(None),
            )
        )
        
        total_result = await self.db.execute(total_query)
        unread_result = await self.db.execute(unread_query)
        
        total = total_result.scalar() or 0
        unread_count = unread_result.scalar() or 0
        
        # Generate next cursor
        next_cursor = None
        if has_next and notifications:
            next_cursor = notifications[-1].created_at.isoformat()
        
        notification_responses = [
            NotificationResponse.model_validate(n) for n in notifications
        ]
        
        return NotificationListResponse(
            notifications=notification_responses,
            total=total,
            unread_count=unread_count,
            has_next=has_next,
            cursor=next_cursor,
        )
    
    async def mark_notification_as_read(
        self,
        notification_id: uuid.UUID,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> bool:
        """
        Mark a notification as read.
        
        Args:
            notification_id: ID of notification to mark as read
            user_id: ID of user (for security check)
            tenant_id: ID of tenant (for security check)
            
        Returns:
            True if notification was marked as read, False if not found
        """
        result = await self.db.execute(
            update(Notification)
            .where(
                and_(
                    Notification.id == notification_id,
                    Notification.user_id == user_id,
                    Notification.tenant_id == tenant_id,
                    Notification.read_at.is_(None),
                )
            )
            .values(read_at=datetime.utcnow())
        )
        await self.db.commit()
        return result.rowcount > 0
    
    async def mark_all_notifications_as_read(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> int:
        """
        Mark all notifications as read for a user.
        
        Args:
            user_id: ID of user
            tenant_id: ID of tenant
            
        Returns:
            Number of notifications marked as read
        """
        result = await self.db.execute(
            update(Notification)
            .where(
                and_(
                    Notification.user_id == user_id,
                    Notification.tenant_id == tenant_id,
                    Notification.read_at.is_(None),
                )
            )
            .values(read_at=datetime.utcnow())
        )
        await self.db.commit()
        return result.rowcount
    
    async def get_notification_stats(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> NotificationStatsResponse:
        """
        Get notification statistics for a user.
        
        Args:
            user_id: ID of user
            tenant_id: ID of tenant
            
        Returns:
            Notification statistics
        """
        base_filter = and_(
            Notification.user_id == user_id,
            Notification.tenant_id == tenant_id,
        )
        
        # Total notifications
        total_query = select(func.count(Notification.id)).where(base_filter)
        
        # Unread notifications
        unread_query = select(func.count(Notification.id)).where(
            and_(base_filter, Notification.read_at.is_(None))
        )
        
        # Notifications today
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_query = select(func.count(Notification.id)).where(
            and_(base_filter, Notification.created_at >= today)
        )
        
        # Notifications this week
        week_ago = today - timedelta(days=7)
        week_query = select(func.count(Notification.id)).where(
            and_(base_filter, Notification.created_at >= week_ago)
        )
        
        # Most common notification type
        type_query = (
            select(Notification.type, func.count(Notification.id).label("count"))
            .where(base_filter)
            .group_by(Notification.type)
            .order_by(desc("count"))
            .limit(1)
        )
        
        # Email delivery rate
        email_sent_query = select(func.count(Notification.id)).where(
            and_(base_filter, Notification.email_sent == True)
        )
        
        # Execute all queries
        total_result = await self.db.execute(total_query)
        unread_result = await self.db.execute(unread_query)
        today_result = await self.db.execute(today_query)
        week_result = await self.db.execute(week_query)
        type_result = await self.db.execute(type_query)
        email_result = await self.db.execute(email_sent_query)
        
        total = total_result.scalar() or 0
        unread = unread_result.scalar() or 0
        today_count = today_result.scalar() or 0
        week_count = week_result.scalar() or 0
        email_sent = email_result.scalar() or 0
        
        most_common_type = None
        type_row = type_result.first()
        if type_row:
            most_common_type = type_row[0]
        
        # Calculate email delivery rate
        delivery_rate = 0.0
        if total > 0:
            delivery_rate = (email_sent / total) * 100
        
        return NotificationStatsResponse(
            total_notifications=total,
            unread_notifications=unread,
            notifications_today=today_count,
            notifications_this_week=week_count,
            most_common_type=most_common_type,
            email_delivery_rate=delivery_rate,
        )
    
    async def get_user_preferences(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> NotificationPreferencesResponse:
        """Get all notification preferences for a user."""
        from app.modules.notifications.schemas import NotificationPreferencesResponse
        
        query = select(NotificationPreference).where(
            and_(
                NotificationPreference.user_id == user_id,
                NotificationPreference.tenant_id == tenant_id,
            )
        )
        
        result = await self.db.execute(query)
        preferences = result.scalars().all()
        
        preference_responses = [
            NotificationPreferenceResponse.model_validate(p) for p in preferences
        ]
        
        return NotificationPreferencesResponse(
            user_id=user_id,
            preferences=preference_responses,
        )
    
    async def update_user_preferences(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        preferences: dict[NotificationType, dict[str, bool]],
    ) -> list[NotificationPreferenceResponse]:
        """
        Update notification preferences for a user.
        
        Args:
            user_id: ID of user
            tenant_id: ID of tenant
            preferences: Dict mapping notification types to preference settings
            
        Returns:
            Updated preferences
        """
        updated_preferences = []
        
        for notification_type, settings in preferences.items():
            # Check if preference exists
            query = select(NotificationPreference).where(
                and_(
                    NotificationPreference.user_id == user_id,
                    NotificationPreference.tenant_id == tenant_id,
                    NotificationPreference.notification_type == notification_type,
                )
            )
            result = await self.db.execute(query)
            preference = result.scalar_one_or_none()
            
            if preference:
                # Update existing preference
                if "in_app" in settings:
                    preference.in_app = settings["in_app"]
                if "email" in settings:
                    preference.email = settings["email"]
                preference.updated_at = datetime.utcnow()
            else:
                # Create new preference
                preference = NotificationPreference(
                    user_id=user_id,
                    tenant_id=tenant_id,
                    notification_type=notification_type,
                    in_app=settings.get("in_app", True),
                    email=settings.get("email", True),
                )
                self.db.add(preference)
            
            updated_preferences.append(preference)
        
        await self.db.commit()
        
        return [
            NotificationPreferenceResponse.model_validate(p) 
            for p in updated_preferences
        ]
    
    async def get_email_template(
        self,
        tenant_id: uuid.UUID,
        notification_type: NotificationType,
    ) -> Optional[EmailTemplateResponse]:
        """Get email template for a tenant and notification type."""
        query = select(EmailTemplate).where(
            and_(
                EmailTemplate.tenant_id == tenant_id,
                EmailTemplate.notification_type == notification_type,
                EmailTemplate.is_active == True,
            )
        )
        
        result = await self.db.execute(query)
        template = result.scalar_one_or_none()
        
        if template:
            return EmailTemplateResponse.model_validate(template)
        return None
    
    async def create_email_template(
        self,
        tenant_id: uuid.UUID,
        notification_type: NotificationType,
        subject_template: str,
        html_template: str,
        text_template: str,
    ) -> EmailTemplateResponse:
        """Create a custom email template for a tenant."""
        template = EmailTemplate(
            tenant_id=tenant_id,
            notification_type=notification_type,
            subject_template=subject_template,
            html_template=html_template,
            text_template=text_template,
        )
        
        self.db.add(template)
        await self.db.commit()
        await self.db.refresh(template)
        
        return EmailTemplateResponse.model_validate(template)
    
    async def render_email_template(
        self,
        tenant_id: uuid.UUID,
        notification_type: NotificationType,
        context: dict[str, Any],
    ) -> tuple[str, str, str]:
        """
        Render email template for a notification.
        
        Args:
            tenant_id: ID of tenant
            notification_type: Type of notification
            context: Template context data
            
        Returns:
            Tuple of (subject, html_content, text_content)
            
        Raises:
            TemplateError: If template rendering fails
        """
        # Try to get custom template first
        template = await self.get_email_template(tenant_id, notification_type)
        
        if not template:
            # Use default template
            default_templates = EmailTemplate.get_default_templates()
            if notification_type not in default_templates:
                raise TemplateError(f"No template found for {notification_type}")
            
            default = default_templates[notification_type]
            subject_template = default["subject"]
            html_template = default["html"]
            text_template = default["text"]
        else:
            subject_template = template.subject_template
            html_template = template.html_template
            text_template = template.text_template
        
        try:
            subject = self.renderer.render(subject_template, context)
            html_content = self.renderer.render(html_template, context)
            text_content = self.renderer.render(text_template, context)
            
            return subject, html_content, text_content
        except Exception as e:
            raise TemplateError(f"Failed to render template: {str(e)}") from e
    
    async def get_notification_by_id(
        self,
        notification_id: uuid.UUID,
        include_user: bool = False,
        include_tenant: bool = False,
    ) -> Optional[Notification]:
        """Get notification by ID with optional related data."""
        query = select(Notification).where(Notification.id == notification_id)
        
        if include_user:
            query = query.options(selectinload(Notification.user))
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def bulk_create_notifications(
        self,
        notifications: list[NotificationCreate],
        send_emails: bool = True,
    ) -> list[NotificationResponse]:
        """Create multiple notifications efficiently."""
        created_notifications = []
        
        for notif_data in notifications:
            try:
                notification = await self.create_notification(
                    user_id=notif_data.user_id,
                    tenant_id=notif_data.tenant_id,
                    notification_type=notif_data.type,
                    title=notif_data.title,
                    message=notif_data.message,
                    metadata=notif_data.metadata,
                    send_email=send_emails,
                )
                created_notifications.append(notification)
            except NotificationError:
                # Skip failed notifications but continue processing
                continue
        
        return created_notifications
    
    async def cleanup_old_notifications(
        self,
        days_old: int = 90,
        batch_size: int = 1000,
    ) -> int:
        """
        Delete old read notifications to keep database clean.
        
        Args:
            days_old: Delete notifications older than this many days
            batch_size: Process deletions in batches
            
        Returns:
            Number of notifications deleted
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days_old)
        
        # Only delete read notifications that are old
        query = select(Notification.id).where(
            and_(
                Notification.created_at < cutoff_date,
                Notification.read_at.is_not(None),
            )
        ).limit(batch_size)
        
        result = await self.db.execute(query)
        notification_ids = [row[0] for row in result]
        
        if notification_ids:
            delete_query = select(Notification).where(
                Notification.id.in_(notification_ids)
            )
            notifications = await self.db.execute(delete_query)
            for notification in notifications.scalars():
                await self.db.delete(notification)
            
            await self.db.commit()
        
        return len(notification_ids)
