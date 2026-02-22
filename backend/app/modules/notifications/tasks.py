"""Celery tasks for email notifications with rate limiting."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

import boto3
import redis
from botocore.exceptions import BotoCoreError, ClientError
from celery import current_app as celery_app
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from app.config import settings
from app.database import get_db_session
from app.modules.auth.models import User
from app.modules.notifications.exceptions import EmailDeliveryError, RateLimitError
from app.modules.notifications.models import Notification
from app.modules.notifications.service import NotificationService
from app.modules.tenants.models import Tenant

logger = logging.getLogger(__name__)

# Redis client for rate limiting
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

# SES client
ses_client = boto3.client(
    'ses',
    region_name=settings.AWS_REGION,
)


class EmailRateLimiter:
    """Redis-based rate limiter for email sending."""
    
    def __init__(self, redis_client: redis.Redis) -> None:
        """Initialize rate limiter."""
        self.redis = redis_client
        self.rate_limit_key = "email_rate_limit"
        self.burst_limit_key = "email_burst_limit"
    
    async def check_rate_limit(self) -> tuple[bool, int]:
        """
        Check if we can send an email without exceeding rate limits.
        
        Returns:
            Tuple of (can_send, wait_seconds)
        """
        current_time = datetime.utcnow()
        minute_window = current_time.replace(second=0, microsecond=0)
        
        # Check per-minute rate limit
        minute_key = f"{self.rate_limit_key}:{minute_window.timestamp()}"
        minute_count = self.redis.get(minute_key)
        
        if minute_count and int(minute_count) >= settings.EMAIL_RATE_LIMIT_PER_MINUTE:
            # Wait until next minute
            next_minute = minute_window + timedelta(minutes=1)
            wait_seconds = int((next_minute - current_time).total_seconds())
            return False, wait_seconds
        
        # Check burst limit (last 5 minutes)
        burst_count = 0
        for i in range(5):
            burst_window = minute_window - timedelta(minutes=i)
            burst_key = f"{self.rate_limit_key}:{burst_window.timestamp()}"
            count = self.redis.get(burst_key)
            if count:
                burst_count += int(count)
        
        if burst_count >= settings.EMAIL_RATE_LIMIT_BURST:
            return False, 60  # Wait 1 minute before retrying
        
        return True, 0
    
    async def increment_counter(self) -> None:
        """Increment the rate limit counter."""
        current_time = datetime.utcnow()
        minute_window = current_time.replace(second=0, microsecond=0)
        minute_key = f"{self.rate_limit_key}:{minute_window.timestamp()}"
        
        pipe = self.redis.pipeline()
        pipe.incr(minute_key)
        pipe.expire(minute_key, 300)  # Expire after 5 minutes
        pipe.execute()


rate_limiter = EmailRateLimiter(redis_client)


def build_email_context(
    notification: Notification,
    user: User,
    tenant: Tenant,
    additional_context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Build template context for email rendering.
    
    Args:
        notification: Notification object
        user: User receiving the notification
        tenant: Tenant context
        additional_context: Additional context variables
        
    Returns:
        Template context dictionary
    """
    base_url = f"https://{tenant.slug}.{settings.ENVIRONMENT}.servicedesk.com"
    if tenant.domain:
        base_url = f"https://{tenant.domain}"
    
    context = {
        "user": user,
        "tenant": tenant,
        "notification": notification,
        "metadata": notification.metadata_,
        "base_url": base_url,
        "settings": settings,
    }
    
    # Add notification-specific URLs
    if "ticket_id" in notification.metadata_:
        context["ticket_url"] = f"{base_url}/tickets/{notification.metadata_['ticket_id']}"
    
    if "escalation_id" in notification.metadata_:
        context["escalation_url"] = f"{base_url}/escalations/{notification.metadata_['escalation_id']}"
    
    if additional_context:
        context.update(additional_context)
    
    return context


