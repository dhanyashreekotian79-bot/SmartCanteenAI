"""Phase 2 integration tests: DB integrity, auth, logout revocation, RBAC, catalog, seeding."""

from sqlalchemy import inspect

from app.core.database import Base
from scripts.seed_db import seed_all


EXPECTED_TABLES = {
    "users",
    "revoked_tokens",
    "audit_logs",
    "food_categories",
    "food_items",
    "suppliers",
    "ingredients",
    "recipes",
    "inventory_transactions",
    "pickup_slots",
    "carts",
    "cart_items",
    "orders",
    "order_items",
    "order_status_history",
    "food_preparation",
    "food_wastage",
    "feedback",
    "notifications",
    "agent_logs",
    "agent_tool_calls",
    "agent_approval_requests",
    "demand_predictions",
    "agent_messages",
    "scheduled_job_runs",
    "system_settings",
}


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_health_and_database_connection(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True


def test_all_expected_tables_exist(test_db_session):
    inspector = inspect(test_db_session.get_bind())
    actual_tables = set(inspector.get_table_names())
    missing = EXPECTED_TABLES - actual_tables
    assert not missing, f"Missing tables: {missing}"
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_seed_is_idempotent(test_db_session):
    first = seed_all(db=test_db_session)
    second = seed_all(db=test_db_session)
    assert first == second
    assert first["food_categories"] == 5
    assert first["food_items"] == 18
    assert first["suppliers"] == 4
    assert first["ingredients"] >= 20
    assert first["recipes"] >= 30
    assert first["orders"] == 18


def test_student_registration_ignores_client_role(client):
    payload = {
        "full_name": "Neha Kapoor",
        "email": "neha.kapoor@campus.edu",
        "password": "StrongPassword123",
        "student_code": "STU-2026-999",
        "role": "ADMIN",  # Malicious attempt to self-escalate
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["user"]["role"] == "STUDENT"
    assert data["user"]["email"] == "neha.kapoor@campus.edu"
    assert data["access_token"]
    assert "password_hash" not in data["user"]

    # Duplicate email rejected
    dup = client.post("/api/v1/auth/register", json=payload)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_EXISTS"


def test_registration_rejects_weak_password(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak User",
            "email": "weak@campus.edu",
            "password": "onlyletters",
        },
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_and_user_retrieval(client):
    bad = _login(client, "aarav@smartcanteen.demo", "WrongPassword1")
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    good = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")
    assert good.status_code == 200
    token = good.json()["access_token"]

    # Unauthenticated /me rejected
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    # Authenticated /me returns exact DB user
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "aarav@smartcanteen.demo"
    assert me.json()["role"] == "STUDENT"

    # Profile update ignores role escalation attempt
    upd = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"phone": "+91-9999988888", "role": "ADMIN"},
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "+91-9999988888"
    assert upd.json()["role"] == "STUDENT"


def test_logout_revokes_token_server_side(client):
    login_res = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Valid before logout
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    # Logout revokes jti
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Reusing revoked token must fail with 401 TOKEN_REVOKED
    after = client.get("/api/v1/auth/me", headers=headers)
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "TOKEN_REVOKED"


def test_role_based_authorization_enforced(client):
    stu_token = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026").json()["access_token"]
    adm_token = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026").json()["access_token"]
    stu_headers = {"Authorization": f"Bearer {stu_token}"}
    adm_headers = {"Authorization": f"Bearer {adm_token}"}

    # Student blocked from every admin endpoint
    for path in ("/api/v1/admin/overview", "/api/v1/admin/users", "/api/v1/admin/ingredients", "/api/v1/admin/suppliers"):
        assert client.get(path, headers=stu_headers).status_code == 403

    create_attempt = client.post(
        "/api/v1/admin/food-items",
        headers=stu_headers,
        json={"category_id": 1, "name": "Unauthorized Dish", "price": 50},
    )
    assert create_attempt.status_code == 403

    # Admin permitted and gets live DB counts
    overview = client.get("/api/v1/admin/overview", headers=adm_headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body["total_admins"] == 1
    assert body["total_students"] == 4
    assert body["total_food_items"] == 18
    assert body["total_orders"] == 18

    assert client.get("/api/v1/admin/ingredients", headers=adm_headers).status_code == 200
    assert client.get("/api/v1/admin/suppliers", headers=adm_headers).status_code == 200


def test_food_categories_and_items_retrieval(client):
    cats = client.get("/api/v1/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 5

    all_items = client.get("/api/v1/food-items?page=1&page_size=10")
    assert all_items.status_code == 200
    body = all_items.json()
    assert body["total"] == 18
    assert len(body["items"]) == 10
    assert body["total_pages"] == 2

    # Filter by dietary & search
    vegan = client.get("/api/v1/food-items?dietary_type=VEGAN")
    assert vegan.status_code == 200
    assert vegan.json()["total"] >= 5
    assert all(i["dietary_type"] == "VEGAN" for i in vegan.json()["items"])

    search = client.get("/api/v1/food-items?search=dosa")
    assert search.status_code == 200
    assert search.json()["items"][0]["name"] == "Masala Dosa"

    # Detail includes recipe ingredients
    dosa_id = search.json()["items"][0]["id"]
    detail = client.get(f"/api/v1/food-items/{dosa_id}")
    assert detail.status_code == 200
    assert len(detail.json()["recipe_ingredients"]) >= 3

    # Unknown item returns 404
    missing = client.get("/api/v1/food-items/999999")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "FOOD_ITEM_NOT_FOUND"


def test_swagger_openapi_docs_available(client):
    assert client.get("/docs").status_code == 200
    openapi = client.get("/api/v1/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/logout" in paths
    assert "/api/v1/food-items" in paths
