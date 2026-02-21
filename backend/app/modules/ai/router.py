"""FastAPI router for AI chat and escalation endpoints."""
from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_tenant_id, get_current_user_id, get_db_session
from app.modules.ai.exceptions import AIServiceError, ConversationNotFoundError, EscalationError
from app.modules.ai.models import AIConversation, AIEscalation, AIMessage
from app.modules.ai.schemas import (
    AIConversationResponse,
    AIStatsResponse,
    BulkEscalationRequest,
    ChatRequest,
    ChatStreamResponse,
    ConversationHistoryResponse,
    ConversationStatsResponse,
    ConversationUpdateRequest,
    EscalationAssignRequest,
    EscalationPickupRequest,
    EscalationQueueResponse,
    EscalationResponse,
    IntentClassificationResponse,
)
from app.modules.ai.duplicate_schemas import (
    DuplicateDetectionRequest,
    DuplicateDetectionResponse,
    PotentialDuplicateResponse,
    TicketSimilarityRequest,
    TicketSimilarityResponse,
    DuplicateDetectionConfigResponse,
)
from app.modules.ai.service import get_ai_service
from app.modules.ai.tasks import process_ai_response_async, update_vector_index_async
from app.modules.tickets.models import Ticket

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["ai"])


# Chat endpoints
@router.post("/chat", response_model=AIConversationResponse)
async def chat_with_ai(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> AIConversationResponse:
    """Start or continue AI chat conversation.
    
    Handles the complete RAG pipeline:
    1. Intent classification
    2. KB context retrieval
    3. AI response generation
    4. Auto-escalation if needed
    """
    try:
        ai_service = get_ai_service()
        
        # Validate ticket exists and user has access
        ticket_query = select(Ticket).where(
            and_(
                Ticket.id == request.ticket_id,
                Ticket.tenant_id == tenant_id
            )
        )
        ticket_result = await session.execute(ticket_query)
        ticket = ticket_result.scalar_one_or_none()
        
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found"
            )
        
        # Handle chat request
        conversation = await ai_service.handle_chat_request(
            session, tenant_id, request
        )
        
        # Schedule background tasks
        background_tasks.add_task(
            process_ai_response_async,
            tenant_id=tenant_id,
            conversation_id=conversation.id
        )
        
        return conversation
        
    except AIServiceError as e:
        logger.error(f"AI service error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Chat endpoint error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process chat request"
        )


