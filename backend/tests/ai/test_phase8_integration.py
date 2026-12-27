"""Phase 8 end-to-end integration tests for AI Control Center, Live Activity, Modify Approvals & Retry."""

from app.models.agent import AgentApprovalRequest
from app.models.catalog import Ingredient


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_multistep_chat_tomorrow_breakfast_and_live_activity(client):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    chat = client.post(
        "/api/v1/admin/agent/chat",
        headers=adm,
        json={"message": "Analyse tomorrow's breakfast demand."},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["task_type"] == "DEMAND"
    assert "predict_food_demand" in body["tools_invoked"]
    assert "check_inventory" in body["tools_invoked"]
    assert "generate_preparation_plan" in body["tools_invoked"]

    # Rich overview status fields
    st = client.get("/api/v1/admin/agent/status", headers=adm).json()
    for field in (
        "total_runs",
        "failed_tasks",
        "scheduled_tasks_count",
        "pending_approvals",
        "active_alerts",
        "demand_prediction_status",
        "inventory_monitoring_status",
        "last_successful_execution_at",
    ):
        assert field in st

    # Real chronological activity stream
    act = client.get("/api/v1/admin/agent/activity", headers=adm)
    assert act.status_code == 200
    assert len(act.json()) >= 3

    # Retry run safely preserves original record
    retry = client.post(f"/api/v1/admin/agent/logs/{body['run_id']}/retry", headers=adm)
    assert retry.status_code == 200
    assert retry.json()["run_id"] != body["run_id"]


def test_approval_modify_quantity_and_execute_verified(client, test_db_session):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    inv_task = client.post("/api/v1/admin/agent/run-task", headers=adm, json={"task_type": "INVENTORY"})
    assert inv_task.status_code == 200

    approvals = client.get("/api/v1/admin/agent/approvals?status=PENDING_APPROVAL", headers=adm).json()
    assert len(approvals) >= 1
    target = approvals[0]

    import json
    ing_id = json.loads(target["action_payload_json"])["ingredient_id"]
    stock_before = float(test_db_session.query(Ingredient).filter(Ingredient.id == ing_id).first().current_stock)

    # Admin overrides quantity to 7.5 and adds comment
    res = client.post(
        f"/api/v1/admin/agent/approvals/{target['id']}/approve",
        headers=adm,
        json={"modified_quantity": 7.5, "decision_note": "Adjusted for weekday demand"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "EXECUTED"
    exec_meta = json.loads(res.json()["execution_result_json"])
    assert exec_meta["verified"] is True
    assert float(exec_meta["executed_quantity"]) == 7.5

    test_db_session.expire_all()
    stock_after = float(test_db_session.query(Ingredient).filter(Ingredient.id == ing_id).first().current_stock)
    assert stock_after == stock_before + 7.5
