"""Student portal routers: dashboard, cart, pickup slots, orders, feedback, notifications, AI assistant."""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import db_transaction, get_db
from app.core.deps import get_current_user, require_admin, require_roles
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.core.security import utc_now
from app.models.enums import NotificationSeverity, NotificationType, OrderStatus, PaymentStatus, UserRole
from app.models.operations import GeneralFeedback, Notification, Order, OrderStatusHistory
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.student import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantMessageResponse,
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
    CheckoutRequest,
    FeedbackCreateRequest,
    FeedbackResponse,
    GeneralFeedbackCreateRequest,
    GeneralFeedbackResponse,
    NotificationListResponse,
    NotificationResponse,
    OrderCancelRequest,
    OrderResponse,
    PickupSlotResponse,
    ReorderResponse,
    StudentDashboardResponse,
)
from app.services.assistant_service import StudentAssistantService
from app.services.cart_service import CartService
from app.services.order_service import StudentOrderService

router = APIRouter(tags=["Student Portal"])

require_student_or_admin = require_roles([UserRole.STUDENT, UserRole.ADMIN])

ALLOWED_ORDER_TRANSITIONS = {
    OrderStatus.PENDING.value: {OrderStatus.CONFIRMED.value, OrderStatus.CANCELLED.value},
    OrderStatus.CONFIRMED.value: {OrderStatus.PREPARING.value, OrderStatus.CANCELLED.value},
    OrderStatus.PREPARING.value: {OrderStatus.READY.value},
    OrderStatus.READY.value: {OrderStatus.COMPLETED.value},
    OrderStatus.COMPLETED.value: set(),
    OrderStatus.CANCELLED.value: set(),
}

STATUS_TITLES = {
    "CONFIRMED": "Order accepted by kitchen",
    "PREPARING": "Your order is being prepared",
    "READY": "Your order is ready for pickup!",
    "COMPLETED": "Order completed — enjoy your meal!",
    "CANCELLED": "Order cancelled",
}


