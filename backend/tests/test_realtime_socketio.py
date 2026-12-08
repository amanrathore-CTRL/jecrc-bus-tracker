from __future__ import annotations

import pytest
from flask_socketio import ConnectionRefusedError as SocketConnectionRefused

from app.models import TripEvent
from tests.conftest import login_token


def test_socketio_realtime_driver_to_student_and_disconnect(app, client, socket_client_factory):
    driver_tok = login_token(client, "driver1@jecrc.edu.in", "Driver@123")
    student_tok = login_token(client, "aman@jecrc.edu.in", "Student@123")

    # Unauthenticated socket connection must be rejected
    try:
        anon = socket_client_factory(None)
        assert not anon.is_connected()
    except SocketConnectionRefused:
        pass

    driver_ws = socket_client_factory(driver_tok)
    student_ws = socket_client_factory(student_tok)
    assert driver_ws.is_connected()
    assert student_ws.is_connected()

    # Clear initial 'connected' events
    driver_ws.get_received()
    student_ws.get_received()

    # Create & start trip on route 1 (Aman's allocated route)
    dh = {"Authorization": f"Bearer {driver_tok}"}
    tid = client.post("/api/trips", headers=dh, json={"route_id": 1, "bus_id": 1}).get_json()["trip"]["id"]
    client.post(f"/api/trips/{tid}/start", headers=dh)

    # Student joins trip room explicitly too
    ack_join = student_ws.emit("join_trip", {"trip_id": tid}, callback=True)
    assert ack_join["ok"] is True

    # Driver pushes live GPS via Socket.IO
    ack = driver_ws.emit(
        "driver:gps_update",
        {
            "trip_id": tid,
            "latitude": 26.8548,
            "longitude": 75.7947,
            "speed_kmh": 33.5,
            "accuracy_m": 9.0,
            "sequence_no": 1,
        },
        callback=True,
    )
    assert ack["ok"] is True

    # Student receives live bus:location_update in real time!
    received = student_ws.get_received()
    loc_events = [evt for evt in received if evt["name"] == "bus:location_update"]
    assert len(loc_events) >= 1
    payload = loc_events[-1]["args"][0]
    assert payload["trip"]["id"] == tid
    assert payload["trip"]["current_lat"] == 26.8548
    assert payload["eta"]["stops"][-1]["eta_minutes"] > 0

    # Driver disconnects unexpectedly -> system logs driver_disconnected event & notifies student
    driver_ws.disconnect()
    with app.app_context():
        ev = TripEvent.query.filter_by(trip_id=tid, event_type="driver_disconnected").first()
        assert ev is not None
