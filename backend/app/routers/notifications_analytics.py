"""Phase 9 Notifications (Announcements + Admin Operational Alert Sync) & Full Analytics Router."""

from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import db_transaction, get_db
from app.core.deps import require_admin
from app.models.agent import AgentApprovalRequest, AgentLog, DemandPrediction, SystemSetting
from app.models.catalog import FoodItem, Ingredient, InventoryTransaction
from app.models.enums import NotificationSeverity, UserRole
from app.models.operations import FoodPreparation, FoodWastage, Notification, Order, OrderItem
from app.models.user import AuditLog, User

router = APIRouter(prefix="/admin", tags=["Notifications & Analytics"])


class AnnouncementRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    message: str = Field(..., min_length=5, max_length=1000)
    severity: str = Field(default="INFO", pattern="^(INFO|WARNING|SUCCESS|CRITICAL)$")


def _setting_float(db: Session, key: str, default: float) -> float:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    try:
        return float(row.value) if row else default
    except Exception:
        return default


def _emit_unique_admin_alert(
    db: Session,
    admin_ids: List[int],
    *,
    notification_type: str,
    severity: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
) -> int:
    today_start = datetime.combine(date.today(), datetime.min.time(), tzinfo=timezone.utc)
    created = 0
    for aid in admin_ids:
        exists = (
            db.query(Notification.id)
            .filter(
                Notification.user_id == aid,
                Notification.notification_type == notification_type,
                Notification.title == title,
                Notification.created_at >= today_start,
            )
            .first()
        )
        if exists is None:
            db.add(
                Notification(
                    user_id=aid,
                    notification_type=notification_type,
                    severity=severity,
                    title=title,
                    message=message,
                    related_entity_type=entity_type,
                    is_read=False,
                )
            )
            created += 1
    return created


