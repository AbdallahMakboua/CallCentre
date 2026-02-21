"""API routes for tickets module."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.models import User, UserRole
from app.modules.auth.permissions import (
    require_agent_or_admin,
    require_any_authenticated,
)
from app.modules.tickets.exceptions import TicketAccessDenied
from app.modules.tickets.schemas import (
    ActivityResponse,
    CommentCreate,
    CommentResponse,
    TicketCreate,
    TicketCustomerUpdate,
    TicketFilters,
    TicketListResponse,
    TicketResponse,
    TicketUpdate,
)
from app.modules.tickets.escalation_schemas import (
    EscalationAssignmentRequest,
    EscalationReassignmentRequest,
    BulkEscalationAssignmentRequest,
    AutoAssignmentRequest,
    QueuedEscalationResponse,
    AgentWorkloadResponse,
    EscalationAssignmentResponse,
    EscalationQueueStatsResponse,
    BulkAssignmentResponse,
    AutoAssignmentResponse,
    EscalationPickupResponse,
    EscalationConfigResponse,
)
from app.modules.tickets.service import TicketService

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=TicketResponse)
async def create_ticket(
    data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Create a new ticket."""
    service = TicketService()
    ticket = await service.create_ticket(db, tenant_id, data, current_user.id)
    return TicketResponse.model_validate(ticket)


@router.get("/", response_model=TicketListResponse)
async def list_tickets(
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    assignee_id: uuid.UUID | None = None,
    requester_id: uuid.UUID | None = None,
    search: str | None = None,
    cursor: str | None = None,
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketListResponse:
    """List tickets with filtering and pagination."""
    filters = TicketFilters(
        status=status_filter,
        priority=priority,
        assignee_id=assignee_id,
        requester_id=requester_id,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    
    service = TicketService()
    return await service.list_tickets(
        db, tenant_id, filters, current_user.id, current_user.role
    )


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Get ticket by ID."""
    service = TicketService()
    ticket = await service.get_ticket(db, tenant_id, ticket_id)
    
    # Customers can only access their own tickets
    if current_user.role == UserRole.customer and ticket.requester_id != current_user.id:
        raise TicketAccessDenied()
    
    return TicketResponse.model_validate(ticket)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: uuid.UUID,
    data: TicketUpdate | TicketCustomerUpdate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> TicketResponse:
    """Update ticket."""
    service = TicketService()
    ticket = await service.get_ticket(db, tenant_id, ticket_id)
    
    # Customers can only update their own tickets and only description
    if current_user.role == UserRole.customer:
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
        # Convert to limited update schema for customers
        if isinstance(data, TicketUpdate):
            # Only allow description updates for customers
            data = TicketUpdate(description=data.description)
    
    updated_ticket = await service.update_ticket(
        db, tenant_id, ticket_id, data, current_user.id
    )
    return TicketResponse.model_validate(updated_ticket)


@router.post("/{ticket_id}/assign", response_model=TicketResponse)
async def assign_ticket(
    ticket_id: uuid.UUID,
    assignee_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> TicketResponse:
    """Assign or unassign ticket."""
    service = TicketService()
    ticket = await service.assign_ticket(
        db, tenant_id, ticket_id, assignee_id, current_user.id
    )
    return TicketResponse.model_validate(ticket)


@router.post("/{ticket_id}/comments", status_code=status.HTTP_201_CREATED, response_model=CommentResponse)
async def add_comment(
    ticket_id: uuid.UUID,
    data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> CommentResponse:
    """Add comment to ticket."""
    service = TicketService()
    
    # Customers can only comment on their own tickets
    if current_user.role == UserRole.customer:
        ticket = await service.get_ticket(db, tenant_id, ticket_id)
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
    
    comment = await service.add_comment(db, tenant_id, ticket_id, data, current_user.id)
    return CommentResponse.model_validate(comment)


@router.get("/{ticket_id}/comments", response_model=list[CommentResponse])
async def get_comments(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_any_authenticated),
) -> list[CommentResponse]:
    """Get ticket comments."""
    service = TicketService()
    
    # Customers can only view comments on their own tickets
    if current_user.role == UserRole.customer:
        ticket = await service.get_ticket(db, tenant_id, ticket_id)
        if ticket.requester_id != current_user.id:
            raise TicketAccessDenied()
    
    # Customers cannot see internal comments
    include_internal = current_user.role in [UserRole.agent, UserRole.admin]
    comments = await service.get_comments(db, tenant_id, ticket_id, include_internal)
    
    return [CommentResponse.model_validate(comment) for comment in comments]


@router.get("/{ticket_id}/activities", response_model=list[ActivityResponse])
async def get_activities(
    ticket_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> list[ActivityResponse]:
    """Get ticket activities (agents/admins only)."""
    service = TicketService()
    activities = await service.get_activities(db, tenant_id, ticket_id)
    
    return [ActivityResponse.model_validate(activity) for activity in activities]


# Escalation queue management endpoints
@router.get("/escalations/queue", response_model=list[QueuedEscalationResponse])
async def get_escalation_queue(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> list[QueuedEscalationResponse]:
    """Get escalation queue with pending assignments."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        escalations = await manager.get_escalation_queue(
            tenant_id=tenant_id,
            limit=limit,
            offset=offset
        )
        
        return [
            QueuedEscalationResponse.model_validate(esc)
            for esc in escalations
        ]
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get escalation queue: {e}"
        )