async def send_ses_email(
    to_email: str,
    to_name: str,
    subject: str,
    html_content: str,
    text_content: str,
    tenant: Tenant,
) -> tuple[str, datetime]:
    """
    Send email via AWS SES.
    
    Args:
        to_email: Recipient email
        to_name: Recipient name
        subject: Email subject
        html_content: HTML email content
        text_content: Plain text email content
        tenant: Tenant context
        
    Returns:
        Tuple of (message_id, sent_at)
        
    Raises:
        EmailDeliveryError: If email sending fails
    """
    from_email = settings.SES_FROM_EMAIL
    from_name = settings.SES_FROM_NAME
    reply_to = settings.SES_REPLY_TO_EMAIL or from_email
    
    # Customize from name with tenant name
    if tenant.name:
        from_name = f"{tenant.name} Support"
    
    try:
        # Prepare email parameters
        email_params = {
            'Source': f"{from_name} <{from_email}>",
            'Destination': {
                'ToAddresses': [f"{to_name} <{to_email}>"]
            },
            'Message': {
                'Subject': {
                    'Data': subject,
                    'Charset': 'UTF-8'
                },
                'Body': {
                    'Html': {
                        'Data': html_content,
                        'Charset': 'UTF-8'
                    },
                    'Text': {
                        'Data': text_content,
                        'Charset': 'UTF-8'
                    }
                }
            },
            'ReplyToAddresses': [reply_to],
        }
        
        # Add configuration set if specified
        if settings.SES_CONFIGURATION_SET:
            email_params['ConfigurationSetName'] = settings.SES_CONFIGURATION_SET
        
        # Send email
        response = ses_client.send_email(**email_params)
        message_id = response['MessageId']
        sent_at = datetime.utcnow()
        
        logger.info(
            f"Email sent successfully to {to_email}, MessageId: {message_id}"
        )
        
        return message_id, sent_at
        
    except (BotoCoreError, ClientError) as e:
        error_message = str(e)
        logger.error(f"SES error sending email to {to_email}: {error_message}")
        raise EmailDeliveryError(f"SES error: {error_message}") from e
    except Exception as e:
        error_message = str(e)
        logger.error(f"Unexpected error sending email to {to_email}: {error_message}")
        raise EmailDeliveryError(f"Unexpected error: {error_message}") from e


@celery_app.task(bind=True, max_retries=settings.NOTIFICATION_MAX_RETRIES)
async def send_notification_email(self, notification_id: str) -> dict[str, Any]:
    """
    Send email notification with rate limiting and retry logic.
    
    Args:
        notification_id: ID of notification to send
        
    Returns:
        Email sending result
    """
    try:
        # Check rate limits
        can_send, wait_seconds = await rate_limiter.check_rate_limit()
        if not can_send:
            logger.info(f"Rate limit exceeded, retrying in {wait_seconds} seconds")
            raise self.retry(countdown=wait_seconds)
        
        # Get notification and related data
        async with get_db_session() as db:
            notification_service = NotificationService(db)
            
            notification = await notification_service.get_notification_by_id(
                uuid.UUID(notification_id),
                include_user=True,
            )
            
            if not notification:
                logger.error(f"Notification {notification_id} not found")
                return {"success": False, "error": "Notification not found"}
            
            if notification.email_sent:
                logger.info(f"Email for notification {notification_id} already sent")
                return {"success": True, "message": "Email already sent"}
            
            # Get user and tenant
            user_query = select(User).where(User.id == notification.user_id)
            user_result = await db.execute(user_query)
            user = user_result.scalar_one_or_none()
            
            if not user:
                logger.error(f"User {notification.user_id} not found")
                return {"success": False, "error": "User not found"}
            
            tenant_query = select(Tenant).where(Tenant.id == notification.tenant_id)
            tenant_result = await db.execute(tenant_query)
            tenant = tenant_result.scalar_one_or_none()
            
            if not tenant:
                logger.error(f"Tenant {notification.tenant_id} not found")
                return {"success": False, "error": "Tenant not found"}
            
            # Build template context
            context = build_email_context(notification, user, tenant)
            
            # Render email template
            try:
                subject, html_content, text_content = await notification_service.render_email_template(
                    tenant.id,
                    notification.type,
                    context,
                )
            except Exception as e:
                logger.error(f"Template rendering failed for notification {notification_id}: {str(e)}")
                return {"success": False, "error": f"Template error: {str(e)}"}
            
            # Send email via SES
            try:
                message_id, sent_at = await send_ses_email(
                    to_email=user.email,
                    to_name=user.full_name,
                    subject=subject,
                    html_content=html_content,
                    text_content=text_content,
                    tenant=tenant,
                )
                
                # Update notification record
                notification.email_sent = True
                notification.email_sent_at = sent_at
                await db.commit()
                
                # Increment rate limit counter
                await rate_limiter.increment_counter()
                
                return {
                    "success": True,
                    "message_id": message_id,
                    "sent_at": sent_at.isoformat(),
                }
                
            except EmailDeliveryError as e:
                logger.error(f"Email delivery failed for notification {notification_id}: {str(e)}")
                # Retry with exponential backoff
                retry_countdown = settings.NOTIFICATION_RETRY_DELAY * (2 ** self.request.retries)
                raise self.retry(countdown=retry_countdown, exc=e)
    
    except Exception as e:
        logger.error(f"Unexpected error processing notification {notification_id}: {str(e)}")
        if self.request.retries < settings.NOTIFICATION_MAX_RETRIES:
            retry_countdown = settings.NOTIFICATION_RETRY_DELAY * (2 ** self.request.retries)
            raise self.retry(countdown=retry_countdown, exc=e)
        else:
            return {"success": False, "error": str(e)}