@router.post("/chat/stream")
async def stream_chat_response(
    request: ChatRequest,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> StreamingResponse:
    """Stream AI chat response for real-time UX."""
    try:
        ai_service = get_ai_service()
        
        # Classify intent and get KB context
        intent_result = await ai_service.classify_intent(request.message)
        kb_articles = await ai_service.get_kb_context(
            tenant_id, request.message, intent_result.intent
        )
        
        async def generate():
            try:
                async for chunk in ai_service.stream_ai_response(
                    request.message, kb_articles
                ):
                    yield f"data: {chunk.model_dump_json()}\n\n"
                
                # Send completion signal
                completion = ChatStreamResponse(chunk="", complete=True)
                yield f"data: {completion.model_dump_json()}\n\n"
                
            except Exception as e:
                error_chunk = ChatStreamResponse(
                    chunk="", complete=True, error=str(e)
                )
                yield f"data: {error_chunk.model_dump_json()}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
        
    except Exception as e:
        logger.error(f"Stream chat error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to stream chat response"
        )


@router.post("/classify-intent", response_model=IntentClassificationResponse)
async def classify_message_intent(
    message: str,
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> IntentClassificationResponse:
    """Classify user message intent for routing and context."""
    try:
        ai_service = get_ai_service()
        return await ai_service.classify_intent(message)
        
    except Exception as e:
        logger.error(f"Intent classification error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to classify intent"
        )


# Conversation management
@router.get("/conversations/{conversation_id}", response_model=ConversationHistoryResponse)
async def get_conversation_history(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> ConversationHistoryResponse:
    """Get full conversation history with messages."""
    try:
        # Get conversation
        conv_query = select(AIConversation).where(
            and_(
                AIConversation.id == conversation_id,
                AIConversation.tenant_id == tenant_id
            )
        )
        conv_result = await session.execute(conv_query)
        conversation = conv_result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        # Get messages
        ai_service = get_ai_service()
        messages = await ai_service.get_conversation_messages(
            session, conversation_id, tenant_id
        )
        
        return ConversationHistoryResponse(
            conversation=AIConversationResponse.model_validate(conversation),
            messages=messages
        )
        
    except Exception as e:
        logger.error(f"Get conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get conversation"
        )


@router.put("/conversations/{conversation_id}", response_model=AIConversationResponse)
async def update_conversation(
    conversation_id: uuid.UUID,
    request: ConversationUpdateRequest,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> AIConversationResponse:
    """Update conversation status."""
    try:
        conv_query = select(AIConversation).where(
            and_(
                AIConversation.id == conversation_id,
                AIConversation.tenant_id == tenant_id
            )
        )
        conv_result = await session.execute(conv_query)
        conversation = conv_result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        conversation.status = request.status
        if request.resolved is not None:
            conversation.resolved = request.resolved
        
        await session.commit()
        await session.refresh(conversation)
        
        return AIConversationResponse.model_validate(conversation)
        
    except Exception as e:
        logger.error(f"Update conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update conversation"
        )


@router.get("/conversations", response_model=list[AIConversationResponse])
async def list_conversations(
    ticket_id: uuid.UUID | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> list[AIConversationResponse]:
    """List conversations with optional filters."""
    try:
        query = select(AIConversation).where(AIConversation.tenant_id == tenant_id)
        
        if ticket_id:
            query = query.where(AIConversation.ticket_id == ticket_id)
        
        if status:
            query = query.where(AIConversation.status == status)
        
        query = query.order_by(AIConversation.created_at.desc()).limit(limit).offset(offset)
        
        result = await session.execute(query)
        conversations = result.scalars().all()
        
        return [
            AIConversationResponse.model_validate(conv) 
            for conv in conversations
        ]
        
    except Exception as e:
        logger.error(f"List conversations error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list conversations"
        )


# Escalation management
@router.post("/escalate/{conversation_id}", response_model=EscalationResponse)
async def escalate_conversation(
    conversation_id: uuid.UUID,
    reason: str = "customer_request",
    priority: str = "medium",
    assigned_to: uuid.UUID | None = None,
    background_tasks: BackgroundTasks = None,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> EscalationResponse:
    """Manually escalate conversation to human agent."""
    try:
        # Get conversation
        conv_query = select(AIConversation).where(
            and_(
                AIConversation.id == conversation_id,
                AIConversation.tenant_id == tenant_id
            )
        )
        conv_result = await session.execute(conv_query)
        conversation = conv_result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        if conversation.escalated:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conversation already escalated"
            )
        
        # Get conversation history for summary
        ai_service = get_ai_service()
        messages = await ai_service.get_conversation_messages(
            session, conversation_id, tenant_id
        )
        
        conversation_history = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        # Create escalation
        from app.modules.ai.schemas import EscalationCreate
        escalation_data = EscalationCreate(
            reason=reason,
            priority=priority,
            assigned_to=assigned_to
        )
        
        escalation = await ai_service.create_escalation(
            session,
            tenant_id,
            conversation.ticket_id,
            conversation_id,
            escalation_data,
            conversation_history
        )
        
        # Schedule notifications
        if background_tasks:
            background_tasks.add_task(
                # notify_escalation_async,
                lambda: None,  # Placeholder for now
                escalation_id=escalation.id
            )
        
        return escalation
        
    except EscalationError as e:
        logger.error(f"Escalation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Escalate conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to escalate conversation"
        )


@router.get("/escalations/queue", response_model=list[EscalationQueueResponse])
async def get_escalation_queue(
    priority: str | None = None,
    assigned_to: uuid.UUID | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> list[EscalationQueueResponse]:
    """Get escalation queue for agents."""
    try:
        query = select(AIEscalation).where(
            and_(
                AIEscalation.tenant_id == tenant_id,
                AIEscalation.picked_up_at.is_(None)  # Not yet picked up
            )
        )
        
        if priority:
            query = query.where(AIEscalation.priority == priority)
        
        if assigned_to:
            query = query.where(AIEscalation.assigned_to == assigned_to)
        
        query = query.order_by(
            # Priority order: critical, high, medium, low
            func.case(
                (AIEscalation.priority == "critical", 1),
                (AIEscalation.priority == "high", 2),
                (AIEscalation.priority == "medium", 3),
                (AIEscalation.priority == "low", 4),
                else_=5
            ),
            AIEscalation.created_at
        ).limit(limit)
        
        result = await session.execute(query)
        escalations = result.scalars().all()
        
        # Build response with additional context
        queue_items = []
        for escalation in escalations:
            # Calculate wait time
            wait_time = (
                escalation.created_at - escalation.created_at
            ).total_seconds() / 60 if escalation.created_at else None
            
            queue_items.append(EscalationQueueResponse(
                escalation=EscalationResponse.model_validate(escalation),
                wait_time_minutes=int(wait_time) if wait_time else None
            ))
        
        return queue_items
        
    except Exception as e:
        logger.error(f"Get escalation queue error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get escalation queue"
        )


@router.post("/escalations/{escalation_id}/pickup", response_model=EscalationResponse)
async def pickup_escalation(
    escalation_id: uuid.UUID,
    request: EscalationPickupRequest,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> EscalationResponse:
    """Agent picks up an escalation from the queue."""
    try:
        escalation_query = select(AIEscalation).where(
            and_(
                AIEscalation.id == escalation_id,
                AIEscalation.tenant_id == tenant_id
            )
        )
        escalation_result = await session.execute(escalation_query)
        escalation = escalation_result.scalar_one_or_none()
        
        if not escalation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Escalation not found"
            )
        
        if escalation.picked_up_at:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Escalation already picked up"
            )
        
        escalation.assigned_to = request.agent_id
        escalation.picked_up_at = func.now()
        
        await session.commit()
        await session.refresh(escalation)
        
        return EscalationResponse.model_validate(escalation)
        
    except Exception as e:
        logger.error(f"Pickup escalation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to pickup escalation"
        )


@router.post("/escalations/bulk-assign", response_model=list[EscalationResponse])
async def bulk_assign_escalations(
    request: BulkEscalationRequest,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> list[EscalationResponse]:
    """Bulk assign escalations to an agent."""
    try:
        escalations_query = select(AIEscalation).where(
            and_(
                AIEscalation.id.in_(request.escalation_ids),
                AIEscalation.tenant_id == tenant_id
            )
        )
        escalations_result = await session.execute(escalations_query)
        escalations = escalations_result.scalars().all()
        
        updated_escalations = []
        for escalation in escalations:
            escalation.assigned_to = request.assigned_to
            updated_escalations.append(escalation)
        
        await session.commit()
        
        return [
            EscalationResponse.model_validate(esc)
            for esc in updated_escalations
        ]
        
    except Exception as e:
        logger.error(f"Bulk assign escalations error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to bulk assign escalations"
        )


# Statistics endpoints
@router.get("/stats", response_model=AIStatsResponse)
async def get_ai_statistics(
    days: int = 30,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> AIStatsResponse:
    """Get AI module statistics."""
    try:
        # Get conversation counts
        conv_counts_query = select(
            func.count(AIConversation.id).label("total"),
            func.count(func.case((AIConversation.status == "active", 1))).label("active"),
            func.count(func.case((AIConversation.resolved == True, 1))).label("resolved"),
            func.count(func.case((AIConversation.escalated == True, 1))).label("escalated"),
        ).where(AIConversation.tenant_id == tenant_id)
        
        conv_result = await session.execute(conv_counts_query)
        conv_stats = conv_result.first()
        
        # Get message count
        msg_count_query = select(func.count(AIMessage.id)).where(
            AIMessage.tenant_id == tenant_id
        )
        msg_result = await session.execute(msg_count_query)
        total_messages = msg_result.scalar() or 0
        
        # Calculate rates
        total_conversations = conv_stats.total or 0
        escalation_rate = (
            (conv_stats.escalated / total_conversations * 100) 
            if total_conversations > 0 else 0
        )
        resolution_rate = (
            (conv_stats.resolved / total_conversations * 100) 
            if total_conversations > 0 else 0
        )
        
        # Get average confidence
        avg_confidence_query = select(func.avg(AIConversation.confidence)).where(
            and_(
                AIConversation.tenant_id == tenant_id,
                AIConversation.confidence.is_not(None)
            )
        )
        avg_conf_result = await session.execute(avg_confidence_query)
        avg_confidence = avg_conf_result.scalar()
        
        # Get most common intents
        intent_query = select(
            AIConversation.intent,
            func.count(AIConversation.intent).label("count")
        ).where(
            and_(
                AIConversation.tenant_id == tenant_id,
                AIConversation.intent.is_not(None)
            )
        ).group_by(AIConversation.intent).order_by(
            func.count(AIConversation.intent).desc()
        ).limit(10)
        
        intent_result = await session.execute(intent_query)
        most_common_intents = [
            {"intent": row.intent, "count": row.count}
            for row in intent_result.fetchall()
        ]
        
        return AIStatsResponse(
            total_conversations=total_conversations,
            active_conversations=conv_stats.active or 0,
            resolved_conversations=conv_stats.resolved or 0,
            escalated_conversations=conv_stats.escalated or 0,
            total_messages=total_messages,
            average_confidence=float(avg_confidence) if avg_confidence else None,
            escalation_rate=escalation_rate,
            resolution_rate=resolution_rate,
            most_common_intents=most_common_intents
        )
        
    except Exception as e:
        logger.error(f"Get AI stats error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get AI statistics"
        )


@router.get("/conversations/{conversation_id}/stats", response_model=ConversationStatsResponse)
async def get_conversation_stats(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> ConversationStatsResponse:
    """Get detailed statistics for a specific conversation."""
    try:
        # Get conversation
        conv_query = select(AIConversation).where(
            and_(
                AIConversation.id == conversation_id,
                AIConversation.tenant_id == tenant_id
            )
        )
        conv_result = await session.execute(conv_query)
        conversation = conv_result.scalar_one_or_none()
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )
        
        # Get message count
        msg_count_query = select(func.count(AIMessage.id)).where(
            AIMessage.conversation_id == conversation_id
        )
        msg_result = await session.execute(msg_count_query)
        message_count = msg_result.scalar() or 0
        
        # Calculate duration
        duration_minutes = None
        if conversation.created_at and conversation.updated_at:
            duration = conversation.updated_at - conversation.created_at
            duration_minutes = int(duration.total_seconds() / 60)
        
        return ConversationStatsResponse(
            conversation_id=conversation_id,
            message_count=message_count,
            duration_minutes=duration_minutes,
            intent=conversation.intent,
            final_confidence=float(conversation.confidence) if conversation.confidence else None,
            kb_articles_count=len(conversation.kb_articles_used or []),
            escalated=conversation.escalated,
            resolved=conversation.resolved
        )
        
    except Exception as e:
        logger.error(f"Get conversation stats error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get conversation statistics"
        )


# Duplicate detection endpoints
@router.post("/duplicates/detect", response_model=DuplicateDetectionResponse)
async def detect_duplicates(
    request: DuplicateDetectionRequest,
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> DuplicateDetectionResponse:
    """Detect potential duplicate tickets using vector similarity."""
    try:
        from app.modules.ai.duplicates import get_duplicate_detector
        from app.modules.ai.duplicate_schemas import DuplicateDetectionResponse
        
        detector = get_duplicate_detector()
        
        detection_result = await detector.detect_duplicates(
            tenant_id=tenant_id,
            title=request.title,
            description=request.description,
            exclude_ticket_id=request.exclude_ticket_id
        )
        
        # Convert to response schema
        from app.modules.ai.duplicate_schemas import PotentialDuplicateResponse
        duplicate_responses = [
            PotentialDuplicateResponse.model_validate(dup)
            for dup in detection_result.duplicates
        ]
        
        return DuplicateDetectionResponse(
            is_potential_duplicate=detection_result.is_potential_duplicate,
            duplicates=duplicate_responses,
            search_text=detection_result.search_text,
            similarity_threshold=detection_result.similarity_threshold,
            total_candidates_checked=detection_result.total_candidates_checked
        )
        
    except Exception as e:
        logger.error(f"Duplicate detection error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to detect duplicates"
        )


@router.post("/duplicates/similarity", response_model=TicketSimilarityResponse)
async def check_ticket_similarity(
    request: TicketSimilarityRequest,
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> TicketSimilarityResponse:
    """Check similarity between two existing tickets."""
    try:
        from app.modules.ai.duplicates import get_duplicate_detector
        from app.modules.ai.duplicate_schemas import TicketSimilarityResponse
        
        detector = get_duplicate_detector()
        
        similarity_score = await detector.check_ticket_similarity(
            ticket1_id=request.ticket1_id,
            ticket2_id=request.ticket2_id,
            tenant_id=tenant_id
        )
        
        # Use the same threshold as configured for duplicate detection
        threshold = detector.config.similarity_threshold
        is_similar = similarity_score >= threshold
        
        return TicketSimilarityResponse(
            ticket1_id=request.ticket1_id,
            ticket2_id=request.ticket2_id,
            similarity_score=similarity_score,
            is_similar=is_similar,
            threshold_used=threshold
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Ticket similarity error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to check ticket similarity"
        )


@router.get("/duplicates/config", response_model=DuplicateDetectionConfigResponse)
async def get_duplicate_detection_config() -> DuplicateDetectionConfigResponse:
    """Get current duplicate detection configuration."""
    try:
        from app.modules.ai.duplicates import get_duplicate_detector
        from app.modules.ai.duplicate_schemas import DuplicateDetectionConfigResponse
        
        detector = get_duplicate_detector()
        
        return DuplicateDetectionConfigResponse(
            similarity_threshold=detector.config.similarity_threshold,
            lookback_days=detector.config.lookback_days,
            max_candidates=detector.config.max_candidates,
            min_text_length=detector.config.min_text_length
        )
        
    except Exception as e:
        logger.error(f"Get duplicate config error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get duplicate detection configuration"
        )


@router.get("/duplicates/tickets/{ticket_id}", response_model=list[PotentialDuplicateResponse])
async def get_ticket_duplicates(
    ticket_id: uuid.UUID,
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
) -> list[PotentialDuplicateResponse]:
    """Get potential duplicates for a specific ticket."""
    try:
        from app.modules.ai.duplicates import get_duplicate_detector
        from app.modules.ai.duplicate_schemas import PotentialDuplicateResponse
        
        detector = get_duplicate_detector()
        
        duplicates = await detector.get_ticket_duplicates_history(
            ticket_id=ticket_id,
            tenant_id=tenant_id
        )
        
        return [
            PotentialDuplicateResponse.model_validate(dup)
            for dup in duplicates
        ]
        
    except Exception as e:
        logger.error(f"Get ticket duplicates error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get ticket duplicates"
        )
