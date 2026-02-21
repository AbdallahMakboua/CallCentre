"""Unit tests for notification tasks."""
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, Mock, patch

import pytest
from botocore.exceptions import ClientError

from app.modules.notifications.exceptions import EmailDeliveryError, RateLimitError
from app.modules.notifications.models import NotificationType
from app.modules.notifications.tasks import (
    EmailRateLimiter,
    build_email_context,
    send_notification_email,
    send_ses_email,
    test_email_delivery,
)


class TestEmailRateLimiter:
    """Test email rate limiting functionality."""
    
    @pytest.fixture
    def mock_redis(self):
        """Mock Redis client."""
        return Mock()
    
    @pytest.fixture
    def rate_limiter(self, mock_redis):
        """Create rate limiter instance."""
        return EmailRateLimiter(mock_redis)
    
    @pytest.mark.asyncio
    async def test_check_rate_limit_allowed(self, rate_limiter, mock_redis):
        """Test rate limit check when under limits."""
        # Mock Redis responses - under limits
        mock_redis.get.return_value = "5"  # Current minute count
        
        # Mock settings
        with patch('app.modules.notifications.tasks.settings') as mock_settings:
            mock_settings.EMAIL_RATE_LIMIT_PER_MINUTE = 50
            mock_settings.EMAIL_RATE_LIMIT_BURST = 100
            
            can_send, wait_seconds = await rate_limiter.check_rate_limit()
            
            assert can_send is True
            assert wait_seconds == 0
    
    @pytest.mark.asyncio
    async def test_check_rate_limit_per_minute_exceeded(self, rate_limiter, mock_redis):
        """Test rate limit check when per-minute limit exceeded."""
        # Mock Redis responses - over per-minute limit
        mock_redis.get.return_value = "51"
        
        with patch('app.modules.notifications.tasks.settings') as mock_settings:
            mock_settings.EMAIL_RATE_LIMIT_PER_MINUTE = 50
            
            can_send, wait_seconds = await rate_limiter.check_rate_limit()
            
            assert can_send is False
            assert wait_seconds > 0  # Should wait until next minute
    
    @pytest.mark.asyncio
    async def test_check_rate_limit_burst_exceeded(self, rate_limiter, mock_redis):
        """Test rate limit check when burst limit exceeded."""
        def mock_get(key):
            return "25"  # 25 per minute for 5 minutes = 125 total
        
        mock_redis.get.side_effect = mock_get
        
        with patch('app.modules.notifications.tasks.settings') as mock_settings:
            mock_settings.EMAIL_RATE_LIMIT_PER_MINUTE = 50
            mock_settings.EMAIL_RATE_LIMIT_BURST = 100
            
            can_send, wait_seconds = await rate_limiter.check_rate_limit()
            
            assert can_send is False
            assert wait_seconds == 60  # Wait 1 minute
    
    @pytest.mark.asyncio
    async def test_increment_counter(self, rate_limiter, mock_redis):
        """Test incrementing rate limit counter."""
        mock_pipe = Mock()
        mock_redis.pipeline.return_value = mock_pipe
        
        await rate_limiter.increment_counter()
        
        mock_pipe.incr.assert_called_once()
        mock_pipe.expire.assert_called_once()
        mock_pipe.execute.assert_called_once()


class TestEmailContext:
    """Test email context building."""
    
    def test_build_email_context_basic(self):
        """Test basic email context building."""
        # Mock objects
        notification = Mock()
        notification.metadata = {"ticket_id": "123", "priority": "high"}
        
        user = Mock()
        user.first_name = "John"
        user.email = "john@example.com"
        
        tenant = Mock()
        tenant.name = "Test Company"
        tenant.slug = "test-company"
        tenant.domain = None
        
        with patch('app.modules.notifications.tasks.settings') as mock_settings:
            mock_settings.ENVIRONMENT = "prod"
            
            context = build_email_context(notification, user, tenant)
            
            assert context["user"] == user
            assert context["tenant"] == tenant
            assert context["notification"] == notification
            assert context["metadata"] == notification.metadata
            assert "ticket_url" in context
            assert "test-company.prod.servicedesk.com" in context["ticket_url"]
    
    def test_build_email_context_custom_domain(self):
        """Test email context with custom domain."""
        notification = Mock()
        notification.metadata = {"escalation_id": "456"}
        
        user = Mock()
        tenant = Mock()
        tenant.domain = "support.company.com"
        tenant.slug = "company"
        
        context = build_email_context(notification, user, tenant)
        
        assert context["base_url"] == "https://support.company.com"
        assert "escalation_url" in context
        assert "support.company.com" in context["escalation_url"]
    
    def test_build_email_context_additional_context(self):
        """Test email context with additional context."""
        notification = Mock()
        notification.metadata = {}
        
        user = Mock()
        tenant = Mock()
        tenant.domain = None
        tenant.slug = "test"
        
        additional = {"custom_field": "custom_value", "override": "new_value"}
        
        context = build_email_context(notification, user, tenant, additional)
        
        assert context["custom_field"] == "custom_value"
        assert context["override"] == "new_value"


