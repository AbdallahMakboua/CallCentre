"""Pydantic schemas for notifications module."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.modules.notifications.models import NotificationType


class NotificationBase(BaseModel):
    """Base schema for notifications."""
    
    type: NotificationType
    title: str = Field(..., max_length=255)
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class NotificationCreate(NotificationBase):
    """Schema for creating notifications."""
    
    user_id: uuid.UUID
    tenant_id: uuid.UUID


class NotificationUpdate(BaseModel):
    """Schema for updating notifications."""
    
    read_at: Optional[datetime] = None


class NotificationResponse(NotificationBase):
    """Schema for notification responses."""
    
    id: uuid.UUID
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="metadata_")
    read_at: Optional[datetime] = None
    email_sent: bool
    email_sent_at: Optional[datetime] = None
    created_at: datetime
    
    # Computed properties
    is_read: bool
    
    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    """Schema for paginated notification list responses."""
    
    notifications: list[NotificationResponse]
    total: int
    unread_count: int
    has_next: bool
    cursor: Optional[str] = None


class NotificationPreferenceBase(BaseModel):
    """Base schema for notification preferences."""
    
    notification_type: NotificationType
    in_app: bool = True
    email: bool = True


class NotificationPreferenceCreate(NotificationPreferenceBase):
    """Schema for creating notification preferences."""
    
    user_id: uuid.UUID
    tenant_id: uuid.UUID


class NotificationPreferenceUpdate(BaseModel):
    """Schema for updating notification preferences."""
    
    in_app: Optional[bool] = None
    email: Optional[bool] = None


class NotificationPreferenceResponse(NotificationPreferenceBase):
    """Schema for notification preference responses."""
    
    id: uuid.UUID
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class NotificationPreferencesResponse(BaseModel):
    """Schema for user's complete notification preferences."""
    
    user_id: uuid.UUID
    preferences: list[NotificationPreferenceResponse]
    
    # Helper method to get preference for a specific type
    def get_preference(self, notification_type: NotificationType) -> NotificationPreferenceResponse:
        """Get preference for a specific notification type."""
        for pref in self.preferences:
            if pref.notification_type == notification_type:
                return pref
        # Return default preferences if not found
        return NotificationPreferenceResponse(
            id=uuid.uuid4(),
            user_id=self.user_id,
            tenant_id=uuid.uuid4(),  # Will be set by the service
            notification_type=notification_type,
            in_app=True,
            email=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )


class EmailTemplateBase(BaseModel):
    """Base schema for email templates."""
    
    notification_type: NotificationType
    subject_template: str = Field(..., max_length=255)
    html_template: str
    text_template: str
    is_active: bool = True


class EmailTemplateCreate(EmailTemplateBase):
    """Schema for creating email templates."""
    
    tenant_id: uuid.UUID


class EmailTemplateUpdate(BaseModel):
    """Schema for updating email templates."""
    
    subject_template: Optional[str] = Field(None, max_length=255)
    html_template: Optional[str] = None
    text_template: Optional[str] = None
    is_active: Optional[bool] = None


class EmailTemplateResponse(EmailTemplateBase):
    """Schema for email template responses."""
    
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class EmailSendRequest(BaseModel):
    """Schema for email sending requests."""
    
    notification_id: uuid.UUID
    to_email: str
    to_name: str
    template_data: dict[str, Any] = Field(default_factory=dict)
    priority: str = Field(default="normal", pattern="^(high|normal|low)$")


class EmailSendResponse(BaseModel):
    """Schema for email send responses."""
    
    success: bool
    message_id: Optional[str] = None
    error: Optional[str] = None
    sent_at: Optional[datetime] = None


class BulkNotificationRequest(BaseModel):
    """Schema for sending notifications to multiple users."""
    
    user_ids: list[uuid.UUID] = Field(..., min_items=1, max_items=1000)
    notification_type: NotificationType
    title: str = Field(..., max_length=255)
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    send_email: bool = True


class BulkNotificationResponse(BaseModel):
    """Schema for bulk notification responses."""
    
    total_requested: int
    notifications_created: int
    emails_queued: int
    failed: int
    errors: list[str] = Field(default_factory=list)


class NotificationStatsResponse(BaseModel):
    """Schema for notification statistics."""
    
    total_notifications: int
    unread_notifications: int
    notifications_today: int
    notifications_this_week: int
    most_common_type: Optional[NotificationType] = None
    email_delivery_rate: float  # Percentage of emails successfully sent


class EmailTemplatePreview(BaseModel):
    """Schema for email template preview."""
    
    subject: str
    html_content: str
    text_content: str
    
    
class NotificationTestRequest(BaseModel):
    """Schema for testing notification sending."""
    
    notification_type: NotificationType
    user_id: uuid.UUID
    test_data: dict[str, Any] = Field(default_factory=dict)
    send_email: bool = True


# Webhook-related schemas for external integrations
class NotificationWebhookPayload(BaseModel):
    """Schema for notification webhook payloads."""
    
    event: str = "notification.created"
    notification_id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    notification_type: NotificationType
    title: str
    message: str
    metadata: dict[str, Any]
    created_at: datetime
    
    
class NotificationEventFilter(BaseModel):
    """Schema for filtering notification events."""
    
    types: Optional[list[NotificationType]] = None
    user_ids: Optional[list[uuid.UUID]] = None
    read_status: Optional[bool] = None  # None = all, True = read, False = unread
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    limit: int = Field(default=50, le=1000)
    cursor: Optional[str] = None
