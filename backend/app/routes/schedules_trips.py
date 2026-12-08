from __future__ import annotations

import json
from flask import Blueprint, g, jsonify, request

from app.extensions import db, socketio
from app.models import Bus, Driver, Route, Schedule, Trip, TripEvent, utcnow
from app.services.notification_service import create_notification
from app.services.tracking_math import compute_stop_etas
from app.services.tracking_pipeline import get_tracking_settings
from app.utils.auth import auth_required, role_required

schedules_trips_bp = Blueprint("schedules_trips", __name__, url_prefix="/api")


def _can_view_trip(user, trip: Trip) -> bool:
    if user.role == "admin":
        return True
    if user.role == "driver":
        return bool(user.driver_profile and trip.driver_id == user.driver_profile.id)
    if user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        return bool(alloc and alloc.route_id == trip.route_id)
    return False


# --- Schedules ---
@schedules_trips_bp.get("/schedules")
@auth_required
def list_schedules():
    user = g.current_user
    if user.role == "admin":
        rows = Schedule.query.order_by(Schedule.departure_time).all()
    elif user.role == "driver" and user.driver_profile:
        rows = Schedule.query.filter_by(driver_id=user.driver_profile.id, is_active=True).order_by(Schedule.departure_time).all()
    elif user.role == "student" and user.student_profile and user.student_profile.allocation:
        rows = Schedule.query.filter_by(
            route_id=user.student_profile.allocation.route_id, is_active=True
        ).order_by(Schedule.departure_time).all()
    else:
        rows = []
    return jsonify({"schedules": [s.to_dict() for s in rows]}), 200


