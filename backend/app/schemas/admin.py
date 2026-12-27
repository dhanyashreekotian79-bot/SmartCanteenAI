"""Pydantic schemas for the Phase 6 Canteen Administrator Portal."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Menu CRUD ---
class AdminFoodUpdateRequest(BaseModel):
    category_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, ge=0)
    dietary_type: Optional[str] = Field(default=None, pattern="^(VEG|VEGAN|NON_VEG|EGG)$")
    allergens: Optional[str] = None
    calories: Optional[int] = Field(default=None, ge=0)
    prep_time_minutes: Optional[int] = Field(default=None, gt=0, le=180)
    image_url: Optional[str] = None
    meal_windows: Optional[str] = None
    is_special: Optional[bool] = None
    is_featured: Optional[bool] = None
    is_available: Optional[bool] = None
    available_quantity: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class AdminFoodAvailabilityRequest(BaseModel):
    is_available: bool
    available_quantity: Optional[int] = Field(default=None, ge=0)


# --- Suppliers & Inventory ---
class SupplierCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    contact_person: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=180)
    phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    lead_time_days: int = Field(default=1, ge=0, le=60)


class IngredientCreateRequest(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    unit: str = Field(..., min_length=1, max_length=20)
    current_stock: Decimal = Field(default=Decimal("0"), ge=0)
    reorder_level: Decimal = Field(default=Decimal("0"), ge=0)
    max_stock: Decimal = Field(..., gt=0)
    unit_cost: Decimal = Field(..., ge=0)
    expiry_date: Optional[date] = None
    storage_info: Optional[str] = Field(default=None, max_length=160)
    supplier_id: Optional[int] = None


class IngredientUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=20)
    reorder_level: Optional[Decimal] = Field(default=None, ge=0)
    max_stock: Optional[Decimal] = Field(default=None, gt=0)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    expiry_date: Optional[date] = None
    storage_info: Optional[str] = Field(default=None, max_length=160)
    supplier_id: Optional[int] = None
    is_active: Optional[bool] = None


class InventoryAdjustRequest(BaseModel):
    change_type: str = Field(..., pattern="^(RESTOCK|MANUAL_ADD|MANUAL_DEDUCT|PREP_DEDUCTION|CORRECTION)$")
    quantity: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=2, max_length=300)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)


class InventoryTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    change_type: str
    quantity_delta: Decimal
    stock_after: Decimal
    unit_cost_snapshot: Decimal
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    reason: Optional[str] = None
    performed_by_user_id: Optional[int] = None
    created_at: datetime


class IngredientDetailResponse(BaseModel):
    id: int
    sku: str
    name: str
    unit: str
    current_stock: Decimal
    reorder_level: Decimal
    max_stock: Decimal
    unit_cost: Decimal
    expiry_date: Optional[date] = None
    last_restocked_date: Optional[date] = None
    storage_info: Optional[str] = None
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    status: str  # OK | LOW | CRITICAL | EXPIRING_SOON
    is_active: bool


class RestockSuggestionResponse(BaseModel):
    ingredient_id: int
    sku: str
    name: str
    unit: str
    current_stock: Decimal
    reorder_level: Decimal
    suggested_order_qty: Decimal
    estimated_cost: Decimal
    supplier_name: Optional[str] = None
    urgency: str


# --- Recipes ---
class RecipeLineInput(BaseModel):
    ingredient_id: int
    quantity_required: Decimal = Field(..., gt=0)
    unit: str = Field(..., min_length=1, max_length=20)


class RecipeUpdateRequest(BaseModel):
    lines: List[RecipeLineInput]


class RecipeLineResponse(BaseModel):
    ingredient_id: int
    ingredient_name: str
    sku: str
    quantity_required: Decimal
    unit: str
    unit_cost: Decimal
    line_cost: Decimal
    available_stock: Decimal


class RecipeDetailResponse(BaseModel):
    food_item_id: int
    food_item_name: str
    selling_price: Decimal
    estimated_unit_cost: Decimal
    estimated_margin_percent: Decimal
    max_producible_servings: Optional[int] = None
    lines: List[RecipeLineResponse]


class RecipeCalcRequest(BaseModel):
    planned_quantity: int = Field(..., ge=1, le=2000)


class RecipeCalcLine(BaseModel):
    ingredient_id: int
    ingredient_name: str
    unit: str
    required_total: Decimal
    available_stock: Decimal
    shortfall: Decimal


# --- Pickup Slots ---
class PickupSlotCreateRequest(BaseModel):
    slot_date: date
    start_time: time
    end_time: time
    meal_window: str = Field(..., pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")
    max_capacity: int = Field(..., ge=1, le=200)


class PickupSlotUpdateRequest(BaseModel):
    max_capacity: Optional[int] = Field(default=None, ge=1, le=200)
    is_active: Optional[bool] = None


# --- Preparation ---
class PreparationCreateRequest(BaseModel):
    food_item_id: int
    batch_date: date
    meal_window: str = Field(..., pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")
    planned_quantity: int = Field(..., ge=1, le=1000)
    notes: Optional[str] = None


class PreparationUpdateRequest(BaseModel):
    planned_quantity: Optional[int] = Field(default=None, ge=1, le=1000)
    actual_quantity: Optional[int] = Field(default=None, ge=0, le=1000)
    remaining_quantity: Optional[int] = Field(default=None, ge=0, le=1000)
    status: Optional[str] = Field(default=None, pattern="^(PLANNED|IN_PROGRESS|COMPLETED|CANCELLED)$")
    notes: Optional[str] = None


class PreparationItemView(BaseModel):
    id: int
    food_item_id: int
    food_item_name: str
    batch_date: date
    meal_window: str
    predicted_demand: Optional[float] = None
    current_orders: int
    recommended_quantity: int
    planned_quantity: int
    actual_quantity: Optional[int] = None
    remaining_quantity: int
    status: str
    notes: Optional[str] = None


# --- Wastage ---
class WastageCreateRequest(BaseModel):
    source_type: str = Field(default="FOOD_ITEM", pattern="^(FOOD_ITEM|INGREDIENT|PREPARATION_BATCH)$")
    food_item_id: Optional[int] = None
    ingredient_id: Optional[int] = None
    preparation_batch_id: Optional[int] = None
    quantity: Decimal = Field(..., gt=0)
    unit: str = Field(default="portions", min_length=1, max_length=20)
    reason: str = Field(..., pattern="^(OVER_PREP|EXPIRED|SPOILED|DAMAGED|RETURNED)$")
    logged_date: Optional[date] = None
    notes: Optional[str] = None


class WastageRecordView(BaseModel):
    id: int
    source_type: str
    item_name: str
    food_item_id: Optional[int] = None
    ingredient_id: Optional[int] = None
    quantity: Decimal
    unit: str
    reason: str
    estimated_cost_loss: Decimal
    logged_date: date
    logged_by_name: str
    notes: Optional[str] = None
    created_at: datetime


class WastageSummaryResponse(BaseModel):
    daily_loss: Decimal
    daily_quantity: Decimal
    weekly_loss: Decimal
    weekly_quantity: Decimal
    by_reason: List[Dict[str, Any]]
    items: List[WastageRecordView]


# --- Dashboard ---
class AdminDashboardResponse(BaseModel):
    target_date: date
    orders_today: int
    sales_today: Decimal
    pending_orders: int
    accepted_orders: int
    preparing_orders: int
    ready_orders: int
    completed_orders: int
    cancelled_orders: int
    predicted_demand_today: float
    wastage_today_cost: Decimal
    wastage_weekly_cost: Decimal
    low_stock_count: int
    expiring_soon_count: int
    pending_ai_approvals: int
    agent_status: str
    most_popular_items: List[Dict[str, Any]]
    least_popular_items: List[Dict[str, Any]]
    low_stock_alerts: List[IngredientDetailResponse]
    daily_sales_chart: List[Dict[str, Any]]
    weekly_sales_chart: List[Dict[str, Any]]
    order_status_distribution: List[Dict[str, Any]]
    inventory_status_chart: List[Dict[str, Any]]
    wastage_chart: List[Dict[str, Any]]
    recommendations: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]


# --- Settings & Audit ---
class SettingItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: str
    value_type: str
    description: str
    updated_at: datetime


class SettingsBulkUpdateRequest(BaseModel):
    updates: Dict[str, str]


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: Optional[int] = None
    actor_role: str
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details_json: Optional[str] = None
    created_at: datetime
