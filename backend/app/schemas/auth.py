"""Authentication, user profile, and role-based access schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Public student registration schema.

    Notice: role is intentionally omitted and extra fields are ignored so a client
    can never self-assign ADMIN privileges.
    """

    model_config = ConfigDict(extra="ignore")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=25)
    student_code: Optional[str] = Field(default=None, max_length=40)
    dietary_preference: Optional[str] = Field(default=None, max_length=30)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError("Password must contain at least one letter and one number.")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ForgotPasswordResponse(BaseModel):
    reset_configured: bool
    message: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    student_code: Optional[str] = None
    phone: Optional[str] = None
    dietary_preference: Optional[str] = None
    is_active: bool
    is_demo: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=25)
    dietary_preference: Optional[str] = Field(default=None, max_length=30)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserResponse


class AdminOverviewSummary(BaseModel):
    total_users: int
    total_students: int
    total_admins: int
    total_food_categories: int
    total_food_items: int
    total_ingredients: int
    total_suppliers: int
    total_orders: int
    database_engine: str
