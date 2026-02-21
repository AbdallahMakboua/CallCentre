"""Unit tests for notification service."""
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User, UserRole
from app.modules.notifications.exceptions import NotificationError, TemplateError
from app.modules.notifications.models import NotificationType
from app.modules.notifications.service import NotificationService, TemplateRenderer
from app.modules.tenants.models import Tenant


class TestTemplateRenderer:
    """Test template rendering functionality."""
    
    def test_render_simple_template(self):
        """Test rendering a simple template."""
        renderer = TemplateRenderer()
        template = "Hello {{ name }}!"
        context = {"name": "World"}
        
        result = renderer.render(template, context)
        assert result == "Hello World!"
    
    def test_render_with_filters(self):
        """Test rendering with custom filters."""
        renderer = TemplateRenderer()
        template = "{{ name|title }} has {{ count|round }} items"
        context = {"name": "john", "count": 3.7}
        
        result = renderer.render(template, context)
        assert result == "John has 4 items"
    
    def test_render_with_loops(self):
        """Test rendering templates with loops."""
        renderer = TemplateRenderer()
        template = "{% for item in items %}{{ item }}{% if not loop.last %}, {% endif %}{% endfor %}"
        context = {"items": ["apple", "banana", "cherry"]}
        
        result = renderer.render(template, context)
        assert result == "apple, banana, cherry"
    
    def test_render_template_error(self):
        """Test template rendering error handling."""
        renderer = TemplateRenderer()
        template = "{{ undefined_var.missing_attr }}"
        context = {}
        
        with pytest.raises(TemplateError):
            renderer.render(template, context)


