"""Phase 9 integration tests for Notifications, Announcements, Full Analytics & CSV verification."""

import csv
from datetime import date, timedelta
import io

from app.models.operations import Order


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_announcements_and_admin_alert_sync_idempotent(client):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")
    stu = _login(client, "aarav@smartcanteen.demo", "StudentDemo@2026")

    # Student blocked from broadcasting
    assert (
        client.post(
            "/api/v1/admin/notifications/announce",
            headers=stu,
            json={"title": "Fake", "message": "Should fail with 403"},
        ).status_code
        == 403
    )

    # Admin broadcasts announcement -> student receives it
    ann = client.post(
        "/api/v1/admin/notifications/announce",
        headers=adm,
        json={"title": "Special Millet Menu Tomorrow", "message": "Fresh harvest bowls available from 12 PM."},
    )
    assert ann.status_code == 200
    assert ann.json()["recipients"] == 4

    stu_notifs = client.get("/api/v1/notifications", headers=stu).json()
    assert any(n["notification_type"] == "ANNOUNCEMENT" and "Millet" in n["title"] for n in stu_notifs["items"])

    # Admin alert sync creates operational alerts & is idempotent on repeat run
    sync1 = client.post("/api/v1/admin/notifications/sync-alerts", headers=adm).json()
    assert sync1["created_alerts"] >= 1
    sync2 = client.post("/api/v1/admin/notifications/sync-alerts", headers=adm).json()
    assert sync2["created_alerts"] == 0


def test_full_analytics_and_csv_matches_database(client, test_db_session):
    adm = _login(client, "admin@smartcanteen.demo", "AdminDemo@2026")
    d_to = date.today()
    d_from = d_to - timedelta(days=29)

    full = client.get(f"/api/v1/admin/analytics/full?date_from={d_from}&date_to={d_to}", headers=adm)
    assert full.status_code == 200
    body = full.json()
    assert body["has_sales_data"] is True
    assert len(body["daily_sales"]) >= 1
    assert len(body["weekly_sales"]) >= 1
    assert len(body["monthly_sales"]) >= 1
    assert len(body["popular_food"]) >= 1

    # Verify reported total orders & revenue exactly match non-cancelled SQLite records
    db_valid = test_db_session.query(Order).filter(Order.status != "CANCELLED").all()
    assert body["summary"]["total_orders"] == len(db_valid)
    expected_rev = round(sum(float(o.total_amount) for o in db_valid), 2)
    assert abs(body["summary"]["total_revenue"] - expected_rev) < 0.05

    # Verify exported CSV totals match the exact analytics revenue
    csv_res = client.get(f"/api/v1/admin/reports/export?report_type=sales&date_from={d_from}&date_to={d_to}", headers=adm)
    assert csv_res.status_code == 200
    reader = csv.DictReader(io.StringIO(csv_res.text))
    csv_total = round(sum(float(row["revenue"]) for row in reader), 2)
    assert abs(csv_total - expected_rev) < 0.05

    # Empty future date range handled cleanly without fabricating numbers
    future = d_to + timedelta(days=30)
    empty = client.get(f"/api/v1/admin/analytics/full?date_from={future}&date_to={future}", headers=adm).json()
    assert empty["has_sales_data"] is False
    assert empty["summary"]["total_orders"] == 0
    assert empty["daily_sales"] == []

    # Preparation CSV export
    prep_csv = client.get(f"/api/v1/admin/analytics/export/preparation?date_from={d_from}&date_to={d_to}", headers=adm)
    assert prep_csv.status_code == 200
    assert "planned_quantity" in prep_csv.text