@router.post("/notifications/announce", summary="Broadcast a canteen announcement to all active students")
def broadcast_announcement(
    payload: AnnouncementRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    students = db.query(User.id).filter(User.role == UserRole.STUDENT.value, User.is_active.is_(True)).all()
    with db_transaction(db):
        for (sid,) in students:
            db.add(
                Notification(
                    user_id=sid,
                    notification_type="ANNOUNCEMENT",
                    severity=payload.severity,
                    title=payload.title.strip(),
                    message=payload.message.strip(),
                    related_entity_type="announcement",
                    is_read=False,
                )
            )
        db.add(
            AuditLog(
                actor_user_id=admin.id,
                actor_role=admin.role,
                action="ANNOUNCEMENT_BROADCAST",
                entity_type="notifications",
                details_json=f'{{"recipients": {len(students)}, "title": "{payload.title.strip()[:60]}"}}',
            )
        )
    return {"recipients": len(students), "title": payload.title.strip()}


@router.post("/notifications/sync-alerts", summary="Idempotently scan live DB and emit admin operational alerts")
def sync_admin_alerts(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    admin_ids = [r[0] for r in db.query(User.id).filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).all()]
    today = date.today()
    expiry_days = int(_setting_float(db, "expiry_alert_days", 3))
    delay_min = int(_setting_float(db, "order_delay_threshold_minutes", 15))
    waste_threshold = _setting_float(db, "daily_wastage_alert_amount", 500.0)
    created_total = 0

    with db_transaction(db):
        # 1. Low stock & 2. Ingredient expiry warnings
        for ing in db.query(Ingredient).filter(Ingredient.is_active.is_(True)).all():
            if ing.current_stock <= ing.reorder_level:
                sev = NotificationSeverity.CRITICAL.value if ing.current_stock <= ing.reorder_level * Decimal("0.6") else NotificationSeverity.WARNING.value
                created_total += _emit_unique_admin_alert(
                    db, admin_ids,
                    notification_type="LOW_STOCK",
                    severity=sev,
                    title=f"Low stock: {ing.name}",
                    message=f"{ing.current_stock} {ing.unit} remaining (min: {ing.reorder_level} {ing.unit}).",
                    entity_type="ingredients",
                )
            if ing.expiry_date and (ing.expiry_date - today).days <= expiry_days:
                created_total += _emit_unique_admin_alert(
                    db, admin_ids,
                    notification_type="EXPIRY_ALERT",
                    severity=NotificationSeverity.WARNING.value,
                    title=f"Expiring soon: {ing.name}",
                    message=f"Batch expires on {ing.expiry_date}. Prioritize menu usage.",
                    entity_type="ingredients",
                )

        # 3. Delayed orders
        now = datetime.now(timezone.utc)
        delayed_count = 0
        for o in db.query(Order).filter(Order.status.in_(["PENDING", "CONFIRMED", "PREPARING"])).all():
            placed = o.placed_at.replace(tzinfo=timezone.utc) if o.placed_at.tzinfo is None else o.placed_at
            if (now - placed).total_seconds() / 60 >= delay_min:
                delayed_count += 1
        if delayed_count > 0:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="ORDER_DELAY",
                severity=NotificationSeverity.WARNING.value,
                title=f"{delayed_count} delayed order(s) active",
                message=f"Active orders have exceeded the {delay_min}-minute SLA threshold.",
                entity_type="orders",
            )

        # 4. High wastage
        daily_waste = float(
            db.query(func.coalesce(func.sum(FoodWastage.estimated_cost_loss), 0))
            .filter(FoodWastage.is_voided.is_(False), FoodWastage.logged_date == today)
            .scalar()
            or 0
        )
        if daily_waste >= waste_threshold:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="WASTAGE_ALERT",
                severity=NotificationSeverity.CRITICAL.value,
                title=f"High wastage alert (₹{daily_waste:.2f})",
                message=f"Today's wastage exceeds configured threshold ₹{waste_threshold:.2f}.",
                entity_type="food_wastage",
            )

        # 5. Preparation shortages
        short_preps = (
            db.query(FoodPreparation)
            .filter(
                FoodPreparation.status == "COMPLETED",
                FoodPreparation.actual_quantity.isnot(None),
                FoodPreparation.actual_quantity < FoodPreparation.planned_quantity,
            )
            .count()
        )
        if short_preps > 0:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="PREP_SHORTAGE",
                severity=NotificationSeverity.WARNING.value,
                title=f"{short_preps} preparation batch shortage(s)",
                message="Completed preparation yielded fewer portions than planned.",
                entity_type="food_preparation",
            )

        # 6. AI prediction alerts
        high_preds = (
            db.query(DemandPrediction)
            .filter(DemandPrediction.forecast_date >= today, DemandPrediction.predicted_quantity >= 15)
            .count()
        )
        if high_preds > 0:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="AI_PREDICTION",
                severity=NotificationSeverity.INFO.value,
                title=f"{high_preds} high-demand AI forecast(s)",
                message="Review upcoming demand spikes in the AI Control Center.",
                entity_type="demand_predictions",
            )

        # 7. Pending approvals
        pending_apr = db.query(AgentApprovalRequest).filter(AgentApprovalRequest.status == "PENDING_APPROVAL").count()
        if pending_apr > 0:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="AI_APPROVAL",
                severity=NotificationSeverity.WARNING.value,
                title=f"{pending_apr} pending AI approval(s)",
                message="Consequential recommendations await administrator authorization.",
                entity_type="agent_approval_requests",
            )

        # 8. Agent execution failures
        failed_runs = db.query(AgentLog).filter(AgentLog.status == "FAILED").count()
        if failed_runs > 0:
            created_total += _emit_unique_admin_alert(
                db, admin_ids,
                notification_type="AGENT_FAILURE",
                severity=NotificationSeverity.CRITICAL.value,
                title=f"{failed_runs} failed AI agent run(s)",
                message="Inspect Audit & Retry inside the AI Control Center.",
                entity_type="agent_logs",
            )

    return {"created_alerts": created_total}


