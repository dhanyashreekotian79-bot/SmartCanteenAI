"""Complete business logic service for the Phase 6 Canteen Administrator Portal.

Every metric, alert, chart series, and suggestion is computed live from SQLite.
"""

from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import io
import json
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import db_transaction
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.security import utc_now
from app.models.agent import AgentApprovalRequest, AgentLog, DemandPrediction, SystemSetting
from app.models.catalog import FoodCategory, FoodItem, Ingredient, InventoryTransaction, Recipe, Supplier
from app.models.operations import FoodPreparation, FoodWastage, Order, OrderItem, PickupSlot
from app.models.user import AuditLog, User
from app.schemas.admin import (
    AdminDashboardResponse,
    AdminFoodAvailabilityRequest,
    AdminFoodUpdateRequest,
    AuditLogResponse,
    IngredientCreateRequest,
    IngredientDetailResponse,
    IngredientUpdateRequest,
    InventoryAdjustRequest,
    InventoryTransactionResponse,
    PickupSlotCreateRequest,
    PickupSlotUpdateRequest,
    PreparationCreateRequest,
    PreparationItemView,
    PreparationUpdateRequest,
    RecipeCalcLine,
    RecipeDetailResponse,
    RecipeLineResponse,
    RecipeUpdateRequest,
    RestockSuggestionResponse,
    SettingItemResponse,
    SupplierCreateRequest,
    WastageCreateRequest,
    WastageRecordView,
    WastageSummaryResponse,
)
from app.schemas.student import OrderResponse, PickupSlotResponse
from app.services.order_service import StudentOrderService
from app.utils.text import slugify


