from __future__ import annotations

from flask import request
from flask_socketio import ConnectionRefusedError, emit, join_room, leave_room

from app.extensions import db, socketio
from app.models import Trip, TripEvent, User
from app.services.tracking_pipeline import process_gps_update
from app.utils.auth import authenticate_token

# Maps active Socket.IO session ID -> {"user_id": int, "role": str}
_SOCKET_SESSIONS: dict[str, dict] = {}


def _get_socket_user() -> User | None:
    info = _SOCKET_SESSIONS.get(request.sid)
    if not info:
        return None
    return db.session.get(User, info["user_id"])


def _can_access_trip(user: User, trip: Trip) -> bool:
    if user.role == "admin":
        return True
    if user.role == "driver":
        return bool(user.driver_profile and trip.driver_id == user.driver_profile.id)
    if user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        return bool(alloc and alloc.route_id == trip.route_id)
    return False


@socketio.on("connect")
def handle_connect(auth=None):
    token = None
    if isinstance(auth, dict):
        token = auth.get("token")
    if not token:
        token = request.args.get("token")

    user = authenticate_token(token) if token else None
    if not user:
        raise ConnectionRefusedError("Authentication required")

    _SOCKET_SESSIONS[request.sid] = {"user_id": user.id, "role": user.role}
    join_room(f"user:{user.id}")

    if user.role == "admin":
        join_room("admins")
    elif user.role == "driver":
        join_room("drivers")
    elif user.role == "student":
        join_room("students")
        alloc = user.student_profile.allocation if user.student_profile else None
        if alloc:
            join_room(f"route:{alloc.route_id}")

    emit("connected", {"user_id": user.id, "role": user.role})
    return True


@socketio.on("disconnect")
def handle_disconnect():
    info = _SOCKET_SESSIONS.pop(request.sid, None)
    if not info or info.get("role") != "driver":
        return

    user = db.session.get(User, info["user_id"])
    if not user or not user.driver_profile:
        return

    active_trips = Trip.query.filter(
        Trip.driver_id == user.driver_profile.id,
        Trip.tracking_mode == "real_gps",
        Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"]),
    ).all()
    for trip in active_trips:
        trip.driver_connected = False
        db.session.add(
            TripEvent(
                trip_id=trip.id,
                event_type="driver_disconnected",
                description="Driver Socket.IO connection closed while trip was active. Waiting for reconnection.",
                reported_by=user.id,
            )
        )
        db.session.commit()
        payload = trip.to_dict()
        socketio.emit("trip:status_changed", payload, to=f"trip:{trip.id}")
        socketio.emit("trip:status_changed", payload, to=f"route:{trip.route_id}")
        socketio.emit("trip:status_changed", payload, to="admins")


@socketio.on("join_trip")
def handle_join_trip(data):
    user = _get_socket_user()
    if not user:
        return {"ok": False, "error": "Unauthorized"}
    trip_id = (data or {}).get("trip_id")
    if not trip_id:
        return {"ok": False, "error": "trip_id required"}
    trip = db.session.get(Trip, int(trip_id))
    if not trip or not _can_access_trip(user, trip):
        return {"ok": False, "error": "Forbidden"}
    join_room(f"trip:{trip.id}")
    return {"ok": True, "trip_id": trip.id}


@socketio.on("leave_trip")
def handle_leave_trip(data):
    trip_id = (data or {}).get("trip_id")
    if trip_id:
        leave_room(f"trip:{int(trip_id)}")
    return {"ok": True}


@socketio.on("driver:gps_update")
def handle_driver_gps_update(data):
    user = _get_socket_user()
    if not user or user.role not in ("driver", "admin"):
        return {"ok": False, "error": "Only authorized drivers can send GPS updates."}

    payload = data or {}
    trip_id = payload.get("trip_id")
    if not trip_id:
        return {"ok": False, "error": "trip_id is required."}

    trip = db.session.get(Trip, int(trip_id))
    if not trip:
        return {"ok": False, "error": "Trip not found."}

    if user.role == "driver":
        if not user.driver_profile or trip.driver_id != user.driver_profile.id:
            return {"ok": False, "error": "Cannot update GPS for another driver's trip."}

    ok, result, status = process_gps_update(
        trip=trip,
        lat=payload.get("latitude"),
        lng=payload.get("longitude"),
        speed_kmh=payload.get("speed_kmh", 0.0),
        heading=payload.get("heading"),
        accuracy_m=payload.get("accuracy_m"),
        recorded_at=payload.get("recorded_at"),
        sequence_no=payload.get("sequence_no"),
        source="driver_gps",
    )
    return {"ok": ok, "status": status, **result}
