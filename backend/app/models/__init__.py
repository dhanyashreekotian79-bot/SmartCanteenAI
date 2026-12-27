"""ORM models package — importing registers all 26 tables on Base.metadata."""

from app.models.agent import (
    AgentApprovalRequest,
    AgentLog,
    AgentMessage,
    AgentToolCall,
    DemandPrediction,
    ScheduledJobRun,
    SystemSetting,
)
from app.models.catalog import (
    FoodCategory,
    FoodItem,
    Ingredient,
    InventoryTransaction,
    Recipe,
    Supplier,
)
from app.models.operations import (
    Cart,
    CartItem,
    Feedback,
    FoodPreparation,
    FoodWastage,
    GeneralFeedback,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
    PickupSlot,
)
from app.models.user import AuditLog, RevokedToken, User

__all__ = [
    "User",
    "RevokedToken",
    "AuditLog",
    "FoodCategory",
    "FoodItem",
    "Supplier",
    "Ingredient",
    "Recipe",
    "InventoryTransaction",
    "PickupSlot",
    "Cart",
    "CartItem",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "FoodPreparation",
    "FoodWastage",
    "Feedback",
    "GeneralFeedback",
    "Notification",
    "AgentLog",
    "AgentToolCall",
    "AgentApprovalRequest",
    "DemandPrediction",
    "AgentMessage",
    "ScheduledJobRun",
    "SystemSetting",
]
