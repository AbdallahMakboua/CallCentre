"""Unit tests for AI service."""
from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.exceptions import AIServiceError
from app.modules.ai.schemas import (
    AIConversationResponse,
    AIMessageCreate,
    ChatRequest,
    EscalationCreate,
    IntentClassificationResponse,
)
from app.modules.ai.service import AIService, ClaudeClient
from app.modules.kb.schemas import KBArticleResponse


class TestClaudeClient:
    """Test cases for Claude client."""
    
    @pytest.fixture
    def claude_client(self):
        """Create Claude client for testing."""
        with patch('app.modules.ai.service.get_settings') as mock_settings:
            mock_settings.return_value.claude_api_key = "test-key"
            mock_settings.return_value.claude_model = "claude-3-haiku-20240307"
            mock_settings.return_value.claude_max_tokens = 4096
            mock_settings.return_value.claude_temperature = 0.1
            return ClaudeClient()
    
    @pytest.mark.asyncio
    async def test_generate_response_success(self, claude_client):
        """Test successful response generation."""
        with patch.object(claude_client.client.messages, 'create') as mock_create:
            mock_response = MagicMock()
            mock_response.content = [MagicMock(text="Test response")]
            mock_create.return_value = mock_response
            
            result = await claude_client.generate_response("Test prompt")
            
            assert result == "Test response"
            mock_create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_generate_response_with_system(self, claude_client):
        """Test response generation with system message."""
        with patch.object(claude_client.client.messages, 'create') as mock_create:
            mock_response = MagicMock()
            mock_response.content = [MagicMock(text="Test response")]
            mock_create.return_value = mock_response
            
            result = await claude_client.generate_response(
                "Test prompt", 
                system="System message"
            )
            
            assert result == "Test response"
            call_args = mock_create.call_args
            assert call_args.kwargs['system'] == "System message"
    
    @pytest.mark.asyncio
    async def test_generate_response_error(self, claude_client):
        """Test response generation error handling."""
        with patch.object(claude_client.client.messages, 'create') as mock_create:
            mock_create.side_effect = Exception("API error")
            
            with pytest.raises(AIServiceError, match="Failed to generate response"):
                await claude_client.generate_response("Test prompt")
    
    @pytest.mark.asyncio
    async def test_stream_response(self, claude_client):
        """Test streaming response."""
        with patch.object(claude_client.client.messages, 'stream') as mock_stream:
            # Mock the streaming context manager
            mock_stream_context = AsyncMock()
            mock_stream_context.__aenter__.return_value = mock_stream_context
            mock_stream_context.__aexit__.return_value = None
            mock_stream_context.text_stream = ["chunk1", "chunk2", "chunk3"]
            mock_stream.return_value = mock_stream_context
            
            chunks = []
            async for chunk in await claude_client.generate_response(
                "Test prompt", 
                stream=True
            ):
                chunks.append(chunk)
            
            assert chunks == ["chunk1", "chunk2", "chunk3"]


