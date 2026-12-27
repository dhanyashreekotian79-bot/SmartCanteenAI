"""Authentication and user profile endpoints."""

from typing import Tuple

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_token_and_payload
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    return AuthService(db).register_student(payload)


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Authenticate user and issue JWT access token",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    return AuthService(db).login(payload)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke current JWT token server-side",
)
def logout(
    token_data: Tuple[str, dict] = Depends(get_token_and_payload),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    _token, jwt_payload = token_data
    AuthService(db).logout(
        jti=jwt_payload["jti"],
        exp_timestamp=jwt_payload.get("exp"),
        user=current_user,
    )
    return MessageResponse(message="Logged out successfully. Your token has been invalidated.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Retrieve authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update authenticated user's permitted profile fields",
)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return AuthService(db).update_profile(current_user, payload)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request password reset guidance (email delivery not configured in local dev)",
)
def forgot_password(_payload: ForgotPasswordRequest) -> ForgotPasswordResponse:
    """Return consistent, non-enumerating guidance without leaking whether an account exists."""
    return ForgotPasswordResponse(
        reset_configured=False,
        message=(
            "Self-service email password reset is not configured in this local environment. "
            "If an account exists for that email, please contact the Canteen Administrator "
            "to reset your credentials securely."
        ),
    )