@celery_app.task
async def send_bulk_notification_emails(notification_ids: list[str]) -> dict[str, Any]:
    """
    Send multiple email notifications in batch with rate limiting.
    
    Args:
        notification_ids: List of notification IDs to process
        
    Returns:
        Batch processing results
    """
    results = {
        "total": len(notification_ids),
        "successful": 0,
        "failed": 0,
        "rate_limited": 0,
        "errors": [],
    }
    
    for notification_id in notification_ids:
        try:
            # Check rate limits before processing each email
            can_send, wait_seconds = await rate_limiter.check_rate_limit()
            if not can_send:
                results["rate_limited"] += 1
                # Queue the notification for later processing
                send_notification_email.apply_async(
                    args=[notification_id],
                    countdown=wait_seconds,
                )
                continue
            
            # Process notification
            result = await send_notification_email(notification_id)
            if result.get("success"):
                results["successful"] += 1
            else:
                results["failed"] += 1
                results["errors"].append(f"{notification_id}: {result.get('error', 'Unknown error')}")
                
        except Exception as e:
            results["failed"] += 1
            results["errors"].append(f"{notification_id}: {str(e)}")
            logger.error(f"Error processing notification {notification_id}: {str(e)}")
    
    logger.info(f"Bulk email processing complete: {results}")
    return results


@celery_app.task
async def cleanup_old_notifications() -> dict[str, int]:
    """
    Cleanup task to remove old read notifications.
    
    Returns:
        Cleanup statistics
    """
    try:
        async with get_db_session() as db:
            notification_service = NotificationService(db)
            
            # Clean up notifications older than 90 days
            deleted_count = await notification_service.cleanup_old_notifications(
                days_old=90,
                batch_size=1000,
            )
            
            logger.info(f"Cleaned up {deleted_count} old notifications")
            
            return {
                "deleted_notifications": deleted_count,
            }
            
    except Exception as e:
        logger.error(f"Error during notification cleanup: {str(e)}")
        return {
            "deleted_notifications": 0,
            "error": str(e),
        }


@celery_app.task
async def send_digest_emails() -> dict[str, Any]:
    """
    Send daily/weekly digest emails to users with notification summaries.
    
    Returns:
        Digest email sending results
    """
    try:
        results = {
            "daily_digests_sent": 0,
            "weekly_digests_sent": 0,
            "errors": [],
        }
        
        # This would implement digest logic - sending summaries of notifications
        # For now, just return empty results
        logger.info("Digest email task executed (not implemented)")
        
        return results
        
    except Exception as e:
        logger.error(f"Error sending digest emails: {str(e)}")
        return {
            "daily_digests_sent": 0,
            "weekly_digests_sent": 0,
            "errors": [str(e)],
        }


@celery_app.task
async def test_email_delivery(
    to_email: str,
    tenant_id: str,
    notification_type: str = "system_announcement",
) -> dict[str, Any]:
    """
    Test email delivery for troubleshooting purposes.
    
    Args:
        to_email: Email address to send test to
        tenant_id: ID of tenant
        notification_type: Type of test notification
        
    Returns:
        Test delivery results
    """
    try:
        async with get_db_session() as db:
            # Get tenant
            tenant_query = select(Tenant).where(Tenant.id == uuid.UUID(tenant_id))
            tenant_result = await db.execute(tenant_query)
            tenant = tenant_result.scalar_one_or_none()
            
            if not tenant:
                return {"success": False, "error": "Tenant not found"}
            
            # Create test context
            context = {
                "user": {"first_name": "Test", "full_name": "Test User"},
                "tenant": tenant,
                "base_url": f"https://{tenant.slug}.{settings.ENVIRONMENT}.servicedesk.com",
                "announcement": {
                    "title": "Email Delivery Test",
                    "content": "This is a test email to verify delivery configuration.",
                    "type": "maintenance",
                },
            }
            
            # Use simple test template
            subject = "Email Delivery Test - {{ tenant.name }}"
            html_content = """
            <html>
            <body>
                <h2>Email Test Successful!</h2>
                <p>Hello {{ user.first_name }},</p>
                <p>This email confirms that email delivery is working correctly for {{ tenant.name }}.</p>
                <p>Test performed at: {{ now }}</p>
            </body>
            </html>
            """
            text_content = """
            Email Test Successful!
            
            Hello {{ user.first_name }},
            
            This email confirms that email delivery is working correctly for {{ tenant.name }}.
            
            Test performed at: {{ now }}
            """
            
            # Add current time to context
            context["now"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            
            # Render templates
            notification_service = NotificationService(db)
            rendered_subject = notification_service.renderer.render(subject, context)
            rendered_html = notification_service.renderer.render(html_content, context)
            rendered_text = notification_service.renderer.render(text_content, context)
            
            # Send test email
            message_id, sent_at = await send_ses_email(
                to_email=to_email,
                to_name="Test User",
                subject=rendered_subject,
                html_content=rendered_html,
                text_content=rendered_text,
                tenant=tenant,
            )
            
            return {
                "success": True,
                "message_id": message_id,
                "sent_at": sent_at.isoformat(),
                "message": "Test email sent successfully",
            }
            
    except Exception as e:
        logger.error(f"Test email delivery failed: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }
