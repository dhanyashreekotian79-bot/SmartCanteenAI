"""Catalog, suppliers, ingredients, recipes (BOM), and inventory ledger models."""

from datetime import date, datetime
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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.models.mixins import TimestampMixin


class FoodCategory(Base, TimestampMixin):
    """Menu category (Breakfast, Lunch, Snacks, Beverages, Specials)."""

    __tablename__ = "food_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    food_items: Mapped[List["FoodItem"]] = relationship(back_populates="category")


class FoodItem(Base, TimestampMixin):
    """Canteen food item available for browsing and ordering."""

    __tablename__ = "food_items"
    __table_args__ = (
        CheckConstraint("price >= 0", name="non_negative_price"),
        CheckConstraint("dietary_type IN ('VEG', 'VEGAN', 'NON_VEG', 'EGG')", name="valid_dietary_type"),
        CheckConstraint("prep_time_minutes > 0", name="positive_prep_time"),
        CheckConstraint("calories IS NULL OR calories >= 0", name="non_negative_calories"),
        Index("ix_food_items_browse", "category_id", "is_active", "is_available"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("food_categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    dietary_type: Mapped[str] = mapped_column(String(20), nullable=False, default="VEG")
    allergens: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    calories: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    prep_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    meal_windows: Mapped[str] = mapped_column(String(120), nullable=False, default="BREAKFAST,LUNCH,SNACKS,DINNER")
    is_special: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    available_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    avg_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False, default=Decimal("0.00"))
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    category: Mapped["FoodCategory"] = relationship(back_populates="food_items")
    recipes: Mapped[List["Recipe"]] = relationship(back_populates="food_item", cascade="all, delete-orphan")
    preparation_batches: Mapped[List["FoodPreparation"]] = relationship(back_populates="food_item")
    order_items: Mapped[List["OrderItem"]] = relationship(back_populates="food_item")
    predictions: Mapped[List["DemandPrediction"]] = relationship(back_populates="food_item")


class Supplier(Base, TimestampMixin):
    """Registered supplier providing canteen ingredients."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    contact_person: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    ingredients: Mapped[List["Ingredient"]] = relationship(back_populates="supplier")


class Ingredient(Base, TimestampMixin):
    """Raw kitchen ingredient tracked in inventory."""

    __tablename__ = "ingredients"
    __table_args__ = (
        CheckConstraint("current_stock >= 0", name="non_negative_stock"),
        CheckConstraint("reorder_level >= 0", name="non_negative_reorder"),
        CheckConstraint("max_stock > 0", name="positive_max_stock"),
        CheckConstraint("unit_cost >= 0", name="non_negative_unit_cost"),
        Index("ix_ingredients_stock_check", "current_stock", "reorder_level"),
        Index("ix_ingredients_expiry", "expiry_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    current_stock: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False, default=Decimal("0.000"))
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False, default=Decimal("0.000"))
    max_stock: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_restocked_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    storage_info: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    supplier: Mapped[Optional["Supplier"]] = relationship(back_populates="ingredients")
    recipe_links: Mapped[List["Recipe"]] = relationship(back_populates="ingredient")
    transactions: Mapped[List["InventoryTransaction"]] = relationship(back_populates="ingredient")


class Recipe(Base, TimestampMixin):
    """Bill of Materials linking a food item to required ingredient quantity per serving."""

    __tablename__ = "recipes"
    __table_args__ = (
        UniqueConstraint("food_item_id", "ingredient_id", name="uq_recipe_item_ingredient"),
        CheckConstraint("quantity_required > 0", name="positive_quantity_required"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_item_id: Mapped[int] = mapped_column(ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False, index=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity_required: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)

    food_item: Mapped["FoodItem"] = relationship(back_populates="recipes")
    ingredient: Mapped["Ingredient"] = relationship(back_populates="recipe_links")


class InventoryTransaction(Base):
    """Immutable inventory movement ledger for every stock change."""

    __tablename__ = "inventory_transactions"
    __table_args__ = (
        CheckConstraint(
            "change_type IN ('INITIAL','RESTOCK','ORDER_DEDUCTION','ORDER_RESTORE',"
            "'PREP_DEDUCTION','WASTAGE','MANUAL_ADD','MANUAL_DEDUCT','CORRECTION')",
            name="valid_change_type",
        ),
        Index("ix_inv_tx_ingredient_created", "ingredient_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id", ondelete="RESTRICT"), nullable=False, index=True)
    change_type: Mapped[str] = mapped_column(String(30), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    stock_after: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reference_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    reference_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    performed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="transactions")