class TestNotificationService:
    """Test notification service functionality."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        return AsyncMock(spec=AsyncSession)
    
    @pytest.fixture
    def service(self, mock_db):
        """Create notification service instance."""
        return NotificationService(mock_db)
    
    @pytest.fixture
    def mock_user(self):
        """Mock user object."""
        user = Mock(spec=User)
        user.id = uuid.uuid4()
        user.tenant_id = uuid.uuid4()
        user.email = "test@example.com"
        user.first_name = "Test"
        user.last_name = "User"
        user.full_name = "Test User"
        user.role = UserRole.customer
        return user
    
    @pytest.fixture
    def mock_tenant(self):
        """Mock tenant object."""
        tenant = Mock(spec=Tenant)
        tenant.id = uuid.uuid4()
        tenant.name = "Test Tenant"
        tenant.slug = "test-tenant"
        return tenant
    
    @pytest.mark.asyncio
    async def test_create_notification_success(self, service, mock_db, mock_user):
        """Test successful notification creation."""
        # Mock user preferences - defaults to enabled
        mock_db.execute.return_value.scalars.return_value.all.return_value = []
        mock_db.flush = AsyncMock()
        mock_db.refresh = AsyncMock()
        
        # Mock notification object
        from app.modules.notifications.models import Notification
        mock_notification = Mock(spec=Notification)
        mock_notification.id = uuid.uuid4()
        mock_notification.user_id = mock_user.id
        mock_notification.tenant_id = mock_user.tenant_id
        mock_notification.type = NotificationType.ticket_created
        mock_notification.title = "Test Notification"
        mock_notification.message = "Test message"
        mock_notification.metadata = {}
        mock_notification.read_at = None
        mock_notification.email_sent = False
        mock_notification.created_at = datetime.utcnow()
        
        with patch('app.modules.notifications.service.Notification') as mock_notification_class:
            mock_notification_class.return_value = mock_notification
            
            result = await service.create_notification(
                user_id=mock_user.id,
                tenant_id=mock_user.tenant_id,
                notification_type=NotificationType.ticket_created,
                title="Test Notification",
                message="Test message",
                send_email=False,  # Skip email for this test
            )
            
            assert result.title == "Test Notification"
            assert result.message == "Test message"
            mock_db.add.assert_called_once()
            mock_db.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_notification_with_email(self, service, mock_db, mock_user):
        """Test notification creation with email sending."""
        # Mock user preferences - email enabled
        mock_db.execute.return_value.scalars.return_value.all.return_value = []
        mock_db.flush = AsyncMock()
        mock_db.refresh = AsyncMock()
        
        from app.modules.notifications.models import Notification
        mock_notification = Mock(spec=Notification)
        mock_notification.id = uuid.uuid4()
        
        with patch('app.modules.notifications.service.Notification') as mock_notification_class, \
             patch('app.modules.notifications.tasks.send_notification_email') as mock_email_task:
            
            mock_notification_class.return_value = mock_notification
            mock_email_task.delay = Mock()
            
            await service.create_notification(
                user_id=mock_user.id,
                tenant_id=mock_user.tenant_id,
                notification_type=NotificationType.ticket_created,
                title="Test Notification",
                message="Test message",
                send_email=True,
            )
            
            # Should queue email task
            mock_email_task.delay.assert_called_once_with(str(mock_notification.id))
    
    @pytest.mark.asyncio
    async def test_get_user_notifications_pagination(self, service, mock_db, mock_user):
        """Test getting user notifications with pagination."""
        # Mock notifications
        mock_notifications = []
        for i in range(5):
            notif = Mock()
            notif.id = uuid.uuid4()
            notif.created_at = datetime.utcnow() - timedelta(minutes=i)
            mock_notifications.append(notif)
        
        # Mock database queries
        mock_db.execute.return_value.scalars.return_value.all.return_value = mock_notifications
        mock_db.execute.return_value.scalar.return_value = 5  # Total count
        
        result = await service.get_user_notifications(
            user_id=mock_user.id,
            tenant_id=mock_user.tenant_id,
            limit=3,
        )
        
        assert len(result.notifications) <= 3
        assert result.total >= 0
        assert result.unread_count >= 0
    
    @pytest.mark.asyncio
    async def test_mark_notification_as_read(self, service, mock_db, mock_user):
        """Test marking notification as read."""
        notification_id = uuid.uuid4()
        
        # Mock successful update
        mock_result = Mock()
        mock_result.rowcount = 1
        mock_db.execute.return_value = mock_result
        mock_db.commit = AsyncMock()
        
        result = await service.mark_notification_as_read(
            notification_id=notification_id,
            user_id=mock_user.id,
            tenant_id=mock_user.tenant_id,
        )
        
        assert result is True
        mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_mark_notification_as_read_not_found(self, service, mock_db, mock_user):
        """Test marking non-existent notification as read."""
        notification_id = uuid.uuid4()
        
        # Mock no rows updated
        mock_result = Mock()
        mock_result.rowcount = 0
        mock_db.execute.return_value = mock_result
        mock_db.commit = AsyncMock()
        
        result = await service.mark_notification_as_read(
            notification_id=notification_id,
            user_id=mock_user.id,
            tenant_id=mock_user.tenant_id,
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_notification_stats(self, service, mock_db, mock_user):
        """Test getting notification statistics."""
        # Mock stat queries
        mock_db.execute.return_value.scalar.side_effect = [
            10,  # total
            3,   # unread
            2,   # today
            5,   # this week
            7,   # email sent
        ]
        
        # Mock most common type query
        mock_type_result = Mock()
        mock_type_result.first.return_value = (NotificationType.ticket_created, 5)
        mock_db.execute.return_value = mock_type_result
        
        result = await service.get_notification_stats(
            user_id=mock_user.id,
            tenant_id=mock_user.tenant_id,
        )
        
        assert result.total_notifications == 10
        assert result.unread_notifications == 3
        assert result.notifications_today == 2
        assert result.notifications_this_week == 5
        assert result.email_delivery_rate == 70.0  # 7/10 * 100
    
    @pytest.mark.asyncio
    async def test_render_email_template_default(self, service, mock_db, mock_user, mock_tenant):
        """Test rendering default email template."""
        # Mock no custom template found
        mock_db.execute.return_value.scalar_one_or_none.return_value = None
        
        context = {
            "user": mock_user,
            "tenant": mock_tenant,
            "ticket": {
                "ticket_number": "123",
                "title": "Test Ticket",
                "priority": "high",
                "status": "new",
            }
        }
        
        subject, html, text = await service.render_email_template(
            tenant_id=mock_tenant.id,
            notification_type=NotificationType.ticket_created,
            context=context,
        )
        
        assert "Test Ticket" in subject
        assert "123" in subject
        assert "Test User" in html
        assert "Test Tenant" in html
        assert "Test User" in text
    
    @pytest.mark.asyncio
    async def test_render_email_template_custom(self, service, mock_db, mock_user, mock_tenant):
        """Test rendering custom email template."""
        # Mock custom template found
        mock_template = Mock()
        mock_template.subject_template = "Custom: {{ ticket.title }}"
        mock_template.html_template = "<h1>{{ ticket.title }}</h1><p>{{ user.first_name }}</p>"
        mock_template.text_template = "{{ ticket.title }}\n{{ user.first_name }}"
        
        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_template
        
        context = {
            "user": mock_user,
            "tenant": mock_tenant,
            "ticket": {"title": "Custom Test Ticket"}
        }
        
        subject, html, text = await service.render_email_template(
            tenant_id=mock_tenant.id,
            notification_type=NotificationType.ticket_created,
            context=context,
        )
        
        assert subject == "Custom: Custom Test Ticket"
        assert "<h1>Custom Test Ticket</h1>" in html
        assert "Test" in html  # user first name
        assert "Custom Test Ticket" in text
        assert "Test" in text  # user first name
    
    @pytest.mark.asyncio
    async def test_bulk_create_notifications(self, service, mock_db):
        """Test bulk notification creation."""
        from app.modules.notifications.schemas import NotificationCreate
        
        notifications = [
            NotificationCreate(
                user_id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                type=NotificationType.ticket_created,
                title=f"Test {i}",
                message=f"Message {i}",
            ) for i in range(3)
        ]
        
        # Mock successful creation for all notifications
        with patch.object(service, 'create_notification') as mock_create:
            mock_create.side_effect = [
                Mock(id=uuid.uuid4(), title=f"Test {i}")
                for i in range(3)
            ]
            
            result = await service.bulk_create_notifications(
                notifications=notifications,
                send_emails=False,
            )
            
            assert len(result) == 3
            assert mock_create.call_count == 3
    
    @pytest.mark.asyncio
    async def test_cleanup_old_notifications(self, service, mock_db):
        """Test cleaning up old notifications."""
        # Mock old notification IDs
        old_ids = [uuid.uuid4() for _ in range(5)]
        mock_db.execute.return_value = [(id,) for id in old_ids]
        
        # Mock notifications to delete
        mock_notifications = [Mock() for _ in range(5)]
        mock_db.execute.return_value.scalars.return_value = mock_notifications
        mock_db.delete = AsyncMock()
        mock_db.commit = AsyncMock()
        
        deleted_count = await service.cleanup_old_notifications(days_old=90)
        
        assert deleted_count == 5
        assert mock_db.delete.call_count == 5
        mock_db.commit.assert_called_once()


@pytest.mark.asyncio 
async def test_notification_preferences_default_behavior():
    """Test that default notification preferences work correctly."""
    from app.modules.notifications.schemas import NotificationPreferencesResponse
    
    user_id = uuid.uuid4()
    preferences_response = NotificationPreferencesResponse(
        user_id=user_id,
        preferences=[],  # No custom preferences
    )
    
    # Should return default preferences for any notification type
    pref = preferences_response.get_preference(NotificationType.ticket_created)
    assert pref.in_app is True
    assert pref.email is True
    assert pref.notification_type == NotificationType.ticket_created