"""Orders, carts, pickup slots, preparation, wastage, feedback, and notifications models."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.models.mixins import TimestampMixin


class PickupSlot(Base, TimestampMixin):
    """Scheduled pickup window with enforced capacity limit."""

    __tablename__ = "pickup_slots"
    __table_args__ = (
        UniqueConstraint("slot_date", "start_time", "end_time", name="uq_pickup_slot_window"),
        CheckConstraint("max_capacity > 0", name="positive_max_capacity"),
        CheckConstraint("reserved_count >= 0 AND reserved_count <= max_capacity", name="valid_reserved_count"),
        CheckConstraint("meal_window IN ('BREAKFAST','LUNCH','SNACKS','DINNER')", name="valid_slot_meal_window"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    meal_window: Mapped[str] = mapped_column(String(20), nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    orders: Mapped[List["Order"]] = relationship(back_populates="pickup_slot")


class Cart(Base, TimestampMixin):
    """Persistent shopping cart owned by a single student."""

    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="cart")
    items: Mapped[List["CartItem"]] = relationship(back_populates="cart", cascade="all, delete-orphan")


class CartItem(Base, TimestampMixin):
    """Line item inside a student's persistent cart."""

    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "food_item_id", name="uq_cart_food_item"),
        CheckConstraint("quantity > 0", name="positive_cart_quantity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cart_id: Mapped[int] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"), nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    cart: Mapped["Cart"] = relationship(back_populates="items")
    food_item: Mapped["FoodItem"] = relationship()


class Order(Base, TimestampMixin):
    """Student canteen order with full financial and status snapshot."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','CONFIRMED','PREPARING','READY','COMPLETED','CANCELLED')",
            name="valid_order_status",
        ),
        CheckConstraint(
            "payment_method IN ('CAMPUS_WALLET','UPI_SIM','PAY_AT_COUNTER')",
            name="valid_payment_method",
        ),
        CheckConstraint(
            "payment_status IN ('PAID','PENDING','REFUNDED')",
            name="valid_payment_status",
        ),
        CheckConstraint("total_amount >= 0", name="non_negative_total"),
        Index("ix_orders_user_placed", "user_id", "placed_at"),
        Index("ix_orders_status_placed", "status", "placed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    pickup_slot_id: Mapped[int] = mapped_column(ForeignKey("pickup_slots.id", ondelete="RESTRICT"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    payment_method: Mapped[str] = mapped_column(String(25), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    special_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    estimated_ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="orders")
    pickup_slot: Mapped["PickupSlot"] = relationship(back_populates="orders")
    items: Mapped[List["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    status_history: Mapped[List["OrderStatusHistory"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    feedback: Mapped[Optional["Feedback"]] = relationship(back_populates="order", uselist=False)


class OrderItem(Base):
    """Snapshot of a food item purchased within an order."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="positive_order_item_qty"),
        CheckConstraint("unit_price_snapshot >= 0", name="non_negative_unit_price"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(ForeignKey("food_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    item_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    order: Mapped["Order"] = relationship(back_populates="items")
    food_item: Mapped["FoodItem"] = relationship(back_populates="order_items")


class OrderStatusHistory(Base):
    """Timestamped audit of every order lifecycle status transition."""

    __tablename__ = "order_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="status_history")


class FoodPreparation(Base, TimestampMixin):
    """Kitchen batch preparation record linked to demand forecasts & AI approvals."""

    __tablename__ = "food_preparation"
    __table_args__ = (
        CheckConstraint("planned_quantity > 0", name="positive_planned_qty"),
        CheckConstraint("actual_quantity IS NULL OR actual_quantity >= 0", name="non_negative_actual_qty"),
        CheckConstraint("remaining_quantity >= 0", name="non_negative_remaining_qty"),
        CheckConstraint("meal_window IN ('BREAKFAST','LUNCH','SNACKS','DINNER')", name="valid_prep_meal_window"),
        CheckConstraint("status IN ('PLANNED','IN_PROGRESS','COMPLETED','CANCELLED')", name="valid_prep_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_item_id: Mapped[int] = mapped_column(ForeignKey("food_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_window: Mapped[str] = mapped_column(String(20), nullable=False)
    planned_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    remaining_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PLANNED")
    source_approval_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("agent_approval_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    food_item: Mapped["FoodItem"] = relationship(back_populates="preparation_batches")


class FoodWastage(Base):
    """Logged food or ingredient wastage record with calculated cost loss."""

    __tablename__ = "food_wastage"
    __table_args__ = (
        CheckConstraint("source_type IN ('FOOD_ITEM','INGREDIENT','PREPARATION_BATCH')", name="valid_wastage_source"),
        CheckConstraint("reason IN ('OVER_PREP','EXPIRED','SPOILED','DAMAGED','RETURNED')", name="valid_wastage_reason"),
        CheckConstraint("quantity > 0", name="positive_wastage_qty"),
        CheckConstraint("estimated_cost_loss >= 0", name="non_negative_wastage_cost"),
        Index("ix_food_wastage_date_reason", "logged_date", "reason"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_type: Mapped[str] = mapped_column(String(25), nullable=False)
    food_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("food_items.id", ondelete="SET NULL"), nullable=True, index=True)
    ingredient_id: Mapped[Optional[int]] = mapped_column(ForeignKey("ingredients.id", ondelete="SET NULL"), nullable=True, index=True)
    preparation_batch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("food_preparation.id", ondelete="SET NULL"), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(String(25), nullable=False)
    estimated_cost_loss: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    logged_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    is_voided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    logged_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Feedback(Base):
    """Student rating and comment on a completed order."""

    __tablename__ = "feedback"
    __table_args__ = (CheckConstraint("rating >= 1 AND rating <= 5", name="valid_rating_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    food_item_id: Mapped[Optional[int]] = mapped_column(ForeignKey("food_items.id", ondelete="SET NULL"), nullable=True, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="feedback")
    user: Mapped["User"] = relationship(back_populates="feedback_entries")


class GeneralFeedback(Base):
    """General canteen and app experience feedback submitted from the student dashboard."""

    __tablename__ = "canteen_feedback"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="valid_general_rating_range"),
        CheckConstraint(
            "category IN ('GENERAL','FOOD_QUALITY','SERVICE','APP_EXPERIENCE','SUGGESTION')",
            name="valid_general_feedback_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="GENERAL")
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    user: Mapped["User"] = relationship()


class Notification(Base):
    """In-app notification or operational alert delivered to a user."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("severity IN ('INFO','WARNING','CRITICAL','SUCCESS')", name="valid_notification_severity"),
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(String(15), nullable=False, default="INFO")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_entity_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    related_entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notifications")
