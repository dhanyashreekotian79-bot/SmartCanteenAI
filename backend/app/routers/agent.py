"""Admin AI Agent Control Center, Approvals, Audit Logs, and Scheduler Router (ADMIN only)."""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, joinedload

from app.ai.agent_orchestrator import SmartCanteenOrchestrator
from app.ai.scheduler import JOB_DEFINITIONS, execute_scheduled_job, get_scheduler_status
from app.ai.tools.manager_tools import GLOBAL_TOOL_REGISTRY
from app.core.database import get_db
from app.core.deps import require_admin
from app.core.exceptions import NotFoundError
from app.models.agent import AgentApprovalRequest, AgentLog, AgentToolCall, DemandPrediction, ScheduledJobRun
from app.models.catalog import Ingredient
from app.models.operations import Notification
from app.models.user import User

router = APIRouter(prefix="/admin/agent", tags=["AI Agent Manager"])


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=600)


class AgentTaskRequest(BaseModel):
    task_type: str = Field(..., pattern="^(DEMAND|INVENTORY|PREPARATION|ORDERS|WASTAGE|SUMMARY|EVALUATE)$")


class ApprovalDecisionRequest(BaseModel):
    decision_note: Optional[str] = Field(default=None, max_length=400)
    modified_quantity: Optional[float] = Field(default=None, gt=0)


class ApprovalView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_log_id: Optional[int] = None
    recommendation_type: str
    title: str
    rationale: str
    action_tool_name: Optional[str] = None
    action_payload_json: Optional[str] = None
    evidence_json: Optional[str] = None
    priority: str
    status: str
    decision_note: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    execution_result_json: Optional[str] = None
    created_at: datetime