class TestSESEmailSending:
    """Test SES email sending functionality."""
    
    @pytest.fixture
    def mock_tenant(self):
        """Mock tenant object."""
        tenant = Mock()
        tenant.name = "Test Company"
        tenant.slug = "test"
        return tenant
    
    @pytest.mark.asyncio
    async def test_send_ses_email_success(self, mock_tenant):
        """Test successful SES email sending."""
        with patch('app.modules.notifications.tasks.ses_client') as mock_ses, \
             patch('app.modules.notifications.tasks.settings') as mock_settings:
            
            # Mock SES response
            mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
            
            # Mock settings
            mock_settings.SES_FROM_EMAIL = "noreply@test.com"
            mock_settings.SES_FROM_NAME = "Test System"
            mock_settings.SES_REPLY_TO_EMAIL = ""
            mock_settings.SES_CONFIGURATION_SET = ""
            
            message_id, sent_at = await send_ses_email(
                to_email="user@example.com",
                to_name="Test User",
                subject="Test Subject",
                html_content="<h1>Test HTML</h1>",
                text_content="Test Text",
                tenant=mock_tenant,
            )
            
            assert message_id == "test-message-id"
            assert isinstance(sent_at, datetime)
            mock_ses.send_email.assert_called_once()
            
            # Check email parameters
            call_args = mock_ses.send_email.call_args[1]
            assert call_args["Source"] == "Test Company Support <noreply@test.com>"
            assert "user@example.com" in str(call_args["Destination"]["ToAddresses"])
            assert call_args["Message"]["Subject"]["Data"] == "Test Subject"
    
    @pytest.mark.asyncio
    async def test_send_ses_email_with_configuration_set(self, mock_tenant):
        """Test SES email sending with configuration set."""
        with patch('app.modules.notifications.tasks.ses_client') as mock_ses, \
             patch('app.modules.notifications.tasks.settings') as mock_settings:
            
            mock_ses.send_email.return_value = {"MessageId": "test-message-id"}
            mock_settings.SES_FROM_EMAIL = "noreply@test.com"
            mock_settings.SES_FROM_NAME = "Test System"
            mock_settings.SES_REPLY_TO_EMAIL = "support@test.com"
            mock_settings.SES_CONFIGURATION_SET = "test-config-set"
            
            await send_ses_email(
                to_email="user@example.com",
                to_name="Test User",
                subject="Test Subject",
                html_content="<h1>Test HTML</h1>",
                text_content="Test Text",
                tenant=mock_tenant,
            )
            
            call_args = mock_ses.send_email.call_args[1]
            assert call_args["ConfigurationSetName"] == "test-config-set"
            assert call_args["ReplyToAddresses"] == ["support@test.com"]
    
    @pytest.mark.asyncio
    async def test_send_ses_email_client_error(self, mock_tenant):
        """Test SES client error handling."""
        with patch('app.modules.notifications.tasks.ses_client') as mock_ses:
            
            # Mock SES error
            mock_ses.send_email.side_effect = ClientError(
                {"Error": {"Code": "MessageRejected", "Message": "Test error"}},
                "SendEmail"
            )
            
            with pytest.raises(EmailDeliveryError, match="SES error"):
                await send_ses_email(
                    to_email="user@example.com",
                    to_name="Test User",
                    subject="Test Subject",
                    html_content="<h1>Test HTML</h1>",
                    text_content="Test Text",
                    tenant=mock_tenant,
                )
    
    @pytest.mark.asyncio
    async def test_send_ses_email_unexpected_error(self, mock_tenant):
        """Test unexpected error handling."""
        with patch('app.modules.notifications.tasks.ses_client') as mock_ses:
            
            # Mock unexpected error
            mock_ses.send_email.side_effect = Exception("Unexpected error")
            
            with pytest.raises(EmailDeliveryError, match="Unexpected error"):
                await send_ses_email(
                    to_email="user@example.com",
                    to_name="Test User",
                    subject="Test Subject",
                    html_content="<h1>Test HTML</h1>",
                    text_content="Test Text",
                    tenant=mock_tenant,
                )


