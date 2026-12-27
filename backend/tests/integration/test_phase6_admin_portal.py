"""Phase 6 integration tests for the Canteen Administrator Portal."""

from datetime import date, time, timedelta


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_student_blocked_from_all_admin_ops_endpoints(client):
    stu = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")
    for path in (
        "/api/v1/admin/dashboard",
        "/api/v1/admin/orders",
        "/api/v1/admin/ingredients/detailed",
        "/api/v1/admin/ingredients/restock-suggestions",
        "/api/v1/admin/preparation",
        "/api/v1/admin/wastage",
        "/api/v1/admin/reports?report_type=sales",
        "/api/v1/admin/settings",
        "/api/v1/admin/audit-logs",
    ):
        assert client.get(path, headers=stu).status_code == 403


def test_admin_dashboard_menu_crud_and_recipe_calculator(client):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    dash = client.get("/api/v1/admin/dashboard", headers=adm)
    assert dash.status_code == 200
    body = dash.json()
    assert body["completed_orders"] >= 10
    assert len(body["daily_sales_chart"]) == 7
    assert len(body["order_status_distribution"]) == 6
    assert body["low_stock_count"] >= 1

    # Menu CRUD
    created = client.post(
        "/api/v1/admin/food-items",
        headers=adm,
        json={"category_id": 2, "name": "Vegetable Pulao", "price": "95.00", "dietary_type": "VEG", "prep_time_minutes": 11},
    )
    assert created.status_code == 201
    food_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/admin/food-items/{food_id}",
        headers=adm,
        json={"price": "105.00", "available_quantity": 30},
    )
    assert updated.status_code == 200
    assert float(updated.json()["price"]) == 105.0
    assert updated.json()["available_quantity"] == 30

    sold_out = client.patch(
        f"/api/v1/admin/food-items/{food_id}/availability",
        headers=adm,
        json={"is_available": False, "available_quantity": 0},
    )
    assert sold_out.status_code == 200
    assert sold_out.json()["is_available"] is False

    # Recipe update + production calculator
    ings = client.get("/api/v1/admin/ingredients/detailed", headers=adm).json()
    rice = next(i for i in ings if i["sku"] == "ING-RICE-01")
    oil = next(i for i in ings if i["sku"] == "ING-OIL-01")
    rec_put = client.put(
        f"/api/v1/admin/recipes/{food_id}",
        headers=adm,
        json={
            "lines": [
                {"ingredient_id": rice["id"], "quantity_required": "0.150", "unit": "kg"},
                {"ingredient_id": oil["id"], "quantity_required": "0.010", "unit": "L"},
            ]
        },
    )
    assert rec_put.status_code == 200
    assert len(rec_put.json()["lines"]) == 2

    calc = client.post(f"/api/v1/admin/recipes/{food_id}/calculate", headers=adm, json={"planned_quantity": 20})
    assert calc.status_code == 200
    rice_req = next(c for c in calc.json() if c["ingredient_id"] == rice["id"])
    assert float(rice_req["required_total"]) == 3.0

    # Soft deactivate
    deact = client.delete(f"/api/v1/admin/food-items/{food_id}", headers=adm)
    assert deact.status_code == 200


def test_inventory_prep_wastage_reports_settings_and_audit(client):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    # Restock low ingredient & verify transaction ledger
    suggestions = client.get("/api/v1/admin/ingredients/restock-suggestions", headers=adm).json()
    assert len(suggestions) >= 1
    ing_id = suggestions[0]["ingredient_id"]
    before = float(suggestions[0]["current_stock"])

    adj = client.post(
        f"/api/v1/admin/ingredients/{ing_id}/adjust",
        headers=adm,
        json={"change_type": "RESTOCK", "quantity": "5.000", "reason": "Morning supplier delivery"},
    )
    assert adj.status_code == 200
    assert float(adj.json()["current_stock"]) == before + 5.0

    txs = client.get(f"/api/v1/admin/ingredients/{ing_id}/transactions", headers=adm).json()
    assert txs[0]["change_type"] == "RESTOCK"

    # Pickup slot create
    slot = client.post(
        "/api/v1/admin/pickup-slots",
        headers=adm,
        json={
            "slot_date": str(date.today() + timedelta(days=3)),
            "start_time": "14:00:00",
            "end_time": "14:30:00",
            "meal_window": "LUNCH",
            "max_capacity": 20,
        },
    )
    assert slot.status_code == 201

    # Preparation batch create & complete
    food_id = client.get("/api/v1/food-items?page_size=1").json()["items"][0]["id"]
    prep = client.post(
        "/api/v1/admin/preparation",
        headers=adm,
        json={"food_item_id": food_id, "batch_date": str(date.today()), "meal_window": "LUNCH", "planned_quantity": 25},
    )
    assert prep.status_code == 201
    prep_done = client.patch(
        f"/api/v1/admin/preparation/{prep.json()['id']}",
        headers=adm,
        json={"status": "COMPLETED", "actual_quantity": 24, "remaining_quantity": 2},
    )
    assert prep_done.status_code == 200
    assert prep_done.json()["status"] == "COMPLETED"

    # Wastage log & summary
    waste = client.post(
        "/api/v1/admin/wastage",
        headers=adm,
        json={
            "source_type": "FOOD_ITEM",
            "food_item_id": food_id,
            "quantity": "2.000",
            "unit": "portions",
            "reason": "OVER_PREP",
            "notes": "Unsold end of lunch batch",
        },
    )
    assert waste.status_code == 201
    assert float(waste.json()["estimated_cost_loss"]) > 0

    w_sum = client.get("/api/v1/admin/wastage", headers=adm).json()
    assert float(w_sum["daily_loss"]) > 0

    # Reports & CSV export
    rep = client.get("/api/v1/admin/reports?report_type=sales", headers=adm)
    assert rep.status_code == 200
    csv_res = client.get("/api/v1/admin/reports/export?report_type=sales", headers=adm)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]

    # Settings update + audit logs
    upd_set = client.patch(
        "/api/v1/admin/settings",
        headers=adm,
        json={"updates": {"canteen_name": "SmartCanteen Central", "prep_safety_buffer_percent": "12"}},
    )
    assert upd_set.status_code == 200
    assert any(s["key"] == "canteen_name" and s["value"] == "SmartCanteen Central" for s in upd_set.json())

    logs = client.get("/api/v1/admin/audit-logs", headers=adm).json()
    actions = {l["action"] for l in logs}
    assert "INVENTORY_ADJUSTED" in actions
    assert "WASTAGE_LOGGED" in actions
    assert "SETTINGS_UPDATED" in actions
