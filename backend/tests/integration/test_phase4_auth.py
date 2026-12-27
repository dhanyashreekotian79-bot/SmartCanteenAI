"""Phase 4 authentication, session expiry/remember-me, forgot-password & landing API tests."""


def test_registration_with_phone_and_duplicate_student_code(client):
    payload = {
        "full_name": "Kavya Menon",
        "student_code": "STU-2026-404",
        "email": "kavya.menon@campus.edu",
        "phone": "+91-9876543210",
        "password": "CampusUser2026",
        "role": "ADMIN",  # Must always be ignored
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    user = res.json()["user"]
    assert user["role"] == "STUDENT"
    assert user["phone"] == "+91-9876543210"
    assert user["student_code"] == "STU-2026-404"

    # Duplicate student code rejected
    dup_code = client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "another.email@campus.edu"},
    )
    assert dup_code.status_code == 409
    assert dup_code.json()["error"]["code"] == "STUDENT_CODE_EXISTS"


def test_remember_me_extends_token_ttl(client):
    normal = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@smartcanteen.demo", "password": "StudentDemo@2026", "remember_me": False},
    )
    assert normal.status_code == 200

    remembered = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav@smartcanteen.demo", "password": "StudentDemo@2026", "remember_me": True},
    )
    assert remembered.status_code == 200
    assert remembered.json()["expires_in_seconds"] == 24 * 60 * 60
    assert remembered.json()["expires_in_seconds"] > normal.json()["expires_in_seconds"]


def test_forgot_password_non_enumerating_response(client):
    existing = client.post("/api/v1/auth/forgot-password", json={"email": "aarav@smartcanteen.demo"})
    missing = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@campus.edu"})
    assert existing.status_code == 200
    assert missing.status_code == 200
    assert existing.json() == missing.json()
    assert existing.json()["reset_configured"] is False


def test_landing_page_featured_items_and_categories(client):
    cats = client.get("/api/v1/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 5

    featured = client.get("/api/v1/food-items?featured_only=true&page_size=6")
    assert featured.status_code == 200
    assert featured.json()["total"] >= 4
    assert all(item["is_featured"] is True for item in featured.json()["items"])
