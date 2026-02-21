"""Escalation queue management and agent assignment."""
from __future__ import annotations

import enum
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_async_session
from app.modules.ai.models import AIEscalation
from app.modules.auth.models import User
from app.modules.tickets.models import Ticket, TicketPriority

logger = logging.getLogger(__name__)


class AgentAssignmentStrategy(str, enum.Enum):
    """Agent assignment strategies."""
    
    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"
    SKILL_BASED = "skill_based"
    MANUAL = "manual"


class EscalationQueueConfig(BaseModel):
    """Configuration for escalation queue management."""
    
    assignment_strategy: AgentAssignmentStrategy = Field(
        AgentAssignmentStrategy.ROUND_ROBIN,
        description="Default agent assignment strategy"
    )
    max_queue_age_hours: int = Field(24, description="Maximum hours an escalation can sit in queue")
    priority_boost_hours: int = Field(4, description="Hours after which to boost escalation priority")
    max_assignments_per_agent: int = Field(10, description="Maximum active assignments per agent")
    enable_skill_matching: bool = Field(False, description="Enable skill-based assignment")


class QueuedEscalation(BaseModel):
    """Escalation in the queue waiting for agent assignment."""
    
    escalation_id: uuid.UUID = Field(..., description="Escalation ID")
    ticket_id: uuid.UUID = Field(..., description="Associated ticket ID")
    ticket_number: int = Field(..., description="Human-readable ticket number")
    ticket_title: str = Field(..., description="Ticket title")
    conversation_id: uuid.UUID = Field(..., description="AI conversation ID")
    reason: str = Field(..., description="Escalation reason")
    priority: TicketPriority = Field(..., description="Current priority")
    ai_summary: str | None = Field(None, description="AI-generated summary")
    created_at: datetime = Field(..., description="When escalation was created")
    queue_position: int = Field(..., description="Position in queue (1-based)")
    estimated_wait_minutes: int | None = Field(None, description="Estimated wait time")
    
    class Config:
        from_attributes = True


class AgentWorkload(BaseModel):
    """Agent workload information."""
    
    agent_id: uuid.UUID = Field(..., description="Agent user ID")
    agent_name: str = Field(..., description="Agent full name")
    agent_email: str = Field(..., description="Agent email")
    active_tickets: int = Field(..., description="Number of active tickets assigned")
    escalations_assigned: int = Field(..., description="Number of active escalations")
    total_workload: int = Field(..., description="Total active items (tickets + escalations)")
    last_assignment: datetime | None = Field(None, description="Last assignment timestamp")
    is_available: bool = Field(..., description="Whether agent is available for new assignments")
    skills: list[str] = Field(default_factory=list, description="Agent skills/categories")
    
    class Config:
        from_attributes = True


class EscalationAssignment(BaseModel):
    """Result of escalation assignment to an agent."""
    
    escalation_id: uuid.UUID = Field(..., description="Escalation ID")
    assigned_agent_id: uuid.UUID = Field(..., description="Assigned agent ID")
    assigned_agent_name: str = Field(..., description="Assigned agent name")
    assignment_reason: str = Field(..., description="Why this agent was selected")
    assigned_at: datetime = Field(..., description="Assignment timestamp")


