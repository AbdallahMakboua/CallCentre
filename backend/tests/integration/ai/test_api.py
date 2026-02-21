"""Integration tests for AI API endpoints."""
from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.modules.ai.models import AIConversation, AIEscalation
from app.modules.ai.schemas import ChatRequest, IntentClassificationResponse
from app.modules.tickets.models import Ticket


class TestAIChatEndpoints:
    """Test AI chat API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_tenant_id(self):
        """Mock tenant ID."""
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_user_id(self):
        """Mock user ID."""
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_ticket_id(self):
        """Mock ticket ID."""
        return uuid.uuid4()
    
    @pytest.fixture
    def sample_chat_request(self, mock_ticket_id, mock_user_id):
        """Sample chat request."""
        return {
            "message": "I can't log into my email account",
            "ticket_id": str(mock_ticket_id),
            "user_id": str(mock_user_id),
            "priority": "medium"
        }
    
    @pytest.fixture
    def mock_auth_dependencies(self, mock_tenant_id, mock_user_id):
        """Mock authentication dependencies."""
        def override_get_current_tenant_id():
            return mock_tenant_id
        
        def override_get_current_user_id():
            return mock_user_id
        
        app.dependency_overrides.update({
            "app.dependencies.get_current_tenant_id": override_get_current_tenant_id,
            "app.dependencies.get_current_user_id": override_get_current_user_id,
        })
        
        yield
        
        # Clean up
        app.dependency_overrides.clear()
    
    @pytest.mark.asyncio
    async def test_chat_with_ai_success(
        self, 
        client, 
        sample_chat_request, 
        mock_auth_dependencies,
        mock_tenant_id,
        mock_ticket_id
    ):
        """Test successful AI chat."""
        with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
            with patch('app.modules.ai.router.get_db_session') as mock_session:
                # Mock ticket exists
                mock_ticket = Ticket(
                    id=mock_ticket_id,
                    tenant_id=mock_tenant_id,
                    title="Email issue",
                    status="open"
                )
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = mock_ticket
                
                # Mock AI service response
                mock_conversation = AIConversation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=mock_ticket_id,
                    user_id=uuid.UUID(sample_chat_request["user_id"]),
                    status="active",
                    intent="email_setup",
                    confidence=0.85
                )
                
                mock_ai_service.return_value.handle_chat_request = AsyncMock(
                    return_value=mock_conversation
                )
                
                response = client.post("/ai/chat", json=sample_chat_request)
                
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "active"
                assert data["intent"] == "email_setup"
                assert data["confidence"] == 0.85
    
    @pytest.mark.asyncio
    async def test_chat_with_ai_ticket_not_found(
        self, 
        client, 
        sample_chat_request, 
        mock_auth_dependencies
    ):
        """Test AI chat with non-existent ticket."""
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock ticket not found
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = None
            
            response = client.post("/ai/chat", json=sample_chat_request)
            
            assert response.status_code == 404
            assert "Ticket not found" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_classify_intent_success(self, client, mock_auth_dependencies):
        """Test successful intent classification."""
        with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
            mock_ai_service.return_value.classify_intent = AsyncMock(
                return_value=IntentClassificationResponse(
                    intent="password_reset",
                    confidence=0.92,
                    raw_response="password_reset|0.92"
                )
            )
            
            response = client.post(
                "/ai/classify-intent", 
                params={"message": "I forgot my password"}
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["intent"] == "password_reset"
            assert data["confidence"] == 0.92
    
    @pytest.mark.asyncio
    async def test_stream_chat_response(self, client, sample_chat_request, mock_auth_dependencies):
        """Test streaming chat response."""
        with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
            # Mock intent classification and KB context
            mock_ai_service.return_value.classify_intent = AsyncMock(
                return_value=IntentClassificationResponse(
                    intent="email_setup",
                    confidence=0.9,
                    raw_response="email_setup|0.9"
                )
            )
            mock_ai_service.return_value.get_kb_context = AsyncMock(return_value=[])
            
            # Mock streaming response
            async def mock_stream():
                from app.modules.ai.schemas import ChatStreamResponse
                yield ChatStreamResponse(chunk="Hello, I can help", complete=False)
                yield ChatStreamResponse(chunk=" with email setup.", complete=False)
                yield ChatStreamResponse(chunk="", complete=True, confidence=0.85)
            
            mock_ai_service.return_value.stream_ai_response = AsyncMock(return_value=mock_stream())
            
            response = client.post("/ai/chat/stream", json=sample_chat_request)
            
            assert response.status_code == 200
            assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    
    @pytest.mark.asyncio
    async def test_get_conversation_history_success(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test getting conversation history."""
        conversation_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
                # Mock conversation exists
                mock_conversation = AIConversation(
                    id=conversation_id,
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    user_id=uuid.uuid4(),
                    status="active"
                )
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = mock_conversation
                
                # Mock messages
                mock_ai_service.return_value.get_conversation_messages = AsyncMock(
                    return_value=[]
                )
                
                response = client.get(f"/ai/conversations/{conversation_id}")
                
                assert response.status_code == 200
                data = response.json()
                assert data["conversation"]["id"] == str(conversation_id)
                assert data["conversation"]["status"] == "active"
                assert data["messages"] == []
    
    @pytest.mark.asyncio
    async def test_get_conversation_history_not_found(
        self, 
        client, 
        mock_auth_dependencies
    ):
        """Test getting non-existent conversation history."""
        conversation_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversation not found
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = None
            
            response = client.get(f"/ai/conversations/{conversation_id}")
            
            assert response.status_code == 404
            assert "Conversation not found" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_update_conversation_success(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test updating conversation status."""
        conversation_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversation exists
            mock_conversation = AIConversation(
                id=conversation_id,
                tenant_id=mock_tenant_id,
                ticket_id=uuid.uuid4(),
                user_id=uuid.uuid4(),
                status="active"
            )
            
            mock_db_session = mock_session.return_value.__aenter__.return_value
            mock_db_session.execute.return_value.scalar_one_or_none.return_value = mock_conversation
            mock_db_session.commit = AsyncMock()
            mock_db_session.refresh = AsyncMock()
            
            update_data = {
                "status": "resolved",
                "resolved": True
            }
            
            response = client.put(f"/ai/conversations/{conversation_id}", json=update_data)
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "resolved"
            assert data["resolved"] is True
    
    @pytest.mark.asyncio
    async def test_list_conversations(self, client, mock_auth_dependencies, mock_tenant_id):
        """Test listing conversations."""
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversations
            mock_conversations = [
                AIConversation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    user_id=uuid.uuid4(),
                    status="active"
                ),
                AIConversation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    user_id=uuid.uuid4(),
                    status="resolved"
                )
            ]
            
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalars.return_value.all.return_value = mock_conversations
            
            response = client.get("/ai/conversations")
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 2
            assert data[0]["status"] == "active"
            assert data[1]["status"] == "resolved"
    
    @pytest.mark.asyncio
    async def test_list_conversations_with_filters(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test listing conversations with filters."""
        ticket_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            mock_conversations = [
                AIConversation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=ticket_id,
                    user_id=uuid.uuid4(),
                    status="active"
                )
            ]
            
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalars.return_value.all.return_value = mock_conversations
            
            response = client.get(
                f"/ai/conversations?ticket_id={ticket_id}&status=active&limit=10&offset=0"
            )
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["ticket_id"] == str(ticket_id)
            assert data[0]["status"] == "active"


