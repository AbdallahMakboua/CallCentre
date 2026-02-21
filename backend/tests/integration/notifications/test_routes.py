"""Integration tests for notification routes."""
import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.modules.auth.models import User, UserRole
from app.modules.notifications.models import (
    Notification,
    NotificationPreference,
    NotificationType,
)
from app.modules.tenants.models import Tenant


class TestNotificationRoutes:
    """Test notification API routes."""
    
    @pytest.fixture
    async def test_tenant(self, db: AsyncSession) -> Tenant:
        """Create test tenant."""
        tenant = Tenant(
            name="Test Company",
            slug="test-company",
            status="active",
            plan="free",
        )
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
        return tenant
    
    @pytest.fixture
    async def test_user(self, db: AsyncSession, test_tenant: Tenant) -> User:
        """Create test user."""
        user = User(
            tenant_id=test_tenant.id,
            email="test@example.com",
            password_hash="$2b$12$fake_hash",
            first_name="Test",
            last_name="User",
            role=UserRole.customer,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    @pytest.fixture
    async def admin_user(self, db: AsyncSession, test_tenant: Tenant) -> User:
        """Create admin test user."""
        user = User(
            tenant_id=test_tenant.id,
            email="admin@example.com",
            password_hash="$2b$12$fake_hash",
            first_name="Admin",
            last_name="User",
            role=UserRole.admin,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    @pytest.fixture
    async def test_notifications(
        self, db: AsyncSession, test_user: User
    ) -> list[Notification]:
        """Create test notifications."""
        notifications = []
        for i in range(5):
            notification = Notification(
                tenant_id=test_user.tenant_id,
                user_id=test_user.id,
                type=NotificationType.ticket_created,
                title=f"Test Notification {i}",
                message=f"Test message {i}",
                metadata={"test": f"data_{i}"},
                read_at=datetime.utcnow() if i < 2 else None,  # First 2 are read
            )
            db.add(notification)
            notifications.append(notification)
        
        await db.commit()
        for notif in notifications:
            await db.refresh(notif)
        
        return notifications
    
    @pytest.mark.asyncio
    async def test_get_notifications_success(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test getting user notifications."""
        # Mock authentication
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.get("/api/notifications/")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "notifications" in data
            assert "total" in data
            assert "unread_count" in data
            assert len(data["notifications"]) <= 50  # Default limit
            assert data["total"] >= 5
            assert data["unread_count"] == 3  # 3 unread notifications
    
    @pytest.mark.asyncio
    async def test_get_notifications_pagination(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test notification pagination."""
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            # Get first page with limit
            response = await client.get("/api/notifications/?limit=2")
            
            assert response.status_code == 200
            data = response.json()
            
            assert len(data["notifications"]) <= 2
            assert data["has_next"] in [True, False]
            
            if data["has_next"]:
                assert data["cursor"] is not None
                
                # Get next page
                next_response = await client.get(
                    f"/api/notifications/?limit=2&cursor={data['cursor']}"
                )
                
                assert next_response.status_code == 200
                next_data = next_response.json()
                assert len(next_data["notifications"]) >= 0
    
    @pytest.mark.asyncio
    async def test_get_notifications_unread_only(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test getting only unread notifications."""
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.get("/api/notifications/?unread_only=true")
            
            assert response.status_code == 200
            data = response.json()
            
            # All returned notifications should be unread
            for notification in data["notifications"]:
                assert notification["read_at"] is None
            
            assert data["unread_count"] == len(data["notifications"])
    
    @pytest.mark.asyncio
    async def test_mark_notification_read_success(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test marking a notification as read."""
        # Find an unread notification
        unread_notification = next(
            n for n in test_notifications if n.read_at is None
        )
        
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post(
                f"/api/notifications/{unread_notification.id}/read"
            )
            
            assert response.status_code == 200
            data = response.json()
            assert "marked as read" in data["message"].lower()
    
    @pytest.mark.asyncio
    async def test_mark_notification_read_not_found(
        self, client: AsyncClient, test_user: User
    ):
        """Test marking non-existent notification as read."""
        fake_id = uuid.uuid4()
        
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post(f"/api/notifications/{fake_id}/read")
            
            assert response.status_code == 404
            data = response.json()
            assert "not found" in data["detail"].lower()
    
    @pytest.mark.asyncio
    async def test_mark_all_notifications_read(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test marking all notifications as read."""
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post("/api/notifications/read-all")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "count" in data
            assert data["count"] >= 0
            assert "marked" in data["message"].lower()
    
    @pytest.mark.asyncio
    async def test_get_notification_stats(
        self, client: AsyncClient, test_user: User, test_notifications: list[Notification]
    ):
        """Test getting notification statistics."""
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.get("/api/notifications/stats")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "total_notifications" in data
            assert "unread_notifications" in data
            assert "notifications_today" in data
            assert "notifications_this_week" in data
            assert "email_delivery_rate" in data
            
            assert data["total_notifications"] >= 5
            assert data["unread_notifications"] >= 0
            assert isinstance(data["email_delivery_rate"], float)
    
    @pytest.mark.asyncio
    async def test_get_notification_preferences(
        self, client: AsyncClient, test_user: User
    ):
        """Test getting notification preferences."""
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.get("/api/notifications/preferences")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "user_id" in data
            assert "preferences" in data
            assert data["user_id"] == str(test_user.id)
    
    @pytest.mark.asyncio
    async def test_update_notification_preferences_success(
        self, client: AsyncClient, test_user: User
    ):
        """Test updating notification preferences."""
        preferences_update = {
            "ticket_created": {
                "in_app": True,
                "email": False
            },
            "ticket_assigned": {
                "in_app": False,
                "email": True
            }
        }
        
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.put(
                "/api/notifications/preferences",
                json=preferences_update
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert isinstance(data, list)
            assert len(data) >= 2  # At least 2 preferences updated
    
    @pytest.mark.asyncio
    async def test_get_email_templates_admin_only(
        self, client: AsyncClient, test_user: User, admin_user: User
    ):
        """Test getting email templates requires admin access."""
        # Test regular user is forbidden
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.get("/api/notifications/templates")
            
            assert response.status_code == 403
        
        # Test admin user can access
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = admin_user
            
            response = await client.get("/api/notifications/templates")
            
            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)
    
    @pytest.mark.asyncio
    async def test_preview_email_template(
        self, client: AsyncClient, admin_user: User
    ):
        """Test previewing email template."""
        test_data = {
            "ticket": {
                "ticket_number": "123",
                "title": "Test Ticket",
                "priority": "high",
                "status": "new"
            }
        }
        
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = admin_user
            
            response = await client.post(
                "/api/notifications/templates/ticket_created/preview",
                json=test_data
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert "subject" in data
            assert "html_content" in data
            assert "text_content" in data
            assert "Test Ticket" in data["subject"]
            assert "123" in data["subject"]
    
    @pytest.mark.asyncio
    async def test_send_bulk_notifications_admin_only(
        self, client: AsyncClient, test_user: User, admin_user: User, db: AsyncSession
    ):
        """Test bulk notification sending requires admin access."""
        # Create another user to send notification to
        another_user = User(
            tenant_id=test_user.tenant_id,
            email="another@example.com",
            password_hash="$2b$12$fake_hash",
            first_name="Another",
            last_name="User",
            role=UserRole.customer,
        )
        db.add(another_user)
        await db.commit()
        await db.refresh(another_user)
        
        bulk_request = {
            "user_ids": [str(test_user.id), str(another_user.id)],
            "notification_type": "system_announcement",
            "title": "System Maintenance",
            "message": "The system will be down for maintenance.",
            "send_email": False
        }
        
        # Test regular user is forbidden
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post(
                "/api/notifications/bulk",
                json=bulk_request
            )
            
            assert response.status_code == 403
        
        # Test admin user can send
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = admin_user
            
            response = await client.post(
                "/api/notifications/bulk",
                json=bulk_request
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert "total_requested" in data
            assert "notifications_created" in data
            assert data["total_requested"] == 2
    
    @pytest.mark.asyncio
    async def test_send_test_notification_admin_only(
        self, client: AsyncClient, test_user: User, admin_user: User
    ):
        """Test sending test notification requires admin access."""
        test_request = {
            "notification_type": "ticket_created",
            "user_id": str(test_user.id),
            "send_email": False,
            "test_data": {"test": "data"}
        }
        
        # Test regular user is forbidden
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post(
                "/api/notifications/test",
                json=test_request
            )
            
            assert response.status_code == 403
        
        # Test admin user can send
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = admin_user
            
            response = await client.post(
                "/api/notifications/test",
                json=test_request
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert "notification_id" in data
            assert "Test notification sent" in data["message"]
    
    @pytest.mark.asyncio
    async def test_test_email_delivery_admin_only(
        self, client: AsyncClient, test_user: User, admin_user: User
    ):
        """Test email delivery test requires admin access."""
        # Test regular user is forbidden
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = test_user
            
            response = await client.post(
                "/api/notifications/test-email?to_email=test@example.com"
            )
            
            assert response.status_code == 403
        
        # Test admin user can test
        with patch('app.dependencies.get_current_user') as mock_auth, \
             patch('app.modules.notifications.router.test_email_delivery') as mock_task:
            
            mock_auth.return_value = admin_user
            mock_task.delay.return_value.id = "task-123"
            
            response = await client.post(
                "/api/notifications/test-email?to_email=test@example.com"
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert "task_id" in data
            assert data["to_email"] == "test@example.com"
            mock_task.delay.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_notification_health_check(self, client: AsyncClient):
        """Test notification system health check."""
        with patch('app.modules.notifications.router.redis_client') as mock_redis:
            mock_redis.ping.return_value = True
            
            response = await client.get("/api/notifications/health")
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["status"] == "healthy"
            assert data["database"] == "connected"
            assert data["redis"] == "connected"
    
    @pytest.mark.asyncio
    async def test_notification_health_check_unhealthy(self, client: AsyncClient):
        """Test notification system health check when unhealthy."""
        with patch('app.modules.notifications.router.redis_client') as mock_redis:
            mock_redis.ping.side_effect = Exception("Redis connection failed")
            
            response = await client.get("/api/notifications/health")
            
            assert response.status_code == 503
            data = response.json()
            
            assert "unhealthy" in data["detail"].lower()


class TestNotificationPermissions:
    """Test notification permission and access controls."""
    
    @pytest.fixture
    async def tenant1(self, db: AsyncSession) -> Tenant:
        """Create first test tenant."""
        tenant = Tenant(
            name="Tenant 1",
            slug="tenant-1",
            status="active",
            plan="free",
        )
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
        return tenant
    
    @pytest.fixture
    async def tenant2(self, db: AsyncSession) -> Tenant:
        """Create second test tenant."""
        tenant = Tenant(
            name="Tenant 2",
            slug="tenant-2",
            status="active",
            plan="free",
        )
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
        return tenant
    
    @pytest.fixture
    async def user_tenant1(self, db: AsyncSession, tenant1: Tenant) -> User:
        """Create user in tenant 1."""
        user = User(
            tenant_id=tenant1.id,
            email="user1@example.com",
            password_hash="$2b$12$fake_hash",
            first_name="User",
            last_name="One",
            role=UserRole.customer,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    @pytest.fixture
    async def user_tenant2(self, db: AsyncSession, tenant2: Tenant) -> User:
        """Create user in tenant 2."""
        user = User(
            tenant_id=tenant2.id,
            email="user2@example.com",
            password_hash="$2b$12$fake_hash",
            first_name="User",
            last_name="Two",
            role=UserRole.customer,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    @pytest.mark.asyncio
    async def test_tenant_isolation_notifications(
        self, 
        client: AsyncClient,
        db: AsyncSession,
        user_tenant1: User,
        user_tenant2: User
    ):
        """Test that users can only see notifications from their own tenant."""
        # Create notifications for both users
        notif1 = Notification(
            tenant_id=user_tenant1.tenant_id,
            user_id=user_tenant1.id,
            type=NotificationType.ticket_created,
            title="Tenant 1 Notification",
            message="This is for tenant 1",
        )
        notif2 = Notification(
            tenant_id=user_tenant2.tenant_id,
            user_id=user_tenant2.id,
            type=NotificationType.ticket_created,
            title="Tenant 2 Notification",
            message="This is for tenant 2",
        )
        
        db.add_all([notif1, notif2])
        await db.commit()
        
        # User from tenant 1 should only see their notifications
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = user_tenant1
            
            response = await client.get("/api/notifications/")
            
            assert response.status_code == 200
            data = response.json()
            
            # Should only see notifications from tenant 1
            notification_titles = [n["title"] for n in data["notifications"]]
            assert "Tenant 1 Notification" in notification_titles
            assert "Tenant 2 Notification" not in notification_titles
    
    @pytest.mark.asyncio
    async def test_cross_tenant_notification_access_denied(
        self,
        client: AsyncClient,
        db: AsyncSession,
        user_tenant1: User,
        user_tenant2: User
    ):
        """Test that users cannot access notifications from other tenants."""
        # Create notification for user in tenant 2
        notif2 = Notification(
            tenant_id=user_tenant2.tenant_id,
            user_id=user_tenant2.id,
            type=NotificationType.ticket_created,
            title="Cross-tenant test",
            message="Should not be accessible",
        )
        db.add(notif2)
        await db.commit()
        await db.refresh(notif2)
        
        # User from tenant 1 tries to mark tenant 2's notification as read
        with patch('app.dependencies.get_current_user') as mock_auth:
            mock_auth.return_value = user_tenant1
            
            response = await client.post(f"/api/notifications/{notif2.id}/read")
            
            # Should fail - notification not found (due to tenant isolation)
            assert response.status_code == 404


# Import patch for mocking
from unittest.mock import patch