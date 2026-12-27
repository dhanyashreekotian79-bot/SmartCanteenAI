"""Tests for student dashboard general feedback and unified admin feedback view."""

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_student_dashboard_feedback_visible_to_admin(client: TestClient) -> None:
    student_headers = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")
    admin_headers = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")

    # Invalid rating rejected
    bad = client.post(
        "/api/v1/student/feedback",
        json={"rating": 6, "category": "FOOD_QUALITY", "comment": "Too high"},
        headers=student_headers,
    )
    assert bad.status_code == 422

    # Valid submission from student dashboard
    created = client.post(
        "/api/v1/student/feedback",
        json={"rating": 5, "category": "FOOD_QUALITY", "comment": "Hot masala dosa and fast pickup!"},
        headers=student_headers,
    )
    assert created.status_code == 201, created.text
    fb = created.json()
    assert fb["rating"] == 5
    assert fb["category"] == "FOOD_QUALITY"

    # Student can see their own feedback
    mine = client.get("/api/v1/student/feedback", headers=student_headers)
    assert mine.status_code == 200
    assert any(item["comment"] == "Hot masala dosa and fast pickup!" for item in mine.json())

    # Student cannot access admin feedback list
    forbidden = client.get("/api/v1/admin/feedback", headers=student_headers)
    assert forbidden.status_code == 403

    # Admin sees BOTH dashboard feedback and seeded order feedback
    admin_res = client.get("/api/v1/admin/feedback", headers=admin_headers)
    assert admin_res.status_code == 200, admin_res.text
    data = admin_res.json()
    assert data["total_count"] >= 7  # 6 seeded order feedback + 1 new dashboard feedback
    assert 1.0 <= data["avg_rating"] <= 5.0
    assert any(
        i["source"] == "DASHBOARD" and i["comment"] == "Hot masala dosa and fast pickup!"
        for i in data["items"]
    )
    assert any(i["source"] == "ORDER" for i in data["items"])

    # Admin received an in-app notification for the new feedback
    notifs = client.get("/api/v1/notifications", headers=admin_headers)
    assert notifs.status_code == 200
    assert any("New Feedback (5/5)" in n["title"] for n in notifs.json()["items"])
