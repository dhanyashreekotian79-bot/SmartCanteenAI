"""Shared domain enumerations for SmartCanteen AI."""

from enum import Enum


class StrEnum(str, Enum):
    """String enum compatible with Pydantic v2 and SQLAlchemy string columns."""


class UserRole(StrEnum):
    STUDENT = "STUDENT"
    ADMIN = "ADMIN"


class DietaryType(StrEnum):
    VEG = "VEG"
    VEGAN = "VEGAN"
    NON_VEG = "NON_VEG"
    EGG = "EGG"


class MealWindow(StrEnum):
    BREAKFAST = "BREAKFAST"
    LUNCH = "LUNCH"
    SNACKS = "SNACKS"
    DINNER = "DINNER"


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    PREPARING = "PREPARING"
    READY = "READY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class PaymentMethod(StrEnum):
    CAMPUS_WALLET = "CAMPUS_WALLET"
    UPI_SIM = "UPI_SIM"
    PAY_AT_COUNTER = "PAY_AT_COUNTER"


class PaymentStatus(StrEnum):
    PAID = "PAID"
    PENDING = "PENDING"
    REFUNDED = "REFUNDED"


class InventoryChangeType(StrEnum):
    INITIAL = "INITIAL"
    RESTOCK = "RESTOCK"
    ORDER_DEDUCTION = "ORDER_DEDUCTION"
    ORDER_RESTORE = "ORDER_RESTORE"
    PREP_DEDUCTION = "PREP_DEDUCTION"
    WASTAGE = "WASTAGE"
    MANUAL_ADD = "MANUAL_ADD"
    MANUAL_DEDUCT = "MANUAL_DEDUCT"
    CORRECTION = "CORRECTION"


class PreparationStatus(StrEnum):
    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class WastageSourceType(StrEnum):
    FOOD_ITEM = "FOOD_ITEM"
    INGREDIENT = "INGREDIENT"
    PREPARATION_BATCH = "PREPARATION_BATCH"


class WastageReason(StrEnum):
    OVER_PREP = "OVER_PREP"
    EXPIRED = "EXPIRED"
    SPOILED = "SPOILED"
    DAMAGED = "DAMAGED"
    RETURNED = "RETURNED"


class NotificationType(StrEnum):
    ORDER_UPDATE = "ORDER_UPDATE"
    ORDER_DELAY = "ORDER_DELAY"
    LOW_STOCK = "LOW_STOCK"
    EXPIRY_ALERT = "EXPIRY_ALERT"
    WASTAGE_ALERT = "WASTAGE_ALERT"
    AI_APPROVAL = "AI_APPROVAL"
    SYSTEM = "SYSTEM"


class NotificationSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    SUCCESS = "SUCCESS"


class AgentTriggerSource(StrEnum):
    CHAT = "CHAT"
    EVENT = "EVENT"
    SCHEDULED = "SCHEDULED"
    MANUAL = "MANUAL"


class AgentExecutionMode(StrEnum):
    LLM = "LLM"
    DETERMINISTIC_FALLBACK = "DETERMINISTIC_FALLBACK"


class AgentRunStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class ToolSafetyLevel(StrEnum):
    READ_ONLY = "READ_ONLY"
    ADVISORY_WRITE = "ADVISORY_WRITE"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"


class ApprovalStatus(StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    EXECUTED = "EXECUTED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class PriorityLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SettingValueType(StrEnum):
    INT = "INT"
    FLOAT = "FLOAT"
    BOOL = "BOOL"
    STRING = "STRING"
    JSON = "JSON"
