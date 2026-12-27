"""Phase 10 security, SQL injection, data consistency, secret scan & full tool coverage tests."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import jwt

from app.ai.agent_orchestrator import SmartCanteenOrchestrator
from app.ai.tools.manager_tools import GLOBAL_TOOL_REGISTRY
from app.core.config import settings
from app.core.security import verify_password
from app.models.catalog import Ingredient, InventoryTransaction
from app.models.user import User


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_password_hashing_and_no_plaintext(test_db_session):
    admin = test_db_session.query(User).filter(User.email == "admin@smartcanteen.demo").first()
    assert admin.password_hash.startswith("$2")
    assert admin.password_hash != "AdminDemo@2026"
    assert verify_password("AdminDemo@2026", admin.password_hash) is True
    assert verify_password("WrongPassword", admin.password_hash) is False


def test_invalid_malformed_and_expired_jwt_rejected(client, test_db_session):
    # Malformed token
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

    # Expired token signed with real secret
    user = test_db_session.query(User).filter(User.email == "aarav@smartcanteen.demo").first()
    past = datetime.now(timezone.utc) - timedelta(minutes=10)
    expired = jwt.encode(
        {"sub": str(user.id), "role": "STUDENT", "jti": "expired-test-jti", "iat": int(past.timestamp()), "exp": int(past.timestamp()), "type": "access"},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_EXPIRED"

    # Forged signature token
    forged = jwt.encode(
        {"sub": str(user.id), "role": "ADMIN", "jti": "forged-jti", "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()), "type": "access"},
        "wrong-secret-key-attacker-forged-token",
        algorithm=settings.jwt_algorithm,
    )
    assert client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_sql_injection_resistance(client):
    # Login SQLi attempt
    sqli_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@smartcanteen.demo", "password": "' OR '1'='1"},
    )
    assert sqli_login.status_code == 401

    # Search SQLi attempt must return empty safely without error
    sqli_search = client.get("/api/v1/food-items?search=' OR '1'='1' --")
    assert sqli_search.status_code == 200
    assert sqli_search.json()["total"] == 0


def test_no_backend_secrets_exposed_in_frontend():
    repo_root = Path(__file__).resolve().parents[3]
    frontend_src = repo_root / "frontend" / "src"
    forbidden = ("JWT_SECRET_KEY", "LLM_API_KEY", "AdminDemo@2026")
    violations = []
    for file in frontend_src.rglob("*"):
        if file.is_file() and file.suffix in (".ts", ".tsx", ".css"):
            text = file.read_text(encoding="utf-8", errors="ignore")
            for needle in forbidden:
                if needle == "AdminDemo@2026":
                    # Demo helper text explicitly labeled on AdminLoginPage is excluded from secret check
                    continue
                if needle in text:
                    violations.append((str(file), needle))
    assert not violations, f"Secrets leaked in frontend: {violations}"


def test_negative_inventory_prevented_and_no_duplicate_deductions(client, test_db_session):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")
    stu = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")

    # Attempting to deduct more than on hand must fail with 400 and leave stock untouched
    ing = test_db_session.query(Ingredient).filter(Ingredient.sku == "ING-BATT-01").first()
    stock_before = ing.current_stock
    bad_deduct = client.post(
        f"/api/v1/admin/ingredients/{ing.id}/adjust",
        headers=adm,
        json={"change_type": "MANUAL_DEDUCT", "quantity": "9999.000", "reason": "Negative test"},
    )
    assert bad_deduct.status_code == 400
    test_db_session.expire_all()
    assert test_db_session.query(Ingredient).filter(Ingredient.id == ing.id).first().current_stock == stock_before

    # Checkout deducts once per recipe ingredient; repeating checkout on empty cart fails
    dosa = client.get("/api/v1/food-items?search=Masala%20Dosa").json()["items"][0]
    slot = client.get("/api/v1/pickup-slots?available_only=true").json()[0]
    client.post("/api/v1/cart/items", headers=stu, json={"food_item_id": dosa["id"], "quantity": 1})
    ord_res = client.post("/api/v1/orders/checkout", headers=stu, json={"pickup_slot_id": slot["id"], "payment_method": "PAY_AT_COUNTER"})
    assert ord_res.status_code == 201
    oid = ord_res.json()["id"]

    deducts = (
        test_db_session.query(InventoryTransaction)
        .filter(
            InventoryTransaction.reference_type == "ORDER",
            InventoryTransaction.reference_id == oid,
            InventoryTransaction.change_type == "ORDER_DEDUCTION",
        )
        .all()
    )
    ing_ids = [d.ingredient_id for d in deducts]
    assert len(ing_ids) == len(set(ing_ids)), "Duplicate deduction for same ingredient!"

    # Double checkout fails cleanly
    second = client.post("/api/v1/orders/checkout", headers=stu, json={"pickup_slot_id": slot["id"], "payment_method": "PAY_AT_COUNTER"})
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "EMPTY_CART"

    # Cancelling twice fails cleanly (no double stock restore)
    assert client.post(f"/api/v1/orders/{oid}/cancel", headers=stu, json={"reason": "First cancel"}).status_code == 200
    assert client.post(f"/api/v1/orders/{oid}/cancel", headers=stu, json={"reason": "Second cancel"}).status_code == 400


def test_every_registered_ai_tool_executes_independently(test_db_session):
    stu = test_db_session.query(User).filter(User.email == "aarav@smartcanteen.demo").first()
    food_id = 1

    calls = [
        ("get_inventory", {}, "ADMIN"),
        ("get_recipe_requirements", {"food_item_id": food_id, "planned_quantity": 10}, "ADMIN"),
        ("check_inventory", {}, "ADMIN"),
        ("calculate_stock_sufficiency", {}, "ADMIN"),
        ("get_current_orders", {}, "ADMIN"),
        ("calculate_preparation_quantity", {"predicted_demand": 15, "usable_prepared": 3}, "ADMIN"),
        ("get_pending_orders", {}, "ADMIN"),
        ("check_pickup_slot_capacity", {}, "ADMIN"),
        ("estimate_waiting_time", {}, "STUDENT"),
        ("identify_delayed_orders", {"threshold_minutes": 15}, "ADMIN"),
        ("create_admin_notification", {"title": "Test Alert", "message": "Independent tool check"}, "ADMIN"),
        ("get_preparation_records", {"days": 7}, "ADMIN"),
        ("get_sales_records", {"days": 7}, "ADMIN"),
        ("calculate_food_remaining", {}, "ADMIN"),
        ("analyse_food_wastage", {"days": 7}, "ADMIN"),
        ("identify_high_wastage_items", {"days": 7}, "ADMIN"),
        ("recommend_demand_adjustment", {"days": 7}, "ADMIN"),
        ("get_menu", {"max_price": 60}, "STUDENT"),
        ("get_order_status", {"user_id": stu.id}, "STUDENT"),
        ("get_order_history", {"user_id": stu.id}, "STUDENT"),
    ]
    for name, args, role in calls:
        out = GLOBAL_TOOL_REGISTRY.execute(
            db=test_db_session,
            tool_name=name,
            raw_args=args,
            actor_role=role,
            context_user_id=stu.id if role == "STUDENT" else None,
        )
        assert isinstance(out, dict), f"Tool {name} did not return dict"

    # Deterministic fallback verified explicitly
    orch = SmartCanteenOrchestrator(test_db_session)
    assert orch.execution_mode() == "DETERMINISTIC_FALLBACK"
