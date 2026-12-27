"""Data access repository for users, revoked tokens, and audit logs."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.user import AuditLog, RevokedToken, User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email.strip().lower()).first()

    def get_by_student_code(self, student_code: str) -> Optional[User]:
        return self.db.query(User).filter(User.student_code == student_code.strip()).first()

    def list_users(self, skip: int = 0, limit: int = 50, role: Optional[str] = None) -> tuple[List[User], int]:
        query = self.db.query(User)
        if role:
            query = query.filter(User.role == role)
        total = query.count()
        items = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
        return items, total

    def count_by_role(self, role: Optional[str] = None) -> int:
        query = self.db.query(func.count(User.id))
        if role:
            query = query.filter(User.role == role)
        return int(query.scalar() or 0)

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def revoke_token(self, jti: str, user_id: Optional[int], expires_at: datetime) -> RevokedToken:
        record = RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at)
        self.db.add(record)
        self.db.flush()
        return record

    def is_token_revoked(self, jti: str) -> bool:
        return self.db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first() is not None

    def add_audit_log(
        self,
        *,
        actor_user_id: Optional[int],
        actor_role: str,
        action: str,
        entity_type: str,
        entity_id: Optional[str] = None,
        details_json: Optional[str] = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details_json,
        )
        self.db.add(entry)
        self.db.flush()
        return entry
