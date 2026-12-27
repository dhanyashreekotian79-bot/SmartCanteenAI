"""Protected administrator verification and foundation inspection endpoints."""

import math
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_admin
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import AdminOverviewSummary, UserResponse
from app.schemas.catalog import IngredientResponse, SupplierResponse
from app.schemas.common import PaginatedResponse
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/admin", tags=["Admin Foundation"])


@router.get(
    "/overview",
    response_model=AdminOverviewSummary,
    summary="Database-backed foundation summary (ADMIN only)",
)
def get_admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminOverviewSummary:
    user_repo = UserRepository(db)
    cat_counts = CatalogRepository(db).get_counts()
    return AdminOverviewSummary(
        total_users=user_repo.count_by_role(),
        total_students=user_repo.count_by_role(UserRole.STUDENT.value),
        total_admins=user_repo.count_by_role(UserRole.ADMIN.value),
        database_engine="sqlite" if settings.is_sqlite else "other",
        **cat_counts,
    )


@router.get(
    "/users",
    response_model=PaginatedResponse[UserResponse],
    summary="List registered users (ADMIN only)",
)
def list_users(
    role: Optional[str] = Query(default=None, pattern="^(STUDENT|ADMIN)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserResponse]:
    skip = (page - 1) * page_size
    users, total = UserRepository(db).list_users(skip=skip, limit=page_size, role=role)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    return PaginatedResponse[UserResponse](
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/ingredients",
    response_model=List[IngredientResponse],
    summary="List kitchen ingredients (ADMIN only)",
)
def list_ingredients(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[IngredientResponse]:
    return CatalogService(db).list_ingredients()


@router.get(
    "/suppliers",
    response_model=List[SupplierResponse],
    summary="List ingredient suppliers (ADMIN only)",
)
def list_suppliers(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[SupplierResponse]:
    return CatalogService(db).list_suppliers()
