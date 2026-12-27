"""FastAPI authentication and role-based authorization dependencies."""

from typing import Callable, Iterable, Tuple

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.models.enums import UserRole
from app.models.user import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_token_and_payload(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Tuple[str, dict]:
    """Extract Bearer token, validate signature/expiry, and verify it is not revoked."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token.", code="AUTH_REQUIRED")

    token = credentials.credentials
    payload = decode_access_token(token)
    jti = payload.get("jti")

    revoked = db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first()
    if revoked is not None:
        raise UnauthorizedError("Token has been revoked. Please log in again.", code="TOKEN_REVOKED")

    return token, payload


def get_current_user(
    token_data: Tuple[str, dict] = Depends(get_token_and_payload),
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated User from the database (never trusts client-supplied roles)."""
    _token, payload = token_data
    subject = payload.get("sub")
    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject.", code="TOKEN_INVALID") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise UnauthorizedError("User account no longer exists.", code="USER_NOT_FOUND")
    if not user.is_active:
        raise ForbiddenError("Your account has been deactivated. Contact the administrator.", code="ACCOUNT_INACTIVE")

    return user


def require_roles(allowed_roles: Iterable[UserRole]) -> Callable[[User], User]:
    """Create a dependency enforcing database-verified role membership."""
    allowed_values = {r.value for r in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise ForbiddenError(
                "You do not have sufficient privileges for this resource.",
                code="INSUFFICIENT_ROLE",
            )
        return current_user

    return _checker


require_student = require_roles([UserRole.STUDENT])
require_admin = require_roles([UserRole.ADMIN])
