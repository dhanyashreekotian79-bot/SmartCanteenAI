"""Phase 5 end-to-end student portal journey & AI assistant isolation tests."""

from app.models.agent import AgentLog, AgentToolCall
from app.models.catalog import Ingredient, InventoryTransaction


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_complete_student_ordering_and_feedback_journey(client, test_db_session):
    # 1. Register new student
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ishaan Rao",
            "student_code": "STU-2026-505",
            "email": "ishaan.rao@campus.edu",
            "phone": "+91-9876001122",
            "password": "StudentJourney2026",
        },
    )
    assert reg.status_code == 201
    stu_headers = _headers(reg.json()["access_token"])
    adm_headers = _headers(_login(client, "admin@smartcanteen.demo", "AdminDemo@2026"))

    # 2. Browse food items & grabMasala Dosa + Masala Cutting Chai
    dosa_res = client.get("/api/v1/food-items?search=Masala%20Dosa")
    assert dosa_res.status_code == 200
    dosa = dosa_res.json()["items"][0]
    chai = client.get("/api/v1/food-items?search=Cutting%20Chai").json()["items"][0]

    # Track ingredient stock before order
    batter_before = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-BATT-01").first().current_stock

    # 3. Add items to persistent cart & update quantity
    add1 = client.post("/api/v1/cart/items", headers=stu_headers, json={"food_item_id": dosa["id"], "quantity": 1})
    assert add1.status_code == 200
    add2 = client.post("/api/v1/cart/items", headers=stu_headers, json={"food_item_id": chai["id"], "quantity": 2})
    assert add2.status_code == 200
    cart = add2.json()
    assert cart["item_count"] == 3
    assert float(cart["subtotal_amount"]) == float(dosa["price"]) + 2 * float(chai["price"])
    assert float(cart["total_amount"]) > float(cart["subtotal_amount"])

    # 4. Fetch available pickup slot
    slots = client.get("/api/v1/pickup-slots?available_only=true")
    assert slots.status_code == 200
    slot = slots.json()[0]
    rem_before = slot["remaining_capacity"]

    # 5. Checkout (strictly PAY_AT_COUNTER / PENDING payment status until confirmed!)
    checkout = client.post(
        "/api/v1/orders/checkout",
        headers=stu_headers,
        json={"pickup_slot_id": slot["id"], "payment_method": "PAY_AT_COUNTER", "special_instructions": "Crispy dosa"},
    )
    assert checkout.status_code == 201
    order = checkout.json()
    assert order["order_number"].startswith("SC-")
    assert order["status"] == "PENDING"
    assert order["payment_status"] == "PENDING"

    # Cart cleared, slot decremented, ingredient stock deducted & ledger written
    assert client.get("/api/v1/cart", headers=stu_headers).json()["item_count"] == 0
    test_db_session.expire_all()
    batter_after = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-BATT-01").first().current_stock
    assert batter_after < batter_before
    ledger = (
        test_db_session.query(InventoryTransaction)
        .filter(InventoryTransaction.reference_type == "ORDER", InventoryTransaction.reference_id == order["id"])
        .all()
    )
    assert len(ledger) >= 1

    slots_after = client.get("/api/v1/pickup-slots?available_only=true").json()
    updated_slot = next(s for s in slots_after if s["id"] == slot["id"])
    assert updated_slot["remaining_capacity"] == rem_before - 1

    # 6. Progress order through full lifecycle (admin)
    for next_status in ("CONFIRMED", "PREPARING", "READY", "COMPLETED"):
        upd = client.patch(
            f"/api/v1/admin/orders/{order['id']}/status",
            headers=adm_headers,
            json={"status": next_status},
        )
        assert upd.status_code == 200
        assert upd.json()["status"] == next_status

    # Verify student received notifications and can inspect timeline
    tracked = client.get(f"/api/v1/orders/{order['id']}", headers=stu_headers)
    assert tracked.status_code == 200
    assert len(tracked.json()["status_history"]) == 5
    notifs = client.get("/api/v1/notifications", headers=stu_headers).json()
    assert notifs["unread_count"] >= 4

    # Mark notifications read
    assert client.post("/api/v1/notifications/read-all", headers=stu_headers).status_code == 200
    assert client.get("/api/v1/notifications", headers=stu_headers).json()["unread_count"] == 0

    # 7. Submit feedback on completed order
    fb = client.post(
        f"/api/v1/orders/{order['id']}/feedback",
        headers=stu_headers,
        json={"rating": 5, "comment": "Hot, crisp, and zero wait!"},
    )
    assert fb.status_code == 201
    assert fb.json()["rating"] == 5

    # Duplicate feedback rejected
    fb_dup = client.post(
        f"/api/v1/orders/{order['id']}/feedback",
        headers=stu_headers,
        json={"rating": 4},
    )
    assert fb_dup.status_code == 409

    # 8. Dashboard & Reorder work cleanly
    dash = client.get("/api/v1/student/dashboard", headers=stu_headers)
    assert dash.status_code == 200
    assert dash.json()["total_orders_placed"] == 1
    assert len(dash.json()["recommended_items"]) >= 1
    assert dash.json()["canteen_info"]["open_time"]

    reorder = client.post(f"/api/v1/orders/{order['id']}/reorder", headers=stu_headers)
    assert reorder.status_code == 200
    assert reorder.json()["added_count"] == 2