@router.get("/escalations/queue/stats", response_model=EscalationQueueStatsResponse)
async def get_queue_stats(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> EscalationQueueStatsResponse:
    """Get escalation queue statistics."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        stats = await manager.get_queue_status(tenant_id=tenant_id)
        
        return EscalationQueueStatsResponse.model_validate(stats)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get queue statistics: {e}"
        )


@router.post("/escalations/assign-next", response_model=EscalationAssignmentResponse | None)
async def assign_next_escalation(
    strategy: str = Query(None, description="Assignment strategy: round_robin, least_loaded, skill_based"),
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> EscalationAssignmentResponse | None:
    """Assign next escalation in queue to available agent."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager, AgentAssignmentStrategy
        
        manager = get_escalation_manager()
        
        # Parse strategy if provided
        assignment_strategy = None
        if strategy:
            try:
                assignment_strategy = AgentAssignmentStrategy(strategy)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid assignment strategy: {strategy}"
                )
        
        assignment = await manager.assign_next_escalation(
            tenant_id=tenant_id,
            strategy=assignment_strategy
        )
        
        if assignment:
            return EscalationAssignmentResponse.model_validate(assignment)
        return None
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to assign escalation: {e}"
        )


@router.post("/escalations/auto-assign", response_model=AutoAssignmentResponse)
async def auto_assign_escalations(
    request: AutoAssignmentRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> AutoAssignmentResponse:
    """Auto-assign multiple escalations to available agents."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        assignments = await manager.auto_assign_escalations(tenant_id=tenant_id)
        
        # Get remaining queue size
        queue_stats = await manager.get_queue_status(tenant_id=tenant_id)
        
        return AutoAssignmentResponse(
            assignments=[
                EscalationAssignmentResponse.model_validate(assignment)
                for assignment in assignments
            ],
            strategy_used=request.strategy or "round_robin",
            total_assigned=len(assignments),
            remaining_in_queue=queue_stats.get("total_in_queue", 0)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to auto-assign escalations: {e}"
        )


@router.post("/escalations/{escalation_id}/assign", response_model=dict)
async def assign_escalation(
    escalation_id: uuid.UUID,
    request: EscalationAssignmentRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> dict:
    """Manually assign escalation to specific agent."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        success = await manager.reassign_escalation(
            escalation_id=escalation_id,
            new_agent_id=request.agent_id,
            tenant_id=tenant_id,
            reason=request.reason
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Escalation not found or agent unavailable"
            )
        
        return {"message": "Escalation assigned successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to assign escalation: {e}"
        )


