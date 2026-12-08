from __future__ import annotations

from app.models import Student


def test_student_registration_and_login(client):
    res = client.post(
        "/api/auth/register",
        json={
            "email": "newstudent@jecrc.edu.in",
            "password": "Password123!",
            "full_name": "Karan Mehta",
            "roll_number": "23BCON9999",
            "department": "CSE",
            "semester": 7,
            "role": "admin",  # Attempt privilege escalation; must remain student
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["user"]["role"] == "student"
    assert "password_hash" not in data["user"]
    assert data["token"]

    login_res = client.post(
        "/api/auth/login",
        json={"email": "newstudent@jecrc.edu.in", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["user"]["email"] == "newstudent@jecrc.edu.in"


def test_invalid_login_and_missing_auth(client):
    assert client.get("/api/auth/me").status_code == 401
    res = client.post("/api/auth/login", json={"email": "admin@jecrc.edu.in", "password": "wrong"})
    assert res.status_code == 401


def test_student_cannot_access_other_students_or_admin_endpoints(client, app, student_headers, driver_headers):
    # Student cannot list all students or drivers
    assert client.get("/api/students", headers=student_headers).status_code == 403
    assert client.get("/api/drivers", headers=student_headers).status_code == 403
    assert client.post("/api/buses", json={"bus_number": "X", "registration_number": "Y"}, headers=student_headers).status_code == 403
    assert client.post("/api/simulator/start", json={"route_id": 1}, headers=student_headers).status_code == 403

    # Student cannot view another student's allocation
    with app.app_context():
        priyal = Student.query.filter_by(roll_number="23BCON1889").first()
        other_id = priyal.id
    res = client.get(f"/api/allocations/student/{other_id}", headers=student_headers)
    assert res.status_code == 403

    # Student can view own transport card
    me_res = client.get("/api/allocations/me", headers=student_headers)
    assert me_res.status_code == 200
    assert me_res.get_json()["allocated"] is True

    # Driver cannot access admin-only student list or simulator
    assert client.get("/api/students", headers=driver_headers).status_code == 403
    assert client.post("/api/simulator/start", json={"route_id": 1}, headers=driver_headers).status_code == 403


def test_driver_cannot_modify_other_drivers_trip(client, admin_headers, driver_headers, driver2_headers):
    # Admin creates a trip assigned to driver 1
    trip_res = client.post(
        "/api/trips",
        json={"route_id": 1, "bus_id": 1, "driver_id": 1},
        headers=admin_headers,
    )
    assert trip_res.status_code == 201
    trip_id = trip_res.get_json()["trip"]["id"]

    # Driver 2 must be blocked from starting, updating GPS, reporting event, or ending Driver 1's trip
    assert client.post(f"/api/trips/{trip_id}/start", headers=driver2_headers).status_code == 403
    assert client.post(
        f"/api/trips/{trip_id}/location",
        json={"latitude": 26.85, "longitude": 75.79, "speed_kmh": 30},
        headers=driver2_headers,
    ).status_code == 403
    assert client.post(
        f"/api/trips/{trip_id}/events",
        json={"event_type": "delay", "description": "Fake delay"},
        headers=driver2_headers,
    ).status_code == 403
    assert client.post(f"/api/trips/{trip_id}/end", headers=driver2_headers).status_code == 403

    # Driver 1 CAN start their own trip
    assert client.post(f"/api/trips/{trip_id}/start", headers=driver_headers).status_code == 200