@router.get("/status", summary="Agent health, mode, tool count, and full AI overview metrics")
def agent_status(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    orch = SmartCanteenOrchestrator(db)
    sched = get_scheduler_status(db)
    pending = db.query(AgentApprovalRequest.id).filter(AgentApprovalRequest.status == "PENDING_APPROVAL").count()
    total_runs = db.query(AgentLog.id).count()
    failed_runs = db.query(AgentLog.id).filter(AgentLog.status == "FAILED").count()
    running_run = db.query(AgentLog).filter(AgentLog.status == "RUNNING").order_by(AgentLog.started_at.desc()).first()
    last_ok = (
        db.query(AgentLog)
        .filter(AgentLog.status == "COMPLETED")
        .order_by(AgentLog.completed_at.desc(), AgentLog.started_at.desc())
        .first()
    )
    last_run = db.query(AgentLog).order_by(AgentLog.started_at.desc()).first()
    active_alerts = (
        db.query(Notification.id)
        .filter(Notification.user_id == admin.id, Notification.is_read.is_(False))
        .count()
    )
    pred_count = db.query(DemandPrediction.id).count()
    last_pred = db.query(DemandPrediction).order_by(DemandPrediction.created_at.desc()).first()
    low_stock_cnt = db.query(Ingredient.id).filter(Ingredient.is_active.is_(True), Ingredient.current_stock <= Ingredient.reorder_level).count()

    return {
        "agent_name": "SmartCanteen Intelligent Manager",
        "execution_mode": orch.execution_mode(),
        "registered_tools_count": len(GLOBAL_TOOL_REGISTRY.list_catalog()),
        "total_runs": total_runs,
        "failed_tasks": failed_runs,
        "current_task": running_run.intent if running_run else None,
        "scheduled_tasks_count": len(JOB_DEFINITIONS),
        "pending_approvals": pending,
        "active_alerts": active_alerts,
        "demand_prediction_status": (
            f"{pred_count} records · {last_pred.model_name}" if last_pred else "Not yet executed"
        ),
        "inventory_monitoring_status": (
            f"{low_stock_cnt} ingredient(s) below minimum" if low_stock_cnt > 0 else "Healthy stock"
        ),
        "last_successful_execution_at": (
            (last_ok.completed_at or last_ok.started_at).isoformat() if last_ok else None
        ),
        "last_run_at": last_run.started_at.isoformat() if last_run else None,
        "last_run_status": last_run.status if last_run else "IDLE",
        "scheduler_running": sched["running"],
    }


@router.get("/activity", summary="Real chronological agent activity event stream from database")
def agent_activity(
    limit: int = Query(default=40, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []

    for run in db.query(AgentLog).order_by(AgentLog.started_at.desc()).limit(15).all():
        events.append(
            {
                "id": f"run-{run.id}",
                "timestamp": run.started_at.isoformat(),
                "category": "TASK",
                "status": run.status,
                "message": f"{run.intent} task ({run.trigger_source}) — {run.final_summary or 'started'}",
            }
        )

    for tc in db.query(AgentToolCall).order_by(AgentToolCall.created_at.desc()).limit(20).all():
        events.append(
            {
                "id": f"tc-{tc.id}",
                "timestamp": tc.created_at.isoformat(),
                "category": "TOOL",
                "status": tc.execution_status,
                "message": f"Tool {tc.tool_name} executed ({tc.verification_status}, {tc.duration_ms or 0}ms)",
            }
        )

    for apr in db.query(AgentApprovalRequest).order_by(AgentApprovalRequest.created_at.desc()).limit(15).all():
        events.append(
            {
                "id": f"apr-{apr.id}",
                "timestamp": apr.created_at.isoformat(),
                "category": "APPROVAL",
                "status": apr.status,
                "message": f"{apr.title} — {apr.status.replace('_', ' ')}",
            }
        )

    for job in db.query(ScheduledJobRun).order_by(ScheduledJobRun.started_at.desc()).limit(10).all():
        events.append(
            {
                "id": f"job-{job.id}",
                "timestamp": job.started_at.isoformat(),
                "category": "SCHEDULER",
                "status": job.status,
                "message": f"Job {job.job_name} [{job.window_key}] — {job.status}",
            }
        )

    events.sort(key=lambda e: e["timestamp"], reverse=True)
    return events[:limit]


@router.get("/tools", summary="List all registered Python tools with schemas and safety levels")
def list_tools(_admin: User = Depends(require_admin)) -> List[Dict[str, Any]]:
    return GLOBAL_TOOL_REGISTRY.list_catalog()


@router.post("/chat", summary="Send natural-language operational request to SmartCanteen Intelligent Manager")
def agent_chat(
    payload: AgentChatRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return SmartCanteenOrchestrator(db).chat(admin, payload.message)


@router.post("/run-task", summary="Run a specific governed agent analysis task")
def agent_run_task(
    payload: AgentTaskRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return SmartCanteenOrchestrator(db).run_task(
        task_type=payload.task_type,
        trigger_source="MANUAL",
        actor_user=admin,
    )


@router.get("/logs", summary="List AI agent execution logs with tool call counts")
def agent_logs(
    limit: int = Query(default=40, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = (
        db.query(AgentLog)
        .options(joinedload(AgentLog.tool_calls))
        .order_by(AgentLog.started_at.desc(), AgentLog.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "trigger_source": r.trigger_source,
            "actor_role": r.actor_role,
            "execution_mode": r.execution_mode,
            "intent": r.intent,
            "user_prompt": r.user_prompt,
            "final_summary": r.final_summary,
            "status": r.status,
            "duration_ms": r.duration_ms,
            "started_at": r.started_at.isoformat(),
            "tool_calls": [
                {
                    "id": tc.id,
                    "tool_name": tc.tool_name,
                    "safety_level": tc.safety_level,
                    "execution_status": tc.execution_status,
                    "verification_status": tc.verification_status,
                    "duration_ms": tc.duration_ms,
                    "output_preview": json.loads(tc.output_json) if tc.output_json else {},
                }
                for tc in r.tool_calls
            ],
        }
        for r in rows
    ]


@router.post("/logs/{log_id}/retry", summary="Safely retry a previous agent run")
def retry_agent_run(
    log_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return SmartCanteenOrchestrator(db).retry_run(log_id, admin)


@router.get("/approvals", response_model=List[ApprovalView], summary="List AI approval requests")
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[ApprovalView]:
    q = db.query(AgentApprovalRequest)
    if status_filter:
        q = q.filter(AgentApprovalRequest.status == status_filter.upper())
    rows = q.order_by(AgentApprovalRequest.created_at.desc(), AgentApprovalRequest.id.desc()).limit(100).all()
    return [ApprovalView.model_validate(r) for r in rows]


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalView)
def approve_request(
    approval_id: int,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApprovalView:
    req = SmartCanteenOrchestrator(db).approve_and_execute(
        approval_id,
        admin,
        payload.decision_note,
        modified_quantity=payload.modified_quantity,
    )
    return ApprovalView.model_validate(req)


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalView)
def reject_request(
    approval_id: int,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApprovalView:
    req = SmartCanteenOrchestrator(db).reject_approval(approval_id, admin, payload.decision_note)
    return ApprovalView.model_validate(req)


@router.get("/scheduler", summary="Inspect singleton background scheduler status and history")
def scheduler_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return get_scheduler_status(db)


@router.post("/scheduler/{job_name}/trigger", summary="Manually trigger a scheduled background job safely")
def trigger_scheduler_job(
    job_name: str,
    force: bool = Query(default=False),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if job_name not in JOB_DEFINITIONS:
        raise NotFoundError(f"Scheduled job '{job_name}' was not found.", code="JOB_NOT_FOUND")
    return execute_scheduled_job(job_name, db=db, force=force)