class TestNotificationEmailTask:
    """Test the main notification email sending task."""
    
    @pytest.fixture
    def mock_notification(self):
        """Mock notification object."""
        notification = Mock()
        notification.id = uuid.uuid4()
        notification.user_id = uuid.uuid4()
        notification.tenant_id = uuid.uuid4()
        notification.type = NotificationType.ticket_created
        notification.title = "Test Notification"
        notification.message = "Test message"
        notification.metadata = {"ticket_id": "123"}
        notification.email_sent = False
        notification.email_sent_at = None
        return notification
    
    @pytest.fixture
    def mock_user(self):
        """Mock user object."""
        user = Mock()
        user.id = uuid.uuid4()
        user.email = "user@example.com"
        user.first_name = "Test"
        user.last_name = "User"
        user.full_name = "Test User"
        return user
    
    @pytest.fixture
    def mock_tenant(self):
        """Mock tenant object."""
        tenant = Mock()
        tenant.id = uuid.uuid4()
        tenant.name = "Test Company"
        tenant.slug = "test"
        tenant.domain = None
        return tenant
    
    @pytest.mark.asyncio
    async def test_send_notification_email_success(
        self, mock_notification, mock_user, mock_tenant
    ):
        """Test successful notification email sending."""
        with patch('app.modules.notifications.tasks.rate_limiter') as mock_rate_limiter, \
             patch('app.modules.notifications.tasks.get_db_session') as mock_get_db, \
             patch('app.modules.notifications.tasks.send_ses_email') as mock_send_ses:
            
            # Mock rate limiter allows sending
            mock_rate_limiter.check_rate_limit.return_value = (True, 0)
            mock_rate_limiter.increment_counter = AsyncMock()
            
            # Mock database session and queries
            mock_db = AsyncMock()
            mock_get_db.return_value.__aenter__.return_value = mock_db
            
            mock_service = Mock()
            mock_service.get_notification_by_id.return_value = mock_notification
            mock_service.render_email_template.return_value = (
                "Test Subject",
                "<h1>Test HTML</h1>",
                "Test Text"
            )
            
            # Mock database query results
            mock_db.execute.return_value.scalar_one_or_none.side_effect = [mock_user, mock_tenant]
            mock_db.commit = AsyncMock()
            
            # Mock SES sending
            mock_send_ses.return_value = ("message-id-123", datetime.utcnow())
            
            with patch('app.modules.notifications.tasks.NotificationService') as mock_service_class:
                mock_service_class.return_value = mock_service
                
                # Create a mock task with retry capabilities
                mock_task = Mock()
                mock_task.request.retries = 0
                
                # Call the task function directly (not via Celery)
                result = await send_notification_email.__wrapped__(
                    mock_task, str(mock_notification.id)
                )
                
                assert result["success"] is True
                assert "message_id" in result
                mock_rate_limiter.increment_counter.assert_called_once()
                mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_send_notification_email_not_found(self):
        """Test notification email task when notification not found."""
        with patch('app.modules.notifications.tasks.rate_limiter') as mock_rate_limiter, \
             patch('app.modules.notifications.tasks.get_db_session') as mock_get_db:
            
            mock_rate_limiter.check_rate_limit.return_value = (True, 0)
            
            mock_db = AsyncMock()
            mock_get_db.return_value.__aenter__.return_value = mock_db
            
            mock_service = Mock()
            mock_service.get_notification_by_id.return_value = None
            
            with patch('app.modules.notifications.tasks.NotificationService') as mock_service_class:
                mock_service_class.return_value = mock_service
                
                mock_task = Mock()
                result = await send_notification_email.__wrapped__(
                    mock_task, str(uuid.uuid4())
                )
                
                assert result["success"] is False
                assert "not found" in result["error"]
    
    @pytest.mark.asyncio
    async def test_send_notification_email_already_sent(self, mock_notification):
        """Test notification email task when email already sent."""
        mock_notification.email_sent = True
        
        with patch('app.modules.notifications.tasks.rate_limiter') as mock_rate_limiter, \
             patch('app.modules.notifications.tasks.get_db_session') as mock_get_db:
            
            mock_rate_limiter.check_rate_limit.return_value = (True, 0)
            
            mock_db = AsyncMock()
            mock_get_db.return_value.__aenter__.return_value = mock_db
            
            mock_service = Mock()
            mock_service.get_notification_by_id.return_value = mock_notification
            
            with patch('app.modules.notifications.tasks.NotificationService') as mock_service_class:
                mock_service_class.return_value = mock_service
                
                mock_task = Mock()
                result = await send_notification_email.__wrapped__(
                    mock_task, str(mock_notification.id)
                )
                
                assert result["success"] is True
                assert "already sent" in result["message"]
    
    @pytest.mark.asyncio
    async def test_send_notification_email_rate_limited(self, mock_notification):
        """Test notification email task when rate limited."""
        with patch('app.modules.notifications.tasks.rate_limiter') as mock_rate_limiter:
            
            # Mock rate limiter blocks sending
            mock_rate_limiter.check_rate_limit.return_value = (False, 30)
            
            mock_task = Mock()
            mock_task.retry = Mock(side_effect=Exception("Retry called"))
            
            # Should raise retry exception
            with pytest.raises(Exception, match="Retry called"):
                await send_notification_email.__wrapped__(
                    mock_task, str(mock_notification.id)
                )
            
            mock_task.retry.assert_called_once_with(countdown=30)


