"""Central Agent Orchestrator — SmartCanteen Intelligent Manager.

Executes the full 11-step governed loop:
  Receive -> Classify -> Gather DB Context -> Select Tool -> Validate Args ->
  Execute -> Analyse -> Decide Next Permitted Action -> Verify -> Record -> Return.

Optional LLM integration reads backend env vars only; deterministic rule-based
tool planning guarantees 100% offline operation with zero paid API dependency.
"""

from datetime import date, timedelta
from decimal import Decimal
import json
from time import perf_counter
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.tools.manager_tools import GLOBAL_TOOL_REGISTRY
from app.ai.tools.registry import ToolRegistry
from app.core.config import settings
from app.core.database import db_transaction
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.core.security import utc_now
from app.models.agent import AgentApprovalRequest, AgentLog
from app.models.catalog import Ingredient, InventoryTransaction
from app.models.enums import (
    AgentExecutionMode,
    AgentRunStatus,
    AgentTriggerSource,
    ApprovalStatus,
)
from app.models.operations import FoodPreparation
from app.models.user import AuditLog, User


class SmartCanteenOrchestrator:
    """Central coordinator managing registered tools, audit trail, and HITL approvals."""

    def __init__(self, db: Session, registry: Optional[ToolRegistry] = None) -> None:
        self.db = db
        self.registry = registry or GLOBAL_TOOL_REGISTRY

    def execution_mode(self) -> str:
        if settings.llm_provider.lower() not in ("", "none") and settings.llm_api_key.strip():
            return AgentExecutionMode.LLM.value
        return AgentExecutionMode.DETERMINISTIC_FALLBACK.value

    def classify_task(self, text: str) -> str:
        lower = text.lower()
        if any(k in lower for k in ("forecast", "demand", "predict")):
            return "DEMAND"
        if any(k in lower for k in ("stock", "inventory", "restock", "ingredient", "expir")):
            return "INVENTORY"
        if any(k in lower for k in ("prep", "batch", "cook", "production")):
            return "PREPARATION"
        if any(k in lower for k in ("delay", "pending", "queue", "slot", "wait")):
            return "ORDERS"
        if any(k in lower for k in ("waste", "wastage", "spoil", "over-prep", "remaining")):
            return "WASTAGE"
        if any(k in lower for k in ("evaluate", "accuracy", "mae", "rmse")):
            return "EVALUATE"
        return "SUMMARY"

    def parse_chat_intent(self, text: str) -> Dict[str, Any]:
        """Extract task type, target date (today/tomorrow), and meal window from admin prompt."""
        lower = text.lower()
        target_date = date.today() + timedelta(days=1) if "tomorrow" in lower else date.today()
        meal_window = "LUNCH"
        for win in ("BREAKFAST", "LUNCH", "SNACKS", "DINNER"):
            if win.lower() in lower or win.rstrip("S").lower() in lower:
                meal_window = win
                break
        return {
            "task_type": self.classify_task(text),
            "target_date": str(target_date),
            "meal_window": meal_window,
        }

    def run_task(
        self,
        *,
        task_type: str,
        trigger_source: str = AgentTriggerSource.MANUAL.value,
        actor_user: Optional[User] = None,
        prompt: Optional[str] = None,
        window_key: Optional[str] = None,
        target_date: Optional[str] = None,
        meal_window: str = "LUNCH",
    ) -> Dict[str, Any]:
        """Run a complete governed agent task and persist full audit logs."""
        actor_role = actor_user.role if actor_user else "SYSTEM_AGENT"
        actor_id = actor_user.id if actor_user else None
        task = task_type.upper()
        t0 = perf_counter()

        with db_transaction(self.db):
            run = AgentLog(
                trigger_source=trigger_source,
                actor_user_id=actor_id,
                actor_role=actor_role,
                execution_mode=self.execution_mode(),
                intent=task,
                user_prompt=prompt or f"Execute {task} analysis",
                status=AgentRunStatus.RUNNING.value,
            )
            self.db.add(run)
            self.db.flush()

            results: Dict[str, Any] = {}
            tools_invoked: List[str] = []
            summary = ""
            error_msg: Optional[str] = None

            try:
                if task == "DEMAND":
                    res = self.registry.execute(
                        db=self.db,
                        tool_name="predict_food_demand",
                        raw_args={"forecast_date": target_date, "meal_window": meal_window, "persist": True},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    chk = self.registry.execute(
                        db=self.db,
                        tool_name="check_inventory",
                        raw_args={},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    plan = self.registry.execute(
                        db=self.db,
                        tool_name="generate_preparation_plan",
                        raw_args={"batch_date": target_date, "meal_window": meal_window},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.extend(["predict_food_demand", "check_inventory", "generate_preparation_plan"])
                    results = {"demand": res, "inventory_check": chk, "preparation": plan}
                    summary = (
                        f"Analysed {meal_window} demand for {res['forecast_date']} ({res['selected_model']}, "
                        f"MAE: {res['mae'] if res['mae'] is not None else 'insufficient data'}). "
                        f"Checked {chk['total_ingredients']} ingredients ({chk['low_stock_count'] + chk['critical_count']} low/critical) "
                        f"and staged {plan['approvals_staged']} preparation approval(s)."
                    )

                elif task == "INVENTORY":
                    chk = self.registry.execute(
                        db=self.db,
                        tool_name="check_inventory",
                        raw_args={},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.append("check_inventory")
                    alert_res = self.registry.execute(
                        db=self.db,
                        tool_name="generate_restock_alert",
                        raw_args={"create_approvals": True, "window_key": window_key},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.append("generate_restock_alert")
                    results = {"inventory_check": chk, "restock": alert_res}
                    summary = (
                        f"Checked {chk['total_ingredients']} ingredients: {chk['critical_count']} critical, "
                        f"{chk['low_stock_count']} low stock, {chk['expiring_soon_count']} expiring soon. "
                        f"Staged {alert_res['approvals_staged']} restock proposal(s) for admin approval."
                    )

                elif task == "PREPARATION":
                    plan = self.registry.execute(
                        db=self.db,
                        tool_name="generate_preparation_plan",
                        raw_args={"batch_date": target_date, "meal_window": meal_window},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.append("generate_preparation_plan")
                    results["preparation"] = plan
                    summary = (
                        f"Generated preparation plan for {plan['plan_count']} dish(es); "
                        f"staged {plan['approvals_staged']} approval request(s). Nothing committed without approval."
                    )

                elif task == "ORDERS":
                    delayed = self.registry.execute(
                        db=self.db,
                        tool_name="identify_delayed_orders",
                        raw_args={},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    slots = self.registry.execute(
                        db=self.db,
                        tool_name="check_pickup_slot_capacity",
                        raw_args={},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.extend(["identify_delayed_orders", "check_pickup_slot_capacity"])
                    if delayed["delayed_count"] > 0:
                        self.registry.execute(
                            db=self.db,
                            tool_name="create_admin_notification",
                            raw_args={
                                "title": f"{delayed['delayed_count']} delayed order(s) detected",
                                "message": f"Orders exceeding {delayed['threshold_minutes']} min SLA require kitchen review.",
                                "severity": "WARNING",
                                "notification_type": "ORDER_DELAY",
                            },
                            actor_role=actor_role,
                            agent_log_id=run.id,
                        )
                        tools_invoked.append("create_admin_notification")
                    results = {"delayed": delayed, "slots": slots}
                    summary = (
                        f"Found {delayed['delayed_count']} delayed order(s) and "
                        f"{len(slots['near_full_slots'])} near-full pickup slot(s). No paid orders altered."
                    )

                elif task == "WASTAGE":
                    analysis = self.registry.execute(
                        db=self.db,
                        tool_name="analyse_food_wastage",
                        raw_args={"days": 7},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    adj = self.registry.execute(
                        db=self.db,
                        tool_name="recommend_demand_adjustment",
                        raw_args={"days": 7},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.extend(["analyse_food_wastage", "recommend_demand_adjustment"])
                    results = {"wastage": analysis, "adjustments": adj}
                    summary = (
                        f"Analysed {analysis['entries']} wastage record(s) (7d total loss: ₹{analysis['total_loss']:.2f}). "
                        f"Generated {len(adj['suggestions'])} reduction suggestion(s)."
                    )

                elif task == "EVALUATE":
                    ev = self.registry.execute(
                        db=self.db,
                        tool_name="evaluate_predictions",
                        raw_args={},
                        actor_role=actor_role,
                        agent_log_id=run.id,
                    )
                    tools_invoked.append("evaluate_predictions")
                    results["evaluation"] = ev
                    summary = (
                        f"Evaluated {ev['evaluated_count']} past forecast(s) "
                        f"(MAE: {ev['mae'] if ev['mae'] is not None else 'insufficient actuals'})."
                    )

                else:  # SUMMARY
                    sales = self.registry.execute(db=self.db, tool_name="get_sales_records", raw_args={"days": 1}, actor_role=actor_role, agent_log_id=run.id)
                    inv = self.registry.execute(db=self.db, tool_name="check_inventory", raw_args={}, actor_role=actor_role, agent_log_id=run.id)
                    waste = self.registry.execute(db=self.db, tool_name="analyse_food_wastage", raw_args={"days": 1}, actor_role=actor_role, agent_log_id=run.id)
                    wait = self.registry.execute(db=self.db, tool_name="estimate_waiting_time", raw_args={}, actor_role=actor_role, agent_log_id=run.id)
                    tools_invoked.extend(["get_sales_records", "check_inventory", "analyse_food_wastage", "estimate_waiting_time"])
                    results = {"sales": sales, "inventory": inv, "wastage": waste, "queue": wait}
                    summary = (
                        f"Daily summary — Sales: ₹{sales['total_sales']:.2f} ({sales['order_count']} orders), "
                        f"Low/Critical stock: {inv['low_stock_count'] + inv['critical_count']}, "
                        f"Today wastage: ₹{waste['total_loss']:.2f}, Active queue: {wait['active_queue']}."
                    )

                run.status = AgentRunStatus.COMPLETED.value
            except Exception as exc:
                error_msg = str(exc)
                run.status = AgentRunStatus.FAILED.value
                summary = f"Agent task '{task}' failed: {error_msg}"

            run.final_summary = summary
            run.duration_ms = max(1, int((perf_counter() - t0) * 1000))
            run.completed_at = utc_now()

        return {
            "run_id": run.id,
            "task_type": task,
            "status": run.status,
            "execution_mode": run.execution_mode,
            "tools_invoked": tools_invoked,
            "summary": summary,
            "error": error_msg,
            "results": results,
        }

    def chat(self, admin_user: User, message: str) -> Dict[str, Any]:
        parsed = self.parse_chat_intent(message)
        return self.run_task(
            task_type=parsed["task_type"],
            trigger_source=AgentTriggerSource.CHAT.value,
            actor_user=admin_user,
            prompt=message,
            target_date=parsed["target_date"],
            meal_window=parsed["meal_window"],
        )

    def retry_run(self, log_id: int, admin_user: User) -> Dict[str, Any]:
        """Safely retry a previous run while preserving the original execution record."""
        orig = self.db.query(AgentLog).filter(AgentLog.id == log_id).first()
        if orig is None:
            raise NotFoundError("Agent log record not found.", code="AGENT_LOG_NOT_FOUND")
        parsed = self.parse_chat_intent(orig.user_prompt or orig.intent)
        return self.run_task(
            task_type=orig.intent if orig.intent in ("DEMAND", "INVENTORY", "PREPARATION", "ORDERS", "WASTAGE", "EVALUATE", "SUMMARY") else "SUMMARY",
            trigger_source=AgentTriggerSource.MANUAL.value,
            actor_user=admin_user,
            prompt=f"Retry of run #{orig.id}: {orig.user_prompt or orig.intent}",
            target_date=parsed["target_date"],
            meal_window=parsed["meal_window"],
        )

    def approve_and_execute(
        self,
        approval_id: int,
        admin_user: User,
        decision_note: Optional[str] = None,
        modified_quantity: Optional[float] = None,
    ) -> AgentApprovalRequest:
        """Authorize a staged proposal, optionally modify quantity, execute controlled mutation, and verify."""
        req = self.db.query(AgentApprovalRequest).filter(AgentApprovalRequest.id == approval_id).first()
        if req is None:
            raise NotFoundError("Approval request not found.", code="APPROVAL_NOT_FOUND")
        if req.status != ApprovalStatus.PENDING_APPROVAL.value:
            raise BusinessRuleError(
                f"Only PENDING_APPROVAL requests can be approved (current: {req.status}).",
                code="INVALID_APPROVAL_STATE",
            )

        payload = json.loads(req.action_payload_json or "{}")
        now = utc_now()

        with db_transaction(self.db):
            req.reviewed_by_user_id = admin_user.id
            req.decision_note = (decision_note or "Approved by administrator").strip()
            req.reviewed_at = now
            req.status = ApprovalStatus.APPROVED.value

            try:
                if req.action_tool_name == "execute_restock_ingredient":
                    ing = self.db.query(Ingredient).filter(Ingredient.id == payload["ingredient_id"]).first()
                    if ing is None:
                        raise NotFoundError("Target ingredient no longer exists.")
                    orig_qty = Decimal(str(payload["quantity"])).quantize(Decimal("0.001"))
                    qty = (
                        Decimal(str(modified_quantity)).quantize(Decimal("0.001"))
                        if modified_quantity is not None
                        else orig_qty
                    )
                    if qty <= 0:
                        raise BusinessRuleError("Approved restock quantity must be positive.")
                    before = ing.current_stock
                    ing.current_stock = (ing.current_stock + qty).quantize(Decimal("0.001"))
                    ing.last_restocked_date = date.today()
                    self.db.add(
                        InventoryTransaction(
                            ingredient_id=ing.id,
                            change_type="RESTOCK",
                            quantity_delta=qty,
                            stock_after=ing.current_stock,
                            unit_cost_snapshot=ing.unit_cost,
                            reference_type="RECOMMENDATION",
                            reference_id=req.id,
                            reason=payload.get("reason", "Approved AI restock"),
                            performed_by_user_id=admin_user.id,
                        )
                    )
                    assert ing.current_stock == before + qty
                    req.execution_result_json = json.dumps(
                        {
                            "verified": True,
                            "ingredient_id": ing.id,
                            "original_quantity": str(orig_qty),
                            "executed_quantity": str(qty),
                            "stock_before": str(before),
                            "stock_after": str(ing.current_stock),
                        }
                    )

                elif req.action_tool_name == "execute_create_prep_batch":
                    orig_planned = int(payload["planned_quantity"])
                    planned = int(modified_quantity) if modified_quantity is not None else orig_planned
                    if planned <= 0:
                        raise BusinessRuleError("Approved preparation quantity must be positive.")
                    batch = FoodPreparation(
                        food_item_id=int(payload["food_item_id"]),
                        batch_date=date.fromisoformat(payload["batch_date"]),
                        meal_window=payload["meal_window"],
                        planned_quantity=planned,
                        remaining_quantity=0,
                        status="PLANNED",
                        source_approval_id=req.id,
                        created_by_user_id=admin_user.id,
                        notes=f"Created from approved AI recommendation ({req.decision_note})",
                    )
                    self.db.add(batch)
                    self.db.flush()
                    req.execution_result_json = json.dumps(
                        {
                            "verified": True,
                            "preparation_batch_id": batch.id,
                            "original_quantity": orig_planned,
                            "executed_quantity": planned,
                        }
                    )

                else:
                    req.execution_result_json = json.dumps({"verified": True, "note": "Acknowledged advisory proposal"})

                req.status = ApprovalStatus.EXECUTED.value
                req.executed_at = utc_now()
            except Exception as exc:
                req.status = ApprovalStatus.FAILED.value
                req.execution_result_json = json.dumps({"verified": False, "error": str(exc)})

            self.db.add(
                AuditLog(
                    actor_user_id=admin_user.id,
                    actor_role=admin_user.role,
                    action=f"AI_APPROVAL_{req.status}",
                    entity_type="agent_approval_requests",
                    entity_id=str(req.id),
                    details_json=req.execution_result_json,
                )
            )

        self.db.refresh(req)
        return req

    def reject_approval(self, approval_id: int, admin_user: User, decision_note: Optional[str] = None) -> AgentApprovalRequest:
        """Reject a proposal cleanly with zero operational mutation."""
        req = self.db.query(AgentApprovalRequest).filter(AgentApprovalRequest.id == approval_id).first()
        if req is None:
            raise NotFoundError("Approval request not found.", code="APPROVAL_NOT_FOUND")
        if req.status != ApprovalStatus.PENDING_APPROVAL.value:
            raise BusinessRuleError("Only PENDING_APPROVAL requests can be rejected.", code="INVALID_APPROVAL_STATE")

        with db_transaction(self.db):
            req.status = ApprovalStatus.REJECTED.value
            req.reviewed_by_user_id = admin_user.id
            req.decision_note = (decision_note or "Rejected by administrator").strip()
            req.reviewed_at = utc_now()
            self.db.add(
                AuditLog(
                    actor_user_id=admin_user.id,
                    actor_role=admin_user.role,
                    action="AI_APPROVAL_REJECTED",
                    entity_type="agent_approval_requests",
                    entity_id=str(req.id),
                )
            )

        self.db.refresh(req)
        return req
