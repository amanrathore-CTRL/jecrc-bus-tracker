from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app import create_app
from app.extensions import db
from app.models import Trip
from app.seed import seed_demo_data


def test_trip_lifecycle_gps_validation_and_stale_handling(client, admin_headers, driver_headers, student_headers):
    # Driver starts a trip on route 1
    t_res = client.post(
        "/api/trips",
        headers=driver_headers,
        json={"route_id": 1, "bus_id": 1},
    )
    assert t_res.status_code == 201
    trip_id = t_res.get_json()["trip"]["id"]

    assert client.post(f"/api/trips/{trip_id}/start", headers=driver_headers).status_code == 200

    # Reject invalid coordinates
    assert client.post(
        f"/api/trips/{trip_id}/location",
        headers=driver_headers,
        json={"latitude": 0, "longitude": 0},
    ).status_code == 400
    assert client.post(
        f"/api/trips/{trip_id}/location",
        headers=driver_headers,
        json={"latitude": 120.5, "longitude": 75.8},
    ).status_code == 400

    t1 = datetime.now(timezone.utc) - timedelta(seconds=10)
    t0 = t1 - timedelta(seconds=20)

    # Valid GPS update seq 2
    ok1 = client.post(
        f"/api/trips/{trip_id}/location",
        headers=driver_headers,
        json={
            "latitude": 26.8712,
            "longitude": 75.7765,
            "speed_kmh": 32.0,
            "accuracy_m": 12.0,
            "sequence_no": 2,
            "recorded_at": t1.isoformat(),
        },
    )
    assert ok1.status_code == 200
    assert ok1.get_json()["trip"]["current_lat"] == 26.8712

    # Out-of-order seq 1 ignored gracefully
    ooo = client.post(
        f"/api/trips/{trip_id}/location",
        headers=driver_headers,
        json={
            "latitude": 26.8794,
            "longitude": 75.7501,
            "speed_kmh": 25.0,
            "sequence_no": 1,
            "recorded_at": t0.isoformat(),
        },
    )
    assert ooo.status_code == 200
    assert ooo.get_json().get("ignored") is True

    # Student on route 1 sees live trip & ETA
    live = client.get("/api/tracking/live", headers=student_headers).get_json()
    assert len(live["active_trips"]) == 1
    assert live["active_trips"][0]["trip"]["is_gps_stale"] is False
    assert live["active_trips"][0]["eta"]["stops"][-1]["eta_minutes"] > 0

    # Report delay -> generates persistent notification
    ev = client.post(
        f"/api/trips/{trip_id}/events",
        headers=driver_headers,
        json={"event_type": "delay", "description": "Heavy traffic near Sanganer Flyover (10 min delay)"},
    )
    assert ev.status_code == 201
    assert ev.get_json()["trip"]["status"] == "delayed"

    notifs = client.get("/api/notifications", headers=student_headers).get_json()["notifications"]
    assert any("Sanganer Flyover" in n["message"] for n in notifs)

    # End trip -> subsequent GPS update must be rejected (409)
    assert client.post(f"/api/trips/{trip_id}/end", headers=driver_headers).status_code == 200
    after_end = client.post(
        f"/api/trips/{trip_id}/location",
        headers=driver_headers,
        json={"latitude": 26.8548, "longitude": 75.7947, "sequence_no": 3},
    )
    assert after_end.status_code == 409


def test_database_persistence_across_backend_restart(tmp_path):
    db_file = tmp_path / "persist_test.db"
    overrides = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
        "SOCKETIO_ASYNC_MODE": "threading",
        "AUTO_SEED_DEMO": False,
        "SECRET_KEY": "persist-test-secret-key-at-least-32-bytes",
        "JWT_SECRET_KEY": "persist-test-jwt-secret-key-at-least-32b",
    }

    # Boot #1: create schema, seed, start trip, record GPS location
    app1 = create_app("testing", config_overrides=overrides)
    with app1.app_context():
        db.create_all()
        seed_demo_data()
        c1 = app1.test_client()
        tok = c1.post("/api/auth/login", json={"email": "driver1@jecrc.edu.in", "password": "Driver@123"}).get_json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        tid = c1.post("/api/trips", headers=h, json={"route_id": 1, "bus_id": 1}).get_json()["trip"]["id"]
        c1.post(f"/api/trips/{tid}/start", headers=h)
        c1.post(f"/api/trips/{tid}/location", headers=h, json={"latitude": 26.8548, "longitude": 75.7947, "speed_kmh": 35.0})

    # Boot #2: brand new Flask app instance reading the same SQLite file (simulates server restart)
    app2 = create_app("testing", config_overrides=overrides)
    with app2.app_context():
        c2 = app2.test_client()
        stok = c2.post("/api/auth/login", json={"email": "aman@jecrc.edu.in", "password": "Student@123"}).get_json()["token"]
        live = c2.get("/api/tracking/live", headers={"Authorization": f"Bearer {stok}"}).get_json()
        assert len(live["active_trips"]) == 1
        assert live["active_trips"][0]["trip"]["id"] == tid
        assert live["active_trips"][0]["trip"]["current_lat"] == 26.8548
        assert db.session.get(Trip, tid).locations[0].speed_kmh == 35.0