class TestEmailDeliveryTest:
    """Test the email delivery test task."""
    
    @pytest.mark.asyncio
    async def test_test_email_delivery_success(self):
        """Test successful test email delivery."""
        tenant_id = str(uuid.uuid4())
        
        with patch('app.modules.notifications.tasks.get_db_session') as mock_get_db, \
             patch('app.modules.notifications.tasks.send_ses_email') as mock_send_ses:
            
            # Mock database session
            mock_db = AsyncMock()
            mock_get_db.return_value.__aenter__.return_value = mock_db
            
            # Mock tenant query
            mock_tenant = Mock()
            mock_tenant.id = uuid.UUID(tenant_id)
            mock_tenant.name = "Test Tenant"
            mock_tenant.slug = "test"
            mock_db.execute.return_value.scalar_one_or_none.return_value = mock_tenant
            
            # Mock SES sending
            mock_send_ses.return_value = ("test-message-id", datetime.utcnow())
            
            result = await test_email_delivery.__wrapped__(
                "test@example.com", tenant_id
            )
            
            assert result["success"] is True
            assert result["message_id"] == "test-message-id"
            assert "sent_at" in result
            mock_send_ses.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_test_email_delivery_tenant_not_found(self):
        """Test test email delivery when tenant not found."""
        tenant_id = str(uuid.uuid4())
        
        with patch('app.modules.notifications.tasks.get_db_session') as mock_get_db:
            
            mock_db = AsyncMock()
            mock_get_db.return_value.__aenter__.return_value = mock_db
            mock_db.execute.return_value.scalar_one_or_none.return_value = None
            
            result = await test_email_delivery.__wrapped__(
                "test@example.com", tenant_id
            )
            
            assert result["success"] is False
            assert "not found" in result["error"]
    
    @pytest.mark.asyncio
    async def test_test_email_delivery_error(self):
        """Test test email delivery with error."""
        tenant_id = str(uuid.uuid4())
        
        with patch('app.modules.notifications.tasks.get_db_session') as mock_get_db:
            
            mock_get_db.side_effect = Exception("Database error")
            
            result = await test_email_delivery.__wrapped__(
                "test@example.com", tenant_id
            )
            
            assert result["success"] is False
            assert "Database error" in result["error"]


@pytest.mark.asyncio
async def test_cleanup_old_notifications_task():
    """Test the cleanup old notifications task."""
    with patch('app.modules.notifications.tasks.get_db_session') as mock_get_db:
        
        mock_db = AsyncMock()
        mock_get_db.return_value.__aenter__.return_value = mock_db
        
        mock_service = Mock()
        mock_service.cleanup_old_notifications.return_value = 42
        
        with patch('app.modules.notifications.tasks.NotificationService') as mock_service_class:
            mock_service_class.return_value = mock_service
            
            from app.modules.notifications.tasks import cleanup_old_notifications
            result = await cleanup_old_notifications.__wrapped__()
            
            assert result["deleted_notifications"] == 42
            mock_service.cleanup_old_notifications.assert_called_once_with(
                days_old=90, batch_size=1000
            )