@router.get("/student/dashboard", response_model=StudentDashboardResponse, summary="Live student dashboard")
def get_student_dashboard(
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> StudentDashboardResponse:
    return StudentOrderService(db).get_dashboard(current_user.id)


# --- Cart ---
@router.get("/cart", response_model=CartResponse, summary="Get caller's persistent shopping cart")
def get_cart(current_user: User = Depends(require_student_or_admin), db: Session = Depends(get_db)) -> CartResponse:
    return CartService(db).get_cart(current_user.id)


@router.post("/cart/items", response_model=CartResponse, summary="Add food item to cart")
def add_cart_item(
    payload: CartItemAddRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).add_item(current_user.id, payload)


@router.patch("/cart/items/{cart_item_id}", response_model=CartResponse, summary="Update cart item quantity or notes")
def update_cart_item(
    cart_item_id: int,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).update_item(current_user.id, cart_item_id, payload)


@router.delete("/cart/items/{cart_item_id}", response_model=CartResponse, summary="Remove item from cart")
def remove_cart_item(
    cart_item_id: int,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).remove_item(current_user.id, cart_item_id)


@router.delete("/cart", response_model=CartResponse, summary="Clear entire cart")
def clear_cart(current_user: User = Depends(require_student_or_admin), db: Session = Depends(get_db)) -> CartResponse:
    return CartService(db).clear_cart(current_user.id)


# --- Pickup Slots ---
@router.get("/pickup-slots", response_model=List[PickupSlotResponse], summary="List available pickup slots")
def list_pickup_slots(
    slot_date: Optional[date] = Query(default=None),
    meal_window: Optional[str] = Query(default=None),
    available_only: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> List[PickupSlotResponse]:
    return StudentOrderService(db).list_pickup_slots(
        slot_date=slot_date,
        meal_window=meal_window,
        available_only=available_only,
    )


# --- Orders ---
@router.post(
    "/orders/checkout",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place atomic order from cart",
)
def checkout(
    payload: CheckoutRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return StudentOrderService(db).checkout(current_user, payload)


@router.get("/orders/my", response_model=PaginatedResponse[OrderResponse], summary="List caller's orders")
def list_my_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderResponse]:
    return StudentOrderService(db).list_my_orders(
        current_user.id,
        status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get("/orders/{order_id}", response_model=OrderResponse, summary="Retrieve single order details")
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return StudentOrderService(db).get_order_for_user(order_id, current_user)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse, summary="Cancel order per role rules")
def cancel_order(
    order_id: int,
    payload: OrderCancelRequest = OrderCancelRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return StudentOrderService(db).cancel_order(order_id, current_user, payload)


@router.post("/orders/{order_id}/reorder", response_model=ReorderResponse, summary="Add past order items back to cart")
def reorder(
    order_id: int,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> ReorderResponse:
    return StudentOrderService(db).reorder(order_id, current_user)


@router.post(
    "/orders/{order_id}/feedback",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit rating & feedback on a completed order",
)
def submit_feedback(
    order_id: int,
    payload: FeedbackCreateRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    return StudentOrderService(db).submit_feedback(order_id, current_user, payload)


# --- General Student Dashboard Feedback ---
@router.post(
    "/student/feedback",
    response_model=GeneralFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit general canteen or app feedback from the student dashboard",
)
def submit_general_feedback(
    payload: GeneralFeedbackCreateRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> GeneralFeedbackResponse:
    comment_clean = payload.comment.strip() if payload.comment else None
    with db_transaction(db):
        entry = GeneralFeedback(
            user_id=current_user.id,
            category=payload.category,
            rating=payload.rating,
            comment=comment_clean or None,
        )
        db.add(entry)
        db.flush()

        # Alert active administrators about the new feedback
        admins = db.query(User.id).filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).all()
        label = payload.category.replace("_", " ").title()
        msg = comment_clean or f"{current_user.full_name} rated {label} {payload.rating}/5."
        for (admin_id,) in admins:
            db.add(
                Notification(
                    user_id=admin_id,
                    notification_type=NotificationType.SYSTEM.value,
                    severity=NotificationSeverity.INFO.value if payload.rating >= 3 else NotificationSeverity.WARNING.value,
                    title=f"New Feedback ({payload.rating}/5) — {label}",
                    message=msg[:300],
                    related_entity_type="canteen_feedback",
                    related_entity_id=entry.id,
                )
            )
    db.refresh(entry)
    return GeneralFeedbackResponse.model_validate(entry)


@router.get(
    "/student/feedback",
    response_model=List[GeneralFeedbackResponse],
    summary="List caller's own dashboard feedback submissions",
)
def list_my_general_feedback(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> List[GeneralFeedbackResponse]:
    rows = (
        db.query(GeneralFeedback)
        .filter(GeneralFeedback.user_id == current_user.id)
        .order_by(GeneralFeedback.created_at.desc(), GeneralFeedback.id.desc())
        .limit(limit)
        .all()
    )
    return [GeneralFeedbackResponse.model_validate(r) for r in rows]


# --- Admin Order Transition (enables full lifecycle testing & student notifications) ---
class OrderStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(CONFIRMED|PREPARING|READY|COMPLETED|CANCELLED)$")
    note: Optional[str] = Field(default=None, max_length=300)
    mark_paid: bool = False


@router.patch(
    "/admin/orders/{order_id}/status",
    response_model=OrderResponse,
    summary="Advance order status (ADMIN only)",
)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> OrderResponse:
    svc = StudentOrderService(db)
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None:
        raise NotFoundError(f"Order #{order_id} was not found.", code="ORDER_NOT_FOUND")
    allowed = ALLOWED_ORDER_TRANSITIONS.get(order.status, set())
    if payload.status not in allowed:
        raise BusinessRuleError(
            f"Cannot transition order from {order.status} to {payload.status}.",
            code="INVALID_STATUS_TRANSITION",
        )
    if payload.status == OrderStatus.CANCELLED.value:
        return svc.cancel_order(order_id, admin, OrderCancelRequest(reason=payload.note or "Cancelled by admin"))

    prev = order.status
    with db_transaction(db):
        order.status = payload.status
        if payload.mark_paid or payload.status == OrderStatus.COMPLETED.value:
            order.payment_status = PaymentStatus.PAID.value
        if payload.status == OrderStatus.COMPLETED.value:
            order.completed_at = utc_now()
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=payload.status,
                changed_by_user_id=admin.id,
                note=payload.note or STATUS_TITLES.get(payload.status, payload.status),
            )
        )
        db.add(
            Notification(
                user_id=order.user_id,
                notification_type=NotificationType.ORDER_UPDATE.value,
                severity=NotificationSeverity.SUCCESS.value if payload.status in ("READY", "COMPLETED") else NotificationSeverity.INFO.value,
                title=f"{order.order_number}: {STATUS_TITLES.get(payload.status, payload.status)}",
                message=payload.note or f"Order status updated to {payload.status}.",
                related_entity_type="ORDER",
                related_entity_id=order.id,
            )
        )
    return svc.get_order_for_user(order.id, admin)


# --- Notifications ---
@router.get("/notifications", response_model=NotificationListResponse, summary="List caller's notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return StudentOrderService(db).list_notifications(current_user.id, unread_only=unread_only)


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return StudentOrderService(db).mark_notification_read(current_user.id, notification_id)


@router.post("/notifications/read-all", response_model=MessageResponse)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = StudentOrderService(db).mark_all_notifications_read(current_user.id)
    return MessageResponse(message=f"Marked {count} notification(s) as read.")


# --- Student AI Food Assistant ---
@router.post("/ai/assistant/chat", response_model=AssistantChatResponse, summary="Chat with Student AI Food Assistant")
def student_assistant_chat(
    payload: AssistantChatRequest,
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> AssistantChatResponse:
    return StudentAssistantService(db).chat(current_user, payload)


@router.get("/ai/assistant/history", response_model=List[AssistantMessageResponse], summary="Caller's AI chat history")
def student_assistant_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    current_user: User = Depends(require_student_or_admin),
    db: Session = Depends(get_db),
) -> List[AssistantMessageResponse]:
    return StudentAssistantService(db).get_history(current_user, session_id=session_id, limit=limit)
