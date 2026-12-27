"""All registered Python tools for the 6 SmartCanteen AI Intelligence Agents."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import math
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.ai.ml.demand_forecaster import evaluate_past_predictions, predict_demand_for_date
from app.ai.tools.registry import ToolDefinition, ToolRegistry
from app.models.agent import AgentApprovalRequest, SystemSetting
from app.models.catalog import FoodCategory, FoodItem, Ingredient, Recipe
from app.models.enums import (
    ApprovalStatus,
    NotificationSeverity,
    NotificationType,
    OrderStatus,
    PriorityLevel,
    ToolSafetyLevel,
    UserRole,
)
from app.models.operations import FoodPreparation, FoodWastage, Notification, Order, OrderItem, PickupSlot
from app.models.user import User


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _setting_float(db: Session, key: str, default: float) -> float:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    try:
        return float(row.value) if row else default
    except Exception:
        return default


def _stage_approval(
    db: Session,
    *,
    recommendation_type: str,
    title: str,
    rationale: str,
    action_tool_name: str,
    action_payload: Dict[str, Any],
    evidence: Dict[str, Any],
    priority: str,
    dedupe_key: str,
    agent_log_id: Optional[int] = None,
) -> Dict[str, Any]:
    existing = db.query(AgentApprovalRequest).filter(AgentApprovalRequest.dedupe_key == dedupe_key).first()
    if existing is not None:
        return {"staged": False, "duplicate_skipped": True, "approval_id": existing.id, "status": existing.status}

    req = AgentApprovalRequest(
        agent_log_id=agent_log_id,
        recommendation_type=recommendation_type,
        title=title[:160],
        rationale=rationale,
        action_tool_name=action_tool_name,
        action_payload_json=json.dumps(action_payload, default=str),
        evidence_json=json.dumps(evidence, default=str),
        priority=priority,
        status=ApprovalStatus.PENDING_APPROVAL.value,
        dedupe_key=dedupe_key,
    )
    db.add(req)
    db.flush()

    admins = db.query(User.id).filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).all()
    for (admin_id,) in admins:
        db.add(
            Notification(
                user_id=admin_id,
                notification_type=NotificationType.AI_APPROVAL.value,
                severity=NotificationSeverity.WARNING.value if priority in ("HIGH", "CRITICAL") else NotificationSeverity.INFO.value,
                title=f"AI Approval Needed: {title[:110]}",
                message=rationale[:300],
                related_entity_type="agent_approval_requests",
                related_entity_id=req.id,
            )
        )
    db.flush()
    return {"staged": True, "duplicate_skipped": False, "approval_id": req.id, "status": req.status}


# ---------------------------------------------------------------------------
# Input Schemas
# ---------------------------------------------------------------------------
class EmptyInput(BaseModel):
    pass


class DemandInput(BaseModel):
    forecast_date: Optional[str] = None
    meal_window: str = Field(default="LUNCH", pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")
    food_item_id: Optional[int] = None
    persist: bool = True


class RecipeReqInput(BaseModel):
    food_item_id: int
    planned_quantity: int = Field(..., ge=1, le=2000)


class RestockAlertInput(BaseModel):
    create_approvals: bool = True
    window_key: Optional[str] = None


class PrepCalcInput(BaseModel):
    predicted_demand: float = Field(..., ge=0)
    usable_prepared: int = Field(default=0, ge=0)
    safety_buffer_percent: Optional[float] = Field(default=None, ge=0, le=100)


class PrepPlanInput(BaseModel):
    batch_date: Optional[str] = None
    meal_window: str = Field(default="LUNCH", pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")


class SubmitPrepApprovalInput(BaseModel):
    food_item_id: int
    batch_date: str
    meal_window: str = Field(..., pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")
    recommended_quantity: int = Field(..., ge=1, le=1000)
    rationale: str


class DelayInput(BaseModel):
    threshold_minutes: Optional[int] = Field(default=None, ge=1, le=240)


class AdminNotifyInput(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    message: str = Field(..., min_length=2, max_length=1000)
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|CRITICAL|SUCCESS)$")
    notification_type: str = Field(default="SYSTEM")


class DateRangeInput(BaseModel):
    days: int = Field(default=7, ge=1, le=90)


class MenuLookupInput(BaseModel):
    category_slug: Optional[str] = None
    max_price: Optional[float] = Field(default=None, ge=0)
    dietary_type: Optional[str] = None
    limit: int = Field(default=8, ge=1, le=50)


class UserScopedInput(BaseModel):
    user_id: int
    limit: int = Field(default=5, ge=1, le=20)


# ---------------------------------------------------------------------------
# Agent 1 — Demand Prediction
# ---------------------------------------------------------------------------
def _predict_food_demand(db: Session, forecast_date: Optional[str], meal_window: str, food_item_id: Optional[int], persist: bool) -> Dict[str, Any]:
    target = date.fromisoformat(forecast_date) if forecast_date else date.today()
    return predict_demand_for_date(
        db,
        forecast_date=target,
        meal_window=meal_window,
        food_item_id=food_item_id,
        persist=persist,
    )


def _evaluate_predictions(db: Session) -> Dict[str, Any]:
    return evaluate_past_predictions(db)


# ---------------------------------------------------------------------------
# Agent 2 — Inventory Intelligence
# ---------------------------------------------------------------------------
def _get_inventory(db: Session) -> Dict[str, Any]:
    rows = db.query(Ingredient).options(joinedload(Ingredient.supplier)).filter(Ingredient.is_active.is_(True)).all()
    items = [
        {
            "id": i.id,
            "sku": i.sku,
            "name": i.name,
            "unit": i.unit,
            "current_stock": float(i.current_stock),
            "reorder_level": float(i.reorder_level),
            "max_stock": float(i.max_stock),
            "unit_cost": float(i.unit_cost),
            "expiry_date": str(i.expiry_date) if i.expiry_date else None,
            "supplier_name": i.supplier.name if i.supplier else None,
        }
        for i in rows
    ]
    return {"count": len(items), "items": items}


def _get_recipe_requirements(db: Session, food_item_id: int, planned_quantity: int) -> Dict[str, Any]:
    recipes = (
        db.query(Recipe)
        .options(joinedload(Recipe.ingredient))
        .filter(Recipe.food_item_id == food_item_id)
        .all()
    )
    reqs = []
    for r in recipes:
        if r.ingredient is None:
            continue
        needed = float((r.quantity_required * planned_quantity).quantize(Decimal("0.001")))
        avail = float(r.ingredient.current_stock)
        reqs.append(
            {
                "ingredient_id": r.ingredient.id,
                "name": r.ingredient.name,
                "unit": r.unit,
                "required": needed,
                "available": avail,
                "shortfall": round(max(0.0, needed - avail), 3),
            }
        )
    return {"food_item_id": food_item_id, "planned_quantity": planned_quantity, "requirements": reqs}


def _check_inventory(db: Session) -> Dict[str, Any]:
    expiry_days = int(_setting_float(db, "expiry_alert_days", 3))
    today = date.today()
    rows = db.query(Ingredient).options(joinedload(Ingredient.supplier)).filter(Ingredient.is_active.is_(True)).all()
    low_stock, critical, expiring = [], [], []
    for i in rows:
        info = {
            "id": i.id,
            "sku": i.sku,
            "name": i.name,
            "unit": i.unit,
            "current_stock": float(i.current_stock),
            "reorder_level": float(i.reorder_level),
            "max_stock": float(i.max_stock),
            "unit_cost": float(i.unit_cost),
            "expiry_date": str(i.expiry_date) if i.expiry_date else None,
            "supplier_name": i.supplier.name if i.supplier else None,
        }
        if i.current_stock <= i.reorder_level * Decimal("0.6"):
            critical.append(info)
        elif i.current_stock <= i.reorder_level:
            low_stock.append(info)
        if i.expiry_date and (i.expiry_date - today).days <= expiry_days:
            expiring.append(info)
    return {
        "total_ingredients": len(rows),
        "critical_count": len(critical),
        "low_stock_count": len(low_stock),
        "expiring_soon_count": len(expiring),
        "critical": critical,
        "low_stock": low_stock,
        "expiring_soon": expiring,
    }


def _calculate_stock_sufficiency(db: Session) -> Dict[str, Any]:
    inv = _check_inventory(db)
    sufficient = inv["critical_count"] == 0 and inv["low_stock_count"] == 0
    return {
        "is_sufficient": sufficient,
        "shortage_items": inv["critical"] + inv["low_stock"],
        "expiring_soon_count": inv["expiring_soon_count"],
    }


def _generate_restock_alert(db: Session, create_approvals: bool, window_key: Optional[str]) -> Dict[str, Any]:
    check = _check_inventory(db)
    day_key = window_key or str(date.today())
    alerts_created = 0
    approvals_staged = 0

    for item in check["critical"] + check["low_stock"]:
        qty_to_order = max(1.0, round(item["max_stock"] - item["current_stock"], 2))
        est_cost = round(qty_to_order * item["unit_cost"], 2)
        priority = PriorityLevel.CRITICAL.value if item in check["critical"] else PriorityLevel.HIGH.value

        if create_approvals:
            res = _stage_approval(
                db,
                recommendation_type="RESTOCK",
                title=f"Restock {item['name']} (+{qty_to_order} {item['unit']})",
                rationale=(
                    f"Stock at {item['current_stock']} {item['unit']} (reorder min: {item['reorder_level']} {item['unit']}). "
                    f"Estimated restock cost: ₹{est_cost:.2f}."
                ),
                action_tool_name="execute_restock_ingredient",
                action_payload={
                    "ingredient_id": item["id"],
                    "quantity": qty_to_order,
                    "reason": "AI Agent approved restock recommendation",
                },
                evidence=item,
                priority=priority,
                dedupe_key=f"restock:{item['sku']}:{day_key}",
            )
            if res["staged"]:
                approvals_staged += 1
                alerts_created += 1

    return {
        "low_or_critical_found": len(check["critical"]) + len(check["low_stock"]),
        "approvals_staged": approvals_staged,
        "notifications_sent": alerts_created,
    }


# ---------------------------------------------------------------------------
# Agent 3 — Food Preparation Intelligence
# ---------------------------------------------------------------------------
def _get_current_orders(db: Session) -> Dict[str, Any]:
    active = [OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value, OrderStatus.PREPARING.value, OrderStatus.READY.value]
    rows = db.query(Order).options(joinedload(Order.items)).filter(Order.status.in_(active)).all()
    by_item: dict[str, int] = {}
    for o in rows:
        for i in o.items:
            by_item[i.item_name_snapshot] = by_item.get(i.item_name_snapshot, 0) + i.quantity
    return {"active_order_count": len(rows), "item_totals": by_item}


def _calculate_preparation_quantity(
    db: Session,
    predicted_demand: float,
    usable_prepared: int,
    safety_buffer_percent: Optional[float],
) -> Dict[str, Any]:
    buf = safety_buffer_percent if safety_buffer_percent is not None else _setting_float(db, "prep_safety_buffer_percent", 10.0)
    safety_units = predicted_demand * (buf / 100.0)
    raw_qty = predicted_demand + safety_units - usable_prepared
    recommended = max(0, int(math.ceil(raw_qty)))
    return {
        "predicted_demand": round(predicted_demand, 2),
        "safety_buffer_percent": buf,
        "safety_buffer_units": round(safety_units, 2),
        "usable_prepared": usable_prepared,
        "recommended_preparation_quantity": recommended,
    }


def _generate_preparation_plan(db: Session, batch_date: Optional[str], meal_window: str) -> Dict[str, Any]:
    tdate = date.fromisoformat(batch_date) if batch_date else date.today()
    forecast = predict_demand_for_date(db, forecast_date=tdate, meal_window=meal_window, persist=True)
    buf = _setting_float(db, "prep_safety_buffer_percent", 10.0)

    existing_batches = (
        db.query(FoodPreparation)
        .filter(FoodPreparation.batch_date == tdate, FoodPreparation.meal_window == meal_window)
        .all()
    )
    usable_map: dict[int, int] = {}
    for b in existing_batches:
        usable_map[b.food_item_id] = usable_map.get(b.food_item_id, 0) + b.remaining_quantity

    plan: list[dict[str, Any]] = []
    approvals_staged = 0
    for pred in forecast["predictions"]:
        usable = usable_map.get(pred["food_item_id"], 0)
        calc = _calculate_preparation_quantity(db, pred["predicted_quantity"], usable, buf)
        qty = calc["recommended_preparation_quantity"]
        if qty > 0:
            plan.append(
                {
                    "food_item_id": pred["food_item_id"],
                    "food_item_name": pred["food_item_name"],
                    "predicted_demand": pred["predicted_quantity"],
                    "usable_prepared": usable,
                    "recommended_quantity": qty,
                    "demand_category": pred["demand_category"],
                }
            )
            if pred["demand_category"] in ("HIGH", "MEDIUM"):
                res = _stage_approval(
                    db,
                    recommendation_type="PREP_BATCH",
                    title=f"Prep {qty}× {pred['food_item_name']} ({meal_window})",
                    rationale=(
                        f"Predicted demand: {pred['predicted_quantity']}, safety buffer: {buf}%, "
                        f"usable remaining: {usable}."
                    ),
                    action_tool_name="execute_create_prep_batch",
                    action_payload={
                        "food_item_id": pred["food_item_id"],
                        "batch_date": str(tdate),
                        "meal_window": meal_window,
                        "planned_quantity": qty,
                    },
                    evidence=calc,
                    priority="HIGH" if pred["demand_category"] == "HIGH" else "MEDIUM",
                    dedupe_key=f"prep:{pred['food_item_id']}:{tdate}:{meal_window}",
                )
                if res["staged"]:
                    approvals_staged += 1

    return {
        "batch_date": str(tdate),
        "meal_window": meal_window,
        "selected_model": forecast["selected_model"],
        "plan_count": len(plan),
        "approvals_staged": approvals_staged,
        "plan": plan[:12],
    }


def _submit_preparation_approval(
    db: Session,
    food_item_id: int,
    batch_date: str,
    meal_window: str,
    recommended_quantity: int,
    rationale: str,
) -> Dict[str, Any]:
    food = db.query(FoodItem).filter(FoodItem.id == food_item_id).first()
    name = food.name if food else f"Item #{food_item_id}"
    return _stage_approval(
        db,
        recommendation_type="PREP_BATCH",
        title=f"Prep {recommended_quantity}× {name} ({meal_window})",
        rationale=rationale,
        action_tool_name="execute_create_prep_batch",
        action_payload={
            "food_item_id": food_item_id,
            "batch_date": batch_date,
            "meal_window": meal_window,
            "planned_quantity": recommended_quantity,
        },
        evidence={"recommended_quantity": recommended_quantity},
        priority="MEDIUM",
        dedupe_key=f"prep:{food_item_id}:{batch_date}:{meal_window}",
    )


# ---------------------------------------------------------------------------
# Agent 4 — Order Management Intelligence
# ---------------------------------------------------------------------------
def _get_pending_orders(db: Session) -> Dict[str, Any]:
    rows = (
        db.query(Order)
        .filter(Order.status.in_([OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value, OrderStatus.PREPARING.value]))
        .order_by(Order.placed_at.asc())
        .all()
    )
    return {
        "count": len(rows),
        "orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "status": o.status,
                "payment_status": o.payment_status,
                "placed_at": o.placed_at.isoformat(),
            }
            for o in rows
        ],
    }


def _check_pickup_slot_capacity(db: Session) -> Dict[str, Any]:
    slots = db.query(PickupSlot).filter(PickupSlot.slot_date >= date.today(), PickupSlot.is_active.is_(True)).all()
    near_full = []
    for s in slots:
        util = round((s.reserved_count / s.max_capacity) * 100, 1) if s.max_capacity > 0 else 0.0
        if util >= 75.0:
            near_full.append(
                {
                    "id": s.id,
                    "slot_date": str(s.slot_date),
                    "window": f"{s.start_time.strftime('%H:%M')}–{s.end_time.strftime('%H:%M')}",
                    "utilization_percent": util,
                }
            )
    return {"total_slots": len(slots), "near_full_slots": near_full}


def _estimate_waiting_time(db: Session) -> Dict[str, Any]:
    active_count = db.query(Order.id).filter(Order.status.in_(["PENDING", "CONFIRMED", "PREPARING"])).count()
    return {"active_queue": active_count, "estimated_wait_minutes": min(40, 6 + active_count * 2)}


def _identify_delayed_orders(db: Session, threshold_minutes: Optional[int]) -> Dict[str, Any]:
    threshold = threshold_minutes or int(_setting_float(db, "order_delay_threshold_minutes", 15))
    now = datetime.now(timezone.utc)
    rows = db.query(Order).filter(Order.status.in_(["PENDING", "CONFIRMED", "PREPARING"])).all()
    delayed = []
    for o in rows:
        placed = o.placed_at.replace(tzinfo=timezone.utc) if o.placed_at.tzinfo is None else o.placed_at
        age_min = int((now - placed).total_seconds() // 60)
        if age_min >= threshold:
            delayed.append(
                {
                    "id": o.id,
                    "order_number": o.order_number,
                    "status": o.status,
                    "payment_status": o.payment_status,
                    "age_minutes": age_min,
                }
            )
    return {"threshold_minutes": threshold, "delayed_count": len(delayed), "delayed_orders": delayed}


def _create_admin_notification(
    db: Session,
    title: str,
    message: str,
    severity: str,
    notification_type: str,
) -> Dict[str, Any]:
    admins = db.query(User.id).filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).all()
    for (admin_id,) in admins:
        db.add(
            Notification(
                user_id=admin_id,
                notification_type=notification_type,
                severity=severity,
                title=title,
                message=message,
                related_entity_type="agent",
            )
        )
    db.flush()
    return {"notified_admins": len(admins)}


# ---------------------------------------------------------------------------
# Agent 5 — Food Waste Reduction
# ---------------------------------------------------------------------------
def _get_preparation_records(db: Session, days: int) -> Dict[str, Any]:
    since = date.today() - timedelta(days=days)
    rows = db.query(FoodPreparation).options(joinedload(FoodPreparation.food_item)).filter(FoodPreparation.batch_date >= since).all()
    return {
        "count": len(rows),
        "records": [
            {
                "id": r.id,
                "food_item": r.food_item.name if r.food_item else str(r.food_item_id),
                "date": str(r.batch_date),
                "planned": r.planned_quantity,
                "actual": r.actual_quantity,
                "remaining": r.remaining_quantity,
            }
            for r in rows
        ],
    }


def _get_sales_records(db: Session, days: int) -> Dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.query(Order).filter(Order.placed_at >= since, Order.status != "CANCELLED").all()
    total = sum((o.total_amount for o in rows), Decimal("0.00"))
    return {"days": days, "order_count": len(rows), "total_sales": float(total)}


def _calculate_food_remaining(db: Session) -> Dict[str, Any]:
    batches = db.query(FoodPreparation).filter(FoodPreparation.remaining_quantity > 0).all()
    total_rem = sum(b.remaining_quantity for b in batches)
    return {"batches_with_remaining": len(batches), "total_remaining_portions": total_rem}


def _analyse_food_wastage(db: Session, days: int) -> Dict[str, Any]:
    since = date.today() - timedelta(days=days)
    rows = db.query(FoodWastage).filter(FoodWastage.is_voided.is_(False), FoodWastage.logged_date >= since).all()
    total_loss = sum((r.estimated_cost_loss for r in rows), Decimal("0.00"))
    total_qty = sum((r.quantity for r in rows), Decimal("0.000"))
    by_reason: dict[str, float] = {}
    for r in rows:
        by_reason[r.reason] = round(by_reason.get(r.reason, 0.0) + float(r.estimated_cost_loss), 2)
    return {
        "days": days,
        "entries": len(rows),
        "total_loss": float(total_loss),
        "total_quantity": float(total_qty),
        "by_reason": by_reason,
    }


def _identify_high_wastage_items(db: Session, days: int) -> Dict[str, Any]:
    since = date.today() - timedelta(days=days)
    rows = (
        db.query(FoodItem.name, func.sum(FoodWastage.estimated_cost_loss).label("loss"), func.sum(FoodWastage.quantity).label("qty"))
        .join(FoodWastage, FoodWastage.food_item_id == FoodItem.id)
        .filter(FoodWastage.is_voided.is_(False), FoodWastage.logged_date >= since)
        .group_by(FoodItem.id)
        .order_by(func.sum(FoodWastage.estimated_cost_loss).desc())
        .limit(5)
        .all()
    )
    return {
        "high_wastage_items": [
            {"name": r.name, "total_loss": float(r.loss or 0), "total_quantity": float(r.qty or 0)} for r in rows
        ]
    }


def _recommend_demand_adjustment(db: Session, days: int) -> Dict[str, Any]:
    high = _identify_high_wastage_items(db, days)["high_wastage_items"]
    suggestions = []
    for item in high:
        suggestions.append(
            {
                "item": item["name"],
                "waste_loss": item["total_loss"],
                "suggestion": f"Consider lowering batch buffer by 10–15% for {item['name']} during off-peak windows.",
            }
        )
    return {"suggestions": suggestions}


# ---------------------------------------------------------------------------
# Agent 6 — Customer AI Tools (row-level isolated)
# ---------------------------------------------------------------------------
def _get_menu(db: Session, category_slug: Optional[str], max_price: Optional[float], dietary_type: Optional[str], limit: int) -> Dict[str, Any]:
    q = (
        db.query(FoodItem)
        .join(FoodCategory, FoodItem.category_id == FoodCategory.id)
        .filter(FoodItem.is_active.is_(True), FoodItem.is_available.is_(True))
    )
    if category_slug:
        q = q.filter(FoodCategory.slug == category_slug.lower())
    if max_price is not None:
        q = q.filter(FoodItem.price <= max_price)
    if dietary_type:
        q = q.filter(FoodItem.dietary_type == dietary_type.upper())
    rows = q.order_by(FoodItem.avg_rating.desc()).limit(limit).all()
    return {"count": len(rows), "items": [{"id": r.id, "name": r.name, "price": float(r.price)} for r in rows]}


def _get_order_status(db: Session, user_id: int, limit: int) -> Dict[str, Any]:
    rows = db.query(Order).filter(Order.user_id == user_id).order_by(Order.placed_at.desc()).limit(limit).all()
    return {"orders": [{"order_number": r.order_number, "status": r.status, "total": float(r.total_amount)} for r in rows]}


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()
    admin_only = {"ADMIN", "SYSTEM_AGENT"}
    all_roles = {"STUDENT", "ADMIN", "SYSTEM_AGENT"}

    # Agent 1
    reg.register(ToolDefinition("predict_food_demand", "Demand Prediction", "Forecast item demand using baseline, moving average, and Scikit-learn regression.", DemandInput, "Predictions + honest MAE/RMSE", ToolSafetyLevel.ADVISORY_WRITE, admin_only, 10.0, _predict_food_demand))
    reg.register(ToolDefinition("evaluate_predictions", "Demand Prediction", "Compare stored forecasts against actual order totals.", EmptyInput, "Evaluation MAE/RMSE", ToolSafetyLevel.ADVISORY_WRITE, admin_only, 10.0, _evaluate_predictions))

    # Agent 2
    reg.register(ToolDefinition("get_inventory", "Inventory Intelligence", "List all active kitchen ingredients and thresholds.", EmptyInput, "Ingredient inventory list", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_inventory))
    reg.register(ToolDefinition("get_recipe_requirements", "Inventory Intelligence", "Calculate ingredient requirements for planned servings.", RecipeReqInput, "Ingredient requirements & shortfalls", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_recipe_requirements))
    reg.register(ToolDefinition("check_inventory", "Inventory Intelligence", "Detect critical, low-stock, and near-expiry ingredients.", EmptyInput, "Stock status buckets", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _check_inventory))
    reg.register(ToolDefinition("calculate_stock_sufficiency", "Inventory Intelligence", "Evaluate whether current inventory satisfies reorder minimums.", EmptyInput, "Sufficiency flag & shortages", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _calculate_stock_sufficiency))
    reg.register(ToolDefinition("generate_restock_alert", "Inventory Intelligence", "Stage approval-gated restock recommendations and notify admins.", RestockAlertInput, "Count of staged restock proposals", ToolSafetyLevel.APPROVAL_REQUIRED, admin_only, 8.0, _generate_restock_alert))

    # Agent 3
    reg.register(ToolDefinition("predict_demand", "Food Preparation", "Alias predicting upcoming demand for preparation planning.", DemandInput, "Forecasted quantities", ToolSafetyLevel.ADVISORY_WRITE, admin_only, 10.0, _predict_food_demand))
    reg.register(ToolDefinition("get_current_orders", "Food Preparation", "Count active orders grouped by food item.", EmptyInput, "Active item quantities", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_current_orders))
    reg.register(ToolDefinition("calculate_preparation_quantity", "Food Preparation", "Compute non-negative prep qty = predicted + buffer - usable.", PrepCalcInput, "Recommended integer batch qty", ToolSafetyLevel.READ_ONLY, admin_only, 3.0, _calculate_preparation_quantity))
    reg.register(ToolDefinition("generate_preparation_plan", "Food Preparation", "Build meal-window prep plan and stage approval requests.", PrepPlanInput, "Prep plan & staged approvals", ToolSafetyLevel.APPROVAL_REQUIRED, admin_only, 10.0, _generate_preparation_plan))
    reg.register(ToolDefinition("submit_preparation_approval", "Food Preparation", "Submit a single preparation batch recommendation for admin approval.", SubmitPrepApprovalInput, "Staged approval ID", ToolSafetyLevel.APPROVAL_REQUIRED, admin_only, 5.0, _submit_preparation_approval))

    # Agent 4
    reg.register(ToolDefinition("get_pending_orders", "Order Management", "List pending, confirmed, and preparing orders.", EmptyInput, "Active orders list", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_pending_orders))
    reg.register(ToolDefinition("check_pickup_slot_capacity", "Order Management", "Flag pickup slots >= 75% capacity.", EmptyInput, "Near-full pickup slots", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _check_pickup_slot_capacity))
    reg.register(ToolDefinition("estimate_waiting_time", "Order Management", "Estimate current kitchen wait time from active queue.", EmptyInput, "Estimated wait minutes", ToolSafetyLevel.READ_ONLY, all_roles, 3.0, _estimate_waiting_time))
    reg.register(ToolDefinition("identify_delayed_orders", "Order Management", "Identify active orders exceeding delay SLA threshold.", DelayInput, "Delayed orders list", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _identify_delayed_orders))
    reg.register(ToolDefinition("create_admin_notification", "Order Management", "Send alert notification to active administrators.", AdminNotifyInput, "Notified admin count", ToolSafetyLevel.ADVISORY_WRITE, admin_only, 5.0, _create_admin_notification))

    # Agent 5
    reg.register(ToolDefinition("get_preparation_records", "Food Waste Reduction", "Fetch recent preparation batch records.", DateRangeInput, "Prep batch records", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_preparation_records))
    reg.register(ToolDefinition("get_sales_records", "Food Waste Reduction", "Summarize recent non-cancelled sales totals.", DateRangeInput, "Sales summary", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _get_sales_records))
    reg.register(ToolDefinition("calculate_food_remaining", "Food Waste Reduction", "Sum unsold remaining portions across prep batches.", EmptyInput, "Remaining portion total", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _calculate_food_remaining))
    reg.register(ToolDefinition("analyse_food_wastage", "Food Waste Reduction", "Aggregate wastage losses & reasons over lookback window.", DateRangeInput, "Wastage breakdown", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _analyse_food_wastage))
    reg.register(ToolDefinition("identify_high_wastage_items", "Food Waste Reduction", "Rank food items generating highest wastage cost loss.", DateRangeInput, "Top wasted dishes", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _identify_high_wastage_items))
    reg.register(ToolDefinition("recommend_demand_adjustment", "Food Waste Reduction", "Generate non-destructive batch reduction suggestions.", DateRangeInput, "Reduction suggestions", ToolSafetyLevel.READ_ONLY, admin_only, 5.0, _recommend_demand_adjustment))

    # Agent 6
    reg.register(ToolDefinition("get_menu", "Customer AI Assistant", "Retrieve live available menu items.", MenuLookupInput, "Available menu list", ToolSafetyLevel.READ_ONLY, all_roles, 5.0, _get_menu))
    reg.register(ToolDefinition("get_order_status", "Customer AI Assistant", "Retrieve caller's own order status.", UserScopedInput, "Caller order statuses", ToolSafetyLevel.READ_ONLY, all_roles, 5.0, _get_order_status))
    reg.register(ToolDefinition("get_order_history", "Customer AI Assistant", "Retrieve caller's own order history.", UserScopedInput, "Caller order history", ToolSafetyLevel.READ_ONLY, all_roles, 5.0, _get_order_status))

    return reg


GLOBAL_TOOL_REGISTRY = build_default_registry()