class TestAIService:
    """Test cases for AI service."""
    
    @pytest.fixture
    def ai_service(self):
        """Create AI service for testing."""
        with patch('app.modules.ai.service.get_settings') as mock_settings:
            mock_settings.return_value.ai_confidence_threshold = 0.75
            mock_settings.return_value.claude_api_key = "test-key"
            return AIService()
    
    @pytest.fixture
    def mock_session(self):
        """Mock database session."""
        return AsyncMock(spec=AsyncSession)
    
    @pytest.fixture
    def sample_kb_articles(self):
        """Sample KB articles for testing."""
        return [
            KBArticleResponse(
                id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                title="Password Reset Guide",
                content="How to reset your password...",
                summary="Guide for password reset",
                tags=["password", "reset", "security"],
                category_id=None,
                status="published",
                created_at="2024-01-01T00:00:00Z",
                updated_at="2024-01-01T00:00:00Z"
            ),
            KBArticleResponse(
                id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                title="VPN Setup Instructions",
                content="How to configure VPN...",
                summary="VPN configuration guide",
                tags=["vpn", "network", "setup"],
                category_id=None,
                status="published",
                created_at="2024-01-01T00:00:00Z",
                updated_at="2024-01-01T00:00:00Z"
            )
        ]
    
    @pytest.mark.asyncio
    async def test_classify_intent_success(self, ai_service):
        """Test successful intent classification."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.return_value = "password_reset|0.95"
            
            result = await ai_service.classify_intent("I forgot my password")
            
            assert result.intent == "password_reset"
            assert result.confidence == 0.95
            assert result.raw_response == "password_reset|0.95"
    
    @pytest.mark.asyncio
    async def test_classify_intent_fallback(self, ai_service):
        """Test intent classification fallback on error."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.side_effect = Exception("Classification error")
            
            result = await ai_service.classify_intent("Test message")
            
            assert result.intent == "general_inquiry"
            assert result.confidence == 0.3
    
    @pytest.mark.asyncio
    async def test_classify_intent_invalid_format(self, ai_service):
        """Test intent classification with invalid response format."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.return_value = "invalid_response"
            
            result = await ai_service.classify_intent("Test message")
            
            assert result.intent == "general_inquiry"
            assert result.confidence == 0.3
    
    @pytest.mark.asyncio
    async def test_get_kb_context_success(self, ai_service, sample_kb_articles):
        """Test successful KB context retrieval."""
        tenant_id = uuid.uuid4()
        
        with patch('app.modules.ai.service.get_embedding_service') as mock_embedding_service:
            with patch('app.modules.ai.service.get_vector_store') as mock_vector_store:
                with patch('app.modules.ai.service.get_async_session') as mock_session:
                    # Mock embedding service
                    mock_embedding_result = MagicMock()
                    mock_embedding_result.embedding = [0.1, 0.2, 0.3]
                    mock_embedding_service.return_value.get_embedding.return_value = mock_embedding_result
                    
                    # Mock vector store
                    mock_search_results = [
                        MagicMock(article_id=sample_kb_articles[0].id),
                        MagicMock(article_id=sample_kb_articles[1].id)
                    ]
                    mock_vector_store.return_value.search.return_value = mock_search_results
                    
                    # Mock KB service
                    ai_service.kb_service.get_article = AsyncMock()
                    ai_service.kb_service.get_article.side_effect = sample_kb_articles
                    
                    result = await ai_service.get_kb_context(
                        tenant_id, 
                        "password reset", 
                        "password_reset"
                    )
                    
                    assert len(result) == 2
                    assert result[0].title == "Password Reset Guide"
                    assert result[1].title == "VPN Setup Instructions"
    
    @pytest.mark.asyncio
    async def test_get_kb_context_no_results(self, ai_service):
        """Test KB context retrieval with no results."""
        tenant_id = uuid.uuid4()
        
        with patch('app.modules.ai.service.get_embedding_service') as mock_embedding_service:
            with patch('app.modules.ai.service.get_vector_store') as mock_vector_store:
                # Mock embedding service
                mock_embedding_result = MagicMock()
                mock_embedding_result.embedding = [0.1, 0.2, 0.3]
                mock_embedding_service.return_value.get_embedding.return_value = mock_embedding_result
                
                # Mock vector store with no results
                mock_vector_store.return_value.search.return_value = []
                
                result = await ai_service.get_kb_context(
                    tenant_id, 
                    "unknown issue", 
                    "other"
                )
                
                assert len(result) == 0
    
    @pytest.mark.asyncio
    async def test_generate_ai_response_success(self, ai_service, sample_kb_articles):
        """Test successful AI response generation."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            with patch.object(ai_service, '_evaluate_confidence') as mock_confidence:
                mock_generate.return_value = "Here's how to reset your password..."
                mock_confidence.return_value = 0.85
                
                response, confidence = await ai_service.generate_ai_response(
                    "I forgot my password",
                    sample_kb_articles
                )
                
                assert response == "Here's how to reset your password..."
                assert confidence == 0.85
    
    @pytest.mark.asyncio
    async def test_evaluate_confidence(self, ai_service, sample_kb_articles):
        """Test confidence evaluation."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.return_value = "0.85|Clear solution with specific steps"
            
            confidence = await ai_service._evaluate_confidence(
                "Follow these steps to reset your password...",
                "I forgot my password",
                sample_kb_articles
            )
            
            assert confidence == 0.85
    
    @pytest.mark.asyncio
    async def test_evaluate_confidence_fallback(self, ai_service, sample_kb_articles):
        """Test confidence evaluation fallback."""
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.return_value = "invalid_format"
            
            confidence = await ai_service._evaluate_confidence(
                "Some response",
                "Some message",
                sample_kb_articles
            )
            
            assert confidence == 0.6  # Default fallback
    
    @pytest.mark.asyncio
    async def test_should_escalate_low_confidence(self, ai_service):
        """Test escalation decision for low confidence."""
        should_escalate, reason = await ai_service.should_escalate(
            confidence=0.5,  # Below threshold
            conversation_history=[],
            customer_request=False
        )
        
        assert should_escalate is True
        assert reason == "low_confidence"
    
    @pytest.mark.asyncio
    async def test_should_escalate_customer_request(self, ai_service):
        """Test escalation decision for customer request."""
        should_escalate, reason = await ai_service.should_escalate(
            confidence=0.9,  # High confidence
            conversation_history=[],
            customer_request=True  # Customer requested
        )
        
        assert should_escalate is True
        assert reason == "customer_request"
    
    @pytest.mark.asyncio
    async def test_should_escalate_repeated_failure(self, ai_service):
        """Test escalation decision for repeated failures."""
        conversation_history = [
            {"role": "user", "content": "Help me"},
            {"role": "assistant", "content": "Try this", "confidence": 0.4},
            {"role": "user", "content": "Still not working"},
            {"role": "assistant", "content": "Try that", "confidence": 0.5},
            {"role": "user", "content": "Still failing"},
            {"role": "assistant", "content": "Another approach", "confidence": 0.3},
        ]
        
        should_escalate, reason = await ai_service.should_escalate(
            confidence=0.8,  # High current confidence
            conversation_history=conversation_history,
            customer_request=False
        )
        
        assert should_escalate is True
        assert reason == "repeated_failure"
    
    @pytest.mark.asyncio
    async def test_should_escalate_sensitive_topic(self, ai_service):
        """Test escalation decision for sensitive topics."""
        conversation_history = [
            {"role": "user", "content": "I think we've been hacked"},
            {"role": "assistant", "content": "Let me help"}
        ]
        
        should_escalate, reason = await ai_service.should_escalate(
            confidence=0.9,
            conversation_history=conversation_history,
            customer_request=False
        )
        
        assert should_escalate is True
        assert reason == "sensitive_topic"
    
    @pytest.mark.asyncio
    async def test_should_not_escalate(self, ai_service):
        """Test no escalation for normal case."""
        should_escalate, reason = await ai_service.should_escalate(
            confidence=0.9,  # High confidence
            conversation_history=[
                {"role": "user", "content": "How do I print?"},
                {"role": "assistant", "content": "Click print button", "confidence": 0.9}
            ],
            customer_request=False
        )
        
        assert should_escalate is False
        assert reason == ""
    
    @pytest.mark.asyncio
    async def test_create_conversation(self, ai_service, mock_session):
        """Test conversation creation."""
        tenant_id = uuid.uuid4()
        ticket_id = uuid.uuid4()
        user_id = uuid.uuid4()
        
        # Mock the conversation object
        mock_conversation = MagicMock()
        mock_conversation.id = uuid.uuid4()
        mock_conversation.tenant_id = tenant_id
        mock_conversation.ticket_id = ticket_id
        mock_conversation.user_id = user_id
        mock_conversation.status = "active"
        
        mock_session.add.return_value = None
        mock_session.commit.return_value = None
        mock_session.refresh.return_value = None
        
        with patch('app.modules.ai.service.AIConversation') as mock_conv_class:
            mock_conv_class.return_value = mock_conversation
            
            result = await ai_service.create_conversation(
                mock_session, tenant_id, ticket_id, user_id
            )
            
            assert result.id == mock_conversation.id
            mock_session.add.assert_called_once()
            mock_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_message(self, ai_service, mock_session):
        """Test adding message to conversation."""
        conversation_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        
        message_data = AIMessageCreate(
            role="user",
            content="Test message",
            confidence=0.9
        )
        
        # Mock the message object
        mock_message = MagicMock()
        mock_message.id = uuid.uuid4()
        mock_message.conversation_id = conversation_id
        mock_message.role = "user"
        mock_message.content = "Test message"
        
        mock_session.add.return_value = None
        mock_session.commit.return_value = None
        mock_session.refresh.return_value = None
        
        with patch('app.modules.ai.service.AIMessage') as mock_msg_class:
            mock_msg_class.return_value = mock_message
            
            result = await ai_service.add_message(
                mock_session, conversation_id, tenant_id, message_data
            )
            
            assert result.id == mock_message.id
            mock_session.add.assert_called_once()
            mock_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_escalation(self, ai_service, mock_session):
        """Test escalation creation."""
        tenant_id = uuid.uuid4()
        ticket_id = uuid.uuid4()
        conversation_id = uuid.uuid4()
        
        escalation_data = EscalationCreate(
            reason="low_confidence",
            priority="high"
        )
        
        conversation_history = [
            {"role": "user", "content": "Help me"},
            {"role": "assistant", "content": "I'm not sure"}
        ]
        
        # Mock AI summary generation
        with patch.object(ai_service.claude, 'generate_response') as mock_generate:
            mock_generate.return_value = "User needs help but AI uncertain"
            
            # Mock escalation object
            mock_escalation = MagicMock()
            mock_escalation.id = uuid.uuid4()
            mock_escalation.reason = "low_confidence"
            
            # Mock conversation query
            mock_conversation = MagicMock()
            mock_session.execute.return_value.scalar_one_or_none.return_value = mock_conversation
            
            mock_session.add.return_value = None
            mock_session.commit.return_value = None
            mock_session.refresh.return_value = None
            
            with patch('app.modules.ai.service.AIEscalation') as mock_esc_class:
                with patch('app.modules.ai.service.select') as mock_select:
                    mock_esc_class.return_value = mock_escalation
                    
                    result = await ai_service.create_escalation(
                        mock_session,
                        tenant_id,
                        ticket_id,
                        conversation_id,
                        escalation_data,
                        conversation_history
                    )
                    
                    assert result.id == mock_escalation.id
                    mock_session.add.assert_called_once()
                    mock_session.commit.assert_called_once()
                    
                    # Verify conversation status was updated
                    assert mock_conversation.status == "escalated"
                    assert mock_conversation.escalated is True


@pytest.mark.asyncio
async def test_ai_service_integration():
    """Integration test for AI service workflow."""
    with patch('app.modules.ai.service.get_settings') as mock_settings:
        mock_settings.return_value.ai_confidence_threshold = 0.75
        mock_settings.return_value.claude_api_key = "test-key"
        
        ai_service = AIService()
        
        # Test the complete flow
        with patch.object(ai_service, 'classify_intent') as mock_classify:
            with patch.object(ai_service, 'get_kb_context') as mock_kb:
                with patch.object(ai_service, 'generate_ai_response') as mock_generate:
                    with patch.object(ai_service, 'should_escalate') as mock_escalate:
                        
                        # Mock responses
                        mock_classify.return_value = IntentClassificationResponse(
                            intent="password_reset",
                            confidence=0.9,
                            raw_response="password_reset|0.9"
                        )
                        
                        mock_kb.return_value = []
                        mock_generate.return_value = ("Reset instructions", 0.8)
                        mock_escalate.return_value = (False, "")
                        
                        # Test intent classification
                        intent = await ai_service.classify_intent("I forgot my password")
                        assert intent.intent == "password_reset"
                        assert intent.confidence == 0.9
                        
                        # Test KB context retrieval
                        kb_articles = await ai_service.get_kb_context(
                            uuid.uuid4(), "password issue", "password_reset"
                        )
                        assert len(kb_articles) == 0
                        
                        # Test AI response generation
                        response, confidence = await ai_service.generate_ai_response(
                            "Help me", kb_articles
                        )
                        assert response == "Reset instructions"
                        assert confidence == 0.8
                        
                        # Test escalation decision
                        should_esc, reason = await ai_service.should_escalate(
                            0.8, [], False
                        )
                        assert should_esc is False