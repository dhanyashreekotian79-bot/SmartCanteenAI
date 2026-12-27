"""Complete Phase 6 Canteen Administrator Portal API Router (ADMIN only)."""

from datetime import date, timedelta
from pathlib import Path
import shutil
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_admin
from app.core.exceptions import BusinessRuleError
from app.models.operations import Feedback, GeneralFeedback
from app.models.user import User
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
    RecipeCalcRequest,
    RecipeDetailResponse,
    RecipeUpdateRequest,
    RestockSuggestionResponse,
    SettingItemResponse,
    SettingsBulkUpdateRequest,
    SupplierCreateRequest,
    WastageCreateRequest,
    WastageRecordView,
    WastageSummaryResponse,
)
from app.schemas.catalog import FoodItemDetailResponse, SupplierResponse
from app.schemas.common import MessageResponse
from app.schemas.student import (
    AdminFeedbackItem,
    AdminFeedbackSummaryResponse,
    OrderResponse,
    PickupSlotResponse,
)
from app.services.admin_service import AdminService
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/admin", tags=["Admin Operations"])

UPLOADS_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


@router.get("/dashboard", response_model=AdminDashboardResponse, summary="Live operational KPI dashboard")
def admin_dashboard(
    target_date: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    return AdminService(db).get_dashboard(target_date=target_date)


# --- Menu CRUD & Image Upload ---
@router.patch("/food-items/{food_id}", response_model=FoodItemDetailResponse)
def update_food_item(
    food_id: int,
    payload: AdminFoodUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FoodItemDetailResponse:
    AdminService(db).update_food_item(food_id, payload, admin)
    return CatalogService(db).get_food_item(food_id)


@router.patch("/food-items/{food_id}/availability", response_model=FoodItemDetailResponse)
def update_food_availability(
    food_id: int,
    payload: AdminFoodAvailabilityRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FoodItemDetailResponse:
    AdminService(db).set_food_availability(food_id, payload, admin)
    return CatalogService(db).get_food_item(food_id)


@router.delete("/food-items/{food_id}", response_model=MessageResponse)
def deactivate_food_item(
    food_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    AdminService(db).deactivate_food_item(food_id, admin)
    return MessageResponse(message="Food item deactivated.")


@router.post("/food-items/{food_id}/image", response_model=FoodItemDetailResponse)
def upload_food_image(
    food_id: int,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> FoodItemDetailResponse:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise BusinessRuleError("Only JPG, PNG, and WEBP image uploads are permitted.", code="INVALID_IMAGE_TYPE")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    saved_name = f"food-{food_id}-{uuid4().hex[:8]}{ext}"
    dest = UPLOADS_DIR / saved_name
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    image_url = f"{settings.api_v1_prefix}/uploads/{saved_name}"
    AdminService(db).update_food_item(food_id, AdminFoodUpdateRequest(image_url=image_url), admin)
    return CatalogService(db).get_food_item(food_id)


# --- Orders & Pickup Slots ---
@router.get("/orders", response_model=List[OrderResponse])
def admin_list_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    slot_id: Optional[int] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[OrderResponse]:
    return AdminService(db).list_orders(status=status_filter, search=search, slot_id=slot_id)


@router.post("/pickup-slots", response_model=PickupSlotResponse, status_code=status.HTTP_201_CREATED)
def admin_create_slot(
    payload: PickupSlotCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PickupSlotResponse:
    return AdminService(db).create_pickup_slot(payload, admin)


@router.patch("/pickup-slots/{slot_id}", response_model=PickupSlotResponse)
def admin_update_slot(
    slot_id: int,
    payload: PickupSlotUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PickupSlotResponse:
    return AdminService(db).update_pickup_slot(slot_id, payload, admin)


# --- Inventory & Suppliers ---
@router.post("/suppliers", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def admin_create_supplier(
    payload: SupplierCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SupplierResponse:
    return SupplierResponse.model_validate(AdminService(db).create_supplier(payload, admin))


@router.get("/ingredients/detailed", response_model=List[IngredientDetailResponse])
def admin_list_ingredients_detailed(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[IngredientDetailResponse]:
    return AdminService(db).list_ingredients_detailed()


@router.get("/ingredients/restock-suggestions", response_model=List[RestockSuggestionResponse])
def admin_restock_suggestions(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[RestockSuggestionResponse]:
    return AdminService(db).get_restock_suggestions()


@router.post("/ingredients", response_model=IngredientDetailResponse, status_code=status.HTTP_201_CREATED)
def admin_create_ingredient(
    payload: IngredientCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngredientDetailResponse:
    return AdminService(db).create_ingredient(payload, admin)


@router.patch("/ingredients/{ing_id}", response_model=IngredientDetailResponse)
def admin_update_ingredient(
    ing_id: int,
    payload: IngredientUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngredientDetailResponse:
    return AdminService(db).update_ingredient(ing_id, payload, admin)


@router.post("/ingredients/{ing_id}/adjust", response_model=IngredientDetailResponse)
def admin_adjust_inventory(
    ing_id: int,
    payload: InventoryAdjustRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngredientDetailResponse:
    return AdminService(db).adjust_inventory(ing_id, payload, admin)


@router.get("/ingredients/{ing_id}/transactions", response_model=List[InventoryTransactionResponse])
def admin_ingredient_transactions(
    ing_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[InventoryTransactionResponse]:
    return AdminService(db).get_ingredient_transactions(ing_id)


# --- Recipes (BOM) ---
@router.get("/recipes/{food_item_id}", response_model=RecipeDetailResponse)
def admin_get_recipe(
    food_item_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RecipeDetailResponse:
    return AdminService(db).get_recipe(food_item_id)


@router.put("/recipes/{food_item_id}", response_model=RecipeDetailResponse)
def admin_replace_recipe(
    food_item_id: int,
    payload: RecipeUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RecipeDetailResponse:
    return AdminService(db).replace_recipe(food_item_id, payload, admin)


@router.post("/recipes/{food_item_id}/calculate", response_model=List[RecipeCalcLine])
def admin_calculate_recipe(
    food_item_id: int,
    payload: RecipeCalcRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[RecipeCalcLine]:
    return AdminService(db).calculate_recipe_requirements(food_item_id, payload.planned_quantity)


# --- Preparation ---
@router.get("/preparation", response_model=List[PreparationItemView])
def admin_list_preparations(
    batch_date: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[PreparationItemView]:
    return AdminService(db).list_preparations(batch_date=batch_date)


@router.post("/preparation", response_model=PreparationItemView, status_code=status.HTTP_201_CREATED)
def admin_create_preparation(
    payload: PreparationCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PreparationItemView:
    return AdminService(db).create_preparation(payload, admin)


@router.patch("/preparation/{batch_id}", response_model=PreparationItemView)
def admin_update_preparation(
    batch_id: int,
    payload: PreparationUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PreparationItemView:
    return AdminService(db).update_preparation(batch_id, payload, admin)


# --- Wastage ---
@router.get("/wastage", response_model=WastageSummaryResponse)
def admin_wastage_summary(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> WastageSummaryResponse:
    return AdminService(db).get_wastage_summary(date_from=date_from, date_to=date_to)


@router.post("/wastage", response_model=WastageRecordView, status_code=status.HTTP_201_CREATED)
def admin_log_wastage(
    payload: WastageCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> WastageRecordView:
    return AdminService(db).log_wastage(payload, admin)


# --- Reports & CSV Export ---
@router.get("/reports")
def admin_get_report(
    report_type: str = Query(default="sales"),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    d_to = date_to or date.today()
    d_from = date_from or (d_to - timedelta(days=29))
    return AdminService(db).get_report(report_type, d_from, d_to)


@router.get("/reports/export", response_class=PlainTextResponse)
def admin_export_report(
    report_type: str = Query(default="sales"),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    d_to = date_to or date.today()
    d_from = date_from or (d_to - timedelta(days=29))
    csv_text = AdminService(db).export_report_csv(report_type, d_from, d_to)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="smartcanteen-{report_type}.csv"'},
    )


# --- Settings & Audit Logs ---
@router.get("/settings", response_model=List[SettingItemResponse])
def admin_list_settings(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[SettingItemResponse]:
    return AdminService(db).list_settings()


@router.patch("/settings", response_model=List[SettingItemResponse])
def admin_update_settings(
    payload: SettingsBulkUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[SettingItemResponse]:
    return AdminService(db).update_settings(payload.updates, admin)


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def admin_list_audit_logs(
    limit: int = Query(default=80, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[AuditLogResponse]:
    return AdminService(db).list_audit_logs(limit=limit)


# --- Student Feedback (General + Order Feedback) ---
@router.get("/feedback", response_model=AdminFeedbackSummaryResponse, summary="List all student feedback")
def admin_list_feedback(
    limit: int = Query(default=40, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminFeedbackSummaryResponse:
    general_rows = (
        db.query(GeneralFeedback)
        .options(joinedload(GeneralFeedback.user))
        .order_by(GeneralFeedback.created_at.desc(), GeneralFeedback.id.desc())
        .all()
    )
    order_rows = (
        db.query(Feedback)
        .options(joinedload(Feedback.user), joinedload(Feedback.order))
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .all()
    )

    items: List[AdminFeedbackItem] = []
    for g in general_rows:
        items.append(
            AdminFeedbackItem(
                id=f"gen-{g.id}",
                source="DASHBOARD",
                student_name=g.user.full_name if g.user else "Student",
                student_email=g.user.email if g.user else "",
                category=g.category,
                rating=g.rating,
                comment=g.comment,
                order_number=None,
                created_at=g.created_at,
            )
        )
    for o in order_rows:
        items.append(
            AdminFeedbackItem(
                id=f"ord-{o.id}",
                source="ORDER",
                student_name=o.user.full_name if o.user else "Student",
                student_email=o.user.email if o.user else "",
                category="ORDER",
                rating=o.rating,
                comment=o.comment,
                order_number=o.order.order_number if o.order else None,
                created_at=o.created_at,
            )
        )

    items.sort(key=lambda x: x.created_at, reverse=True)
    total = len(items)
    avg = round(sum(i.rating for i in items) / total, 2) if total > 0 else 0.0
    return AdminFeedbackSummaryResponse(total_count=total, avg_rating=avg, items=items[:limit])
