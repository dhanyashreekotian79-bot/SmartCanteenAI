"""Registered READ_ONLY Python tools for the Student AI Food Assistant.

Every order-scoped tool enforces user_id == authenticated caller to guarantee
row-level data isolation.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.catalog import FoodCategory, FoodItem
from app.models.enums import OrderStatus, ToolSafetyLevel
from app.models.operations import Order


@dataclass(frozen=True)
class RegisteredTool:
    name: str
    safety_level: ToolSafetyLevel
    description: str
    func: Callable[..., Dict[str, Any]]


def tool_get_available_menu(
    db: Session,
    *,
    category_slug: Optional[str] = None,
    max_price: Optional[float] = None,
    dietary_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 8,
) -> Dict[str, Any]:
    """Retrieve live available food items matching optional student filters."""
    query = (
        db.query(FoodItem)
        .join(FoodCategory, FoodItem.category_id == FoodCategory.id)
        .options(joinedload(FoodItem.category))
        .filter(FoodItem.is_active.is_(True), FoodItem.is_available.is_(True))
    )
    if category_slug:
        query = query.filter(FoodCategory.slug == category_slug.lower())
    if max_price is not None:
        query = query.filter(FoodItem.price <= max_price)
    if dietary_type:
        query = query.filter(FoodItem.dietary_type == dietary_type.upper())
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(FoodItem.name.ilike(pattern))

    rows = query.order_by(FoodItem.avg_rating.desc(), FoodItem.price.asc()).limit(limit).all()
    return {
        "count": len(rows),
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "category": r.category.name if r.category else "Menu",
                "price": float(r.price),
                "dietary_type": r.dietary_type,
                "prep_time_minutes": r.prep_time_minutes,
                "avg_rating": float(r.avg_rating),
            }
            for r in rows
        ],
        "_orm_items": rows,
    }


def tool_get_my_orders(db: Session, *, user_id: int, limit: int = 5) -> Dict[str, Any]:
    """Retrieve ONLY the authenticated student's recent/active orders."""
    active_statuses = {
        OrderStatus.PENDING.value,
        OrderStatus.CONFIRMED.value,
        OrderStatus.PREPARING.value,
        OrderStatus.READY.value,
    }
    rows = (
        db.query(Order)
        .options(joinedload(Order.pickup_slot), joinedload(Order.items))
        .filter(Order.user_id == user_id)
        .order_by(Order.placed_at.desc(), Order.id.desc())
        .limit(limit)
        .all()
    )
    active = [r for r in rows if r.status in active_statuses]
    return {
        "total_recent": len(rows),
        "active_count": len(active),
        "orders": [
            {
                "order_number": r.order_number,
                "status": r.status,
                "payment_status": r.payment_status,
                "total_amount": float(r.total_amount),
                "pickup_window": (
                    f"{r.pickup_slot.start_time.strftime('%H:%M')}–{r.pickup_slot.end_time.strftime('%H:%M')}"
                    if r.pickup_slot
                    else ""
                ),
                "item_names": [i.item_name_snapshot for i in r.items],
                "max_prep_hint_minutes": 15,
            }
            for r in rows
        ],
    }


def tool_estimate_order_wait_time(db: Session, *, user_id: int) -> Dict[str, Any]:
    """Estimate wait time for caller's active order or current kitchen queue."""
    active_statuses = [
        OrderStatus.PENDING.value,
        OrderStatus.CONFIRMED.value,
        OrderStatus.PREPARING.value,
        OrderStatus.READY.value,
    ]
    queue_count = db.query(Order.id).filter(Order.status.in_(active_statuses)).count()
    my_active = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.pickup_slot))
        .filter(Order.user_id == user_id, Order.status.in_(active_statuses))
        .order_by(Order.placed_at.desc())
        .first()
    )
    base_wait = min(35, 6 + queue_count * 2)
    if my_active is None:
        return {
            "has_active_order": False,
            "kitchen_queue_count": queue_count,
            "estimated_wait_minutes": base_wait,
        }

    status_eta = {
        OrderStatus.READY.value: 0,
        OrderStatus.PREPARING.value: max(4, base_wait // 2),
        OrderStatus.CONFIRMED.value: base_wait,
        OrderStatus.PENDING.value: base_wait + 3,
    }.get(my_active.status, base_wait)

    return {
        "has_active_order": True,
        "order_number": my_active.order_number,
        "status": my_active.status,
        "kitchen_queue_count": queue_count,
        "estimated_wait_minutes": status_eta,
    }


STUDENT_TOOL_REGISTRY: Dict[str, RegisteredTool] = {
    "get_available_menu": RegisteredTool(
        name="get_available_menu",
        safety_level=ToolSafetyLevel.READ_ONLY,
        description="Search live available food items with optional price, category, and dietary filters.",
        func=tool_get_available_menu,
    ),
    "get_my_orders": RegisteredTool(
        name="get_my_orders",
        safety_level=ToolSafetyLevel.READ_ONLY,
        description="Retrieve the authenticated student's own orders and live status.",
        func=tool_get_my_orders,
    ),
    "estimate_order_wait_time": RegisteredTool(
        name="estimate_order_wait_time",
        safety_level=ToolSafetyLevel.READ_ONLY,
        description="Estimate pickup wait time for the authenticated student's active order or kitchen queue.",
        func=tool_estimate_order_wait_time,
    ),
}
