"""API router for notifications module."""
from __future__ import annotations

import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.notifications.exceptions import NotificationError, TemplateError
from app.modules.notifications.models import NotificationType
from app.modules.notifications.schemas import (
    BulkNotificationRequest,
    BulkNotificationResponse,
    EmailTemplateCreate,
    EmailTemplatePreview,
    EmailTemplateResponse,
    EmailTemplateUpdate,
    NotificationEventFilter,
    NotificationListResponse,
    NotificationPreferenceUpdate,
    NotificationPreferencesResponse,
    NotificationResponse,
    NotificationStatsResponse,
    NotificationTestRequest,
)
from app.modules.notifications.service import NotificationService
from app.modules.notifications.tasks import send_notification_email, test_email_delivery

router = APIRouter()


@router.get(
    "/",
    response_model=NotificationListResponse,
    summary="Get user notifications",
    description="Retrieve paginated notifications for the current user"
)
async def get_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, ge=1, le=100, description="Number of notifications to retrieve"),
    cursor: Optional[str] = Query(None, description="Pagination cursor"),
    unread_only: bool = Query(False, description="Only return unread notifications"),
) -> NotificationListResponse:
    """Get paginated notifications for the current user."""
    service = NotificationService(db)
    
    try:
        return await service.get_user_notifications(
            user_id=current_user.id,
            tenant_id=current_user.tenant_id,
            limit=limit,
            cursor=cursor,
            unread_only=unread_only,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve notifications: {str(e)}"
        )


@router.post(
    "/{notification_id}/read",
    summary="Mark notification as read",
    description="Mark a specific notification as read"
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Mark a notification as read."""
    service = NotificationService(db)
    
    success = await service.mark_notification_as_read(
        notification_id=notification_id,
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found or already read"
        )
    
    return {"message": "Notification marked as read"}


@router.post(
    "/read-all",
    summary="Mark all notifications as read",
    description="Mark all notifications as read for the current user"
)
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Mark all notifications as read for the current user."""
    service = NotificationService(db)
    
    count = await service.mark_all_notifications_as_read(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
    )
    
    return {
        "message": f"Marked {count} notifications as read",
        "count": count,
    }


@router.get(
    "/stats",
    response_model=NotificationStatsResponse,
    summary="Get notification statistics",
    description="Get notification statistics for the current user"
)
async def get_notification_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationStatsResponse:
    """Get notification statistics."""
    service = NotificationService(db)
    
    try:
        return await service.get_notification_stats(
            user_id=current_user.id,
            tenant_id=current_user.tenant_id,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve statistics: {str(e)}"
        )


@router.get(
    "/preferences",
    response_model=NotificationPreferencesResponse,
    summary="Get notification preferences",
    description="Get notification preferences for the current user"
)
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationPreferencesResponse:
    """Get user's notification preferences."""
    service = NotificationService(db)
    
    return await service.get_user_preferences(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
    )


@router.put(
    "/preferences",
    response_model=list[NotificationPreferenceUpdate],
    summary="Update notification preferences",
    description="Update notification preferences for the current user"
)
async def update_notification_preferences(
    preferences: dict[NotificationType, NotificationPreferenceUpdate],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationPreferenceUpdate]:
    """Update user's notification preferences."""
    service = NotificationService(db)
    
    try:
        # Convert preference updates to dict format
        preference_dict = {}
        for notification_type, update in preferences.items():
            preference_dict[notification_type] = {}
            if update.in_app is not None:
                preference_dict[notification_type]["in_app"] = update.in_app
            if update.email is not None:
                preference_dict[notification_type]["email"] = update.email
        
        updated_preferences = await service.update_user_preferences(
            user_id=current_user.id,
            tenant_id=current_user.tenant_id,
            preferences=preference_dict,
        )
        
        return updated_preferences
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update preferences: {str(e)}"
        )


