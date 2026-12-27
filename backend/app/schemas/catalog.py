"""Schemas for food categories, food items, ingredients, recipes, and suppliers."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class FoodCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: Optional[str] = None
    display_order: int
    is_active: bool


class FoodCategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class FoodItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    category: Optional[FoodCategoryBrief] = None
    name: str
    slug: str
    description: Optional[str] = None
    price: Decimal
    dietary_type: str
    allergens: Optional[str] = None
    calories: Optional[int] = None
    prep_time_minutes: int
    image_url: Optional[str] = None
    meal_windows: str
    is_special: bool
    is_featured: bool
    is_available: bool
    available_quantity: Optional[int] = None
    is_active: bool
    avg_rating: Decimal
    rating_count: int
    created_at: datetime


class FoodItemCreateRequest(BaseModel):
    category_id: int
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    price: Decimal = Field(..., ge=0)
    dietary_type: str = Field(default="VEG", pattern="^(VEG|VEGAN|NON_VEG|EGG)$")
    allergens: Optional[str] = None
    calories: Optional[int] = Field(default=None, ge=0)
    prep_time_minutes: int = Field(default=10, gt=0, le=180)
    image_url: Optional[str] = None
    meal_windows: str = "BREAKFAST,LUNCH,SNACKS,DINNER"
    is_special: bool = False
    is_featured: bool = False
    is_available: bool = True


class RecipeIngredientSummary(BaseModel):
    ingredient_id: int
    ingredient_name: str
    sku: str
    quantity_required: Decimal
    unit: str


class FoodItemDetailResponse(FoodItemResponse):
    recipe_ingredients: List[RecipeIngredientSummary] = []


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    lead_time_days: int
    is_active: bool


class IngredientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    is_active: bool
