"""Food categories and food item retrieval endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin
from app.models.user import User
from app.schemas.catalog import (
    FoodCategoryResponse,
    FoodItemCreateRequest,
    FoodItemDetailResponse,
    FoodItemResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.catalog_service import CatalogService

router = APIRouter(tags=["Food Catalog"])


@router.get(
    "/categories",
    response_model=List[FoodCategoryResponse],
    summary="List food categories",
)
def list_categories(
    active_only: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> List[FoodCategoryResponse]:
    return CatalogService(db).list_categories(active_only=active_only)


@router.get(
    "/food-items",
    response_model=PaginatedResponse[FoodItemResponse],
    summary="Browse food items with search, filters, and pagination",
)
def list_food_items(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    dietary_type: Optional[str] = Query(default=None),
    available_only: bool = Query(default=False),
    special_only: bool = Query(default=False),
    featured_only: bool = Query(default=False),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    meal_window: Optional[str] = Query(default=None),
    sort_by: str = Query(default="name", pattern="^(name|price|rating|prep_time|created_at)$"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FoodItemResponse]:
    return CatalogService(db).list_food_items(
        search=search,
        category_id=category_id,
        dietary_type=dietary_type,
        available_only=available_only,
        special_only=special_only,
        featured_only=featured_only,
        min_price=min_price,
        max_price=max_price,
        meal_window=meal_window,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/food-items/{food_item_id}",
    response_model=FoodItemDetailResponse,
    summary="Retrieve single food item details including recipe ingredients",
)
def get_food_item(food_item_id: int, db: Session = Depends(get_db)) -> FoodItemDetailResponse:
    return CatalogService(db).get_food_item(food_item_id)


@router.post(
    "/admin/food-items",
    response_model=FoodItemDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new food item (ADMIN only)",
)
def create_food_item(
    payload: FoodItemCreateRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FoodItemDetailResponse:
    return CatalogService(db).create_food_item(payload)
