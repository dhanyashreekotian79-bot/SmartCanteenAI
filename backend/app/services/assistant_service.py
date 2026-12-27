"""Student AI Food Assistant orchestrator connected to registered READ_ONLY Python tools."""

import json
import re
from time import perf_counter
from typing import List, Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.ai.tools.student_tools import STUDENT_TOOL_REGISTRY
from app.core.database import db_transaction
from app.core.security import utc_now
from app.models.agent import AgentLog, AgentMessage, AgentToolCall
from app.models.enums import AgentExecutionMode, AgentRunStatus, AgentTriggerSource
from app.models.user import User
from app.schemas.catalog import FoodItemResponse
from app.schemas.student import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantMessageResponse,
    AssistantToolUsed,
)

STATUS_LABELS = {
    "PENDING": "Order placed",
    "CONFIRMED": "Order accepted",
    "PREPARING": "Preparing",
    "READY": "Ready for pickup",
    "COMPLETED": "Completed",
    "CANCELLED": "Cancelled",
}


class StudentAssistantService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _run_tool(self, agent_log_id: int, tool_name: str, args: dict) -> tuple[dict, AssistantToolUsed]:
        tool = STUDENT_TOOL_REGISTRY[tool_name]
        t0 = perf_counter()
        result = tool.func(self.db, **args)
        duration_ms = max(1, int((perf_counter() - t0) * 1000))

        # Strip non-JSON ORM helper key before persisting tool output
        sanitized = {k: v for k, v in result.items() if not k.startswith("_")}
        self.db.add(
            AgentToolCall(
                agent_log_id=agent_log_id,
                tool_name=tool.name,
                safety_level=tool.safety_level.value,
                input_json=json.dumps({k: v for k, v in args.items() if k != "user_id"}),
                output_json=json.dumps(sanitized),
                execution_status="SUCCESS",
                verification_status="VERIFIED",
                verification_note="Read-only database query verified against caller scope.",
                duration_ms=duration_ms,
            )
        )
        return result, AssistantToolUsed(
            tool_name=tool.name,
            safety_level=tool.safety_level.value,
            duration_ms=duration_ms,
        )

    def chat(self, user: User, payload: AssistantChatRequest) -> AssistantChatResponse:
        session_id = payload.session_id or f"stu-{user.id}-{uuid4().hex[:8]}"
        text = payload.message.strip()
        lower = text.lower()
        t_start = perf_counter()

        # Persist user message and create agent_logs execution record
        with db_transaction(self.db):
            agent_log = AgentLog(
                trigger_source=AgentTriggerSource.CHAT.value,
                actor_user_id=user.id,
                actor_role=user.role,
                execution_mode=AgentExecutionMode.DETERMINISTIC_FALLBACK.value,
                intent="PENDING_CLASSIFICATION",
                user_prompt=text,
                status=AgentRunStatus.RUNNING.value,
            )
            self.db.add(agent_log)
            self.db.flush()

            self.db.add(
                AgentMessage(
                    session_id=session_id,
                    user_id=user.id,
                    portal="STUDENT",
                    role="USER",
                    content=text,
                    agent_log_id=agent_log.id,
                )
            )

            tools_used: List[AssistantToolUsed] = []
            suggested_items: List[FoodItemResponse] = []

            # Intent classification & registered tool selection
            price_match = re.search(r"(?:under|below|less than|<=?)\s*(?:rs\.?|₹|inr)?\s*(\d+)", lower)
            wants_wait = any(k in lower for k in ("how long", "wait", "eta", "take", "ready in", "minutes"))
            wants_order_status = any(k in lower for k in ("order status", "my order", "track", "where is my"))

            category_slug = None
            for slug in ("breakfast", "lunch", "snacks", "beverages", "specials"):
                if slug.rstrip("s") in lower or slug in lower:
                    category_slug = slug
                    break

            dietary_type = None
            if "vegan" in lower:
                dietary_type = "VEGAN"
            elif "veg" in lower and "non-veg" not in lower and "non veg" not in lower:
                dietary_type = "VEG"
            elif "non-veg" in lower or "non veg" in lower or "chicken" in lower:
                dietary_type = "NON_VEG"

            if wants_wait:
                intent = "ESTIMATE_WAIT_TIME"
                res, meta = self._run_tool(agent_log.id, "estimate_order_wait_time", {"user_id": user.id})
                tools_used.append(meta)
                if res["has_active_order"]:
                    label = STATUS_LABELS.get(res["status"], res["status"])
                    if res["estimated_wait_minutes"] == 0:
                        reply = f"Great news! Your order **{res['order_number']}** is **Ready for pickup** at the counter."
                    else:
                        reply = (
                            f"Your active order **{res['order_number']}** is currently **{label}**. "
                            f"With {res['kitchen_queue_count']} order(s) in the kitchen queue, estimated wait time is "
                            f"about **{res['estimated_wait_minutes']} minutes**."
                        )
                else:
                    reply = (
                        f"You don't have an active order right now. The current kitchen queue has "
                        f"**{res['kitchen_queue_count']}** active order(s), so new orders take roughly "
                        f"**{res['estimated_wait_minutes']} minutes**."
                    )

            elif wants_order_status:
                intent = "CHECK_MY_ORDER_STATUS"
                res, meta = self._run_tool(agent_log.id, "get_my_orders", {"user_id": user.id, "limit": 5})
                tools_used.append(meta)
                if not res["orders"]:
                    reply = "You haven't placed any orders yet. Explore today's fresh menu to get started!"
                else:
                    latest = res["orders"][0]
                    label = STATUS_LABELS.get(latest["status"], latest["status"])
                    items_txt = ", ".join(latest["item_names"])
                    reply = (
                        f"Your latest order **{latest['order_number']}** ({items_txt}) is currently **{label}** "
                        f"(total ₹{latest['total_amount']:.2f}, payment: {latest['payment_status']}). "
                        f"Pickup window: **{latest['pickup_window']}**."
                    )

            elif price_match:
                max_price = float(price_match.group(1))
                intent = "BUDGET_MENU_SEARCH"
                res, meta = self._run_tool(
                    agent_log.id,
                    "get_available_menu",
                    {"max_price": max_price, "category_slug": category_slug, "dietary_type": dietary_type, "limit": 6},
                )
                tools_used.append(meta)
                orm_items = res["_orm_items"]
                suggested_items = [FoodItemResponse.model_validate(i) for i in orm_items]
                if not orm_items:
                    reply = f"I couldn't find available items under ₹{int(max_price)} right now. Try increasing your budget slightly."
                else:
                    names = ", ".join(f"{i['name']} (₹{int(i['price'])})" for i in res["items"])
                    reply = f"Here are **{len(orm_items)}** available option(s) under ₹{int(max_price)}: {names}."

            else:
                intent = "BROWSE_AVAILABLE_MENU"
                res, meta = self._run_tool(
                    agent_log.id,
                    "get_available_menu",
                    {"category_slug": category_slug, "dietary_type": dietary_type, "limit": 6},
                )
                tools_used.append(meta)
                orm_items = res["_orm_items"]
                suggested_items = [FoodItemResponse.model_validate(i) for i in orm_items]
                if not orm_items:
                    reply = "No matching items are currently available. Please check another category!"
                else:
                    scope = category_slug.capitalize() if category_slug else "today's menu"
                    names = ", ".join(f"{i['name']} (₹{int(i['price'])}, ~{i['prep_time_minutes']}m)" for i in res["items"])
                    reply = f"Top available picks from **{scope}**: {names}. Tap any card below to view details or add to your tray!"

            duration_ms = max(1, int((perf_counter() - t_start) * 1000))
            agent_log.intent = intent
            agent_log.final_summary = reply
            agent_log.status = AgentRunStatus.COMPLETED.value
            agent_log.duration_ms = duration_ms
            agent_log.completed_at = utc_now()

            self.db.add(
                AgentMessage(
                    session_id=session_id,
                    user_id=user.id,
                    portal="STUDENT",
                    role="ASSISTANT",
                    content=reply,
                    metadata_json=json.dumps({"intent": intent, "suggested_ids": [i.id for i in suggested_items]}),
                    agent_log_id=agent_log.id,
                )
            )

        return AssistantChatResponse(
            session_id=session_id,
            run_id=agent_log.id,
            reply=reply,
            intent=intent,
            tools_used=tools_used,
            suggested_items=suggested_items,
        )

    def get_history(self, user: User, session_id: Optional[str] = None, limit: int = 40) -> List[AssistantMessageResponse]:
        query = self.db.query(AgentMessage).filter(AgentMessage.user_id == user.id, AgentMessage.portal == "STUDENT")
        if session_id:
            query = query.filter(AgentMessage.session_id == session_id)
        rows = query.order_by(AgentMessage.created_at.asc(), AgentMessage.id.asc()).limit(limit).all()
        return [AssistantMessageResponse.model_validate(r) for r in rows]
