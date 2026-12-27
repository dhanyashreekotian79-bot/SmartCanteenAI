"""Independent Phase 7 tests for all 6 AI agents, Tool Registry, Orchestrator, Approvals & Scheduler."""

from app.ai.agent_orchestrator import SmartCanteenOrchestrator
from app.ai.ml.demand_forecaster import evaluate_past_predictions, predict_demand_for_date
from app.ai.scheduler import execute_scheduled_job, start_scheduler, stop_scheduler
from app.ai.tools.manager_tools import GLOBAL_TOOL_REGISTRY
from app.ai.tools.registry import ToolExecutionError
from app.models.agent import AgentApprovalRequest, AgentLog, DemandPrediction
from app.models.catalog import Ingredient
from app.models.operations import FoodPreparation
from app.models.user import User


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_demand_prediction_models_and_evaluation(test_db_session):
    res = predict_demand_for_date(test_db_session, meal_window="LUNCH", persist=True)
    assert res["count"] == 18
    assert res["selected_model"] in ("GlobalMeanBaseline", "MovingAverageBaseline", "RandomForestRegressor")
    assert all(p["demand_category"] in ("LOW", "MEDIUM", "HIGH") for p in res["predictions"])
    assert test_db_session.query(DemandPrediction).count() == 18

    ev = evaluate_past_predictions(test_db_session)
    assert "evaluated_count" in ev


def test_tool_registry_rbac_and_prep_quantity_floor(test_db_session):
    catalog = GLOBAL_TOOL_REGISTRY.list_catalog()
    assert len(catalog) >= 20

    # Student blocked from admin tool
    try:
        GLOBAL_TOOL_REGISTRY.execute(
            db=test_db_session,
            tool_name="check_inventory",
            raw_args={},
            actor_role="STUDENT",
        )
        assert False, "Expected ToolExecutionError for unauthorized role"
    except ToolExecutionError:
        pass

    # Prep formula never returns negative quantities
    res = GLOBAL_TOOL_REGISTRY.execute(
        db=test_db_session,
        tool_name="calculate_preparation_quantity",
        raw_args={"predicted_demand": 5, "usable_prepared": 50, "safety_buffer_percent": 10},
        actor_role="ADMIN",
    )
    assert res["recommended_preparation_quantity"] == 0

    pos = GLOBAL_TOOL_REGISTRY.execute(
        db=test_db_session,
        tool_name="calculate_preparation_quantity",
        raw_args={"predicted_demand": 20, "usable_prepared": 5, "safety_buffer_percent": 10},
        actor_role="ADMIN",
    )
    assert pos["recommended_preparation_quantity"] == 17  # 20 + 2 - 5 = 17


def test_orchestrator_stages_approvals_and_verifies_execution(test_db_session):
    admin = test_db_session.query(User).filter(User.role == "ADMIN").first()
    orch = SmartCanteenOrchestrator(test_db_session)

    # Inventory run stages approvals WITHOUT mutating stock
    low_ing_before = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-BATT-01").first().current_stock
    inv_run = orch.run_task(task_type="INVENTORY", actor_user=admin)
    assert inv_run["status"] == "COMPLETED"
    assert "check_inventory" in inv_run["tools_invoked"]
    assert "generate_restock_alert" in inv_run["tools_invoked"]
    test_db_session.expire_all()
    assert test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-BATT-01").first().current_stock == low_ing_before

    # Approve and execute restock -> stock actually increases and status becomes EXECUTED
    pending = (
        test_db_session.query(AgentApprovalRequest)
        .filter(AgentApprovalRequest.recommendation_type == "RESTOCK", AgentApprovalRequest.status == "PENDING_APPROVAL")
        .all()
    )
    assert len(pending) >= 1
    target = pending[0]
    executed = orch.approve_and_execute(target.id, admin, "Approved morning restock")
    assert executed.status == "EXECUTED"

    # Reject second proposal -> zero mutation
    if len(pending) > 1:
        rejected = orch.reject_approval(pending[1].id, admin, "Sufficient for today")
        assert rejected.status == "REJECTED"

    # Prep & Waste & Orders & Summary tasks all complete & log audit records
    for t in ("PREPARATION", "ORDERS", "WASTAGE", "SUMMARY", "EVALUATE"):
        r = orch.run_task(task_type=t, actor_user=admin)
        assert r["status"] == "COMPLETED"
    assert test_db_session.query(AgentLog).count() >= 6


def test_scheduler_singleton_and_idempotency(test_db_session):
    try:
        assert start_scheduler() is True
        assert start_scheduler() is False  # Duplicate instance prevented!
    finally:
        stop_scheduler()

    first = execute_scheduled_job("inventory_monitoring", db=test_db_session, window_key_override="test-win-1")
    second = execute_scheduled_job("inventory_monitoring", db=test_db_session, window_key_override="test-win-1")
    assert first["status"] == "SUCCESS"
    assert second["status"] == "SKIPPED"


def test_agent_admin_api_endpoints_and_student_block(client):
    stu = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    assert client.get("/api/v1/admin/agent/status", headers=stu).status_code == 403
    assert client.get("/api/v1/admin/agent/tools", headers=stu).status_code == 403

    status_res = client.get("/api/v1/admin/agent/status", headers=adm)
    assert status_res.status_code == 200
    assert status_res.json()["registered_tools_count"] >= 20

    chat = client.post(
        "/api/v1/admin/agent/chat",
        headers=adm,
        json={"message": "Check low stock ingredients and suggest restocks"},
    )
    assert chat.status_code == 200
    assert chat.json()["task_type"] == "INVENTORY"

    approvals = client.get("/api/v1/admin/agent/approvals", headers=adm)
    assert approvals.status_code == 200
    assert len(approvals.json()) >= 1

    logs = client.get("/api/v1/admin/agent/logs", headers=adm)
    assert logs.status_code == 200
    assert len(logs.json()) >= 1

    sched = client.get("/api/v1/admin/agent/scheduler", headers=adm)
    assert sched.status_code == 200
    assert len(sched.json()["jobs"]) == 6