class TestAIEscalationEndpoints:
    """Test AI escalation API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_tenant_id(self):
        """Mock tenant ID."""
        return uuid.uuid4()
    
    @pytest.fixture
    def mock_auth_dependencies(self, mock_tenant_id):
        """Mock authentication dependencies."""
        def override_get_current_tenant_id():
            return mock_tenant_id
        
        app.dependency_overrides.update({
            "app.dependencies.get_current_tenant_id": override_get_current_tenant_id,
        })
        
        yield
        
        app.dependency_overrides.clear()
    
    @pytest.mark.asyncio
    async def test_escalate_conversation_success(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test successful conversation escalation."""
        conversation_id = uuid.uuid4()
        ticket_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
                # Mock conversation exists and not escalated
                mock_conversation = AIConversation(
                    id=conversation_id,
                    tenant_id=mock_tenant_id,
                    ticket_id=ticket_id,
                    user_id=uuid.uuid4(),
                    status="active",
                    escalated=False
                )
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = mock_conversation
                
                # Mock AI service methods
                mock_ai_service.return_value.get_conversation_messages = AsyncMock(return_value=[])
                
                mock_escalation = AIEscalation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=ticket_id,
                    conversation_id=conversation_id,
                    reason="customer_request",
                    priority="medium"
                )
                mock_ai_service.return_value.create_escalation = AsyncMock(
                    return_value=mock_escalation
                )
                
                response = client.post(
                    f"/ai/escalate/{conversation_id}",
                    params={
                        "reason": "customer_request",
                        "priority": "medium"
                    }
                )
                
                assert response.status_code == 200
                data = response.json()
                assert data["reason"] == "customer_request"
                assert data["priority"] == "medium"
    
    @pytest.mark.asyncio
    async def test_escalate_conversation_not_found(
        self, 
        client, 
        mock_auth_dependencies
    ):
        """Test escalating non-existent conversation."""
        conversation_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversation not found
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = None
            
            response = client.post(f"/ai/escalate/{conversation_id}")
            
            assert response.status_code == 404
            assert "Conversation not found" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_escalate_conversation_already_escalated(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test escalating already escalated conversation."""
        conversation_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversation exists but already escalated
            mock_conversation = AIConversation(
                id=conversation_id,
                tenant_id=mock_tenant_id,
                ticket_id=uuid.uuid4(),
                user_id=uuid.uuid4(),
                status="escalated",
                escalated=True
            )
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = mock_conversation
            
            response = client.post(f"/ai/escalate/{conversation_id}")
            
            assert response.status_code == 400
            assert "already escalated" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_get_escalation_queue(self, client, mock_auth_dependencies, mock_tenant_id):
        """Test getting escalation queue."""
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock escalations in queue
            mock_escalations = [
                AIEscalation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    conversation_id=uuid.uuid4(),
                    reason="low_confidence",
                    priority="high",
                    picked_up_at=None
                ),
                AIEscalation(
                    id=uuid.uuid4(),
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    conversation_id=uuid.uuid4(),
                    reason="customer_request",
                    priority="medium",
                    picked_up_at=None
                )
            ]
            
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalars.return_value.all.return_value = mock_escalations
            
            response = client.get("/ai/escalations/queue")
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 2
            assert data[0]["escalation"]["priority"] == "high"
            assert data[1]["escalation"]["priority"] == "medium"
    
    @pytest.mark.asyncio
    async def test_pickup_escalation_success(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test successful escalation pickup."""
        escalation_id = uuid.uuid4()
        agent_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock escalation exists and not picked up
            mock_escalation = AIEscalation(
                id=escalation_id,
                tenant_id=mock_tenant_id,
                ticket_id=uuid.uuid4(),
                conversation_id=uuid.uuid4(),
                reason="low_confidence",
                priority="medium",
                picked_up_at=None
            )
            
            mock_db_session = mock_session.return_value.__aenter__.return_value
            mock_db_session.execute.return_value.scalar_one_or_none.return_value = mock_escalation
            mock_db_session.commit = AsyncMock()
            mock_db_session.refresh = AsyncMock()
            
            pickup_data = {"agent_id": str(agent_id)}
            
            response = client.post(
                f"/ai/escalations/{escalation_id}/pickup", 
                json=pickup_data
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["assigned_to"] == str(agent_id)
    
    @pytest.mark.asyncio
    async def test_pickup_escalation_not_found(
        self, 
        client, 
        mock_auth_dependencies
    ):
        """Test picking up non-existent escalation."""
        escalation_id = uuid.uuid4()
        agent_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock escalation not found
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = None
            
            pickup_data = {"agent_id": str(agent_id)}
            
            response = client.post(
                f"/ai/escalations/{escalation_id}/pickup", 
                json=pickup_data
            )
            
            assert response.status_code == 404
            assert "Escalation not found" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_bulk_assign_escalations(
        self, 
        client, 
        mock_auth_dependencies,
        mock_tenant_id
    ):
        """Test bulk assigning escalations."""
        escalation_ids = [uuid.uuid4(), uuid.uuid4()]
        agent_id = uuid.uuid4()
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock escalations exist
            mock_escalations = [
                AIEscalation(
                    id=escalation_ids[0],
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    conversation_id=uuid.uuid4(),
                    reason="low_confidence",
                    priority="medium"
                ),
                AIEscalation(
                    id=escalation_ids[1],
                    tenant_id=mock_tenant_id,
                    ticket_id=uuid.uuid4(),
                    conversation_id=uuid.uuid4(),
                    reason="customer_request",
                    priority="high"
                )
            ]
            
            mock_db_session = mock_session.return_value.__aenter__.return_value
            mock_db_session.execute.return_value.scalars.return_value.all.return_value = mock_escalations
            mock_db_session.commit = AsyncMock()
            
            bulk_assign_data = {
                "escalation_ids": [str(eid) for eid in escalation_ids],
                "assigned_to": str(agent_id)
            }
            
            response = client.post("/ai/escalations/bulk-assign", json=bulk_assign_data)
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 2
            assert all(esc["assigned_to"] == str(agent_id) for esc in data)


class TestAIStatsEndpoints:
    """Test AI statistics API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_auth_dependencies(self):
        """Mock authentication dependencies."""
        mock_tenant_id = uuid.uuid4()
        
        def override_get_current_tenant_id():
            return mock_tenant_id
        
        app.dependency_overrides.update({
            "app.dependencies.get_current_tenant_id": override_get_current_tenant_id,
        })
        
        yield mock_tenant_id
        
        app.dependency_overrides.clear()
    
    @pytest.mark.asyncio
    async def test_get_ai_statistics(self, client, mock_auth_dependencies):
        """Test getting AI statistics."""
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock database queries
            mock_db_session = mock_session.return_value.__aenter__.return_value
            
            # Mock conversation stats
            mock_conv_stats = type('MockStats', (), {
                'total': 100,
                'active': 20,
                'resolved': 60,
                'escalated': 20
            })()
            mock_db_session.execute.return_value.first.return_value = mock_conv_stats
            
            # Mock message count
            mock_db_session.execute.return_value.scalar.side_effect = [500, 0.75]  # total_messages, avg_confidence
            
            # Mock intent stats
            mock_intent_stats = [
                type('MockIntent', (), {'intent': 'password_reset', 'count': 30})(),
                type('MockIntent', (), {'intent': 'email_setup', 'count': 25})(),
            ]
            mock_db_session.execute.return_value.fetchall.return_value = mock_intent_stats
            
            response = client.get("/ai/stats")
            
            assert response.status_code == 200
            data = response.json()
            assert data["total_conversations"] == 100
            assert data["active_conversations"] == 20
            assert data["resolved_conversations"] == 60
            assert data["escalated_conversations"] == 20
            assert data["total_messages"] == 500
            assert data["escalation_rate"] == 20.0  # 20/100 * 100
            assert data["resolution_rate"] == 60.0  # 60/100 * 100
    
    @pytest.mark.asyncio
    async def test_get_conversation_stats(self, client, mock_auth_dependencies):
        """Test getting conversation statistics."""
        conversation_id = uuid.uuid4()
        mock_tenant_id = mock_auth_dependencies
        
        with patch('app.modules.ai.router.get_db_session') as mock_session:
            # Mock conversation exists
            mock_conversation = AIConversation(
                id=conversation_id,
                tenant_id=mock_tenant_id,
                ticket_id=uuid.uuid4(),
                user_id=uuid.uuid4(),
                status="resolved",
                intent="password_reset",
                confidence=0.88,
                kb_articles_used=[uuid.uuid4(), uuid.uuid4()],
                escalated=False,
                resolved=True
            )
            
            mock_db_session = mock_session.return_value.__aenter__.return_value
            mock_db_session.execute.return_value.scalar_one_or_none.return_value = mock_conversation
            mock_db_session.execute.return_value.scalar.return_value = 5  # message count
            
            response = client.get(f"/ai/conversations/{conversation_id}/stats")
            
            assert response.status_code == 200
            data = response.json()
            assert data["conversation_id"] == str(conversation_id)
            assert data["message_count"] == 5
            assert data["intent"] == "password_reset"
            assert data["final_confidence"] == 0.88
            assert data["kb_articles_count"] == 2
            assert data["escalated"] is False
            assert data["resolved"] is True


@pytest.mark.asyncio
async def test_full_ai_workflow_integration():
    """Integration test for complete AI workflow."""
    client = TestClient(app)
    mock_tenant_id = uuid.uuid4()
    mock_user_id = uuid.uuid4()
    mock_ticket_id = uuid.uuid4()
    
    # Mock auth dependencies
    def override_get_current_tenant_id():
        return mock_tenant_id
    
    def override_get_current_user_id():
        return mock_user_id
    
    app.dependency_overrides.update({
        "app.dependencies.get_current_tenant_id": override_get_current_tenant_id,
        "app.dependencies.get_current_user_id": override_get_current_user_id,
    })
    
    try:
        with patch('app.modules.ai.router.get_ai_service') as mock_ai_service:
            with patch('app.modules.ai.router.get_db_session') as mock_session:
                # Mock ticket exists
                mock_ticket = Ticket(
                    id=mock_ticket_id,
                    tenant_id=mock_tenant_id,
                    title="Password issue",
                    status="open"
                )
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalar_one_or_none.return_value = mock_ticket
                
                # 1. Start chat conversation
                chat_request = {
                    "message": "I can't remember my password",
                    "ticket_id": str(mock_ticket_id),
                    "user_id": str(mock_user_id)
                }
                
                conversation_id = uuid.uuid4()
                mock_conversation = AIConversation(
                    id=conversation_id,
                    tenant_id=mock_tenant_id,
                    ticket_id=mock_ticket_id,
                    user_id=mock_user_id,
                    status="active",
                    intent="password_reset",
                    confidence=0.75  # At threshold, may trigger escalation
                )
                
                mock_ai_service.return_value.handle_chat_request = AsyncMock(
                    return_value=mock_conversation
                )
                
                chat_response = client.post("/ai/chat", json=chat_request)
                assert chat_response.status_code == 200
                
                # 2. Check if escalation was triggered (low confidence)
                # Mock that the conversation needs escalation
                mock_conversation.escalated = True
                mock_conversation.status = "escalated"
                
                escalation_id = uuid.uuid4()
                mock_escalation = AIEscalation(
                    id=escalation_id,
                    tenant_id=mock_tenant_id,
                    ticket_id=mock_ticket_id,
                    conversation_id=conversation_id,
                    reason="low_confidence",
                    priority="medium",
                    picked_up_at=None
                )
                
                mock_ai_service.return_value.get_conversation_messages = AsyncMock(return_value=[])
                mock_ai_service.return_value.create_escalation = AsyncMock(
                    return_value=mock_escalation
                )
                
                # 3. Manual escalation (if auto-escalation didn't trigger)
                escalation_response = client.post(f"/ai/escalate/{conversation_id}")
                
                if escalation_response.status_code == 400:
                    # Already escalated, that's fine
                    pass
                else:
                    assert escalation_response.status_code == 200
                
                # 4. Check escalation queue
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalars.return_value.all.return_value = [mock_escalation]
                
                queue_response = client.get("/ai/escalations/queue")
                assert queue_response.status_code == 200
                queue_data = queue_response.json()
                assert len(queue_data) > 0
                
                # 5. Agent picks up escalation
                agent_id = uuid.uuid4()
                mock_escalation.assigned_to = agent_id
                mock_escalation.picked_up_at = "2024-01-01T12:00:00Z"
                
                pickup_response = client.post(
                    f"/ai/escalations/{escalation_id}/pickup",
                    json={"agent_id": str(agent_id)}
                )
                assert pickup_response.status_code == 200
                
                # 6. Get final statistics
                # Mock stats data
                mock_conv_stats = type('MockStats', (), {
                    'total': 1,
                    'active': 0,
                    'resolved': 0,
                    'escalated': 1
                })()
                mock_session.return_value.__aenter__.return_value.execute.return_value.first.return_value = mock_conv_stats
                mock_session.return_value.__aenter__.return_value.execute.return_value.scalar.side_effect = [1, 0.75]
                mock_session.return_value.__aenter__.return_value.execute.return_value.fetchall.return_value = [
                    type('MockIntent', (), {'intent': 'password_reset', 'count': 1})()
                ]
                
                stats_response = client.get("/ai/stats")
                assert stats_response.status_code == 200
                stats_data = stats_response.json()
                assert stats_data["total_conversations"] == 1
                assert stats_data["escalated_conversations"] == 1
                assert stats_data["escalation_rate"] == 100.0
    
    finally:
        # Clean up
        app.dependency_overrides.clear()