class EscalationQueueManager:
    """Manager for escalation queue operations and agent assignments."""
    
    def __init__(self, config: EscalationQueueConfig | None = None) -> None:
        """Initialize the escalation queue manager.
        
        Args:
            config: Configuration for queue management
        """
        self.config = config or EscalationQueueConfig()
    
    async def get_queue_status(self, tenant_id: uuid.UUID) -> dict[str, Any]:
        """Get current escalation queue status.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            Dictionary with queue statistics
        """
        async with get_async_session() as session:
            # Get unassigned escalations
            unassigned_query = select(func.count(AIEscalation.id)).where(
                and_(
                    AIEscalation.tenant_id == tenant_id,
                    AIEscalation.assigned_to.is_(None),
                    AIEscalation.picked_up_at.is_(None)
                )
            )
            unassigned_result = await session.execute(unassigned_query)
            unassigned_count = unassigned_result.scalar() or 0
            
            # Get assigned but not picked up escalations
            assigned_query = select(func.count(AIEscalation.id)).where(
                and_(
                    AIEscalation.tenant_id == tenant_id,
                    AIEscalation.assigned_to.isnot(None),
                    AIEscalation.picked_up_at.is_(None)
                )
            )
            assigned_result = await session.execute(assigned_query)
            assigned_count = assigned_result.scalar() or 0
            
            # Get average wait time for recent escalations
            recent_cutoff = datetime.utcnow() - timedelta(days=7)
            avg_wait_query = select(
                func.avg(
                    func.extract('epoch', AIEscalation.picked_up_at - AIEscalation.created_at)
                ) / 60  # Convert to minutes
            ).where(
                and_(
                    AIEscalation.tenant_id == tenant_id,
                    AIEscalation.picked_up_at.isnot(None),
                    AIEscalation.created_at >= recent_cutoff
                )
            )
            avg_wait_result = await session.execute(avg_wait_query)
            avg_wait_minutes = avg_wait_result.scalar() or 0
            
            # Get oldest unassigned escalation age
            oldest_query = select(
                func.min(AIEscalation.created_at)
            ).where(
                and_(
                    AIEscalation.tenant_id == tenant_id,
                    AIEscalation.assigned_to.is_(None),
                    AIEscalation.picked_up_at.is_(None)
                )
            )
            oldest_result = await session.execute(oldest_query)
            oldest_created = oldest_result.scalar()
            
            oldest_age_minutes = 0
            if oldest_created:
                age_delta = datetime.utcnow() - oldest_created
                oldest_age_minutes = int(age_delta.total_seconds() / 60)
            
            return {
                "total_in_queue": unassigned_count,
                "assigned_pending": assigned_count,
                "average_wait_minutes": round(avg_wait_minutes, 1),
                "oldest_queue_age_minutes": oldest_age_minutes,
                "queue_health": self._calculate_queue_health(unassigned_count, oldest_age_minutes)
            }
    
    async def get_escalation_queue(
        self,
        tenant_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0
    ) -> list[QueuedEscalation]:
        """Get escalations in the queue ordered by priority and age.
        
        Args:
            tenant_id: Tenant UUID
            limit: Maximum number of escalations to return
            offset: Number of escalations to skip
            
        Returns:
            List of QueuedEscalation objects
        """
        async with get_async_session() as session:
            # Join with tickets to get ticket information
            query = (
                select(AIEscalation, Ticket)
                .join(Ticket, AIEscalation.ticket_id == Ticket.id)
                .where(
                    and_(
                        AIEscalation.tenant_id == tenant_id,
                        AIEscalation.assigned_to.is_(None),
                        AIEscalation.picked_up_at.is_(None)
                    )
                )
                .order_by(
                    self._get_priority_order(),
                    AIEscalation.created_at.asc()  # FIFO within same priority
                )
                .limit(limit)
                .offset(offset)
            )
            
            result = await session.execute(query)
            rows = result.all()
            
            # Convert to QueuedEscalation objects with queue positions
            escalations = []
            for position, (escalation, ticket) in enumerate(rows, start=offset + 1):
                # Estimate wait time based on queue position and average processing time
                estimated_wait = self._estimate_wait_time(position)
                
                escalations.append(QueuedEscalation(
                    escalation_id=escalation.id,
                    ticket_id=escalation.ticket_id,
                    ticket_number=ticket.ticket_number,
                    ticket_title=ticket.title,
                    conversation_id=escalation.conversation_id,
                    reason=escalation.reason.value,
                    priority=escalation.priority,
                    ai_summary=escalation.ai_summary,
                    created_at=escalation.created_at,
                    queue_position=position,
                    estimated_wait_minutes=estimated_wait
                ))
            
            return escalations
    
    async def assign_next_escalation(
        self,
        tenant_id: uuid.UUID,
        strategy: AgentAssignmentStrategy | None = None
    ) -> EscalationAssignment | None:
        """Assign the next escalation in queue to an available agent.
        
        Args:
            tenant_id: Tenant UUID
            strategy: Assignment strategy to use (defaults to config strategy)
            
        Returns:
            EscalationAssignment if successful, None if no escalations or agents available
        """
        strategy = strategy or self.config.assignment_strategy
        
        async with get_async_session() as session:
            # Get next unassigned escalation
            escalation_query = (
                select(AIEscalation)
                .where(
                    and_(
                        AIEscalation.tenant_id == tenant_id,
                        AIEscalation.assigned_to.is_(None),
                        AIEscalation.picked_up_at.is_(None)
                    )
                )
                .order_by(
                    self._get_priority_order(),
                    AIEscalation.created_at.asc()
                )
                .limit(1)
            )
            
            escalation_result = await session.execute(escalation_query)
            escalation = escalation_result.scalar_one_or_none()
            
            if not escalation:
                return None
            
            # Find available agent using the specified strategy
            selected_agent = await self._select_agent(session, tenant_id, escalation, strategy)
            
            if not selected_agent:
                logger.warning(f"No available agents for escalation {escalation.id}")
                return None
            
            # Assign the escalation
            await session.execute(
                update(AIEscalation)
                .where(AIEscalation.id == escalation.id)
                .values(
                    assigned_to=selected_agent.id,
                    updated_at=datetime.utcnow()
                )
            )
            
            await session.commit()
            
            assignment_reason = self._get_assignment_reason(strategy, selected_agent)
            
            return EscalationAssignment(
                escalation_id=escalation.id,
                assigned_agent_id=selected_agent.id,
                assigned_agent_name=f"{selected_agent.first_name} {selected_agent.last_name}".strip(),
                assignment_reason=assignment_reason,
                assigned_at=datetime.utcnow()
            )
    
    async def pickup_escalation(
        self,
        escalation_id: uuid.UUID,
        agent_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> bool:
        """Mark an escalation as picked up by an agent.
        
        Args:
            escalation_id: Escalation ID
            agent_id: Agent user ID
            tenant_id: Tenant UUID
            
        Returns:
            True if successful, False otherwise
        """
        async with get_async_session() as session:
            # Update the escalation
            result = await session.execute(
                update(AIEscalation)
                .where(
                    and_(
                        AIEscalation.id == escalation_id,
                        AIEscalation.tenant_id == tenant_id,
                        AIEscalation.assigned_to == agent_id,
                        AIEscalation.picked_up_at.is_(None)
                    )
                )
                .values(
                    picked_up_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
            )
            
            if result.rowcount == 0:
                return False
            
            await session.commit()
            logger.info(f"Escalation {escalation_id} picked up by agent {agent_id}")
            return True
    
    async def reassign_escalation(
        self,
        escalation_id: uuid.UUID,
        new_agent_id: uuid.UUID,
        tenant_id: uuid.UUID,
        reason: str | None = None
    ) -> bool:
        """Reassign an escalation to a different agent.
        
        Args:
            escalation_id: Escalation ID
            new_agent_id: New agent user ID
            tenant_id: Tenant UUID
            reason: Optional reason for reassignment
            
        Returns:
            True if successful, False otherwise
        """
        async with get_async_session() as session:
            # Verify the new agent exists and is active
            agent_query = select(User).where(
                and_(
                    User.id == new_agent_id,
                    User.tenant_id == tenant_id,
                    User.role.in_(["agent", "admin"]),
                    User.is_active == True,
                    User.deleted_at.is_(None)
                )
            )
            agent_result = await session.execute(agent_query)
            agent = agent_result.scalar_one_or_none()
            
            if not agent:
                logger.warning(f"Agent {new_agent_id} not found or not available")
                return False
            
            # Update the escalation
            result = await session.execute(
                update(AIEscalation)
                .where(
                    and_(
                        AIEscalation.id == escalation_id,
                        AIEscalation.tenant_id == tenant_id
                    )
                )
                .values(
                    assigned_to=new_agent_id,
                    picked_up_at=None,  # Reset pickup time for reassignment
                    updated_at=datetime.utcnow()
                )
            )
            
            if result.rowcount == 0:
                return False
            
            await session.commit()
            logger.info(f"Escalation {escalation_id} reassigned to agent {new_agent_id}")
            return True
    
    async def get_agent_workloads(self, tenant_id: uuid.UUID) -> list[AgentWorkload]:
        """Get workload information for all agents.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            List of AgentWorkload objects
        """
        async with get_async_session() as session:
            # Get all active agents
            agents_query = select(User).where(
                and_(
                    User.tenant_id == tenant_id,
                    User.role.in_(["agent", "admin"]),
                    User.is_active == True,
                    User.deleted_at.is_(None)
                )
            )
            agents_result = await session.execute(agents_query)
            agents = agents_result.scalars().all()
            
            agent_workloads = []
            
            for agent in agents:
                # Count active tickets assigned to agent
                active_tickets_query = select(func.count(Ticket.id)).where(
                    and_(
                        Ticket.assignee_id == agent.id,
                        Ticket.status.in_(["open", "in_progress", "pending"]),
                        Ticket.deleted_at.is_(None)
                    )
                )
                active_tickets_result = await session.execute(active_tickets_query)
                active_tickets = active_tickets_result.scalar() or 0
                
                # Count active escalations assigned to agent
                escalations_query = select(func.count(AIEscalation.id)).where(
                    and_(
                        AIEscalation.assigned_to == agent.id,
                        AIEscalation.picked_up_at.is_(None)
                    )
                )
                escalations_result = await session.execute(escalations_query)
                escalations_assigned = escalations_result.scalar() or 0
                
                # Get last assignment timestamp (from both tickets and escalations)
                last_ticket_query = select(func.max(Ticket.updated_at)).where(
                    Ticket.assignee_id == agent.id
                )
                last_escalation_query = select(func.max(AIEscalation.updated_at)).where(
                    AIEscalation.assigned_to == agent.id
                )
                
                last_ticket_result = await session.execute(last_ticket_query)
                last_escalation_result = await session.execute(last_escalation_query)
                
                last_ticket_time = last_ticket_result.scalar()
                last_escalation_time = last_escalation_result.scalar()
                
                last_assignment = None
                if last_ticket_time and last_escalation_time:
                    last_assignment = max(last_ticket_time, last_escalation_time)
                elif last_ticket_time:
                    last_assignment = last_ticket_time
                elif last_escalation_time:
                    last_assignment = last_escalation_time
                
                total_workload = active_tickets + escalations_assigned
                is_available = total_workload < self.config.max_assignments_per_agent
                
                # For now, skills are not implemented - would come from user metadata
                skills = []
                
                agent_workloads.append(AgentWorkload(
                    agent_id=agent.id,
                    agent_name=f"{agent.first_name} {agent.last_name}".strip(),
                    agent_email=agent.email,
                    active_tickets=active_tickets,
                    escalations_assigned=escalations_assigned,
                    total_workload=total_workload,
                    last_assignment=last_assignment,
                    is_available=is_available,
                    skills=skills
                ))
            
            return agent_workloads
    
    async def auto_assign_escalations(self, tenant_id: uuid.UUID) -> list[EscalationAssignment]:
        """Automatically assign all pending escalations to available agents.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            List of successful assignments
        """
        assignments = []
        
        # Keep assigning until no more escalations or agents available
        while True:
            assignment = await self.assign_next_escalation(tenant_id)
            if not assignment:
                break
            assignments.append(assignment)
        
        logger.info(f"Auto-assigned {len(assignments)} escalations for tenant {tenant_id}")
        return assignments
    
    async def boost_stale_escalations(self, tenant_id: uuid.UUID) -> int:
        """Boost priority of escalations that have been waiting too long.
        
        Args:
            tenant_id: Tenant UUID
            
        Returns:
            Number of escalations boosted
        """
        boost_cutoff = datetime.utcnow() - timedelta(hours=self.config.priority_boost_hours)
        
        async with get_async_session() as session:
            # Find stale escalations that can be boosted
            stale_escalations_query = (
                select(AIEscalation)
                .where(
                    and_(
                        AIEscalation.tenant_id == tenant_id,
                        AIEscalation.assigned_to.is_(None),
                        AIEscalation.created_at <= boost_cutoff,
                        AIEscalation.priority != TicketPriority.urgent  # Don't boost beyond urgent
                    )
                )
            )
            
            result = await session.execute(stale_escalations_query)
            stale_escalations = result.scalars().all()
            
            boosted_count = 0
            
            for escalation in stale_escalations:
                # Boost priority one level
                new_priority = self._boost_priority(escalation.priority)
                if new_priority != escalation.priority:
                    await session.execute(
                        update(AIEscalation)
                        .where(AIEscalation.id == escalation.id)
                        .values(
                            priority=new_priority,
                            updated_at=datetime.utcnow()
                        )
                    )
                    boosted_count += 1
            
            if boosted_count > 0:
                await session.commit()
                logger.info(f"Boosted priority for {boosted_count} stale escalations")
            
            return boosted_count
    
    def _get_priority_order(self):
        """Get SQLAlchemy order clause for priority-based sorting."""
        # Order by priority: urgent -> high -> medium -> low
        return func.case(
            (AIEscalation.priority == TicketPriority.urgent, 1),
            (AIEscalation.priority == TicketPriority.high, 2),
            (AIEscalation.priority == TicketPriority.medium, 3),
            (AIEscalation.priority == TicketPriority.low, 4),
            else_=5
        )
    
    def _estimate_wait_time(self, queue_position: int) -> int:
        """Estimate wait time based on queue position.
        
        Args:
            queue_position: Position in queue (1-based)
            
        Returns:
            Estimated wait time in minutes
        """
        # Rough estimate: 15 minutes per position for the first 5, then 10 minutes each
        if queue_position <= 5:
            return queue_position * 15
        else:
            return 75 + (queue_position - 5) * 10  # 75 = 5 * 15
    
    def _calculate_queue_health(self, queue_size: int, oldest_age_minutes: int) -> str:
        """Calculate overall queue health status.
        
        Args:
            queue_size: Number of items in queue
            oldest_age_minutes: Age of oldest item in minutes
            
        Returns:
            Health status: "good", "warning", or "critical"
        """
        max_healthy_age = self.config.max_queue_age_hours * 60
        
        if queue_size == 0:
            return "good"
        elif queue_size <= 5 and oldest_age_minutes < max_healthy_age // 2:
            return "good"
        elif queue_size <= 15 and oldest_age_minutes < max_healthy_age:
            return "warning"
        else:
            return "critical"
    
    async def _select_agent(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        escalation: AIEscalation,
        strategy: AgentAssignmentStrategy
    ) -> User | None:
        """Select an agent for assignment based on strategy.
        
        Args:
            session: Database session
            tenant_id: Tenant UUID
            escalation: Escalation to assign
            strategy: Assignment strategy
            
        Returns:
            Selected User (agent) or None if no agent available
        """
        # Get available agents
        available_agents_query = select(User).where(
            and_(
                User.tenant_id == tenant_id,
                User.role.in_(["agent", "admin"]),
                User.is_active == True,
                User.deleted_at.is_(None)
            )
        )
        
        result = await session.execute(available_agents_query)
        agents = result.scalars().all()
        
        if not agents:
            return None
        
        # Filter out agents at capacity
        available_agents = []
        for agent in agents:
            workload_query = select(
                func.count(Ticket.id) + func.count(AIEscalation.id)
            ).select_from(
                Ticket.outerjoin(AIEscalation, AIEscalation.assigned_to == agent.id)
            ).where(
                or_(
                    and_(
                        Ticket.assignee_id == agent.id,
                        Ticket.status.in_(["open", "in_progress", "pending"])
                    ),
                    AIEscalation.picked_up_at.is_(None)
                )
            )
            
            workload_result = await session.execute(workload_query)
            workload = workload_result.scalar() or 0
            
            if workload < self.config.max_assignments_per_agent:
                available_agents.append(agent)
        
        if not available_agents:
            return None
        
        # Apply assignment strategy
        if strategy == AgentAssignmentStrategy.ROUND_ROBIN:
            return await self._select_round_robin_agent(session, available_agents)
        elif strategy == AgentAssignmentStrategy.LEAST_LOADED:
            return await self._select_least_loaded_agent(session, available_agents)
        else:
            # Default to round robin
            return await self._select_round_robin_agent(session, available_agents)
    
    async def _select_round_robin_agent(self, session: AsyncSession, agents: list[User]) -> User:
        """Select agent using round-robin strategy.
        
        Args:
            session: Database session
            agents: List of available agents
            
        Returns:
            Selected agent
        """
        # Find agent with oldest last assignment
        last_assigned_agent = None
        oldest_assignment = datetime.utcnow()
        
        for agent in agents:
            # Get last assignment time
            last_assignment_query = select(
                func.max(
                    func.greatest(
                        func.coalesce(func.max(Ticket.updated_at), datetime.min),
                        func.coalesce(func.max(AIEscalation.updated_at), datetime.min)
                    )
                )
            ).where(
                or_(
                    Ticket.assignee_id == agent.id,
                    AIEscalation.assigned_to == agent.id
                )
            )
            
            result = await session.execute(last_assignment_query)
            last_assignment = result.scalar()
            
            if not last_assignment:
                # Agent has never been assigned anything, select them
                return agent
            
            if last_assignment < oldest_assignment:
                oldest_assignment = last_assignment
                last_assigned_agent = agent
        
        return last_assigned_agent or agents[0]
    
    async def _select_least_loaded_agent(self, session: AsyncSession, agents: list[User]) -> User:
        """Select agent with least current workload.
        
        Args:
            session: Database session
            agents: List of available agents
            
        Returns:
            Agent with least workload
        """
        least_loaded_agent = agents[0]
        min_workload = float('inf')
        
        for agent in agents:
            # Calculate current workload
            workload_query = select(
                func.coalesce(func.count(Ticket.id), 0) + 
                func.coalesce(func.count(AIEscalation.id), 0)
            ).select_from(
                Ticket.outerjoin(AIEscalation, AIEscalation.assigned_to == agent.id)
            ).where(
                or_(
                    and_(
                        Ticket.assignee_id == agent.id,
                        Ticket.status.in_(["open", "in_progress", "pending"])
                    ),
                    and_(
                        AIEscalation.assigned_to == agent.id,
                        AIEscalation.picked_up_at.is_(None)
                    )
                )
            )
            
            result = await session.execute(workload_query)
            workload = result.scalar() or 0
            
            if workload < min_workload:
                min_workload = workload
                least_loaded_agent = agent
        
        return least_loaded_agent
    
    def _boost_priority(self, current_priority: TicketPriority) -> TicketPriority:
        """Boost priority by one level.
        
        Args:
            current_priority: Current priority level
            
        Returns:
            Boosted priority level
        """
        if current_priority == TicketPriority.low:
            return TicketPriority.medium
        elif current_priority == TicketPriority.medium:
            return TicketPriority.high
        elif current_priority == TicketPriority.high:
            return TicketPriority.urgent
        else:
            return current_priority  # Already at max
    
    def _get_assignment_reason(self, strategy: AgentAssignmentStrategy, agent: User) -> str:
        """Get human-readable reason for agent assignment.
        
        Args:
            strategy: Assignment strategy used
            agent: Selected agent
            
        Returns:
            Assignment reason string
        """
        if strategy == AgentAssignmentStrategy.ROUND_ROBIN:
            return "Selected using round-robin assignment"
        elif strategy == AgentAssignmentStrategy.LEAST_LOADED:
            return "Selected as least loaded available agent"
        elif strategy == AgentAssignmentStrategy.SKILL_BASED:
            return "Selected based on skill matching"
        else:
            return "Automatically assigned"


# Global instance
_escalation_manager: EscalationQueueManager | None = None


def get_escalation_manager() -> EscalationQueueManager:
    """Get singleton escalation queue manager instance."""
    global _escalation_manager
    if _escalation_manager is None:
        _escalation_manager = EscalationQueueManager()
    return _escalation_manager