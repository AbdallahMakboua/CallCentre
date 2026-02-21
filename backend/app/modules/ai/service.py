"""AI service layer with Claude integration for chat and escalation."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any, AsyncGenerator

import anthropic
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_async_session
from app.modules.ai.embeddings import get_embedding_service
from app.modules.ai.exceptions import AIServiceError, EscalationError
from app.modules.ai.models import AIConversation, AIEscalation, AIMessage
from app.modules.ai.prompts import (
    CONFIDENCE_EVALUATION_PROMPT,
    ESCALATION_SUMMARY_PROMPT,
    INTENT_CLASSIFICATION_PROMPT,
    IT_SUPPORT_SYSTEM_PROMPT,
    format_conversation_history,
    format_kb_context,
)
from app.modules.ai.schemas import (
    AIConversationResponse,
    AIMessageCreate,
    AIMessageResponse,
    ChatRequest,
    ChatStreamResponse,
    EscalationCreate,
    EscalationResponse,
    IntentClassificationResponse,
)
from app.modules.ai.vector_store import get_vector_store
from app.modules.kb.schemas import KBArticleResponse
from app.modules.kb.service import KBService
from app.modules.tickets.models import Ticket

logger = logging.getLogger(__name__)


class ClaudeClient:
    """Claude API client wrapper."""
    
    def __init__(self) -> None:
        """Initialize Claude client."""
        settings = get_settings()
        self.client = anthropic.AsyncAnthropic(
            api_key=settings.claude_api_key
        )
        self.model = getattr(settings, 'claude_model', 'claude-3-haiku-20240307')
        self.max_tokens = getattr(settings, 'claude_max_tokens', 4096)
        self.temperature = getattr(settings, 'claude_temperature', 0.1)
    
    async def generate_response(
        self, 
        prompt: str, 
        system: str | None = None,
        stream: bool = False
    ) -> str | AsyncGenerator[str, None]:
        """Generate response from Claude.
        
        Args:
            prompt: User prompt
            system: System message
            stream: Whether to stream the response
            
        Returns:
            Generated response or stream generator
        """
        try:
            messages = [{"role": "user", "content": prompt}]
            
            kwargs = {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
                "messages": messages,
                "stream": stream
            }
            
            if system:
                kwargs["system"] = system
            
            if stream:
                return self._stream_response(**kwargs)
            else:
                response = await self.client.messages.create(**kwargs)
                return response.content[0].text
                
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise AIServiceError(f"Failed to generate response: {e}")
    
    async def _stream_response(self, **kwargs) -> AsyncGenerator[str, None]:
        """Stream response from Claude."""
        try:
            async with self.client.messages.stream(**kwargs) as stream:
                async for text in stream.text_stream:
                    yield text
        except Exception as e:
            logger.error(f"Claude streaming error: {e}")
            raise AIServiceError(f"Failed to stream response: {e}")


class AIService:
    """AI service for chat, escalation, and conversation management."""
    
    def __init__(self) -> None:
        """Initialize AI service."""
        self.claude = ClaudeClient()
        self.kb_service = KBService()
        self.confidence_threshold = get_settings().ai_confidence_threshold or 0.75
    
    async def classify_intent(self, message: str) -> IntentClassificationResponse:
        """Classify user message intent using Claude.
        
        Args:
            message: User message to classify
            
        Returns:
            Intent classification result
        """
        try:
            prompt = INTENT_CLASSIFICATION_PROMPT.format(message=message)
            response = await self.claude.generate_response(prompt)
            
            # Parse response: CATEGORY_NAME|CONFIDENCE_SCORE
            parts = response.strip().split('|')
            if len(parts) != 2:
                raise ValueError("Invalid classification response format")
            
            intent = parts[0].strip()
            confidence = float(parts[1].strip())
            
            return IntentClassificationResponse(
                intent=intent,
                confidence=confidence,
                raw_response=response
            )
            
        except Exception as e:
            logger.error(f"Intent classification error: {e}")
            # Fallback to general_inquiry with low confidence
            return IntentClassificationResponse(
                intent="general_inquiry",
                confidence=0.3,
                raw_response=str(e)
            )
    
    async def get_kb_context(
        self, 
        tenant_id: uuid.UUID, 
        message: str, 
        intent: str,
        max_articles: int = 5
    ) -> list[KBArticleResponse]:
        """Retrieve relevant KB articles for context.
        
        Args:
            tenant_id: Tenant ID
            message: User message
            intent: Classified intent
            max_articles: Maximum articles to retrieve
            
        Returns:
            List of relevant KB articles
        """
        try:
            # Get embedding for the message
            embedding_service = get_embedding_service()
            embedding_result = await embedding_service.get_embedding(message)
            
            # Search vector store
            vector_store = get_vector_store()
            search_results = await vector_store.search(
                tenant_id=tenant_id,
                query_embedding=embedding_result.embedding,
                k=max_articles,
                threshold=0.7  # Reasonable similarity threshold
            )
            
            if not search_results:
                return []
            
            # Get full article details
            article_ids = [result.article_id for result in search_results]
            articles = []
            
            async with get_async_session() as session:
                for article_id in article_ids:
                    article = await self.kb_service.get_article(
                        session, article_id, tenant_id
                    )
                    if article:
                        articles.append(article)
            
            return articles
            
        except Exception as e:
            logger.error(f"KB context retrieval error: {e}")
            return []
    
    async def generate_ai_response(
        self,
        message: str,
        kb_articles: list[KBArticleResponse],
        conversation_history: list[dict[str, Any]] | None = None
    ) -> tuple[str, float]:
        """Generate AI response using RAG pattern.
        
        Args:
            message: User message
            kb_articles: Relevant KB articles for context
            conversation_history: Previous conversation messages
            
        Returns:
            Tuple of (response_text, confidence_score)
        """
        try:
            # Format KB context
            kb_context = format_kb_context(kb_articles)
            
            # Build system prompt with context
            system_prompt = IT_SUPPORT_SYSTEM_PROMPT.format(
                kb_context=kb_context,
                user_message=message
            )
            
            # Generate response
            response = await self.claude.generate_response(
                prompt=message,
                system=system_prompt
            )
            
            # Evaluate confidence
            confidence = await self._evaluate_confidence(
                ai_response=response,
                user_message=message,
                kb_articles=kb_articles
            )
            
            return response, confidence
            
        except Exception as e:
            logger.error(f"AI response generation error: {e}")
            raise AIServiceError(f"Failed to generate AI response: {e}")
    
    async def stream_ai_response(
        self,
        message: str,
        kb_articles: list[KBArticleResponse],
        conversation_history: list[dict[str, Any]] | None = None
    ) -> AsyncGenerator[ChatStreamResponse, None]:
        """Stream AI response for real-time UX.
        
        Args:
            message: User message
            kb_articles: Relevant KB articles for context
            conversation_history: Previous conversation messages
            
        Yields:
            Streaming chat response chunks
        """
        try:
            # Format KB context
            kb_context = format_kb_context(kb_articles)
            
            # Build system prompt
            system_prompt = IT_SUPPORT_SYSTEM_PROMPT.format(
                kb_context=kb_context,
                user_message=message
            )
            
            # Stream response
            response_chunks = []
            async for chunk in await self.claude.generate_response(
                prompt=message,
                system=system_prompt,
                stream=True
            ):
                response_chunks.append(chunk)
                yield ChatStreamResponse(
                    chunk=chunk,
                    complete=False
                )
            
            # Evaluate final response confidence
            full_response = ''.join(response_chunks)
            confidence = await self._evaluate_confidence(
                ai_response=full_response,
                user_message=message,
                kb_articles=kb_articles
            )
            
            # Send completion signal with confidence
            yield ChatStreamResponse(
                chunk="",
                complete=True,
                confidence=confidence
            )
            
        except Exception as e:
            logger.error(f"AI streaming error: {e}")
            yield ChatStreamResponse(
                chunk="",
                complete=True,
                error=str(e)
            )
    
    async def _evaluate_confidence(
        self,
        ai_response: str,
        user_message: str,
        kb_articles: list[KBArticleResponse]
    ) -> float:
        """Evaluate AI response confidence using Claude.
        
        Args:
            ai_response: Generated AI response
            user_message: Original user message
            kb_articles: KB articles used as context
            
        Returns:
            Confidence score (0.0-1.0)
        """
        try:
            kb_articles_text = "\n".join([
                f"- {article.title}: {article.summary or article.content[:100]}..."
                for article in kb_articles
            ]) if kb_articles else "None"
            
            prompt = CONFIDENCE_EVALUATION_PROMPT.format(
                ai_response=ai_response,
                user_message=user_message,
                kb_articles=kb_articles_text
            )
            
            response = await self.claude.generate_response(prompt)
            
            # Parse: SCORE|JUSTIFICATION
            parts = response.strip().split('|', 1)
            if len(parts) >= 1:
                try:
                    return float(parts[0])
                except ValueError:
                    pass
            
            # Fallback: moderate confidence
            return 0.6
            
        except Exception as e:
            logger.error(f"Confidence evaluation error: {e}")
            return 0.5  # Low confidence on error
    
    async def create_conversation(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        user_id: uuid.UUID
    ) -> AIConversationResponse:
        """Create a new AI conversation.
        
        Args:
            session: Database session
            tenant_id: Tenant ID
            ticket_id: Associated ticket ID
            user_id: User ID
            
        Returns:
            Created conversation
        """
        try:
            conversation = AIConversation(
                tenant_id=tenant_id,
                ticket_id=ticket_id,
                user_id=user_id,
                status="active"
            )
            
            session.add(conversation)
            await session.commit()
            await session.refresh(conversation)
            
            return AIConversationResponse.model_validate(conversation)
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Conversation creation error: {e}")
            raise AIServiceError(f"Failed to create conversation: {e}")
    
    async def add_message(
        self,
        session: AsyncSession,
        conversation_id: uuid.UUID,
        tenant_id: uuid.UUID,
        message_data: AIMessageCreate
    ) -> AIMessageResponse:
        """Add message to conversation.
        
        Args:
            session: Database session
            conversation_id: Conversation ID
            tenant_id: Tenant ID
            message_data: Message data
            
        Returns:
            Created message
        """
        try:
            message = AIMessage(
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                role=message_data.role,
                content=message_data.content,
                confidence=message_data.confidence,
                tokens_used=message_data.tokens_used,
                model=message_data.model
            )
            
            session.add(message)
            await session.commit()
            await session.refresh(message)
            
            return AIMessageResponse.model_validate(message)
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Message creation error: {e}")
            raise AIServiceError(f"Failed to add message: {e}")
    
    async def get_conversation_messages(
        self,
        session: AsyncSession,
        conversation_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> list[AIMessageResponse]:
        """Get all messages in a conversation.
        
        Args:
            session: Database session
            conversation_id: Conversation ID
            tenant_id: Tenant ID
            
        Returns:
            List of conversation messages
        """
        try:
            query = select(AIMessage).where(
                and_(
                    AIMessage.conversation_id == conversation_id,
                    AIMessage.tenant_id == tenant_id
                )
            ).order_by(AIMessage.created_at)
            
            result = await session.execute(query)
            messages = result.scalars().all()
            
            return [AIMessageResponse.model_validate(msg) for msg in messages]
            
        except Exception as e:
            logger.error(f"Get messages error: {e}")
            raise AIServiceError(f"Failed to get messages: {e}")
    
    async def should_escalate(
        self, 
        confidence: float, 
        conversation_history: list[dict[str, Any]],
        customer_request: bool = False
    ) -> tuple[bool, str]:
        """Determine if conversation should be escalated.
        
        Args:
            confidence: AI confidence score
            conversation_history: Conversation messages
            customer_request: Whether customer explicitly requested human
            
        Returns:
            Tuple of (should_escalate, reason)
        """
        if customer_request:
            return True, "customer_request"
        
        if confidence < self.confidence_threshold:
            return True, "low_confidence"
        
        # Check for repeated failures (multiple AI attempts with low confidence)
        ai_attempts = [
            msg for msg in conversation_history 
            if msg.get("role") == "assistant"
        ]
        
        if len(ai_attempts) >= 3:
            avg_confidence = sum(
                msg.get("confidence", 0.5) for msg in ai_attempts
            ) / len(ai_attempts)
            
            if avg_confidence < 0.6:
                return True, "repeated_failure"
        
        # Check for sensitive topics (security, data loss, etc.)
        last_user_message = None
        for msg in reversed(conversation_history):
            if msg.get("role") == "user":
                last_user_message = msg.get("content", "").lower()
                break
        
        if last_user_message:
            sensitive_keywords = [
                "hack", "breach", "security", "malware", "virus",
                "data loss", "deleted files", "corruption", "breach"
            ]
            if any(keyword in last_user_message for keyword in sensitive_keywords):
                return True, "sensitive_topic"
        
        return False, ""
    
    async def create_escalation(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        ticket_id: uuid.UUID,
        conversation_id: uuid.UUID,
        escalation_data: EscalationCreate,
        conversation_history: list[dict[str, Any]]
    ) -> EscalationResponse:
        """Create escalation for human agent.
        
        Args:
            session: Database session
            tenant_id: Tenant ID
            ticket_id: Ticket ID
            conversation_id: Conversation ID
            escalation_data: Escalation data
            conversation_history: Full conversation history
            
        Returns:
            Created escalation
        """
        try:
            # Generate AI summary of the conversation
            summary_prompt = ESCALATION_SUMMARY_PROMPT.format(
                conversation_history=format_conversation_history(conversation_history)
            )
            
            ai_summary = await self.claude.generate_response(summary_prompt)
            
            # Create escalation record
            escalation = AIEscalation(
                tenant_id=tenant_id,
                ticket_id=ticket_id,
                conversation_id=conversation_id,
                reason=escalation_data.reason,
                ai_summary=ai_summary,
                priority=escalation_data.priority,
                assigned_to=escalation_data.assigned_to
            )
            
            session.add(escalation)
            
            # Update conversation status
            conv_query = select(AIConversation).where(
                and_(
                    AIConversation.id == conversation_id,
                    AIConversation.tenant_id == tenant_id
                )
            )
            conv_result = await session.execute(conv_query)
            conversation = conv_result.scalar_one_or_none()
            
            if conversation:
                conversation.status = "escalated"
                conversation.escalated = True
            
            await session.commit()
            await session.refresh(escalation)
            
            return EscalationResponse.model_validate(escalation)
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Escalation creation error: {e}")
            raise EscalationError(f"Failed to create escalation: {e}")
    
    async def handle_chat_request(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        request: ChatRequest
    ) -> AIConversationResponse:
        """Handle complete chat request flow.
        
        Args:
            session: Database session
            tenant_id: Tenant ID
            request: Chat request data
            
        Returns:
            Updated conversation with AI response
        """
        try:
            # Get or create conversation
            if request.conversation_id:
                conv_query = select(AIConversation).where(
                    and_(
                        AIConversation.id == request.conversation_id,
                        AIConversation.tenant_id == tenant_id
                    )
                )
                conv_result = await session.execute(conv_query)
                conversation = conv_result.scalar_one_or_none()
                
                if not conversation:
                    raise AIServiceError("Conversation not found")
            else:
                # Create new conversation
                conversation_resp = await self.create_conversation(
                    session, tenant_id, request.ticket_id, request.user_id
                )
                conversation = conversation_resp
            
            # Add user message
            user_message = await self.add_message(
                session,
                conversation.id,
                tenant_id,
                AIMessageCreate(
                    role="user",
                    content=request.message
                )
            )
            
            # Classify intent
            intent_result = await self.classify_intent(request.message)
            
            # Get KB context
            kb_articles = await self.get_kb_context(
                tenant_id, request.message, intent_result.intent
            )
            
            # Get conversation history
            messages = await self.get_conversation_messages(
                session, conversation.id, tenant_id
            )
            conversation_history = [
                {"role": msg.role, "content": msg.content, "confidence": msg.confidence}
                for msg in messages
            ]
            
            # Generate AI response
            ai_response, confidence = await self.generate_ai_response(
                request.message, kb_articles, conversation_history
            )
            
            # Add AI message
            ai_message = await self.add_message(
                session,
                conversation.id,
                tenant_id,
                AIMessageCreate(
                    role="assistant",
                    content=ai_response,
                    confidence=confidence,
                    model=self.claude.model
                )
            )
            
            # Update conversation
            await session.execute(
                select(AIConversation)
                .where(AIConversation.id == conversation.id)
            )
            result = await session.execute(
                select(AIConversation)
                .where(AIConversation.id == conversation.id)
            )
            updated_conv = result.scalar_one()
            updated_conv.intent = intent_result.intent
            updated_conv.confidence = confidence
            updated_conv.kb_articles_used = [article.id for article in kb_articles]
            
            await session.commit()
            
            # Check for escalation
            should_escalate, reason = await self.should_escalate(
                confidence, conversation_history, request.escalate_requested
            )
            
            if should_escalate:
                await self.create_escalation(
                    session,
                    tenant_id,
                    request.ticket_id,
                    conversation.id,
                    EscalationCreate(
                        reason=reason,
                        priority=request.priority or "medium"
                    ),
                    conversation_history
                )
            
            return AIConversationResponse.model_validate(updated_conv)
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Chat request handling error: {e}")
            raise AIServiceError(f"Failed to handle chat request: {e}")


# Global service instance
_ai_service: AIService | None = None


def get_ai_service() -> AIService:
    """Get singleton AI service instance."""
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service
