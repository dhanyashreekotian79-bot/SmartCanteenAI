"""Atomic order placement, tracking, reorder, cancellation, feedback, and student dashboard service."""

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import db_transaction
from app.core.exceptions import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import utc_now
from app.models.catalog import FoodItem, Ingredient, InventoryTransaction, Recipe
from app.models.enums import NotificationSeverity, NotificationType, OrderStatus, PaymentMethod, PaymentStatus, UserRole
from app.models.agent import SystemSetting
from app.models.operations import (
    Cart,
    CartItem,
    Feedback,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
    PickupSlot,
)
from app.models.user import AuditLog, User
from app.schemas.catalog import FoodItemResponse
from app.schemas.common import PaginatedResponse
from app.schemas.student import (
    CanteenInfoResponse,
    CheckoutRequest,
    FeedbackCreateRequest,
    FeedbackResponse,
    NotificationListResponse,
    NotificationResponse,
    OrderCancelRequest,
    OrderItemResponse,
    OrderResponse,
    OrderStatusHistoryResponse,
    PickupSlotResponse,
    ReorderResponse,
    StudentDashboardResponse,
)
from app.services.cart_service import CartService
from app.services.settings_helper import get_tax_rate_percent


class StudentOrderService:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _serialize_slot(slot: PickupSlot) -> PickupSlotResponse:
        return PickupSlotResponse(
            id=slot.id,
            slot_date=slot.slot_date,
            start_time=slot.start_time,
            end_time=slot.end_time,
            meal_window=slot.meal_window,
            max_capacity=slot.max_capacity,
            reserved_count=slot.reserved_count,
            remaining_capacity=max(0, slot.max_capacity - slot.reserved_count),
            is_active=slot.is_active,
        )

    def _serialize_order(self, order: Order) -> OrderResponse:
        history = sorted(order.status_history, key=lambda h: h.created_at)
        return OrderResponse(
            id=order.id,
            order_number=order.order_number,
            user_id=order.user_id,
            pickup_slot=self._serialize_slot(order.pickup_slot),
            status=order.status,
            payment_method=order.payment_method,
            payment_status=order.payment_status,
            subtotal_amount=order.subtotal_amount,
            tax_amount=order.tax_amount,
            total_amount=order.total_amount,
            special_instructions=order.special_instructions,
            cancellation_reason=order.cancellation_reason,
            placed_at=order.placed_at,
            estimated_ready_at=order.estimated_ready_at,
            completed_at=order.completed_at,
            items=[OrderItemResponse.model_validate(i) for i in order.items],
            status_history=[OrderStatusHistoryResponse.model_validate(h) for h in history],
            feedback=FeedbackResponse.model_validate(order.feedback) if order.feedback else None,
        )

    def _load_order(self, order_id: int) -> Order:
        order = (
            self.db.query(Order)
            .options(
                joinedload(Order.pickup_slot),
                joinedload(Order.items),
                joinedload(Order.status_history),
                joinedload(Order.feedback),
            )
            .filter(Order.id == order_id)
            .first()
        )
        if order is None:
            raise NotFoundError(f"Order #{order_id} was not found.", code="ORDER_NOT_FOUND")
        return order

    def list_pickup_slots(
        self,
        *,
        slot_date: Optional[date] = None,
        meal_window: Optional[str] = None,
        available_only: bool = True,
    ) -> List[PickupSlotResponse]:
        query = self.db.query(PickupSlot).filter(PickupSlot.is_active.is_(True))
        if slot_date is not None:
            query = query.filter(PickupSlot.slot_date == slot_date)
        else:
            query = query.filter(PickupSlot.slot_date >= date.today())
        if meal_window:
            query = query.filter(PickupSlot.meal_window == meal_window.upper())
        if available_only:
            query = query.filter(PickupSlot.reserved_count < PickupSlot.max_capacity)
        slots = query.order_by(PickupSlot.slot_date.asc(), PickupSlot.start_time.asc()).all()
        return [self._serialize_slot(s) for s in slots]

    def checkout(self, user: User, payload: CheckoutRequest) -> OrderResponse:
        """Atomically place an order from the caller's server-backed cart."""
        cart = (
            self.db.query(Cart)
            .options(
                joinedload(Cart.items)
                .joinedload(CartItem.food_item)
                .joinedload(FoodItem.recipes)
                .joinedload(Recipe.ingredient)
            )
            .filter(Cart.user_id == user.id)
            .first()
        )
        if cart is None or not cart.items:
            raise BusinessRuleError("Your cart is empty. Add items before checking out.", code="EMPTY_CART")

        slot = self.db.query(PickupSlot).filter(PickupSlot.id == payload.pickup_slot_id).first()
        if slot is None or not slot.is_active:
            raise NotFoundError("Selected pickup slot is unavailable.", code="SLOT_NOT_FOUND")
        if slot.reserved_count >= slot.max_capacity:
            raise ConflictError("Selected pickup slot is full. Please choose another time window.", code="SLOT_FULL")

        tax_rate = get_tax_rate_percent(self.db)
        now = utc_now()

        # Verify all items available and compute required ingredient deductions upfront
        subtotal = Decimal("0.00")
        ingredient_needs: dict[int, Decimal] = {}
        max_prep_time = 10

        for ci in cart.items:
            food = ci.food_item
            if food is None or not food.is_active or not food.is_available:
                raise BusinessRuleError(
                    f"'{food.name if food else 'Selected item'}' is no longer available.",
                    code="ITEM_UNAVAILABLE",
                )
            subtotal += (food.price * ci.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            max_prep_time = max(max_prep_time, food.prep_time_minutes)
            for recipe in food.recipes:
                need = (recipe.quantity_required * ci.quantity).quantize(Decimal("0.001"))
                ingredient_needs[recipe.ingredient_id] = ingredient_needs.get(recipe.ingredient_id, Decimal("0.000")) + need

        tax_amount = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_amount = subtotal + tax_amount

        # Check aggregate stock across all items in the cart before committing
        ingredients_by_id: dict[int, Ingredient] = {}
        if ingredient_needs:
            rows = self.db.query(Ingredient).filter(Ingredient.id.in_(ingredient_needs.keys())).all()
            ingredients_by_id = {r.id: r for r in rows}
            for ing_id, required in ingredient_needs.items():
                ing = ingredients_by_id.get(ing_id)
                if ing is None or ing.current_stock < required:
                    ing_name = ing.name if ing else f"Ingredient #{ing_id}"
                    avail = str(ing.current_stock) if ing else "0"
                    raise ConflictError(
                        f"Insufficient kitchen stock for {ing_name} (need {required}, have {avail}).",
                        code="INSUFFICIENT_STOCK",
                        details={"ingredient_id": ing_id, "required": str(required), "available": avail},
                    )

        # Phase 5 rule: never mark orders as PAID without explicit payment confirmation.
        payment_status = PaymentStatus.PENDING.value
        seq = int(self.db.query(func.count(Order.id)).scalar() or 0) + 1
        order_number = f"SC-{now.strftime('%Y%m%d')}-{seq:04d}"

        with db_transaction(self.db):
            # Atomic slot reservation check
            slot.reserved_count += 1

            order = Order(
                order_number=order_number,
                user_id=user.id,
                pickup_slot_id=slot.id,
                status=OrderStatus.PENDING.value,
                payment_method=payload.payment_method,
                payment_status=payment_status,
                subtotal_amount=subtotal,
                tax_amount=tax_amount,
                total_amount=total_amount,
                special_instructions=payload.special_instructions.strip() if payload.special_instructions else None,
                placed_at=now,
                estimated_ready_at=now + timedelta(minutes=max_prep_time + 5),
            )
            self.db.add(order)
            self.db.flush()

            for ci in cart.items:
                food = ci.food_item
                line_total = (food.price * ci.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                self.db.add(
                    OrderItem(
                        order_id=order.id,
                        food_item_id=food.id,
                        item_name_snapshot=food.name,
                        unit_price_snapshot=food.price,
                        quantity=ci.quantity,
                        line_total=line_total,
                        notes=ci.notes,
                    )
                )

            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=None,
                    to_status=OrderStatus.PENDING.value,
                    changed_by_user_id=user.id,
                    note="Order placed by student",
                    created_at=now,
                )
            )

            # Deduct recipe ingredients and record immutable ledger entries
            for ing_id, required in ingredient_needs.items():
                ing = ingredients_by_id[ing_id]
                ing.current_stock = (ing.current_stock - required).quantize(Decimal("0.001"))
                self.db.add(
                    InventoryTransaction(
                        ingredient_id=ing.id,
                        change_type="ORDER_DEDUCTION",
                        quantity_delta=-required,
                        stock_after=ing.current_stock,
                        unit_cost_snapshot=ing.unit_cost,
                        reference_type="ORDER",
                        reference_id=order.id,
                        reason=f"Auto-deducted for order {order_number}",
                        performed_by_user_id=user.id,
                    )
                )

            # Clear cart atomically
            self.db.query(CartItem).filter(CartItem.cart_id == cart.id).delete(synchronize_session="fetch")

            # Notify student
            self.db.add(
                Notification(
                    user_id=user.id,
                    notification_type=NotificationType.ORDER_UPDATE.value,
                    severity=NotificationSeverity.SUCCESS.value,
                    title=f"Order {order_number} confirmed",
                    message=(
                        f"Your order totaling ₹{total_amount} is queued for pickup "
                        f"({slot.start_time.strftime('%H:%M')}–{slot.end_time.strftime('%H:%M')})."
                    ),
                    related_entity_type="ORDER",
                    related_entity_id=order.id,
                )
            )

            # Notify admins
            admins = self.db.query(User.id).filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).all()
            for (admin_id,) in admins:
                self.db.add(
                    Notification(
                        user_id=admin_id,
                        notification_type=NotificationType.ORDER_UPDATE.value,
                        severity=NotificationSeverity.INFO.value,
                        title=f"New order {order_number}",
                        message=f"{user.full_name} placed an order of ₹{total_amount} ({slot.meal_window}).",
                        related_entity_type="ORDER",
                        related_entity_id=order.id,
                    )
                )

            self.db.add(
                AuditLog(
                    actor_user_id=user.id,
                    actor_role=user.role,
                    action="ORDER_CREATED",
                    entity_type="orders",
                    entity_id=str(order.id),
                )
            )

        return self._serialize_order(self._load_order(order.id))

    def list_my_orders(
        self,
        user_id: int,
        *,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[OrderResponse]:
        query = (
            self.db.query(Order)
            .options(
                joinedload(Order.pickup_slot),
                joinedload(Order.items),
                joinedload(Order.status_history),
                joinedload(Order.feedback),
            )
            .filter(Order.user_id == user_id)
        )
        if status:
            query = query.filter(Order.status == status.upper())

        total = query.count()
        rows = (
            query.order_by(Order.placed_at.desc(), Order.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse[OrderResponse](
            items=[self._serialize_order(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_order_for_user(self, order_id: int, user: User) -> OrderResponse:
        order = self._load_order(order_id)
        if user.role != UserRole.ADMIN.value and order.user_id != user.id:
            raise ForbiddenError("You can only view your own orders.", code="FORBIDDEN_ORDER")
        return self._serialize_order(order)

    def cancel_order(self, order_id: int, user: User, payload: OrderCancelRequest) -> OrderResponse:
        """Allow students to cancel only their own PENDING PAY_AT_COUNTER orders; restore stock atomically."""
        order = self._load_order(order_id)
        if user.role != UserRole.ADMIN.value and order.user_id != user.id:
            raise ForbiddenError("You cannot cancel another student's order.", code="FORBIDDEN_ORDER")

        if user.role != UserRole.ADMIN.value:
            cancel_setting = (
                self.db.query(SystemSetting).filter(SystemSetting.key == "allow_student_cancel_pending").first()
            )
            cancel_enabled = True if cancel_setting is None else cancel_setting.value.lower() == "true"
            if not cancel_enabled:
                raise BusinessRuleError(
                    "Self-service order cancellation is currently disabled by the canteen administrator.",
                    code="CANCELLATION_DISABLED",
                )
            if order.status != OrderStatus.PENDING.value:
                raise BusinessRuleError(
                    "Only PENDING orders can be self-cancelled. Contact the canteen desk for help.",
                    code="CANNOT_CANCEL_STATUS",
                )
            if order.payment_status == PaymentStatus.PAID.value:
                raise BusinessRuleError(
                    "Paid orders cannot be self-cancelled automatically. Please request admin assistance.",
                    code="PAID_ORDER_PROTECTED",
                )
        else:
            if order.status not in (OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value):
                raise BusinessRuleError(
                    "Orders already in preparation or completed cannot be cancelled.",
                    code="CANNOT_CANCEL_STATUS",
                )

        reason = (payload.reason or "Cancelled").strip()
        prev_status = order.status

        with db_transaction(self.db):
            order.status = OrderStatus.CANCELLED.value
            order.cancellation_reason = reason
            if order.payment_status == PaymentStatus.PAID.value and user.role == UserRole.ADMIN.value:
                order.payment_status = PaymentStatus.REFUNDED.value

            if order.pickup_slot.reserved_count > 0:
                order.pickup_slot.reserved_count -= 1

            # Restore recipe deductions made for this order
            deductions = (
                self.db.query(InventoryTransaction)
                .filter(
                    InventoryTransaction.reference_type == "ORDER",
                    InventoryTransaction.reference_id == order.id,
                    InventoryTransaction.change_type == "ORDER_DEDUCTION",
                )
                .all()
            )
            for tx in deductions:
                ing = self.db.query(Ingredient).filter(Ingredient.id == tx.ingredient_id).first()
                if ing is not None:
                    restore_qty = abs(tx.quantity_delta)
                    ing.current_stock = (ing.current_stock + restore_qty).quantize(Decimal("0.001"))
                    self.db.add(
                        InventoryTransaction(
                            ingredient_id=ing.id,
                            change_type="ORDER_RESTORE",
                            quantity_delta=restore_qty,
                            stock_after=ing.current_stock,
                            unit_cost_snapshot=ing.unit_cost,
                            reference_type="ORDER",
                            reference_id=order.id,
                            reason=f"Restored on cancellation of {order.order_number}",
                            performed_by_user_id=user.id,
                        )
                    )

            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev_status,
                    to_status=OrderStatus.CANCELLED.value,
                    changed_by_user_id=user.id,
                    note=reason,
                )
            )
            self.db.add(
                Notification(
                    user_id=order.user_id,
                    notification_type=NotificationType.ORDER_UPDATE.value,
                    severity=NotificationSeverity.WARNING.value,
                    title=f"Order {order.order_number} cancelled",
                    message=f"Reason: {reason}",
                    related_entity_type="ORDER",
                    related_entity_id=order.id,
                )
            )
            self.db.add(
                AuditLog(
                    actor_user_id=user.id,
                    actor_role=user.role,
                    action="ORDER_CANCELLED",
                    entity_type="orders",
                    entity_id=str(order.id),
                )
            )

        return self._serialize_order(self._load_order(order.id))

    def reorder(self, order_id: int, user: User) -> ReorderResponse:
        order = self._load_order(order_id)
        if order.user_id != user.id:
            raise ForbiddenError("You can only reorder your own past orders.", code="FORBIDDEN_ORDER")

        cart_svc = CartService(self.db)
        added = 0
        skipped: list[str] = []
        for item in order.items:
            try:
                from app.schemas.student import CartItemAddRequest

                cart_svc.add_item(
                    user.id,
                    CartItemAddRequest(food_item_id=item.food_item_id, quantity=item.quantity, notes=item.notes),
                )
                added += 1
            except (BusinessRuleError, ConflictError, NotFoundError):
                skipped.append(item.item_name_snapshot)

        return ReorderResponse(added_count=added, skipped_items=skipped, cart=cart_svc.get_cart(user.id))

    def submit_feedback(self, order_id: int, user: User, payload: FeedbackCreateRequest) -> FeedbackResponse:
        order = self._load_order(order_id)
        if order.user_id != user.id:
            raise ForbiddenError("You can only rate your own orders.", code="FORBIDDEN_ORDER")
        if order.status != OrderStatus.COMPLETED.value:
            raise BusinessRuleError("Feedback can only be submitted for COMPLETED orders.", code="ORDER_NOT_COMPLETED")
        if order.feedback is not None:
            raise ConflictError("Feedback has already been submitted for this order.", code="FEEDBACK_EXISTS")

        target_food_id = payload.food_item_id or (order.items[0].food_item_id if order.items else None)
        with db_transaction(self.db):
            fb = Feedback(
                order_id=order.id,
                user_id=user.id,
                food_item_id=target_food_id,
                rating=payload.rating,
                comment=payload.comment.strip() if payload.comment else None,
            )
            self.db.add(fb)
            if target_food_id is not None:
                food = self.db.query(FoodItem).filter(FoodItem.id == target_food_id).first()
                if food is not None:
                    new_count = food.rating_count + 1
                    weighted = (food.avg_rating * food.rating_count + Decimal(payload.rating)) / Decimal(new_count)
                    food.avg_rating = weighted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    food.rating_count = new_count

        self.db.refresh(fb)
        return FeedbackResponse.model_validate(fb)

    def list_notifications(self, user_id: int, unread_only: bool = False) -> NotificationListResponse:
        base_q = self.db.query(Notification).filter(Notification.user_id == user_id)
        unread_count = base_q.filter(Notification.is_read.is_(False)).count()
        query = base_q.filter(Notification.is_read.is_(False)) if unread_only else base_q
        items = query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(50).all()
        return NotificationListResponse(
            items=[NotificationResponse.model_validate(n) for n in items],
            unread_count=unread_count,
            total=base_q.count(),
        )

    def mark_notification_read(self, user_id: int, notification_id: int) -> NotificationResponse:
        notif = (
            self.db.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )
        if notif is None:
            raise NotFoundError("Notification was not found.", code="NOTIFICATION_NOT_FOUND")
        with db_transaction(self.db):
            notif.is_read = True
        self.db.refresh(notif)
        return NotificationResponse.model_validate(notif)

    def mark_all_notifications_read(self, user_id: int) -> int:
        with db_transaction(self.db):
            updated = (
                self.db.query(Notification)
                .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
                .update({Notification.is_read: True})
            )
        return int(updated)

    def get_dashboard(self, user_id: int) -> StudentDashboardResponse:
        active_statuses = [
            OrderStatus.PENDING.value,
            OrderStatus.CONFIRMED.value,
            OrderStatus.PREPARING.value,
            OrderStatus.READY.value,
        ]
        active_rows = (
            self.db.query(Order)
            .options(
                joinedload(Order.pickup_slot),
                joinedload(Order.items),
                joinedload(Order.status_history),
                joinedload(Order.feedback),
            )
            .filter(Order.user_id == user_id, Order.status.in_(active_statuses))
            .order_by(Order.placed_at.desc())
            .limit(5)
            .all()
        )
        recent_rows = (
            self.db.query(Order)
            .options(
                joinedload(Order.pickup_slot),
                joinedload(Order.items),
                joinedload(Order.status_history),
                joinedload(Order.feedback),
            )
            .filter(Order.user_id == user_id)
            .order_by(Order.placed_at.desc())
            .limit(5)
            .all()
        )
        featured = (
            self.db.query(FoodItem)
            .options(joinedload(FoodItem.category))
            .filter(FoodItem.is_active.is_(True), FoodItem.is_available.is_(True), FoodItem.is_featured.is_(True))
            .order_by(FoodItem.avg_rating.desc())
            .limit(4)
            .all()
        )
        specials = (
            self.db.query(FoodItem)
            .options(joinedload(FoodItem.category))
            .filter(FoodItem.is_active.is_(True), FoodItem.is_available.is_(True), FoodItem.is_special.is_(True))
            .order_by(FoodItem.avg_rating.desc())
            .limit(3)
            .all()
        )
        unread = (
            self.db.query(func.count(Notification.id))
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .scalar()
            or 0
        )
        total_orders = self.db.query(func.count(Order.id)).filter(Order.user_id == user_id).scalar() or 0
        queue_count = self.db.query(func.count(Order.id)).filter(Order.status.in_(active_statuses)).scalar() or 0
        est_wait = min(35, 6 + int(queue_count) * 2)

        # Personalized recommendations from real student order history + popularity + live availability
        ordered_category_ids = [
            cid
            for (cid,) in self.db.query(FoodItem.category_id)
            .join(OrderItem, OrderItem.food_item_id == FoodItem.id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.user_id == user_id)
            .distinct()
            .all()
        ]
        student_user = self.db.query(User).filter(User.id == user_id).first()
        rec_query = (
            self.db.query(FoodItem)
            .options(joinedload(FoodItem.category))
            .outerjoin(OrderItem, OrderItem.food_item_id == FoodItem.id)
            .filter(FoodItem.is_active.is_(True), FoodItem.is_available.is_(True))
        )
        if ordered_category_ids:
            rec_query = rec_query.filter(FoodItem.category_id.in_(ordered_category_ids))
        elif student_user and student_user.dietary_preference in ("VEG", "VEGAN", "NON_VEG", "EGG"):
            rec_query = rec_query.filter(FoodItem.dietary_type == student_user.dietary_preference)

        recommended = (
            rec_query.group_by(FoodItem.id)
            .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc(), FoodItem.avg_rating.desc())
            .limit(4)
            .all()
        )
        if len(recommended) < 4:
            existing_ids = {r.id for r in recommended}
            extras = (
                self.db.query(FoodItem)
                .options(joinedload(FoodItem.category))
                .outerjoin(OrderItem, OrderItem.food_item_id == FoodItem.id)
                .filter(
                    FoodItem.is_active.is_(True),
                    FoodItem.is_available.is_(True),
                    FoodItem.id.notin_(existing_ids) if existing_ids else True,
                )
                .group_by(FoodItem.id)
                .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc(), FoodItem.avg_rating.desc())
                .limit(4 - len(recommended))
                .all()
            )
            recommended.extend(extras)

        open_row = self.db.query(SystemSetting).filter(SystemSetting.key == "canteen_open_time").first()
        close_row = self.db.query(SystemSetting).filter(SystemSetting.key == "canteen_close_time").first()
        cancel_row = self.db.query(SystemSetting).filter(SystemSetting.key == "allow_student_cancel_pending").first()
        open_time = open_row.value if open_row else "07:30"
        close_time = close_row.value if close_row else "21:30"
        cancel_allowed = True if cancel_row is None else cancel_row.value.lower() == "true"

        return StudentDashboardResponse(
            active_orders=[self._serialize_order(r) for r in active_rows],
            recent_orders=[self._serialize_order(r) for r in recent_rows],
            featured_items=[FoodItemResponse.model_validate(f) for f in featured],
            special_items=[FoodItemResponse.model_validate(f) for f in specials],
            recommended_items=[FoodItemResponse.model_validate(f) for f in recommended],
            unread_notifications=int(unread),
            total_orders_placed=int(total_orders),
            estimated_kitchen_wait_minutes=est_wait,
            canteen_info=CanteenInfoResponse(
                open_time=open_time,
                close_time=close_time,
                is_open=True,
                estimated_wait_minutes=est_wait,
                cancellation_allowed_for_pending=cancel_allowed,
            ),
        )
