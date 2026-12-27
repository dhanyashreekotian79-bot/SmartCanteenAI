"""Pydantic schemas for student cart, pickup slots, orders, feedback, notifications, and dashboard."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalog import FoodItemResponse


class PickupSlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_date: date
    start_time: time
    end_time: time
    meal_window: str
    max_capacity: int
    reserved_count: int
    remaining_capacity: int
    is_active: bool


class CartItemAddRequest(BaseModel):
    food_item_id: int
    quantity: int = Field(default=1, ge=1, le=20)
    notes: Optional[str] = Field(default=None, max_length=255)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=20)
    notes: Optional[str] = Field(default=None, max_length=255)


class CartItemResponse(BaseModel):
    id: int
    food_item_id: int
    name: str
    slug: str
    image_url: Optional[str] = None
    dietary_type: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    prep_time_minutes: int
    is_available: bool
    notes: Optional[str] = None


class CartResponse(BaseModel):
    id: int
    items: List[CartItemResponse]
    item_count: int
    subtotal_amount: Decimal
    tax_rate_percent: Decimal
    tax_amount: Decimal
    total_amount: Decimal


class CheckoutRequest(BaseModel):
    pickup_slot_id: int
    payment_method: str = Field(default="PAY_AT_COUNTER", pattern="^(PAY_AT_COUNTER|CAMPUS_WALLET|UPI_SIM)$")
    special_instructions: Optional[str] = Field(default=None, max_length=500)


class OrderCancelRequest(BaseModel):
    reason: Optional[str] = Field(default="Cancelled by student", max_length=300)


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    food_item_id: int
    item_name_snapshot: str
    unit_price_snapshot: Decimal
    quantity: int
    line_total: Decimal
    notes: Optional[str] = None


class OrderStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: Optional[str] = None
    to_status: str
    note: Optional[str] = None
    created_at: datetime


class FeedbackCreateRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=600)
    food_item_id: Optional[int] = None


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    user_id: int
    food_item_id: Optional[int] = None
    rating: int
    comment: Optional[str] = None
    created_at: datetime


class GeneralFeedbackCreateRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    category: str = Field(
        default="GENERAL",
        pattern="^(GENERAL|FOOD_QUALITY|SERVICE|APP_EXPERIENCE|SUGGESTION)$",
    )
    comment: Optional[str] = Field(default=None, max_length=600)


class GeneralFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime


class AdminFeedbackItem(BaseModel):
    id: str
    source: str
    student_name: str
    student_email: str
    category: str
    rating: int
    comment: Optional[str] = None
    order_number: Optional[str] = None
    created_at: datetime


class AdminFeedbackSummaryResponse(BaseModel):
    total_count: int
    avg_rating: float
    items: List[AdminFeedbackItem]


class OrderResponse(BaseModel):
    id: int
    order_number: str
    user_id: int
    pickup_slot: PickupSlotResponse
    status: str
    payment_method: str
    payment_status: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    special_instructions: Optional[str] = None
    cancellation_reason: Optional[str] = None
    placed_at: datetime
    estimated_ready_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    items: List[OrderItemResponse]
    status_history: List[OrderStatusHistoryResponse] = []
    feedback: Optional[FeedbackResponse] = None


class ReorderResponse(BaseModel):
    added_count: int
    skipped_items: List[str]
    cart: CartResponse


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_type: str
    severity: str
    title: str
    message: str
    related_entity_type: Optional[str] = None
    related_entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: List[NotificationResponse]
    unread_count: int
    total: int


class CanteenInfoResponse(BaseModel):
    open_time: str
    close_time: str
    is_open: bool
    estimated_wait_minutes: int
    cancellation_allowed_for_pending: bool


class StudentDashboardResponse(BaseModel):
    active_orders: List[OrderResponse]
    recent_orders: List[OrderResponse]
    featured_items: List[FoodItemResponse]
    special_items: List[FoodItemResponse]
    recommended_items: List[FoodItemResponse]
    unread_notifications: int
    total_orders_placed: int
    estimated_kitchen_wait_minutes: int
    canteen_info: CanteenInfoResponse


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=600)
    session_id: Optional[str] = Field(default=None, max_length=64)


class AssistantToolUsed(BaseModel):
    tool_name: str
    safety_level: str
    duration_ms: int


class AssistantChatResponse(BaseModel):
    session_id: str
    run_id: int
    reply: str
    intent: str
    tools_used: List[AssistantToolUsed]
    suggested_items: List[FoodItemResponse] = []


class AssistantMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    role: str
    content: str
    created_at: datetime
