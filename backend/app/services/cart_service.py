"""Server-backed shopping cart service with live DB price & stock checks."""

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session, joinedload

from app.core.database import db_transaction
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models.catalog import FoodItem, Recipe
from app.models.operations import Cart, CartItem
from app.schemas.student import (
    CartItemAddRequest,
    CartItemResponse,
    CartItemUpdateRequest,
    CartResponse,
)
from app.services.settings_helper import get_tax_rate_percent


def compute_max_producible(food_item: FoodItem) -> int | None:
    """Compute max servings supported by linked ingredient stock (None if no recipe)."""
    if not food_item.recipes:
        return None
    caps: list[int] = []
    for recipe in food_item.recipes:
        if recipe.ingredient is None or recipe.quantity_required <= 0:
            continue
        possible = int(recipe.ingredient.current_stock // recipe.quantity_required)
        caps.append(max(0, possible))
    return min(caps) if caps else None


class CartService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_or_create_cart(self, user_id: int) -> Cart:
        cart = (
            self.db.query(Cart)
            .populate_existing()
            .options(joinedload(Cart.items).joinedload(CartItem.food_item))
            .filter(Cart.user_id == user_id)
            .first()
        )
        if cart is None:
            with db_transaction(self.db):
                cart = Cart(user_id=user_id)
                self.db.add(cart)
            self.db.refresh(cart)
        return cart

    def _reload_cart(self, cart_id: int) -> Cart:
        self.db.expire_all()
        return (
            self.db.query(Cart)
            .options(joinedload(Cart.items).joinedload(CartItem.food_item))
            .filter(Cart.id == cart_id)
            .first()
        )

    def _load_food_with_recipe(self, food_item_id: int) -> FoodItem:
        food = (
            self.db.query(FoodItem)
            .options(joinedload(FoodItem.recipes).joinedload(Recipe.ingredient))
            .filter(FoodItem.id == food_item_id, FoodItem.is_active.is_(True))
            .first()
        )
        if food is None:
            raise NotFoundError(f"Food item #{food_item_id} was not found.", code="FOOD_ITEM_NOT_FOUND")
        return food

    def _validate_stock(self, food: FoodItem, target_qty: int) -> None:
        if not food.is_available:
            raise BusinessRuleError(f"{food.name} is currently sold out.", code="ITEM_UNAVAILABLE")
        max_servings = compute_max_producible(food)
        if max_servings is not None and target_qty > max_servings:
            raise ConflictError(
                f"Only {max_servings} portion(s) of {food.name} can be prepared from current stock.",
                code="INSUFFICIENT_STOCK",
                details={"food_item_id": food.id, "requested": target_qty, "available": max_servings},
            )

    def _serialize(self, cart: Cart) -> CartResponse:
        tax_rate = get_tax_rate_percent(self.db)
        items_out: list[CartItemResponse] = []
        subtotal = Decimal("0.00")
        total_qty = 0

        for ci in sorted(cart.items, key=lambda x: x.id):
            food = ci.food_item
            if food is None:
                continue
            line_total = (food.price * ci.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            subtotal += line_total
            total_qty += ci.quantity
            items_out.append(
                CartItemResponse(
                    id=ci.id,
                    food_item_id=food.id,
                    name=food.name,
                    slug=food.slug,
                    image_url=food.image_url,
                    dietary_type=food.dietary_type,
                    unit_price=food.price,
                    quantity=ci.quantity,
                    line_total=line_total,
                    prep_time_minutes=food.prep_time_minutes,
                    is_available=food.is_available and food.is_active,
                    notes=ci.notes,
                )
            )

        tax_amount = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total = subtotal + tax_amount
        return CartResponse(
            id=cart.id,
            items=items_out,
            item_count=total_qty,
            subtotal_amount=subtotal,
            tax_rate_percent=tax_rate,
            tax_amount=tax_amount,
            total_amount=total,
        )

    def get_cart(self, user_id: int) -> CartResponse:
        cart = self._get_or_create_cart(user_id)
        return self._serialize(cart)

    def add_item(self, user_id: int, payload: CartItemAddRequest) -> CartResponse:
        cart = self._get_or_create_cart(user_id)
        food = self._load_food_with_recipe(payload.food_item_id)

        existing = next((ci for ci in cart.items if ci.food_item_id == food.id), None)
        target_qty = (existing.quantity if existing else 0) + payload.quantity
        self._validate_stock(food, target_qty)

        with db_transaction(self.db):
            if existing is not None:
                existing.quantity = target_qty
                if payload.notes is not None:
                    existing.notes = payload.notes.strip() or None
            else:
                self.db.add(
                    CartItem(
                        cart_id=cart.id,
                        food_item_id=food.id,
                        quantity=payload.quantity,
                        notes=payload.notes.strip() if payload.notes else None,
                    )
                )

        return self._serialize(self._reload_cart(cart.id))

    def update_item(self, user_id: int, cart_item_id: int, payload: CartItemUpdateRequest) -> CartResponse:
        cart = self._get_or_create_cart(user_id)
        ci = next((x for x in cart.items if x.id == cart_item_id), None)
        if ci is None:
            raise NotFoundError("Cart item was not found.", code="CART_ITEM_NOT_FOUND")

        if payload.quantity == 0:
            with db_transaction(self.db):
                self.db.delete(ci)
        else:
            food = self._load_food_with_recipe(ci.food_item_id)
            self._validate_stock(food, payload.quantity)
            with db_transaction(self.db):
                ci.quantity = payload.quantity
                if payload.notes is not None:
                    ci.notes = payload.notes.strip() or None

        return self._serialize(self._reload_cart(cart.id))

    def remove_item(self, user_id: int, cart_item_id: int) -> CartResponse:
        cart = self._get_or_create_cart(user_id)
        ci = next((x for x in cart.items if x.id == cart_item_id), None)
        if ci is None:
            raise NotFoundError("Cart item was not found.", code="CART_ITEM_NOT_FOUND")
        with db_transaction(self.db):
            self.db.delete(ci)
        return self._serialize(self._reload_cart(cart.id))

    def clear_cart(self, user_id: int) -> CartResponse:
        cart = self._get_or_create_cart(user_id)
        with db_transaction(self.db):
            for ci in list(cart.items):
                self.db.delete(ci)
        return self._serialize(self._reload_cart(cart.id))
