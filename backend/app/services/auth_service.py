"""Authentication, registration, logout/revocation, and profile business logic."""

from datetime import datetime, timezone
import json
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import db_transaction
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, hash_password, utc_now, verify_password
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import AuthTokenResponse, LoginRequest, RegisterRequest, UpdateProfileRequest, UserResponse


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def _build_token_response(self, user: User, expires_minutes: Optional[int] = None) -> AuthTokenResponse:
        ttl_minutes = expires_minutes if expires_minutes is not None else settings.jwt_access_token_expire_minutes
        token, _jti, _exp = create_access_token(
            subject=str(user.id),
            role=user.role,
            expires_minutes=ttl_minutes,
        )
        return AuthTokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_seconds=ttl_minutes * 60,
            user=UserResponse.model_validate(user),
        )

    def register_student(self, payload: RegisterRequest) -> AuthTokenResponse:
        """Publicly register a STUDENT account (never permits ADMIN role elevation)."""
        if self.repo.get_by_email(payload.email) is not None:
            raise ConflictError("An account with this email already exists.", code="EMAIL_EXISTS")

        if payload.student_code and self.repo.get_by_student_code(payload.student_code) is not None:
            raise ConflictError("This student code is already registered.", code="STUDENT_CODE_EXISTS")

        with db_transaction(self.db):
            user = User(
                full_name=payload.full_name,
                email=payload.email,
                password_hash=hash_password(payload.password),
                role=UserRole.STUDENT.value,  # Always enforced server-side
                phone=payload.phone.strip() if payload.phone else None,
                student_code=payload.student_code.strip() if payload.student_code else None,
                dietary_preference=payload.dietary_preference.upper() if payload.dietary_preference else None,
                is_active=True,
                is_demo=False,
                last_login_at=utc_now(),
            )
            self.repo.create(user)
            self.repo.add_audit_log(
                actor_user_id=user.id,
                actor_role=user.role,
                action="USER_REGISTERED",
                entity_type="users",
                entity_id=str(user.id),
                details_json=json.dumps({"email": user.email}),
            )

        self.db.refresh(user)
        return self._build_token_response(user)

    def login(self, payload: LoginRequest) -> AuthTokenResponse:
        """Authenticate user with bcrypt hash verification and issue JWT."""
        user = self.repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")

        if not user.is_active:
            raise ForbiddenError("Your account has been deactivated. Contact the administrator.", code="ACCOUNT_INACTIVE")

        with db_transaction(self.db):
            user.last_login_at = utc_now()
            self.repo.add_audit_log(
                actor_user_id=user.id,
                actor_role=user.role,
                action="USER_LOGIN",
                entity_type="users",
                entity_id=str(user.id),
            )

        self.db.refresh(user)
        ttl_minutes = 60 * 24 if payload.remember_me else settings.jwt_access_token_expire_minutes
        return self._build_token_response(user, expires_minutes=ttl_minutes)

    def logout(self, *, jti: str, exp_timestamp: Optional[int], user: User) -> None:
        """Invalidate the current JWT server-side via revoked_tokens blacklist."""
        expires_at = (
            datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
            if exp_timestamp is not None
            else utc_now()
        )
        with db_transaction(self.db):
            if not self.repo.is_token_revoked(jti):
                self.repo.revoke_token(jti=jti, user_id=user.id, expires_at=expires_at)
            self.repo.add_audit_log(
                actor_user_id=user.id,
                actor_role=user.role,
                action="USER_LOGOUT",
                entity_type="users",
                entity_id=str(user.id),
                details_json=json.dumps({"jti": jti}),
            )

    def update_profile(self, user: User, payload: UpdateProfileRequest) -> UserResponse:
        """Update permitted self-profile fields only."""
        with db_transaction(self.db):
            if payload.full_name is not None:
                user.full_name = payload.full_name.strip()
            if payload.phone is not None:
                user.phone = payload.phone.strip() or None
            if payload.dietary_preference is not None:
                user.dietary_preference = payload.dietary_preference.strip().upper() or None
            self.repo.add_audit_log(
                actor_user_id=user.id,
                actor_role=user.role,
                action="PROFILE_UPDATED",
                entity_type="users",
                entity_id=str(user.id),
            )

        self.db.refresh(user)
        return UserResponse.model_validate(user)
