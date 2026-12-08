from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models import BusLocation, Trip
from app.services.tracking_math import compute_stop_etas
from app.services.tracking_pipeline import get_tracking_settings, process_gps_update
from app.utils.auth import auth_required, role_required
from app.utils.rate_limit import limit_requests

tracking_bp = Blueprint("tracking", __name__, url_prefix="/api")


def _can_view_trip(user, trip: Trip) -> bool:
    if user.role == "admin":
        return True
    if user.role == "driver":
        return bool(user.driver_profile and trip.driver_id == user.driver_profile.id)
    if user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        return bool(alloc and alloc.route_id == trip.route_id)
    return False


@tracking_bp.post("/trips/<int:trip_id>/location")
@role_required("driver", "admin")
@limit_requests(limit=180, window_sec=60, scope="gps_post")
def post_trip_location(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404

    user = g.current_user
    if user.role == "driver":
        if not user.driver_profile or trip.driver_id != user.driver_profile.id:
            return jsonify({"error": "Drivers cannot update GPS location for another driver's trip."}), 403

    data = request.get_json(silent=True) or {}
    ok, payload, status = process_gps_update(
        trip=trip,
        lat=data.get("latitude"),
        lng=data.get("longitude"),
        speed_kmh=data.get("speed_kmh", 0.0),
        heading=data.get("heading"),
        accuracy_m=data.get("accuracy_m"),
        recorded_at=data.get("recorded_at"),
        sequence_no=data.get("sequence_no"),
        source="driver_gps",
    )
    return jsonify(payload), status


@tracking_bp.get("/trips/<int:trip_id>/eta")
@auth_required
def get_trip_eta(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404
    if not _can_view_trip(g.current_user, trip):
        return jsonify({"error": "Permission denied."}), 403

    settings = get_tracking_settings()
    is_stale, age_sec = trip.compute_gps_freshness(settings["stale_gps_timeout_sec"])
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
            "trip_id": trip.id,
            "is_gps_stale": is_stale,
            "gps_age_sec": age_sec,
            "eta": eta_info,
        }),
        200,
    )


@tracking_bp.get("/trips/<int:trip_id>/locations")
@auth_required
def get_trip_locations(trip_id: int):
    trip = db.session.get(Trip, trip_id)
    if not trip:
        return jsonify({"error": "Trip not found."}), 404
    if not _can_view_trip(g.current_user, trip):
        return jsonify({"error": "Permission denied."}), 403

    limit = min(500, max(10, int(request.args.get("limit", 150))))
    rows = (
        BusLocation.query.filter_by(trip_id=trip.id)
        .order_by(BusLocation.recorded_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return jsonify({"locations": [r.to_dict() for r in rows]}), 200


@tracking_bp.get("/tracking/live")
@auth_required
def get_live_tracking():
    user = g.current_user
    settings = get_tracking_settings()
    active_statuses = ["in_progress", "paused", "delayed", "breakdown"]

    q = Trip.query.filter(Trip.status.in_(active_statuses))
    if user.role == "driver":
        if not user.driver_profile:
            return jsonify({"active_trips": []}), 200
        q = q.filter(Trip.driver_id == user.driver_profile.id)
    elif user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        if not alloc:
            return jsonify({"active_trips": []}), 200
        q = q.filter(Trip.route_id == alloc.route_id)

    trips = q.order_by(Trip.started_at.desc()).all()
    results = []
    for t in trips:
        is_stale, _ = t.compute_gps_freshness(settings["stale_gps_timeout_sec"])
        eta_info = compute_stop_etas(
            current_lat=t.current_lat,
            current_lng=t.current_lng,
            ema_speed_kmh=t.ema_speed_kmh,
            current_speed_kmh=t.current_speed_kmh,
            accuracy_m=t.current_accuracy_m,
            is_gps_stale=is_stale,
            polyline=t.route.get_polyline() if t.route else [],
            stops=t.route.stops if t.route else [],
            default_avg_speed_kmh=settings["default_avg_speed_kmh"],
            min_moving_speed_kmh=settings["min_moving_speed_kmh"],
        )
        results.append({
            "trip": t.to_dict(stale_timeout_sec=settings["stale_gps_timeout_sec"]),
            "route": t.route.to_dict(include_stops=True) if t.route else None,
            "eta": eta_info,
        })

    return jsonify({"active_trips": results, "stale_gps_timeout_sec": settings["stale_gps_timeout_sec"]}), 200
