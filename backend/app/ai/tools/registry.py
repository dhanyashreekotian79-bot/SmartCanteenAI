"""Formal Tool Registry & execution engine for SmartCanteen Intelligent Manager."""

from dataclasses import dataclass
import json
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional, Set, Type

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.models.agent import AgentToolCall
from app.models.enums import ToolSafetyLevel


class ToolExecutionError(Exception):
    """Raised when tool validation, permission, timeout, or execution fails."""


@dataclass
class ToolDefinition:
    name: str
    agent_name: str
    description: str
    input_schema: Type[BaseModel]
    output_summary: str
    safety_level: ToolSafetyLevel
    allowed_roles: Set[str]
    timeout_seconds: float
    handler: Callable[..., Dict[str, Any]]


class ToolRegistry:
    """Central registry enforcing schema validation, RBAC, timeouts, and logging."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition:
        if name not in self._tools:
            raise ToolExecutionError(f"Tool '{name}' is not registered.")
        return self._tools[name]

    def list_catalog(self, role: Optional[str] = None) -> List[Dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for tool in sorted(self._tools.values(), key=lambda t: (t.agent_name, t.name)):
            if role and role not in tool.allowed_roles:
                continue
            out.append(
                {
                    "name": tool.name,
                    "agent_name": tool.agent_name,
                    "description": tool.description,
                    "safety_level": tool.safety_level.value,
                    "allowed_roles": sorted(tool.allowed_roles),
                    "timeout_seconds": tool.timeout_seconds,
                    "input_schema": tool.input_schema.model_json_schema(),
                    "output_summary": tool.output_summary,
                }
            )
        return out

    def execute(
        self,
        *,
        db: Session,
        tool_name: str,
        raw_args: Dict[str, Any],
        actor_role: str,
        agent_log_id: Optional[int] = None,
        context_user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        tool = self.get(tool_name)

        # Permission enforcement
        if actor_role not in tool.allowed_roles:
            if agent_log_id is not None:
                db.add(
                    AgentToolCall(
                        agent_log_id=agent_log_id,
                        tool_name=tool.name,
                        safety_level=tool.safety_level.value,
                        input_json=json.dumps(raw_args, default=str),
                        output_json=json.dumps({"error": "Permission denied"}),
                        execution_status="BLOCKED",
                        verification_status="NOT_APPLICABLE",
                        verification_note=f"Role {actor_role} not allowed for {tool.name}",
                        duration_ms=0,
                    )
                )
            raise ToolExecutionError(f"Role '{actor_role}' is not authorized to invoke '{tool.name}'.")

        # Strict Pydantic input validation
        try:
            validated = tool.input_schema.model_validate(raw_args)
        except ValidationError as exc:
            raise ToolExecutionError(f"Invalid arguments for '{tool.name}': {exc.errors()}") from exc

        t0 = perf_counter()
        exec_status = "SUCCESS"
        verify_status = "VERIFIED"
        verify_note = "Python tool executed cleanly within timeout."
        result: Dict[str, Any] = {}

        try:
            kwargs = validated.model_dump()
            if context_user_id is not None and "user_id" in kwargs and actor_role == "STUDENT":
                kwargs["user_id"] = context_user_id  # hard scope for student callers
            result = tool.handler(db, **kwargs)
            elapsed = perf_counter() - t0
            if elapsed > tool.timeout_seconds:
                verify_status = "FAILED"
                verify_note = f"Completed over timeout budget ({elapsed:.2f}s > {tool.timeout_seconds}s)"
        except Exception as exc:
            exec_status = "ERROR"
            verify_status = "FAILED"
            verify_note = str(exc)
            result = {"error": str(exc)}
            raise
        finally:
            duration_ms = max(1, int((perf_counter() - t0) * 1000))
            if agent_log_id is not None:
                safe_out = {k: v for k, v in result.items() if not str(k).startswith("_")}
                db.add(
                    AgentToolCall(
                        agent_log_id=agent_log_id,
                        tool_name=tool.name,
                        safety_level=tool.safety_level.value,
                        input_json=json.dumps(validated.model_dump(), default=str),
                        output_json=json.dumps(safe_out, default=str)[:4000],
                        execution_status=exec_status,
                        verification_status=verify_status,
                        verification_note=verify_note,
                        duration_ms=duration_ms,
                    )
                )

        return result