def _ingredient_status(ing: Ingredient, expiry_alert_days: int = 3) -> str:
    today = date.today()
    if ing.current_stock <= ing.reorder_level * Decimal("0.6"):
        return "CRITICAL"
    if ing.current_stock <= ing.reorder_level:
        return "LOW"
    if ing.expiry_date and (ing.expiry_date - today).days <= expiry_alert_days:
        return "EXPIRING_SOON"
    return "OK"


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _audit(
        self,
        admin: User,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        details: Optional[dict] = None,
    ) -> None:
        self.db.add(
            AuditLog(
                actor_user_id=admin.id,
                actor_role=admin.role,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details_json=json.dumps(details) if details else None,
            )
        )

    def _get_expiry_days(self) -> int:
        row = self.db.query(SystemSetting).filter(SystemSetting.key == "expiry_alert_days").first()
        try:
            return int(row.value) if row else 3
        except Exception:
            return 3

    def _serialize_ingredient(self, ing: Ingredient) -> IngredientDetailResponse:
        return IngredientDetailResponse(
            id=ing.id,
            sku=ing.sku,
            name=ing.name,
            unit=ing.unit,
            current_stock=ing.current_stock,
            reorder_level=ing.reorder_level,
            max_stock=ing.max_stock,
            unit_cost=ing.unit_cost,
            expiry_date=ing.expiry_date,
            last_restocked_date=ing.last_restocked_date,
            storage_info=ing.storage_info,
            supplier_id=ing.supplier_id,
            supplier_name=ing.supplier.name if ing.supplier else None,
            status=_ingredient_status(ing, self._get_expiry_days()),
            is_active=ing.is_active,
        )

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    def get_dashboard(self, target_date: Optional[date] = None) -> AdminDashboardResponse:
        tdate = target_date or date.today()
        day_start = datetime.combine(tdate, datetime.min.time(), tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)

        all_orders = self.db.query(Order).all()
        today_orders = [
            o for o in all_orders if day_start <= (o.placed_at.replace(tzinfo=timezone.utc) if o.placed_at.tzinfo is None else o.placed_at) < day_end
        ]

        non_cancelled_today = [o for o in today_orders if o.status != "CANCELLED"]
        sales_today = sum((o.total_amount for o in non_cancelled_today), Decimal("0.00")).quantize(Decimal("0.01"))

        status_counts: dict[str, int] = defaultdict(int)
        for o in all_orders:
            status_counts[o.status] += 1

        # Item popularity from live order_items
        pop_rows = (
            self.db.query(
                FoodItem.id,
                FoodItem.name,
                FoodItem.price,
                func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
                func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
            )
            .outerjoin(OrderItem, OrderItem.food_item_id == FoodItem.id)
            .filter(FoodItem.is_active.is_(True))
            .group_by(FoodItem.id)
            .all()
        )
        pop_list = [
            {
                "id": r.id,
                "name": r.name,
                "units_sold": int(r.units_sold or 0),
                "revenue": float(r.revenue or 0),
            }
            for r in pop_rows
        ]
        most_popular = sorted(pop_list, key=lambda x: (-x["units_sold"], -x["revenue"]))[:5]
        least_popular = sorted(pop_list, key=lambda x: (x["units_sold"], x["revenue"]))[:5]

        # Daily sales chart (last 7 days up to target_date)
        daily_sales: list[dict[str, Any]] = []
        for offset in range(6, -1, -1):
            d = tdate - timedelta(days=offset)
            ds = datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc)
            de = ds + timedelta(days=1)
            day_ords = [
                o
                for o in all_orders
                if o.status != "CANCELLED"
                and ds <= (o.placed_at.replace(tzinfo=timezone.utc) if o.placed_at.tzinfo is None else o.placed_at) < de
            ]
            daily_sales.append(
                {
                    "label": d.strftime("%d %b"),
                    "sales": float(sum((o.total_amount for o in day_ords), Decimal("0.00"))),
                    "orders": len(day_ords),
                }
            )

        # Weekly sales chart (last 4 weeks)
        weekly_sales: list[dict[str, Any]] = []
        for w in range(3, -1, -1):
            wend = tdate - timedelta(days=w * 7)
            wstart = wend - timedelta(days=6)
            ws_dt = datetime.combine(wstart, datetime.min.time(), tzinfo=timezone.utc)
            we_dt = datetime.combine(wend + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
            words = [
                o
                for o in all_orders
                if o.status != "CANCELLED"
                and ws_dt <= (o.placed_at.replace(tzinfo=timezone.utc) if o.placed_at.tzinfo is None else o.placed_at) < we_dt
            ]
            weekly_sales.append(
                {
                    "label": f"{wstart.strftime('%d %b')}",
                    "sales": float(sum((o.total_amount for o in words), Decimal("0.00"))),
                    "orders": len(words),
                }
            )

        # Inventory health & alerts
        ings = (
            self.db.query(Ingredient)
            .options(joinedload(Ingredient.supplier))
            .filter(Ingredient.is_active.is_(True))
            .all()
        )
        inv_views = [self._serialize_ingredient(i) for i in ings]
        inv_counts = defaultdict(int)
        for v in inv_views:
            inv_counts[v.status] += 1
        low_alerts = [v for v in inv_views if v.status in ("CRITICAL", "LOW", "EXPIRING_SOON")]

        # Wastage summary
        week_start = tdate - timedelta(days=6)
        wastage_rows = self.db.query(FoodWastage).filter(FoodWastage.is_voided.is_(False)).all()
        wastage_today = sum(
            (w.estimated_cost_loss for w in wastage_rows if w.logged_date == tdate),
            Decimal("0.00"),
        )
        wastage_weekly = sum(
            (w.estimated_cost_loss for w in wastage_rows if week_start <= w.logged_date <= tdate),
            Decimal("0.00"),
        )
        reason_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for w in wastage_rows:
            reason_totals[w.reason] += w.estimated_cost_loss
        wastage_chart = [{"reason": k.replace("_", " ").title(), "loss": float(v)} for k, v in reason_totals.items()]

        # Predicted demand & AI status
        pred_total = (
            self.db.query(func.coalesce(func.sum(DemandPrediction.predicted_quantity), 0))
            .filter(DemandPrediction.forecast_date == tdate)
            .scalar()
        )
        pending_approvals = (
            self.db.query(func.count(AgentApprovalRequest.id))
            .filter(AgentApprovalRequest.status == "PENDING_APPROVAL")
            .scalar()
            or 0
        )
        last_agent = self.db.query(AgentLog).order_by(AgentLog.started_at.desc()).first()
        agent_status = "ACTIVE" if last_agent and last_agent.status == "COMPLETED" else "READY"

        # Live recommendations synthesized from DB conditions + staged approval table
        recs: list[dict[str, Any]] = []
        staged = (
            self.db.query(AgentApprovalRequest)
            .filter(AgentApprovalRequest.status == "PENDING_APPROVAL")
            .order_by(AgentApprovalRequest.created_at.desc())
            .limit(4)
            .all()
        )
        for s in staged:
            recs.append(
                {
                    "id": f"apr-{s.id}",
                    "title": s.title,
                    "category": s.recommendation_type,
                    "priority": s.priority,
                    "rationale": s.rationale,
                }
            )
        if not recs:
            for alert in low_alerts[:3]:
                recs.append(
                    {
                        "id": f"ing-{alert.id}",
                        "title": f"Review stock: {alert.name} ({alert.current_stock} {alert.unit})",
                        "category": "INVENTORY",
                        "priority": "HIGH" if alert.status == "CRITICAL" else "MEDIUM",
                        "rationale": f"Current stock is flagged as {alert.status.replace('_', ' ')} against reorder level {alert.reorder_level} {alert.unit}.",
                    }
                )

        recent_logs = self.db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(8).all()
        recent_activity = [
            {
                "id": log.id,
                "action": log.action.replace("_", " ").title(),
                "entity": log.entity_type,
                "role": log.actor_role,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ]

        return AdminDashboardResponse(
            target_date=tdate,
            orders_today=len(today_orders),
            sales_today=sales_today,
            pending_orders=status_counts["PENDING"],
            accepted_orders=status_counts["CONFIRMED"],
            preparing_orders=status_counts["PREPARING"],
            ready_orders=status_counts["READY"],
            completed_orders=status_counts["COMPLETED"],
            cancelled_orders=status_counts["CANCELLED"],
            predicted_demand_today=float(pred_total or 0),
            wastage_today_cost=wastage_today,
            wastage_weekly_cost=wastage_weekly,
            low_stock_count=inv_counts["CRITICAL"] + inv_counts["LOW"],
            expiring_soon_count=inv_counts["EXPIRING_SOON"],
            pending_ai_approvals=int(pending_approvals),
            agent_status=agent_status,
            most_popular_items=most_popular,
            least_popular_items=least_popular,
            low_stock_alerts=low_alerts[:8],
            daily_sales_chart=daily_sales,
            weekly_sales_chart=weekly_sales,
            order_status_distribution=[
                {"status": st.title(), "count": status_counts[st]}
                for st in ("PENDING", "CONFIRMED", "PREPARING", "READY", "COMPLETED", "CANCELLED")
            ],
            inventory_status_chart=[
                {"status": "Healthy", "count": inv_counts["OK"]},
                {"status": "Low Stock", "count": inv_counts["LOW"]},
                {"status": "Critical", "count": inv_counts["CRITICAL"]},
                {"status": "Expiring Soon", "count": inv_counts["EXPIRING_SOON"]},
            ],
            wastage_chart=wastage_chart,
            recommendations=recs,
            recent_activity=recent_activity,
        )

    # ------------------------------------------------------------------
    # Menu Management
    # ------------------------------------------------------------------
    def update_food_item(self, food_id: int, payload: AdminFoodUpdateRequest, admin: User) -> FoodItem:
        item = self.db.query(FoodItem).filter(FoodItem.id == food_id).first()
        if item is None:
            raise NotFoundError(f"Food item #{food_id} was not found.", code="FOOD_ITEM_NOT_FOUND")
        updates = payload.model_dump(exclude_unset=True)
        if "category_id" in updates:
            if not self.db.query(FoodCategory.id).filter(FoodCategory.id == updates["category_id"]).first():
                raise NotFoundError("Selected category does not exist.", code="CATEGORY_NOT_FOUND")
        if "name" in updates and updates["name"]:
            new_slug = slugify(updates["name"])
            dup = self.db.query(FoodItem.id).filter(FoodItem.slug == new_slug, FoodItem.id != food_id).first()
            if dup:
                raise ConflictError("Another item already uses that name.", code="FOOD_ITEM_EXISTS")
            item.slug = new_slug

        with db_transaction(self.db):
            for field, value in updates.items():
                setattr(item, field, value)
            self._audit(admin, "MENU_ITEM_UPDATED", "food_items", str(food_id), {"fields": list(updates.keys())})
        self.db.refresh(item)
        return item

    def set_food_availability(self, food_id: int, payload: AdminFoodAvailabilityRequest, admin: User) -> FoodItem:
        item = self.db.query(FoodItem).filter(FoodItem.id == food_id).first()
        if item is None:
            raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
        with db_transaction(self.db):
            item.is_available = payload.is_available
            if payload.available_quantity is not None:
                item.available_quantity = payload.available_quantity
            self._audit(
                admin,
                "MENU_AVAILABILITY_UPDATED",
                "food_items",
                str(food_id),
                {"is_available": payload.is_available},
            )
        self.db.refresh(item)
        return item

    def deactivate_food_item(self, food_id: int, admin: User) -> None:
        item = self.db.query(FoodItem).filter(FoodItem.id == food_id).first()
        if item is None:
            raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
        with db_transaction(self.db):
            item.is_active = False
            item.is_available = False
            self._audit(admin, "MENU_ITEM_DEACTIVATED", "food_items", str(food_id))

    # ------------------------------------------------------------------
    # Order Queue & Pickup Slots
    # ------------------------------------------------------------------
    def list_orders(
        self,
        *,
        status: Optional[str] = None,
        search: Optional[str] = None,
        slot_id: Optional[int] = None,
    ) -> List[OrderResponse]:
        svc = StudentOrderService(self.db)
        query = (
            self.db.query(Order)
            .options(
                joinedload(Order.pickup_slot),
                joinedload(Order.items),
                joinedload(Order.status_history),
                joinedload(Order.feedback),
                joinedload(Order.user),
            )
        )
        if status:
            query = query.filter(Order.status == status.upper())
        if slot_id:
            query = query.filter(Order.pickup_slot_id == slot_id)
        if search:
            pat = f"%{search.strip()}%"
            query = query.filter(Order.order_number.ilike(pat))
        rows = query.order_by(Order.placed_at.desc(), Order.id.desc()).limit(100).all()
        return [svc._serialize_order(r) for r in rows]

    def create_pickup_slot(self, payload: PickupSlotCreateRequest, admin: User) -> PickupSlotResponse:
        if payload.end_time <= payload.start_time:
            raise BusinessRuleError("End time must be after start time.", code="INVALID_SLOT_TIME")
        dup = (
            self.db.query(PickupSlot.id)
            .filter(
                PickupSlot.slot_date == payload.slot_date,
                PickupSlot.start_time == payload.start_time,
                PickupSlot.end_time == payload.end_time,
            )
            .first()
        )
        if dup:
            raise ConflictError("A pickup slot for that date and time already exists.", code="SLOT_EXISTS")
        with db_transaction(self.db):
            slot = PickupSlot(**payload.model_dump(), reserved_count=0, is_active=True)
            self.db.add(slot)
            self.db.flush()
            self._audit(admin, "PICKUP_SLOT_CREATED", "pickup_slots", str(slot.id))
        self.db.refresh(slot)
        return StudentOrderService._serialize_slot(slot)

    def update_pickup_slot(self, slot_id: int, payload: PickupSlotUpdateRequest, admin: User) -> PickupSlotResponse:
        slot = self.db.query(PickupSlot).filter(PickupSlot.id == slot_id).first()
        if slot is None:
            raise NotFoundError("Pickup slot not found.", code="SLOT_NOT_FOUND")
        if payload.max_capacity is not None and payload.max_capacity < slot.reserved_count:
            raise BusinessRuleError(
                f"Capacity cannot be lower than current reservations ({slot.reserved_count}).",
                code="INVALID_CAPACITY",
            )
        with db_transaction(self.db):
            if payload.max_capacity is not None:
                slot.max_capacity = payload.max_capacity
            if payload.is_active is not None:
                slot.is_active = payload.is_active
            self._audit(admin, "PICKUP_SLOT_UPDATED", "pickup_slots", str(slot_id))
        self.db.refresh(slot)
        return StudentOrderService._serialize_slot(slot)

    # ------------------------------------------------------------------
    # Suppliers & Inventory
    # ------------------------------------------------------------------
    def create_supplier(self, payload: SupplierCreateRequest, admin: User) -> Supplier:
        if self.db.query(Supplier.id).filter(Supplier.name == payload.name.strip()).first():
            raise ConflictError("A supplier with this name already exists.", code="SUPPLIER_EXISTS")
        with db_transaction(self.db):
            sup = Supplier(**payload.model_dump(), is_active=True)
            self.db.add(sup)
            self.db.flush()
            self._audit(admin, "SUPPLIER_CREATED", "suppliers", str(sup.id))
        self.db.refresh(sup)
        return sup

    def list_ingredients_detailed(self) -> List[IngredientDetailResponse]:
        rows = (
            self.db.query(Ingredient)
            .options(joinedload(Ingredient.supplier))
            .filter(Ingredient.is_active.is_(True))
            .order_by(Ingredient.name.asc())
            .all()
        )
        return [self._serialize_ingredient(i) for i in rows]

    def create_ingredient(self, payload: IngredientCreateRequest, admin: User) -> IngredientDetailResponse:
        if self.db.query(Ingredient.id).filter(Ingredient.sku == payload.sku.strip().upper()).first():
            raise ConflictError("An ingredient with this SKU already exists.", code="SKU_EXISTS")
        with db_transaction(self.db):
            ing = Ingredient(
                sku=payload.sku.strip().upper(),
                name=payload.name.strip(),
                unit=payload.unit.strip(),
                current_stock=payload.current_stock,
                reorder_level=payload.reorder_level,
                max_stock=payload.max_stock,
                unit_cost=payload.unit_cost,
                expiry_date=payload.expiry_date,
                last_restocked_date=date.today() if payload.current_stock > 0 else None,
                storage_info=payload.storage_info,
                supplier_id=payload.supplier_id,
                is_active=True,
            )
            self.db.add(ing)
            self.db.flush()
            if payload.current_stock > 0:
                self.db.add(
                    InventoryTransaction(
                        ingredient_id=ing.id,
                        change_type="INITIAL",
                        quantity_delta=payload.current_stock,
                        stock_after=payload.current_stock,
                        unit_cost_snapshot=payload.unit_cost,
                        reference_type="ADMIN",
                        reason="Initial stock on ingredient creation",
                        performed_by_user_id=admin.id,
                    )
                )
            self._audit(admin, "INGREDIENT_CREATED", "ingredients", str(ing.id), {"sku": ing.sku})
        ing = self.db.query(Ingredient).options(joinedload(Ingredient.supplier)).filter(Ingredient.id == ing.id).first()
        return self._serialize_ingredient(ing)

    def update_ingredient(self, ing_id: int, payload: IngredientUpdateRequest, admin: User) -> IngredientDetailResponse:
        ing = self.db.query(Ingredient).options(joinedload(Ingredient.supplier)).filter(Ingredient.id == ing_id).first()
        if ing is None:
            raise NotFoundError("Ingredient not found.", code="INGREDIENT_NOT_FOUND")
        updates = payload.model_dump(exclude_unset=True)
        with db_transaction(self.db):
            for k, v in updates.items():
                setattr(ing, k, v)
            self._audit(admin, "INGREDIENT_UPDATED", "ingredients", str(ing_id), {"fields": list(updates.keys())})
        self.db.refresh(ing)
        return self._serialize_ingredient(ing)

    def adjust_inventory(self, ing_id: int, payload: InventoryAdjustRequest, admin: User) -> IngredientDetailResponse:
        ing = self.db.query(Ingredient).options(joinedload(Ingredient.supplier)).filter(Ingredient.id == ing_id).first()
        if ing is None:
            raise NotFoundError("Ingredient not found.", code="INGREDIENT_NOT_FOUND")

        if payload.change_type in ("RESTOCK", "MANUAL_ADD"):
            delta = payload.quantity
        elif payload.change_type in ("MANUAL_DEDUCT", "PREP_DEDUCTION"):
            delta = -payload.quantity
        else:
            # CORRECTION sets absolute delta cleanly? Here quantity is treated as positive addition unless insufficient
            delta = payload.quantity

        new_stock = (ing.current_stock + delta).quantize(Decimal("0.001"))
        if new_stock < 0:
            raise BusinessRuleError(
                f"Cannot deduct {payload.quantity} {ing.unit}; only {ing.current_stock} {ing.unit} on hand.",
                code="INSUFFICIENT_STOCK",
            )

        cost_snap = payload.unit_cost if payload.unit_cost is not None else ing.unit_cost
        with db_transaction(self.db):
            ing.current_stock = new_stock
            if payload.unit_cost is not None:
                ing.unit_cost = payload.unit_cost
            if payload.change_type == "RESTOCK":
                ing.last_restocked_date = date.today()
            self.db.add(
                InventoryTransaction(
                    ingredient_id=ing.id,
                    change_type=payload.change_type,
                    quantity_delta=delta,
                    stock_after=new_stock,
                    unit_cost_snapshot=cost_snap,
                    reference_type="ADMIN",
                    reason=payload.reason.strip(),
                    performed_by_user_id=admin.id,
                )
            )
            self._audit(
                admin,
                "INVENTORY_ADJUSTED",
                "ingredients",
                str(ing.id),
                {"type": payload.change_type, "delta": str(delta), "reason": payload.reason},
            )
        self.db.refresh(ing)
        if ing.current_stock <= ing.reorder_level:
            from app.ai.events import dispatch_domain_event
            dispatch_domain_event(self.db, "INVENTORY_LOW", actor_user_id=admin.id)
        return self._serialize_ingredient(ing)

    def get_ingredient_transactions(self, ing_id: int) -> List[InventoryTransactionResponse]:
        rows = (
            self.db.query(InventoryTransaction)
            .filter(InventoryTransaction.ingredient_id == ing_id)
            .order_by(InventoryTransaction.created_at.desc(), InventoryTransaction.id.desc())
            .limit(100)
            .all()
        )
        return [InventoryTransactionResponse.model_validate(r) for r in rows]

    def get_restock_suggestions(self) -> List[RestockSuggestionResponse]:
        ings = (
            self.db.query(Ingredient)
            .options(joinedload(Ingredient.supplier))
            .filter(Ingredient.is_active.is_(True), Ingredient.current_stock <= Ingredient.reorder_level)
            .all()
        )
        out: list[RestockSuggestionResponse] = []
        for i in ings:
            suggested_qty = max(Decimal("1.000"), (i.max_stock - i.current_stock).quantize(Decimal("0.001")))
            urgency = "CRITICAL" if i.current_stock <= i.reorder_level * Decimal("0.6") else "HIGH"
            out.append(
                RestockSuggestionResponse(
                    ingredient_id=i.id,
                    sku=i.sku,
                    name=i.name,
                    unit=i.unit,
                    current_stock=i.current_stock,
                    reorder_level=i.reorder_level,
                    suggested_order_qty=suggested_qty,
                    estimated_cost=(suggested_qty * i.unit_cost).quantize(Decimal("0.01")),
                    supplier_name=i.supplier.name if i.supplier else None,
                    urgency=urgency,
                )
            )
        return out

    # ------------------------------------------------------------------
    # Recipes (BOM)
    # ------------------------------------------------------------------
    def get_recipe(self, food_item_id: int) -> RecipeDetailResponse:
        food = (
            self.db.query(FoodItem)
            .options(joinedload(FoodItem.recipes).joinedload(Recipe.ingredient))
            .filter(FoodItem.id == food_item_id)
            .first()
        )
        if food is None:
            raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
        lines: list[RecipeLineResponse] = []
        total_cost = Decimal("0.00")
        caps: list[int] = []
        for r in food.recipes:
            if r.ingredient is None:
                continue
            lc = (r.quantity_required * r.ingredient.unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_cost += lc
            caps.append(int(r.ingredient.current_stock // r.quantity_required) if r.quantity_required > 0 else 0)
            lines.append(
                RecipeLineResponse(
                    ingredient_id=r.ingredient.id,
                    ingredient_name=r.ingredient.name,
                    sku=r.ingredient.sku,
                    quantity_required=r.quantity_required,
                    unit=r.unit,
                    unit_cost=r.ingredient.unit_cost,
                    line_cost=lc,
                    available_stock=r.ingredient.current_stock,
                )
            )
        margin = (
            ((food.price - total_cost) / food.price * Decimal("100")).quantize(Decimal("0.01"))
            if food.price > 0
            else Decimal("0.00")
        )
        return RecipeDetailResponse(
            food_item_id=food.id,
            food_item_name=food.name,
            selling_price=food.price,
            estimated_unit_cost=total_cost,
            estimated_margin_percent=margin,
            max_producible_servings=min(caps) if caps else None,
            lines=lines,
        )

    def replace_recipe(self, food_item_id: int, payload: RecipeUpdateRequest, admin: User) -> RecipeDetailResponse:
        food = self.db.query(FoodItem).filter(FoodItem.id == food_item_id).first()
        if food is None:
            raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
        seen: set[int] = set()
        for line in payload.lines:
            if line.ingredient_id in seen:
                raise BusinessRuleError("Duplicate ingredient in recipe.", code="DUPLICATE_RECIPE_INGREDIENT")
            seen.add(line.ingredient_id)
            if not self.db.query(Ingredient.id).filter(Ingredient.id == line.ingredient_id).first():
                raise NotFoundError(f"Ingredient #{line.ingredient_id} not found.", code="INGREDIENT_NOT_FOUND")
        with db_transaction(self.db):
            self.db.query(Recipe).filter(Recipe.food_item_id == food_item_id).delete(synchronize_session="fetch")
            for line in payload.lines:
                self.db.add(
                    Recipe(
                        food_item_id=food_item_id,
                        ingredient_id=line.ingredient_id,
                        quantity_required=line.quantity_required,
                        unit=line.unit.strip(),
                    )
                )
            self._audit(admin, "RECIPE_UPDATED", "recipes", str(food_item_id), {"lines": len(payload.lines)})
        self.db.expire_all()
        return self.get_recipe(food_item_id)

    def calculate_recipe_requirements(self, food_item_id: int, planned_qty: int) -> List[RecipeCalcLine]:
        recipe = self.get_recipe(food_item_id)
        out: list[RecipeCalcLine] = []
        for line in recipe.lines:
            req_total = (line.quantity_required * planned_qty).quantize(Decimal("0.001"))
            shortfall = max(Decimal("0.000"), req_total - line.available_stock).quantize(Decimal("0.001"))
            out.append(
                RecipeCalcLine(
                    ingredient_id=line.ingredient_id,
                    ingredient_name=line.ingredient_name,
                    unit=line.unit,
                    required_total=req_total,
                    available_stock=line.available_stock,
                    shortfall=shortfall,
                )
            )
        return out

    # ------------------------------------------------------------------
    # Food Preparation
    # ------------------------------------------------------------------
    def list_preparations(self, batch_date: Optional[date] = None) -> List[PreparationItemView]:
        query = self.db.query(FoodPreparation).options(joinedload(FoodPreparation.food_item))
        if batch_date:
            query = query.filter(FoodPreparation.batch_date == batch_date)
        rows = query.order_by(FoodPreparation.batch_date.desc(), FoodPreparation.id.desc()).limit(60).all()

        # Live buffer setting
        buf_row = self.db.query(SystemSetting).filter(SystemSetting.key == "prep_safety_buffer_percent").first()
        buffer_pct = float(buf_row.value) / 100.0 if buf_row else 0.10

        out: list[PreparationItemView] = []
        for p in rows:
            pred = (
                self.db.query(DemandPrediction.predicted_quantity)
                .filter(
                    DemandPrediction.food_item_id == p.food_item_id,
                    DemandPrediction.forecast_date == p.batch_date,
                    DemandPrediction.meal_window == p.meal_window,
                )
                .scalar()
            )
            cur_orders = (
                self.db.query(func.coalesce(func.sum(OrderItem.quantity), 0))
                .join(Order, Order.id == OrderItem.order_id)
                .filter(OrderItem.food_item_id == p.food_item_id, Order.status != "CANCELLED")
                .scalar()
                or 0
            )
            base_rec = float(pred) if pred is not None else max(float(p.planned_quantity), float(cur_orders))
            recommended = int(round(base_rec * (1.0 + buffer_pct)))
            out.append(
                PreparationItemView(
                    id=p.id,
                    food_item_id=p.food_item_id,
                    food_item_name=p.food_item.name if p.food_item else f"Item #{p.food_item_id}",
                    batch_date=p.batch_date,
                    meal_window=p.meal_window,
                    predicted_demand=float(pred) if pred is not None else None,
                    current_orders=int(cur_orders),
                    recommended_quantity=recommended,
                    planned_quantity=p.planned_quantity,
                    actual_quantity=p.actual_quantity,
                    remaining_quantity=p.remaining_quantity,
                    status=p.status,
                    notes=p.notes,
                )
            )
        return out

    def create_preparation(self, payload: PreparationCreateRequest, admin: User) -> PreparationItemView:
        food = self.db.query(FoodItem).filter(FoodItem.id == payload.food_item_id).first()
        if food is None:
            raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
        with db_transaction(self.db):
            batch = FoodPreparation(
                food_item_id=payload.food_item_id,
                batch_date=payload.batch_date,
                meal_window=payload.meal_window,
                planned_quantity=payload.planned_quantity,
                remaining_quantity=0,
                status="PLANNED",
                created_by_user_id=admin.id,
                notes=payload.notes,
            )
            self.db.add(batch)
            self.db.flush()
            self._audit(admin, "PREP_BATCH_CREATED", "food_preparation", str(batch.id))
        return next(p for p in self.list_preparations() if p.id == batch.id)

    def update_preparation(self, batch_id: int, payload: PreparationUpdateRequest, admin: User) -> PreparationItemView:
        batch = self.db.query(FoodPreparation).filter(FoodPreparation.id == batch_id).first()
        if batch is None:
            raise NotFoundError("Preparation batch not found.", code="PREP_NOT_FOUND")
        updates = payload.model_dump(exclude_unset=True)
        with db_transaction(self.db):
            for k, v in updates.items():
                setattr(batch, k, v)
            if updates.get("status") == "COMPLETED" and batch.actual_quantity is None:
                batch.actual_quantity = batch.planned_quantity
            self._audit(admin, "PREP_BATCH_UPDATED", "food_preparation", str(batch_id), {"updates": updates})
        return next(p for p in self.list_preparations() if p.id == batch_id)

    # ------------------------------------------------------------------
    # Food Wastage
    # ------------------------------------------------------------------
    def get_wastage_summary(self, date_from: Optional[date] = None, date_to: Optional[date] = None) -> WastageSummaryResponse:
        today = date.today()
        d_to = date_to or today
        d_from = date_from or (d_to - timedelta(days=29))

        rows = (
            self.db.query(FoodWastage)
            .filter(FoodWastage.is_voided.is_(False), FoodWastage.logged_date >= d_from, FoodWastage.logged_date <= d_to)
            .order_by(FoodWastage.logged_date.desc(), FoodWastage.id.desc())
            .all()
        )
        food_names = {f.id: f.name for f in self.db.query(FoodItem.id, FoodItem.name).all()}
        ing_names = {i.id: i.name for i in self.db.query(Ingredient.id, Ingredient.name).all()}
        user_names = {u.id: u.full_name for u in self.db.query(User.id, User.full_name).all()}

        daily_loss = Decimal("0.00")
        daily_qty = Decimal("0.000")
        weekly_loss = Decimal("0.00")
        weekly_qty = Decimal("0.000")
        reason_map: dict[str, dict[str, Any]] = {}
        views: list[WastageRecordView] = []
        week_start = today - timedelta(days=6)

        for r in rows:
            if r.logged_date == today:
                daily_loss += r.estimated_cost_loss
                daily_qty += r.quantity
            if week_start <= r.logged_date <= today:
                weekly_loss += r.estimated_cost_loss
                weekly_qty += r.quantity
            bucket = reason_map.setdefault(r.reason, {"reason": r.reason.replace("_", " ").title(), "loss": 0.0, "quantity": 0.0})
            bucket["loss"] += float(r.estimated_cost_loss)
            bucket["quantity"] += float(r.quantity)

            name = (
                food_names.get(r.food_item_id, "Menu Item")
                if r.food_item_id
                else ing_names.get(r.ingredient_id, "Ingredient")
            )
            views.append(
                WastageRecordView(
                    id=r.id,
                    source_type=r.source_type,
                    item_name=name,
                    food_item_id=r.food_item_id,
                    ingredient_id=r.ingredient_id,
                    quantity=r.quantity,
                    unit=r.unit,
                    reason=r.reason,
                    estimated_cost_loss=r.estimated_cost_loss,
                    logged_date=r.logged_date,
                    logged_by_name=user_names.get(r.logged_by_user_id, "Admin"),
                    notes=r.notes,
                    created_at=r.created_at,
                )
            )

        return WastageSummaryResponse(
            daily_loss=daily_loss.quantize(Decimal("0.01")),
            daily_quantity=daily_qty.quantize(Decimal("0.001")),
            weekly_loss=weekly_loss.quantize(Decimal("0.01")),
            weekly_quantity=weekly_qty.quantize(Decimal("0.001")),
            by_reason=list(reason_map.values()),
            items=views,
        )

    def log_wastage(self, payload: WastageCreateRequest, admin: User) -> WastageRecordView:
        log_date = payload.logged_date or date.today()
        est_cost = Decimal("0.00")

        with db_transaction(self.db):
            if payload.source_type == "INGREDIENT":
                if not payload.ingredient_id:
                    raise BusinessRuleError("ingredient_id is required for INGREDIENT wastage.", code="MISSING_INGREDIENT")
                ing = self.db.query(Ingredient).filter(Ingredient.id == payload.ingredient_id).first()
                if ing is None:
                    raise NotFoundError("Ingredient not found.", code="INGREDIENT_NOT_FOUND")
                est_cost = (payload.quantity * ing.unit_cost).quantize(Decimal("0.01"))
                deduct = min(ing.current_stock, payload.quantity)
                ing.current_stock = (ing.current_stock - deduct).quantize(Decimal("0.001"))
                self.db.add(
                    InventoryTransaction(
                        ingredient_id=ing.id,
                        change_type="WASTAGE",
                        quantity_delta=-deduct,
                        stock_after=ing.current_stock,
                        unit_cost_snapshot=ing.unit_cost,
                        reference_type="WASTAGE",
                        reason=f"Wastage ({payload.reason}): {payload.notes or ''}".strip(),
                        performed_by_user_id=admin.id,
                    )
                )
            else:
                if not payload.food_item_id:
                    raise BusinessRuleError("food_item_id is required for food wastage.", code="MISSING_FOOD_ITEM")
                food = self.db.query(FoodItem).filter(FoodItem.id == payload.food_item_id).first()
                if food is None:
                    raise NotFoundError("Food item not found.", code="FOOD_ITEM_NOT_FOUND")
                # Estimate cost from recipe cost when linked, else 60% of selling price
                rec = self.get_recipe(food.id)
                unit_cost = rec.estimated_unit_cost if rec.estimated_unit_cost > 0 else (food.price * Decimal("0.60"))
                est_cost = (payload.quantity * unit_cost).quantize(Decimal("0.01"))

            entry = FoodWastage(
                source_type=payload.source_type,
                food_item_id=payload.food_item_id,
                ingredient_id=payload.ingredient_id,
                preparation_batch_id=payload.preparation_batch_id,
                quantity=payload.quantity,
                unit=payload.unit,
                reason=payload.reason,
                estimated_cost_loss=est_cost,
                logged_date=log_date,
                is_voided=False,
                notes=payload.notes,
                logged_by_user_id=admin.id,
            )
            self.db.add(entry)
            self.db.flush()
            self._audit(
                admin,
                "WASTAGE_LOGGED",
                "food_wastage",
                str(entry.id),
                {"reason": payload.reason, "loss": str(est_cost)},
            )

        from app.ai.events import dispatch_domain_event
        dispatch_domain_event(self.db, "WASTAGE_LOGGED", actor_user_id=admin.id)
        summary = self.get_wastage_summary(date_from=log_date, date_to=log_date)
        return next(x for x in summary.items if x.id == entry.id)

    # ------------------------------------------------------------------
    # Reports & CSV Export
    # ------------------------------------------------------------------
    def get_report(self, report_type: str, date_from: date, date_to: date) -> Dict[str, Any]:
        start_dt = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        end_dt = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

        orders = (
            self.db.query(Order)
            .options(joinedload(Order.items), joinedload(Order.pickup_slot))
            .filter(Order.placed_at >= start_dt, Order.placed_at < end_dt)
            .all()
        )
        valid_orders = [o for o in orders if o.status != "CANCELLED"]

        if report_type == "sales":
            by_day: dict[str, dict[str, Any]] = {}
            for o in valid_orders:
                key = o.placed_at.strftime("%Y-%m-%d")
                b = by_day.setdefault(key, {"date": key, "orders": 0, "revenue": 0.0})
                b["orders"] += 1
                b["revenue"] = round(b["revenue"] + float(o.total_amount), 2)
            rows = sorted(by_day.values(), key=lambda x: x["date"])
            return {"report_type": "sales", "rows": rows, "total_revenue": round(sum(r["revenue"] for r in rows), 2)}

        if report_type == "popularity":
            counts: dict[str, dict[str, Any]] = {}
            for o in valid_orders:
                for i in o.items:
                    b = counts.setdefault(i.item_name_snapshot, {"item": i.item_name_snapshot, "quantity": 0, "revenue": 0.0})
                    b["quantity"] += i.quantity
                    b["revenue"] = round(b["revenue"] + float(i.line_total), 2)
            rows = sorted(counts.values(), key=lambda x: -x["quantity"])
            return {"report_type": "popularity", "rows": rows}

        if report_type == "peak_hours":
            buckets: dict[int, int] = defaultdict(int)
            for o in valid_orders:
                buckets[o.placed_at.hour] += 1
            rows = [{"hour": f"{h:02d}:00", "orders": buckets[h]} for h in sorted(buckets)]
            return {"report_type": "peak_hours", "rows": rows}

        if report_type == "wastage":
            w = self.get_wastage_summary(date_from=date_from, date_to=date_to)
            rows = [
                {
                    "date": str(r.logged_date),
                    "item": r.item_name,
                    "reason": r.reason,
                    "quantity": float(r.quantity),
                    "unit": r.unit,
                    "cost_loss": float(r.estimated_cost_loss),
                }
                for r in w.items
            ]
            return {"report_type": "wastage", "rows": rows, "total_loss": float(sum(r.estimated_cost_loss for r in w.items))}

        if report_type == "inventory":
            txs = (
                self.db.query(InventoryTransaction)
                .options(joinedload(InventoryTransaction.ingredient))
                .filter(InventoryTransaction.created_at >= start_dt, InventoryTransaction.created_at < end_dt)
                .order_by(InventoryTransaction.created_at.desc())
                .limit(200)
                .all()
            )
            rows = [
                {
                    "date": t.created_at.strftime("%Y-%m-%d %H:%M"),
                    "ingredient": t.ingredient.name if t.ingredient else str(t.ingredient_id),
                    "type": t.change_type,
                    "delta": float(t.quantity_delta),
                    "stock_after": float(t.stock_after),
                    "reason": t.reason or "",
                }
                for t in txs
            ]
            return {"report_type": "inventory", "rows": rows}

        if report_type == "forecasts":
            preds = (
                self.db.query(DemandPrediction)
                .options(joinedload(DemandPrediction.food_item))
                .filter(DemandPrediction.forecast_date >= date_from, DemandPrediction.forecast_date <= date_to)
                .all()
            )
            rows = [
                {
                    "date": str(p.forecast_date),
                    "item": p.food_item.name if p.food_item else str(p.food_item_id),
                    "window": p.meal_window,
                    "predicted": float(p.predicted_quantity),
                    "actual": p.actual_quantity,
                    "model": p.model_name,
                    "mae": float(p.mae_score) if p.mae_score is not None else None,
                }
                for p in preds
            ]
            return {"report_type": "forecasts", "rows": rows}

        raise BusinessRuleError(f"Unsupported report type: {report_type}", code="INVALID_REPORT_TYPE")

    def export_report_csv(self, report_type: str, date_from: date, date_to: date) -> str:
        report = self.get_report(report_type, date_from, date_to)
        rows = report["rows"]
        output = io.StringIO()
        if not rows:
            output.write("message\nNo records in selected date range\n")
            return output.getvalue()
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue()

    # ------------------------------------------------------------------
    # Settings & Audit Logs
    # ------------------------------------------------------------------
    def list_settings(self) -> List[SettingItemResponse]:
        rows = self.db.query(SystemSetting).order_by(SystemSetting.key.asc()).all()
        return [SettingItemResponse.model_validate(r) for r in rows]

    def update_settings(self, updates: Dict[str, str], admin: User) -> List[SettingItemResponse]:
        with db_transaction(self.db):
            for key, value in updates.items():
                setting = self.db.query(SystemSetting).filter(SystemSetting.key == key).first()
                if setting is None:
                    setting = SystemSetting(
                        key=key,
                        value=str(value),
                        value_type="STRING",
                        description=key.replace("_", " ").title(),
                        updated_by_user_id=admin.id,
                    )
                    self.db.add(setting)
                else:
                    setting.value = str(value)
                    setting.updated_by_user_id = admin.id
            self._audit(admin, "SETTINGS_UPDATED", "system_settings", None, {"keys": list(updates.keys())})
        return self.list_settings()

    def list_audit_logs(self, limit: int = 80) -> List[AuditLogResponse]:
        rows = self.db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
        return [AuditLogResponse.model_validate(r) for r in rows]