def test_cancel_pending_order_restores_stock_and_enforces_ownership(client, test_db_session):
    stu_a = _headers(_login(client, "aarav@smartcanteen.demo", "StudentDemo@2026"))
    stu_b = _headers(_login(client, "priya@smartcanteen.demo", "StudentDemo@2026"))

    poha = client.get("/api/v1/food-items?search=Indori%20Poha").json()["items"][0]
    poha_stock_before = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-POHA-01").first().current_stock
    client.post("/api/v1/cart/items", headers=stu_a, json={"food_item_id": poha["id"], "quantity": 2})
    slot = client.get("/api/v1/pickup-slots?available_only=true").json()[0]
    order = client.post(
        "/api/v1/orders/checkout",
        headers=stu_a,
        json={"pickup_slot_id": slot["id"], "payment_method": "PAY_AT_COUNTER"},
    ).json()

    # Student B blocked from viewing or cancelling Student A's order
    assert client.get(f"/api/v1/orders/{order['id']}", headers=stu_b).status_code == 403
    assert client.post(f"/api/v1/orders/{order['id']}/cancel", headers=stu_b, json={}).status_code == 403

    # Student A cancels own PENDING counter order -> stock restored
    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=stu_a, json={"reason": "Changed plans"})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    test_db_session.expire_all()
    poha_stock_after = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-POHA-01").first().current_stock
    assert poha_stock_after == poha_stock_before


def test_student_ai_assistant_uses_registered_tools_and_isolates_orders(client, test_db_session):
    stu_headers = _headers(_login(client, "aarav@smartcanteen.demo", "StudentDemo@2026"))

    r1 = client.post("/api/v1/ai/assistant/chat", headers=stu_headers, json={"message": "What can I eat under ₹50?"})
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["intent"] == "BUDGET_MENU_SEARCH"
    assert any(t["tool_name"] == "get_available_menu" for t in body1["tools_used"])
    assert all(float(i["price"]) <= 50 for i in body1["suggested_items"])

    r2 = client.post("/api/v1/ai/assistant/chat", headers=stu_headers, json={"message": "What is my order status?"})
    assert r2.status_code == 200
    assert any(t["tool_name"] == "get_my_orders" for t in r2.json()["tools_used"])

    r3 = client.post("/api/v1/ai/assistant/chat", headers=stu_headers, json={"message": "How long will my order take?"})
    assert r3.status_code == 200
    assert any(t["tool_name"] == "estimate_order_wait_time" for t in r3.json()["tools_used"])

    # Verify audit trail recorded in agent_logs & agent_tool_calls
    assert test_db_session.query(AgentLog).count() >= 3
    assert test_db_session.query(AgentToolCall).count() >= 3
    hist = client.get("/api/v1/ai/assistant/history", headers=stu_headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 6
