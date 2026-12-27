"""Data access repository for food categories, food items, ingredients, and suppliers."""

from typing import List, Optional, Tuple

from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import FoodCategory, FoodItem, Ingredient, Recipe, Supplier
from app.models.operations import Order


class CatalogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_categories(self, active_only: bool = True) -> List[FoodCategory]:
        query = self.db.query(FoodCategory)
        if active_only:
            query = query.filter(FoodCategory.is_active.is_(True))
        return query.order_by(FoodCategory.display_order.asc(), FoodCategory.name.asc()).all()

    def get_category_by_id(self, category_id: int) -> Optional[FoodCategory]:
        return self.db.query(FoodCategory).filter(FoodCategory.id == category_id).first()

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
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[FoodItem], int]:
        query = self.db.query(FoodItem).options(joinedload(FoodItem.category)).filter(FoodItem.is_active.is_(True))

        if search:
            pattern = f"%{search.strip()}%"
            query = query.filter(or_(FoodItem.name.ilike(pattern), FoodItem.description.ilike(pattern)))
        if category_id is not None:
            query = query.filter(FoodItem.category_id == category_id)
        if dietary_type:
            query = query.filter(FoodItem.dietary_type == dietary_type.upper())
        if available_only:
            query = query.filter(FoodItem.is_available.is_(True))
        if special_only:
            query = query.filter(FoodItem.is_special.is_(True))
        if featured_only:
            query = query.filter(FoodItem.is_featured.is_(True))
        if min_price is not None:
            query = query.filter(FoodItem.price >= min_price)
        if max_price is not None:
            query = query.filter(FoodItem.price <= max_price)
        if meal_window:
            query = query.filter(FoodItem.meal_windows.ilike(f"%{meal_window.upper()}%"))

        sort_columns = {
            "name": FoodItem.name,
            "price": FoodItem.price,
            "rating": FoodItem.avg_rating,
            "prep_time": FoodItem.prep_time_minutes,
            "created_at": FoodItem.created_at,
        }
        order_col = sort_columns.get(sort_by, FoodItem.name)
        order_expr = desc(order_col) if sort_dir.lower() == "desc" else asc(order_col)

        total = query.count()
        items = query.order_by(order_expr, FoodItem.id.asc()).offset(skip).limit(limit).all()
        return items, total

    def get_food_item_by_id(self, food_item_id: int) -> Optional[FoodItem]:
        return (
            self.db.query(FoodItem)
            .options(
                joinedload(FoodItem.category),
                joinedload(FoodItem.recipes).joinedload(Recipe.ingredient),
            )
            .filter(FoodItem.id == food_item_id, FoodItem.is_active.is_(True))
            .first()
        )

    def create_food_item(self, item: FoodItem) -> FoodItem:
        self.db.add(item)
        self.db.flush()
        return item

    def list_ingredients(self) -> List[Ingredient]:
        return self.db.query(Ingredient).filter(Ingredient.is_active.is_(True)).order_by(Ingredient.name.asc()).all()

    def list_suppliers(self) -> List[Supplier]:
        return self.db.query(Supplier).filter(Supplier.is_active.is_(True)).order_by(Supplier.name.asc()).all()

    def get_counts(self) -> dict:
        return {
            "total_food_categories": int(self.db.query(func.count(FoodCategory.id)).scalar() or 0),
            "total_food_items": int(self.db.query(func.count(FoodItem.id)).scalar() or 0),
            "total_ingredients": int(self.db.query(func.count(Ingredient.id)).scalar() or 0),
            "total_suppliers": int(self.db.query(func.count(Supplier.id)).scalar() or 0),
            "total_orders": int(self.db.query(func.count(Order.id)).scalar() or 0),
        }
