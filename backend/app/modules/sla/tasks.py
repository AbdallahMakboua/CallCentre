"""Celery tasks for SLA monitoring."""
import asyncio
from typing import Dict

from app.celery_app import celery_app
from app.database import AsyncSessionLocal as async_session_factory
from app.modules.sla.service import SLAService


@celery_app.task(name="sla.check_breaches")
def check_sla_breaches() -> Dict[str, int]:
    """Periodic task: scan for SLA breaches and trigger escalations."""
    async def _check_breaches():
        async with async_session_factory() as db:
            breached_instances = await SLAService.check_breaches(db)
            
            # TODO: In future tasks, trigger notifications for breached SLAs
            # For now, just return the count
            return {
                "checked": len(breached_instances),
                "breached": len(breached_instances)
            }
    
    # Run the async function
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(_check_breaches())
