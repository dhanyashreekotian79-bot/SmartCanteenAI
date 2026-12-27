"""Business logic for food categories, menu browsing, ingredients, and suppliers."""

import math
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.database import db_transaction
from app.core.exceptions import ConflictError, NotFoundError
from app.models.catalog import FoodItem
from app.repositories.catalog_repo import CatalogRepository
from app.schemas.catalog import (
    FoodCategoryResponse,
    FoodItemCreateRequest,
    FoodItemDetailResponse,
    FoodItemResponse,
    IngredientResponse,
    RecipeIngredientSummary,
    SupplierResponse,
)
from app.schemas.common import PaginatedResponse
from app.utils.text import slugify


class CatalogService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CatalogRepository(db)

    def list_categories(self, active_only: bool = True) -> List[FoodCategoryResponse]:
        categories = self.repo.list_categories(active_only=active_only)
        return [FoodCategoryResponse.model_validate(c) for c in categories]

    def list_food_items(
        self,
        *,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        dietary_type: Optional[str] = None,
        available_only: bool = False,
        special_only: bool = False,
        featured_only: bool = False,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        meal_window: Optional[str] = None,
        sort_by: str = "name",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[FoodItemResponse]:
        skip = (page - 1) * page_size
        items, total = self.repo.list_food_items(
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
            skip=skip,
            limit=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedResponse[FoodItemResponse](
            items=[FoodItemResponse.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_food_item(self, food_item_id: int) -> FoodItemDetailResponse:
        item = self.repo.get_food_item_by_id(food_item_id)
        if item is None:
            raise NotFoundError(f"Food item #{food_item_id} was not found.", code="FOOD_ITEM_NOT_FOUND")

        recipe_summary = [
            RecipeIngredientSummary(
                ingredient_id=r.ingredient.id,
                ingredient_name=r.ingredient.name,
                sku=r.ingredient.sku,
                quantity_required=r.quantity_required,
                unit=r.unit,
            )
            for r in item.recipes
            if r.ingredient is not None
        ]
        base_data = FoodItemResponse.model_validate(item).model_dump()
        return FoodItemDetailResponse(**base_data, recipe_ingredients=recipe_summary)

    def create_food_item(self, payload: FoodItemCreateRequest) -> FoodItemDetailResponse:
        category = self.repo.get_category_by_id(payload.category_id)
        if category is None:
            raise NotFoundError(f"Food category #{payload.category_id} was not found.", code="CATEGORY_NOT_FOUND")

        slug = slugify(payload.name)
        if self.db.query(FoodItem.id).filter(FoodItem.slug == slug).first() is not None:
            raise ConflictError(f"A food item named '{payload.name}' already exists.", code="FOOD_ITEM_EXISTS")

        with db_transaction(self.db):
            item = FoodItem(
                category_id=payload.category_id,
                name=payload.name.strip(),
                slug=slug,
                description=payload.description,
                price=payload.price,
                dietary_type=payload.dietary_type,
                allergens=payload.allergens,
                calories=payload.calories,
                prep_time_minutes=payload.prep_time_minutes,
                image_url=payload.image_url,
                meal_windows=payload.meal_windows,
                is_special=payload.is_special,
                is_featured=payload.is_featured,
                is_available=payload.is_available,
                is_active=True,
            )
            self.repo.create_food_item(item)

        return self.get_food_item(item.id)

    def list_ingredients(self) -> List[IngredientResponse]:
        return [IngredientResponse.model_validate(i) for i in self.repo.list_ingredients()]

    def list_suppliers(self) -> List[SupplierResponse]:
        return [SupplierResponse.model_validate(s) for s in self.repo.list_suppliers()]
