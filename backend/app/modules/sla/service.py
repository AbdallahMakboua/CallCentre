"""Service layer for SLA module with business hours calculation."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.sla.exceptions import SLANotFound, SLAPolicyNotFound
from app.modules.sla.models import SLAInstance, SLAPolicy
from app.modules.tenants.models import TenantSettings
from app.modules.tickets.models import Ticket


class SLAService:
    """Service layer for SLA operations."""

    @staticmethod
    async def attach_to_ticket(db: AsyncSession, ticket: Ticket) -> SLAInstance:
        """Find matching policy and create SLA instance with calculated due times."""
        # Get the policy for this ticket's priority
        policy_stmt = select(SLAPolicy).where(
            and_(
                SLAPolicy.tenant_id == ticket.tenant_id,
                SLAPolicy.priority == ticket.priority,
                SLAPolicy.is_active.is_(True),
            )
        )
        policy_result = await db.execute(policy_stmt)
        policy = policy_result.scalar_one_or_none()

        if not policy:
            raise SLAPolicyNotFound(f"No active SLA policy found for priority {ticket.priority}")

        # Get tenant settings for business hours calculation
        settings_stmt = select(TenantSettings).where(
            TenantSettings.tenant_id == ticket.tenant_id
        )
        settings_result = await db.execute(settings_stmt)
        settings = settings_result.scalar_one_or_none()

        # Calculate due times
        created_at = ticket.created_at
        if policy.business_hours_only and settings:
            response_due_at = SLAService._calculate_business_hours_due_time(
                created_at, policy.response_time_minutes, settings
            )
            resolution_due_at = SLAService._calculate_business_hours_due_time(
                created_at, policy.resolution_time_minutes, settings
            )
        else:
            # Simple calculation - just add minutes
            response_due_at = created_at + timedelta(minutes=policy.response_time_minutes)
            resolution_due_at = created_at + timedelta(minutes=policy.resolution_time_minutes)

        # Create SLA instance
        sla_instance = SLAInstance(
            tenant_id=ticket.tenant_id,
            ticket_id=ticket.id,
            policy_id=policy.id,
            response_due_at=response_due_at,
            resolution_due_at=resolution_due_at,
        )

        db.add(sla_instance)
        await db.commit()
        await db.refresh(sla_instance)

        return sla_instance

    @staticmethod
    async def check_response_met(db: AsyncSession, ticket_id: uuid.UUID) -> None:
        """Mark response as met on first agent reply/assignment."""
        stmt = select(SLAInstance).where(
            and_(
                SLAInstance.ticket_id == ticket_id,
                SLAInstance.response_met_at.is_(None),
            )
        )
        result = await db.execute(stmt)
        sla_instance = result.scalar_one_or_none()

        if sla_instance:
            sla_instance.response_met_at = datetime.utcnow()
            await db.commit()

    @staticmethod
    async def check_resolution_met(db: AsyncSession, ticket_id: uuid.UUID) -> None:
        """Mark resolution as met when ticket is resolved."""
        stmt = select(SLAInstance).where(
            and_(
                SLAInstance.ticket_id == ticket_id,
                SLAInstance.resolution_met_at.is_(None),
            )
        )
        result = await db.execute(stmt)
        sla_instance = result.scalar_one_or_none()

        if sla_instance:
            sla_instance.resolution_met_at = datetime.utcnow()
            await db.commit()

    @staticmethod
    async def check_breaches(db: AsyncSession) -> list[SLAInstance]:
        """Find and mark breached SLAs."""
        now = datetime.utcnow()
        breached_instances = []

        # Check response breaches
        response_breach_stmt = select(SLAInstance).where(
            and_(
                SLAInstance.response_due_at < now,
                SLAInstance.response_met_at.is_(None),
                SLAInstance.response_breached.is_(False),
            )
        )
        response_result = await db.execute(response_breach_stmt)
        response_breached = response_result.scalars().all()

        for instance in response_breached:
            instance.response_breached = True
            breached_instances.append(instance)

        # Check resolution breaches
        resolution_breach_stmt = select(SLAInstance).where(
            and_(
                SLAInstance.resolution_due_at < now,
                SLAInstance.resolution_met_at.is_(None),
                SLAInstance.resolution_breached.is_(False),
            )
        )
        resolution_result = await db.execute(resolution_breach_stmt)
        resolution_breached = resolution_result.scalars().all()

        for instance in resolution_breached:
            instance.resolution_breached = True
            breached_instances.append(instance)

        if breached_instances:
            await db.commit()

        return breached_instances

    @staticmethod
    async def get_metrics(
        db: AsyncSession, 
        tenant_id: uuid.UUID, 
        start_date: datetime, 
        end_date: datetime
    ) -> dict[str, Any]:
        """Calculate SLA compliance rates and averages."""
        base_query = select(SLAInstance).where(
            and_(
                SLAInstance.tenant_id == tenant_id,
                SLAInstance.created_at >= start_date,
                SLAInstance.created_at <= end_date,
            )
        ).options(selectinload(SLAInstance.policy))

        result = await db.execute(base_query)
        instances = result.scalars().all()

        if not instances:
            return {
                "total_slas": 0,
                "response_compliance_rate": 0.0,
                "resolution_compliance_rate": 0.0,
                "avg_response_time_minutes": 0.0,
                "avg_resolution_time_minutes": 0.0,
                "by_priority": {},
            }

        # Calculate overall metrics
        total_slas = len(instances)
        response_met = sum(1 for i in instances if i.response_met_at is not None)
        resolution_met = sum(1 for i in instances if i.resolution_met_at is not None)

        response_compliance = (response_met / total_slas) * 100 if total_slas > 0 else 0
        resolution_compliance = (resolution_met / total_slas) * 100 if total_slas > 0 else 0

        # Calculate average times
        response_times = []
        resolution_times = []

        for instance in instances:
            if instance.response_met_at:
                response_time = (instance.response_met_at - instance.created_at).total_seconds() / 60
                response_times.append(response_time)
            
            if instance.resolution_met_at:
                resolution_time = (instance.resolution_met_at - instance.created_at).total_seconds() / 60
                resolution_times.append(resolution_time)

        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        avg_resolution_time = sum(resolution_times) / len(resolution_times) if resolution_times else 0

        # Calculate metrics by priority
        by_priority = {}
        priorities = set(instance.policy.priority for instance in instances)

        for priority in priorities:
            priority_instances = [i for i in instances if i.policy.priority == priority]
            priority_total = len(priority_instances)
            priority_response_met = sum(1 for i in priority_instances if i.response_met_at is not None)
            priority_resolution_met = sum(1 for i in priority_instances if i.resolution_met_at is not None)

            by_priority[priority] = {
                "total": priority_total,
                "response_compliance_rate": (priority_response_met / priority_total) * 100 if priority_total > 0 else 0,
                "resolution_compliance_rate": (priority_resolution_met / priority_total) * 100 if priority_total > 0 else 0,
            }

        return {
            "total_slas": total_slas,
            "response_compliance_rate": response_compliance,
            "resolution_compliance_rate": resolution_compliance,
            "avg_response_time_minutes": avg_response_time,
            "avg_resolution_time_minutes": avg_resolution_time,
            "by_priority": by_priority,
        }

    @staticmethod
    async def get_sla_by_ticket_id(db: AsyncSession, ticket_id: uuid.UUID) -> SLAInstance | None:
        """Get SLA instance for a specific ticket."""
        stmt = select(SLAInstance).where(SLAInstance.ticket_id == ticket_id).options(
            selectinload(SLAInstance.policy)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    def _calculate_business_hours_due_time(
        start_time: datetime, minutes_to_add: int, settings: TenantSettings
    ) -> datetime:
        """Calculate due time based on business hours."""
        business_hours = settings.business_hours
        holidays = settings.holidays or []
        
        # Convert holidays to dates for comparison
        holiday_dates = set()
        for holiday in holidays:
            if isinstance(holiday, str):
                try:
                    holiday_dates.add(datetime.fromisoformat(holiday).date())
                except ValueError:
                    continue
            elif isinstance(holiday, datetime):
                holiday_dates.add(holiday.date())

        current_time = start_time
        remaining_minutes = minutes_to_add

        while remaining_minutes > 0:
            # Get current day of week (Monday = 0)
            weekday = current_time.weekday()
            day_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
            day_name = day_names[weekday]

            # Skip weekends and holidays
            if day_name not in business_hours or current_time.date() in holiday_dates:
                # Move to next day at start of business hours
                current_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                continue

            day_config = business_hours[day_name]
            if not day_config:
                # No business hours for this day
                current_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                continue

            # Parse business hours
            start_hour, start_minute = map(int, day_config["start"].split(":"))
            end_hour, end_minute = map(int, day_config["end"].split(":"))

            day_start = current_time.replace(hour=start_hour, minute=start_minute, second=0, microsecond=0)
            day_end = current_time.replace(hour=end_hour, minute=end_minute, second=0, microsecond=0)

            # If current time is before business hours, move to start
            if current_time < day_start:
                current_time = day_start

            # If current time is after business hours, move to next day
            if current_time >= day_end:
                current_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                continue

            # Calculate available minutes in this business day
            available_minutes = (day_end - current_time).total_seconds() / 60

            if remaining_minutes <= available_minutes:
                # We can finish within this business day
                return current_time + timedelta(minutes=remaining_minutes)
            else:
                # Use all remaining business hours for today and continue tomorrow
                remaining_minutes -= available_minutes
                current_time = current_time.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

        return current_time