@schedules_trips_bp.post("/schedules")
@role_required("admin")
def create_schedule():
    data = request.get_json(silent=True) or {}
    route_id = data.get("route_id")
    bus_id = data.get("bus_id")
    driver_id = data.get("driver_id")
    departure_time = (data.get("departure_time") or "").strip()
    arrival_time = (data.get("arrival_time") or "").strip()

    if not all([route_id, bus_id, driver_id, departure_time, arrival_time]):
        return jsonify({"error": "route_id, bus_id, driver_id, departure_time, and arrival_time are required."}), 400
    if not db.session.get(Route, int(route_id)) or not db.session.get(Bus, int(bus_id)) or not db.session.get(Driver, int(driver_id)):
        return jsonify({"error": "Referenced route, bus, or driver not found."}), 404

    batch = (data.get("batch") or "morning").strip().lower()
    if batch not in ("morning", "evening"):
        batch = "morning"

    sched = Schedule(
        route_id=int(route_id),
        bus_id=int(bus_id),
        driver_id=int(driver_id),
        batch=batch,
        shift_name=(data.get("shift_name") or "Morning Pickup").strip(),
        departure_time=departure_time,
        arrival_time=arrival_time,
        days_of_week=(data.get("days_of_week") or "Mon,Tue,Wed,Thu,Fri,Sat").strip(),
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(sched)
    db.session.commit()
    return jsonify({"schedule": sched.to_dict()}), 201


@schedules_trips_bp.put("/schedules/<int:sched_id>")
@role_required("admin")
def update_schedule(sched_id: int):
    sched = db.session.get(Schedule, sched_id)
    if not sched:
        return jsonify({"error": "Schedule not found."}), 404
    data = request.get_json(silent=True) or {}

    for field in ("route_id", "bus_id", "driver_id"):
        if field in data and data[field]:
            setattr(sched, field, int(data[field]))
    for field in ("shift_name", "departure_time", "arrival_time", "days_of_week"):
        if field in data and data[field]:
            setattr(sched, field, str(data[field]).strip())
    if "is_active" in data:
        sched.is_active = bool(data["is_active"])

    db.session.commit()
    return jsonify({"schedule": sched.to_dict()}), 200


@schedules_trips_bp.delete("/schedules/<int:sched_id>")
@role_required("admin")
def delete_schedule(sched_id: int):
    sched = db.session.get(Schedule, sched_id)
    if not sched:
        return jsonify({"error": "Schedule not found."}), 404
    db.session.delete(sched)
    db.session.commit()
    return jsonify({"deleted": True}), 200


# --- Trips ---
@schedules_trips_bp.get("/trips")
@auth_required
def list_trips():
    user = g.current_user
    settings = get_tracking_settings()
    status_filter = request.args.get("status")

    q = Trip.query
    if user.role == "driver":
        if not user.driver_profile:
            return jsonify({"trips": []}), 200
        q = q.filter(Trip.driver_id == user.driver_profile.id)
    elif user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        if not alloc:
            return jsonify({"trips": []}), 200
        q = q.filter(Trip.route_id == alloc.route_id)

    if status_filter == "active":
        q = q.filter(Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"]))
    elif status_filter:
        q = q.filter(Trip.status == status_filter)

    trips = q.order_by(Trip.created_at.desc()).limit(100).all()
    return jsonify({"trips": [t.to_dict(stale_timeout_sec=settings["stale_gps_timeout_sec"]) for t in trips]}), 200


@schedules_trips_bp.post("/trips")
@role_required("admin", "driver")
def create_trip():
    user = g.current_user
    data = request.get_json(silent=True) or {}
    schedule_id = data.get("schedule_id")

    if schedule_id:
        sched = db.session.get(Schedule, int(schedule_id))
        if not sched:
            return jsonify({"error": "Schedule not found."}), 404
        route_id = sched.route_id
        bus_id = sched.bus_id
        driver_id = sched.driver_id
        batch = sched.batch
    else:
        route_id = data.get("route_id")
        bus_id = data.get("bus_id")
        driver_id = data.get("driver_id")
        batch = (data.get("batch") or "morning").strip().lower()
        if batch not in ("morning", "evening"):
            batch = "morning"

    if user.role == "driver":
        if not user.driver_profile:
            return jsonify({"error": "Driver profile not found."}), 404
        if driver_id and int(driver_id) != user.driver_profile.id:
            return jsonify({"error": "Drivers cannot create trips assigned to other drivers."}), 403
        driver_id = user.driver_profile.id

    if not all([route_id, bus_id, driver_id]):
        return jsonify({"error": "route_id, bus_id, and driver_id (or schedule_id) are required."}), 400

    route = db.session.get(Route, int(route_id))
    bus = db.session.get(Bus, int(bus_id))
    driver = db.session.get(Driver, int(driver_id))
    if not route or not bus or not driver:
        return jsonify({"error": "Route, Bus, or Driver not found."}), 404

    tracking_mode = data.get("tracking_mode") or "real_gps"
    if tracking_mode not in ("real_gps", "demo_mode"):
        tracking_mode = "real_gps"
    if user.role == "driver":
        tracking_mode = "real_gps"

    trip = Trip(
        schedule_id=int(schedule_id) if schedule_id else None,
        route_id=route.id,
        bus_id=bus.id,
        driver_id=driver.id,
        batch=batch,
        status="scheduled",
        tracking_mode=tracking_mode,
        notes=(data.get("notes") or "").strip() or None,
    )
    db.session.add(trip)
    db.session.commit()
    return jsonify({"trip": trip.to_dict()}), 201


@schedules_trips_bp.get("/trips/<int:trip_id>")
@auth_required
def get_trip_detail(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404
    if not _can_view_trip(g.current_user, trip):
        return jsonify({"error": "You do not have permission to view this trip."}), 403

    settings = get_tracking_settings()
    is_stale, _ = trip.compute_gps_freshness(settings["stale_gps_timeout_sec"])
    eta_info = compute_stop_etas(
        current_lat=trip.current_lat,
        current_lng=trip.current_lng,
        ema_speed_kmh=trip.ema_speed_kmh,
        current_speed_kmh=trip.current_speed_kmh,
        accuracy_m=trip.current_accuracy_m,
        is_gps_stale=is_stale,
        polyline=trip.route.get_polyline() if trip.route else [],
        stops=trip.route.stops if trip.route else [],
        default_avg_speed_kmh=settings["default_avg_speed_kmh"],
        min_moving_speed_kmh=settings["min_moving_speed_kmh"],
    )

    return (
        jsonify({
            "trip": trip.to_dict(stale_timeout_sec=settings["stale_gps_timeout_sec"]),
            "route": trip.route.to_dict(include_stops=True) if trip.route else None,
            "eta": eta_info,
            "events": [e.to_dict() for e in sorted(trip.events, key=lambda x: x.created_at, reverse=True)[:30]],
            "deviation_events": [d.to_dict() for d in sorted(trip.deviation_events, key=lambda x: x.created_at, reverse=True)[:20]],
        }),
        200,
    )


@schedules_trips_bp.post("/trips/<int:trip_id>/start")
@role_required("admin", "driver")
def start_trip(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404

    user = g.current_user
    if user.role == "driver":
        if not user.driver_profile or trip.driver_id != user.driver_profile.id:
            return jsonify({"error": "Drivers cannot start trips assigned to other drivers."}), 403

    if trip.status in ("completed", "cancelled"):
        return jsonify({"error": f"Cannot start a {trip.status} trip."}), 409

    # Ensure driver doesn't already have a different active real_gps trip running
    other_active = Trip.query.filter(
        Trip.id != trip.id,
        Trip.driver_id == trip.driver_id,
        Trip.tracking_mode == "real_gps",
        Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"]),
    ).first()
    if other_active:
        return jsonify({"error": f"Driver already has active trip #{other_active.id}. End it first."}), 409

    trip.status = "in_progress"
    if not trip.started_at:
        trip.started_at = utcnow()
    trip.driver.status = "on_trip"

    db.session.add(
        TripEvent(
            trip_id=trip.id,
            event_type="started",
            description=f"Trip started by {user.full_name}.",
            reported_by=user.id,
        )
    )
    create_notification(
        title=f"Bus {trip.bus.bus_number} Departed",
        message=f"Trip on {trip.route.route_code} ({trip.route.name}) is now live.",
        category="arrival",
        severity="info",
        route_id=trip.route_id,
        trip_id=trip.id,
        created_by=user.id,
        commit=False,
    )
    db.session.commit()

    payload = trip.to_dict()
    socketio.emit("trip:status_changed", payload, to=f"trip:{trip.id}")
    socketio.emit("trip:status_changed", payload, to=f"route:{trip.route_id}")
    socketio.emit("trip:status_changed", payload, to="admins")
    return jsonify({"trip": payload}), 200


@schedules_trips_bp.post("/trips/<int:trip_id>/end")
@role_required("admin", "driver")
def end_trip(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404

    user = g.current_user
    if user.role == "driver":
        if not user.driver_profile or trip.driver_id != user.driver_profile.id:
            return jsonify({"error": "Drivers cannot end trips assigned to other drivers."}), 403

    if trip.status == "completed":
        return jsonify({"trip": trip.to_dict()}), 200

    trip.status = "completed"
    trip.ended_at = utcnow()
    trip.driver_connected = False
    trip.driver.status = "available"

    db.session.add(
        TripEvent(
            trip_id=trip.id,
            event_type="ended",
            description=f"Trip completed by {user.full_name}.",
            reported_by=user.id,
        )
    )
    create_notification(
        title=f"Trip Completed: Bus {trip.bus.bus_number}",
        message=f"Bus {trip.bus.bus_number} has completed its trip on {trip.route.route_code}.",
        category="arrival",
        severity="info",
        route_id=trip.route_id,
        trip_id=trip.id,
        created_by=user.id,
        commit=False,
    )
    db.session.commit()

    payload = trip.to_dict()
    socketio.emit("trip:status_changed", payload, to=f"trip:{trip.id}")
    socketio.emit("trip:status_changed", payload, to=f"route:{trip.route_id}")
    socketio.emit("trip:status_changed", payload, to="admins")
    return jsonify({"trip": payload}), 200


@schedules_trips_bp.post("/trips/<int:trip_id>/events")
@role_required("admin", "driver")
def report_trip_event(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404

    user = g.current_user
    if user.role == "driver":
        if not user.driver_profile or trip.driver_id != user.driver_profile.id:
            return jsonify({"error": "Drivers cannot report events on trips assigned to other drivers."}), 403

    data = request.get_json(silent=True) or {}
    event_type = (data.get("event_type") or "").strip().lower()
    description = (data.get("description") or "").strip()

    allowed = {"delay", "breakdown", "route_change", "resumed", "paused"}
    if event_type not in allowed or not description:
        return jsonify({"error": f"event_type must be one of {sorted(allowed)} and description is required."}), 400

    severity = "warning"
    if event_type == "breakdown":
        trip.status = "breakdown"
        severity = "critical"
    elif event_type == "delay":
        trip.status = "delayed"
        severity = "warning"
    elif event_type == "paused":
        trip.status = "paused"
        severity = "info"
    elif event_type == "resumed":
        trip.status = "in_progress"
        severity = "info"
    elif event_type == "route_change":
        severity = "warning"

    ev = TripEvent(
        trip_id=trip.id,
        event_type=event_type,
        description=description,
        reported_by=user.id,
        metadata_json=json.dumps(data.get("metadata")) if data.get("metadata") else None,
    )
    db.session.add(ev)

    title_map = {
        "delay": f"Delay Reported: {trip.route.route_code}",
        "breakdown": f"URGENT Breakdown: Bus {trip.bus.bus_number}",
        "route_change": f"Route Diversion: {trip.route.route_code}",
        "paused": f"Trip Paused: {trip.route.route_code}",
        "resumed": f"Trip Resumed: {trip.route.route_code}",
    }
    create_notification(
        title=title_map[event_type],
        message=description,
        category=event_type if event_type in ("delay", "breakdown", "route_change") else "system",
        severity=severity,
        route_id=trip.route_id,
        trip_id=trip.id,
        created_by=user.id,
        commit=False,
    )
    db.session.commit()

    trip_payload = trip.to_dict()
    socketio.emit("trip:status_changed", trip_payload, to=f"trip:{trip.id}")
    socketio.emit("trip:status_changed", trip_payload, to=f"route:{trip.route_id}")
    socketio.emit("trip:status_changed", trip_payload, to="admins")
    return jsonify({"event": ev.to_dict(), "trip": trip_payload}), 201
