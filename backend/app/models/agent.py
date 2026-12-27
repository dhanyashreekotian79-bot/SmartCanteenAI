"""AI agent execution logs, approvals, forecasts, messages, scheduler, and settings models."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now
from app.models.mixins import TimestampMixin


class AgentLog(Base):
    """Master execution log for every SmartCanteen Intelligent Manager run."""

    __tablename__ = "agent_logs"
    __table_args__ = (
        CheckConstraint("trigger_source IN ('CHAT','EVENT','SCHEDULED','MANUAL')", name="valid_trigger_source"),
        CheckConstraint("execution_mode IN ('LLM','DETERMINISTIC_FALLBACK')", name="valid_execution_mode"),
        CheckConstraint("status IN ('RUNNING','COMPLETED','PARTIAL','FAILED')", name="valid_agent_run_status"),
        Index("ix_agent_logs_source_status", "trigger_source", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trigger_source: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    intent: Mapped[str] = mapped_column(String(80), nullable=False)
    user_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="RUNNING")
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    tool_calls: Mapped[List["AgentToolCall"]] = relationship(back_populates="agent_log", cascade="all, delete-orphan")
    approval_requests: Mapped[List["AgentApprovalRequest"]] = relationship(back_populates="agent_log")


class AgentToolCall(Base):
    """Detailed audit trace for each registered Python tool invoked by the AI agent."""

    __tablename__ = "agent_tool_calls"
    __table_args__ = (
        CheckConstraint("safety_level IN ('READ_ONLY','ADVISORY_WRITE','APPROVAL_REQUIRED')", name="valid_safety_level"),
        CheckConstraint("execution_status IN ('SUCCESS','STAGED','BLOCKED','ERROR')", name="valid_exec_status"),
        CheckConstraint("verification_status IN ('VERIFIED','NOT_APPLICABLE','FAILED')", name="valid_verify_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_log_id: Mapped[int] = mapped_column(ForeignKey("agent_logs.id", ondelete="CASCADE"), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    safety_level: Mapped[str] = mapped_column(String(25), nullable=False)
    input_json: Mapped[str] = mapped_column(Text, nullable=False)
    output_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_status: Mapped[str] = mapped_column(String(20), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_APPLICABLE")
    verification_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    agent_log: Mapped["AgentLog"] = relationship(back_populates="tool_calls")


class AgentApprovalRequest(Base, TimestampMixin):
    """Human-in-the-loop approval request for consequential AI recommendations."""

    __tablename__ = "agent_approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_APPROVAL','APPROVED','EXECUTED','REJECTED','FAILED','EXPIRED')",
            name="valid_approval_status",
        ),
        CheckConstraint("priority IN ('LOW','MEDIUM','HIGH','CRITICAL')", name="valid_approval_priority"),
        Index("ix_approvals_status_priority", "status", "priority"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_log_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_logs.id", ondelete="SET NULL"), nullable=True)
    recommendation_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    action_tool_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    action_payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(15), nullable=False, default="MEDIUM")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="PENDING_APPROVAL")
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(120), unique=True, nullable=True)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    execution_result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    agent_log: Mapped[Optional["AgentLog"]] = relationship(back_populates="approval_requests")


class DemandPrediction(Base):
    """ML demand forecast record with model accuracy tracking."""

    __tablename__ = "demand_predictions"
    __table_args__ = (
        UniqueConstraint("food_item_id", "forecast_date", "meal_window", name="uq_prediction_item_date_window"),
        CheckConstraint("predicted_quantity >= 0", name="non_negative_prediction"),
        CheckConstraint("meal_window IN ('BREAKFAST','LUNCH','SNACKS','DINNER')", name="valid_pred_meal_window"),
        CheckConstraint("confidence_level IN ('LOW','MEDIUM','HIGH')", name="valid_confidence_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_item_id: Mapped[int] = mapped_column(ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False, index=True)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_window: Mapped[str] = mapped_column(String(20), nullable=False)
    predicted_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    actual_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str] = mapped_column(String(60), nullable=False)
    mae_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    rmse_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    confidence_level: Mapped[str] = mapped_column(String(15), nullable=False, default="MEDIUM")
    agent_log_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_logs.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    food_item: Mapped["FoodItem"] = relationship(back_populates="predictions")


class AgentMessage(Base):
    """Persistent conversation message for Student AI Assistant and Admin Agent Console."""

    __tablename__ = "agent_messages"
    __table_args__ = (
        CheckConstraint("portal IN ('STUDENT','ADMIN')", name="valid_msg_portal"),
        CheckConstraint("role IN ('USER','ASSISTANT')", name="valid_msg_role"),
        Index("ix_agent_messages_session", "session_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    portal: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    agent_log_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_logs.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="agent_messages")


class ScheduledJobRun(Base):
    """Idempotency ledger guaranteeing safe non-duplicating background scheduler runs."""

    __tablename__ = "scheduled_job_runs"
    __table_args__ = (
        UniqueConstraint("job_name", "window_key", name="uq_scheduler_job_window"),
        CheckConstraint("status IN ('RUNNING','SUCCESS','SKIPPED','FAILED')", name="valid_job_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    window_key: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    agent_log_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agent_logs.id", ondelete="SET NULL"), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SystemSetting(Base):
    """Configurable canteen operational, AI, and scheduler settings."""

    __tablename__ = "system_settings"
    __table_args__ = (
        CheckConstraint("value_type IN ('INT','FLOAT','BOOL','STRING','JSON')", name="valid_setting_type"),
    )

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    updated_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