@router.get("/analytics/full", summary="Complete database-backed Phase 9 analytics payload")
def get_full_analytics(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    d_to = date_to or date.today()
    d_from = date_from or (d_to - timedelta(days=29))
    start_dt = datetime.combine(d_from, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(d_to + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

    orders = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.placed_at >= start_dt, Order.placed_at < end_dt)
        .all()
    )
    valid = [o for o in orders if o.status != "CANCELLED"]

    # 1. Daily sales & order volume
    daily_map: dict[str, dict[str, Any]] = {}
    for o in valid:
        k = o.placed_at.strftime("%Y-%m-%d")
        b = daily_map.setdefault(k, {"label": k, "sales": 0.0, "orders": 0})
        b["sales"] = round(b["sales"] + float(o.total_amount), 2)
        b["orders"] += 1
    daily_sales = sorted(daily_map.values(), key=lambda x: x["label"])

    # 2. Weekly sales
    weekly_map: dict[str, dict[str, Any]] = {}
    for o in valid:
        iso = o.placed_at.isocalendar()
        k = f"{iso.year}-W{iso.week:02d}"
        b = weekly_map.setdefault(k, {"label": k, "sales": 0.0, "orders": 0})
        b["sales"] = round(b["sales"] + float(o.total_amount), 2)
        b["orders"] += 1
    weekly_sales = sorted(weekly_map.values(), key=lambda x: x["label"])

    # 3. Monthly sales
    monthly_map: dict[str, dict[str, Any]] = {}
    for o in valid:
        k = o.placed_at.strftime("%Y-%m")
        b = monthly_map.setdefault(k, {"label": k, "sales": 0.0, "orders": 0})
        b["sales"] = round(b["sales"] + float(o.total_amount), 2)
        b["orders"] += 1
    monthly_sales = sorted(monthly_map.values(), key=lambda x: x["label"])

    # 4. Peak ordering hours
    hour_buckets: dict[int, int] = defaultdict(int)
    for o in valid:
        hour_buckets[o.placed_at.hour] += 1
    peak_hours = [{"label": f"{h:02d}:00", "orders": hour_buckets[h]} for h in sorted(hour_buckets)]

    # 5 & 6. Popular & Least Popular Food
    item_sales: dict[str, dict[str, Any]] = {}
    for f in db.query(FoodItem).filter(FoodItem.is_active.is_(True)).all():
        item_sales[f.name] = {"name": f.name, "units": 0, "revenue": 0.0}
    for o in valid:
        for i in o.items:
            b = item_sales.setdefault(i.item_name_snapshot, {"name": i.item_name_snapshot, "units": 0, "revenue": 0.0})
            b["units"] += i.quantity
            b["revenue"] = round(b["revenue"] + float(i.line_total), 2)
    popular_food = sorted(item_sales.values(), key=lambda x: (-x["units"], -x["revenue"]))[:8]
    least_popular_food = sorted(item_sales.values(), key=lambda x: (x["units"], x["revenue"]))[:8]

    # 7. Inventory consumption (deductions + wastage)
    cons_map: dict[str, float] = defaultdict(float)
    txs = (
        db.query(InventoryTransaction)
        .options(joinedload(InventoryTransaction.ingredient))
        .filter(
            InventoryTransaction.created_at >= start_dt,
            InventoryTransaction.created_at < end_dt,
            InventoryTransaction.change_type.in_(["ORDER_DEDUCTION", "PREP_DEDUCTION", "WASTAGE", "MANUAL_DEDUCT"]),
        )
        .all()
    )
    for tx in txs:
        name = tx.ingredient.name if tx.ingredient else f"Ing #{tx.ingredient_id}"
        cons_map[name] = round(cons_map[name] + abs(float(tx.quantity_delta)), 3)
    inventory_consumption = sorted(
        [{"ingredient": k, "consumed": v} for k, v in cons_map.items()],
        key=lambda x: -x["consumed"],
    )[:10]

    # 8. Preparation efficiency
    preps = (
        db.query(FoodPreparation)
        .options(joinedload(FoodPreparation.food_item))
        .filter(FoodPreparation.batch_date >= d_from, FoodPreparation.batch_date <= d_to)
        .all()
    )
    preparation_efficiency = [
        {
            "name": p.food_item.name if p.food_item else f"Item #{p.food_item_id}",
            "date": str(p.batch_date),
            "planned": p.planned_quantity,
            "actual": p.actual_quantity if p.actual_quantity is not None else 0,
            "remaining": p.remaining_quantity,
        }
        for p in preps
    ]

    # 9. Food wastage (by reason & trend)
    w_rows = (
        db.query(FoodWastage)
        .filter(FoodWastage.is_voided.is_(False), FoodWastage.logged_date >= d_from, FoodWastage.logged_date <= d_to)
        .all()
    )
    w_reason: dict[str, float] = defaultdict(float)
    w_trend: dict[str, float] = defaultdict(float)
    for w in w_rows:
        w_reason[w.reason.replace("_", " ").title()] += float(w.estimated_cost_loss)
        w_trend[str(w.logged_date)] += float(w.estimated_cost_loss)

    # 10. Demand prediction evaluation (strictly distinguishes predicted vs actual)
    preds = (
        db.query(DemandPrediction)
        .options(joinedload(DemandPrediction.food_item))
        .filter(DemandPrediction.forecast_date >= d_from, DemandPrediction.forecast_date <= d_to)
        .order_by(DemandPrediction.forecast_date.asc())
        .limit(20)
        .all()
    )
    prediction_comparison = [
        {
            "label": (p.food_item.name[:14] if p.food_item else f"#{p.food_item_id}"),
            "date": str(p.forecast_date),
            "predicted": float(p.predicted_quantity),
            "actual": p.actual_quantity,  # None stays null so UI never fakes actuals
            "model": p.model_name,
        }
        for p in preds
    ]

    return {
        "date_from": str(d_from),
        "date_to": str(d_to),
        "has_sales_data": len(valid) > 0,
        "has_prediction_data": len(preds) > 0,
        "summary": {
            "total_orders": len(valid),
            "total_revenue": round(sum(float(o.total_amount) for o in valid), 2),
            "total_wastage_loss": round(sum(float(w.estimated_cost_loss) for w in w_rows), 2),
            "avg_order_value": round(sum(float(o.total_amount) for o in valid) / len(valid), 2) if valid else 0.0,
        },
        "daily_sales": daily_sales,
        "weekly_sales": weekly_sales,
        "monthly_sales": monthly_sales,
        "peak_hours": peak_hours,
        "popular_food": popular_food,
        "least_popular_food": least_popular_food,
        "inventory_consumption": inventory_consumption,
        "preparation_efficiency": preparation_efficiency,
        "wastage_by_reason": [{"reason": k, "loss": round(v, 2)} for k, v in w_reason.items()],
        "wastage_trend": [{"label": k, "loss": round(v, 2)} for k, v in sorted(w_trend.items())],
        "prediction_comparison": prediction_comparison,
    }


@router.get("/analytics/export/preparation", response_class=PlainTextResponse)
def export_preparation_csv(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    d_to = date_to or date.today()
    d_from = date_from or (d_to - timedelta(days=29))
    rows = (
        db.query(FoodPreparation)
        .options(joinedload(FoodPreparation.food_item))
        .filter(FoodPreparation.batch_date >= d_from, FoodPreparation.batch_date <= d_to)
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["batch_date", "food_item", "meal_window", "planned_quantity", "actual_quantity", "remaining_quantity", "status"])
    for p in rows:
        writer.writerow([
            str(p.batch_date),
            p.food_item.name if p.food_item else p.food_item_id,
            p.meal_window,
            p.planned_quantity,
            p.actual_quantity if p.actual_quantity is not None else "",
            p.remaining_quantity,
            p.status,
        ])
    return PlainTextResponse(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smartcanteen-preparation.csv"'},
    )