# Admin-only endpoints for managing email templates
@router.get(
    "/templates",
    response_model=list[EmailTemplateResponse],
    summary="Get email templates",
    description="Get all email templates for the tenant (admin only)"
)
async def get_email_templates(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[EmailTemplateResponse]:
    """Get email templates for tenant (admin only)."""
    if current_user.role not in ["admin", "agent"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    service = NotificationService(db)
    templates = []
    
    # Get all notification types and check for custom templates
    for notification_type in NotificationType:
        template = await service.get_email_template(
            tenant_id=current_user.tenant_id,
            notification_type=notification_type,
        )
        if template:
            templates.append(template)
    
    return templates


@router.get(
    "/templates/{notification_type}",
    response_model=EmailTemplateResponse,
    summary="Get specific email template",
    description="Get email template for a specific notification type (admin only)"
)
async def get_email_template(
    notification_type: NotificationType,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailTemplateResponse:
    """Get email template for specific notification type."""
    if current_user.role not in ["admin", "agent"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    service = NotificationService(db)
    template = await service.get_email_template(
        tenant_id=current_user.tenant_id,
        notification_type=notification_type,
    )
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email template not found"
        )
    
    return template


@router.post(
    "/templates",
    response_model=EmailTemplateResponse,
    summary="Create email template",
    description="Create a custom email template for the tenant (admin only)"
)
async def create_email_template(
    template_data: EmailTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailTemplateResponse:
    """Create a custom email template."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    service = NotificationService(db)
    
    try:
        return await service.create_email_template(
            tenant_id=current_user.tenant_id,
            notification_type=template_data.notification_type,
            subject_template=template_data.subject_template,
            html_template=template_data.html_template,
            text_template=template_data.text_template,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create email template: {str(e)}"
        )


@router.post(
    "/templates/{notification_type}/preview",
    response_model=EmailTemplatePreview,
    summary="Preview email template",
    description="Preview email template with sample data (admin only)"
)
async def preview_email_template(
    notification_type: NotificationType,
    test_data: dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailTemplatePreview:
    """Preview email template with test data."""
    if current_user.role not in ["admin", "agent"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    service = NotificationService(db)
    
    try:
        # Add user and tenant to test data
        context = {
            "user": current_user,
            "tenant": {"name": "Test Tenant", "slug": "test"},
            **test_data
        }
        
        subject, html_content, text_content = await service.render_email_template(
            tenant_id=current_user.tenant_id,
            notification_type=notification_type,
            context=context,
        )
        
        return EmailTemplatePreview(
            subject=subject,
            html_content=html_content,
            text_content=text_content,
        )
    except TemplateError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Template rendering error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to preview template: {str(e)}"
        )


@router.post(
    "/bulk",
    response_model=BulkNotificationResponse,
    summary="Send bulk notifications",
    description="Send notifications to multiple users (admin only)"
)
async def send_bulk_notifications(
    request: BulkNotificationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BulkNotificationResponse:
    """Send notifications to multiple users."""
    if current_user.role not in ["admin", "agent"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )
    
    service = NotificationService(db)
    
    try:
        from app.modules.notifications.schemas import NotificationCreate
        
        # Create notification objects for each user
        notifications = []
        for user_id in request.user_ids:
            notifications.append(NotificationCreate(
                user_id=user_id,
                tenant_id=current_user.tenant_id,
                type=request.notification_type,
                title=request.title,
                message=request.message,
                metadata=request.metadata,
            ))
        
        # Send notifications
        created_notifications = await service.bulk_create_notifications(
            notifications=notifications,
            send_emails=request.send_email,
        )
        
        return BulkNotificationResponse(
            total_requested=len(request.user_ids),
            notifications_created=len(created_notifications),
            emails_queued=len(created_notifications) if request.send_email else 0,
            failed=len(request.user_ids) - len(created_notifications),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send bulk notifications: {str(e)}"
        )


@router.post(
    "/test",
    summary="Test notification sending",
    description="Send a test notification (admin only)"
)
async def test_notification_sending(
    request: NotificationTestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Send a test notification."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    service = NotificationService(db)
    
    try:
        # Create test notification
        notification = await service.create_notification(
            user_id=request.user_id,
            tenant_id=current_user.tenant_id,
            notification_type=request.notification_type,
            title="Test Notification",
            message="This is a test notification to verify the system is working correctly.",
            metadata=request.test_data,
            send_email=request.send_email,
        )
        
        return {
            "message": "Test notification sent successfully",
            "notification_id": str(notification.id),
            "email_queued": request.send_email,
        }
    except NotificationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send test notification: {str(e)}"
        )


@router.post(
    "/test-email",
    summary="Test email delivery",
    description="Test email delivery configuration (admin only)"
)
async def test_email_delivery_endpoint(
    to_email: str = Query(..., description="Email address to send test to"),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Test email delivery configuration."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    try:
        # Queue test email delivery task
        result = test_email_delivery.delay(
            to_email=to_email,
            tenant_id=str(current_user.tenant_id),
        )
        
        return {
            "message": "Test email queued for delivery",
            "task_id": result.id,
            "to_email": to_email,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue test email: {str(e)}"
        )


# Health check endpoint for notification system
@router.get(
    "/health",
    summary="Notification system health check",
    description="Check the health of the notification system"
)
async def notification_health_check(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Health check for notification system."""
    try:
        # Test database connectivity
        from sqlalchemy import text
        await db.execute(text("SELECT 1"))
        
        # Test Redis connectivity (for rate limiting)
        from app.modules.notifications.tasks import redis_client
        redis_client.ping()
        
        return {
            "status": "healthy",
            "database": "connected",
            "redis": "connected",
            "message": "Notification system is operational",
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Notification system unhealthy: {str(e)}"
        )