@router.post("/escalations/{escalation_id}/pickup", response_model=EscalationPickupResponse)
async def pickup_escalation(
    escalation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> EscalationPickupResponse:
    """Agent picks up an assigned escalation."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        from datetime import datetime
        
        manager = get_escalation_manager()
        success = await manager.pickup_escalation(
            escalation_id=escalation_id,
            agent_id=current_user.id,
            tenant_id=tenant_id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Escalation not available for pickup"
            )
        
        return EscalationPickupResponse(
            escalation_id=escalation_id,
            agent_id=current_user.id,
            picked_up_at=datetime.utcnow(),
            wait_time_minutes=None  # Could calculate this from escalation created_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to pickup escalation: {e}"
        )


@router.post("/escalations/{escalation_id}/reassign", response_model=dict)
async def reassign_escalation(
    escalation_id: uuid.UUID,
    request: EscalationReassignmentRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> dict:
    """Reassign escalation to different agent."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        success = await manager.reassign_escalation(
            escalation_id=escalation_id,
            new_agent_id=request.new_agent_id,
            tenant_id=tenant_id,
            reason=request.reason
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Escalation not found or new agent unavailable"
            )
        
        return {"message": "Escalation reassigned successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reassign escalation: {e}"
        )


@router.post("/escalations/bulk-assign", response_model=BulkAssignmentResponse)
async def bulk_assign_escalations(
    request: BulkEscalationAssignmentRequest,
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> BulkAssignmentResponse:
    """Bulk assign multiple escalations to an agent."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        
        successful_assignments = []
        failed_assignments = []
        
        for escalation_id in request.escalation_ids:
            try:
                success = await manager.reassign_escalation(
                    escalation_id=escalation_id,
                    new_agent_id=request.agent_id,
                    tenant_id=tenant_id,
                    reason=request.reason
                )
                
                if success:
                    successful_assignments.append({
                        "escalation_id": str(escalation_id),
                        "assigned_agent_id": str(request.agent_id),
                        "assigned_at": datetime.utcnow().isoformat()
                    })
                else:
                    failed_assignments.append({
                        "escalation_id": str(escalation_id),
                        "reason": "Escalation not found or agent unavailable"
                    })
            except Exception as e:
                failed_assignments.append({
                    "escalation_id": str(escalation_id),
                    "reason": str(e)
                })
        
        return BulkAssignmentResponse(
            successful_assignments=[],  # Would need to properly map to response schema
            failed_assignments=failed_assignments,
            total_requested=len(request.escalation_ids),
            total_successful=len(successful_assignments),
            total_failed=len(failed_assignments)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to bulk assign escalations: {e}"
        )


@router.get("/escalations/agents/workload", response_model=list[AgentWorkloadResponse])
async def get_agent_workloads(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> list[AgentWorkloadResponse]:
    """Get workload information for all agents."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        workloads = await manager.get_agent_workloads(tenant_id=tenant_id)
        
        return [
            AgentWorkloadResponse.model_validate(workload)
            for workload in workloads
        ]
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent workloads: {e}"
        )


@router.post("/escalations/boost-stale", response_model=dict)
async def boost_stale_escalations(
    db: AsyncSession = Depends(get_db),
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    current_user: User = Depends(require_agent_or_admin),
) -> dict:
    """Boost priority of escalations that have been waiting too long."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        boosted_count = await manager.boost_stale_escalations(tenant_id=tenant_id)
        
        return {
            "message": f"Boosted priority for {boosted_count} stale escalations",
            "boosted_count": boosted_count
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to boost stale escalations: {e}"
        )


@router.get("/escalations/config", response_model=EscalationConfigResponse)
async def get_escalation_config() -> EscalationConfigResponse:
    """Get escalation queue configuration."""
    try:
        from app.modules.tickets.escalation import get_escalation_manager
        
        manager = get_escalation_manager()
        config = manager.config
        
        return EscalationConfigResponse(
            assignment_strategy=config.assignment_strategy.value,
            max_queue_age_hours=config.max_queue_age_hours,
            priority_boost_hours=config.priority_boost_hours,
            max_assignments_per_agent=config.max_assignments_per_agent,
            enable_skill_matching=config.enable_skill_matching
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get escalation configuration: {e}"
        )
