"""Safe, non-blocking internal event hooks connecting canteen operations to SmartCanteen AI.

Failure rule: agent failures are logged cleanly and NEVER block or roll back
normal canteen ordering, inventory, or wastage transactions.
"""

from sqlalchemy.orm import Session

from app.ai.agent_orchestrator import SmartCanteenOrchestrator
from app.core.logging import get_logger
from app.models.enums import AgentTriggerSource

logger = get_logger(__name__)


def dispatch_domain_event(db: Session, event_name: str, *, actor_user_id: int | None = None) -> None:
    """Trigger lightweight safe AI monitoring after a committed canteen transaction."""
    task_map = {
        "INVENTORY_LOW": "INVENTORY",
        "WASTAGE_LOGGED": "WASTAGE",
        "ORDER_PLACED": "ORDERS",
    }
    task_type = task_map.get(event_name)
    if not task_type:
        return
    try:
        orch = SmartCanteenOrchestrator(db)
        orch.run_task(
            task_type=task_type,
            trigger_source=AgentTriggerSource.EVENT.value,
            prompt=f"Event trigger: {event_name}",
        )
    except Exception as exc:
        logger.warning("Non-blocking AI event hook %s failed safely: %s", event_name, exc)
