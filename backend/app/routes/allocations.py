from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models import (
    Bus,
    Route,
    RouteStop,
    Schedule,
    Student,
    StudentTransportAllocation,
    Trip,
)
from app.services.tracking_math import compute_stop_etas
from app.services.tracking_pipeline import get_tracking_settings
from app.utils.auth import auth_required, role_required

allocations_bp = Blueprint("allocations", __name__, url_prefix="/api/allocations")


@allocations_bp.get("")
@role_required("admin", "student")
def list_allocations():
    user = g.current_user
    if user.role == "admin":
        allocs = StudentTransportAllocation.query.all()
        return jsonify({"allocations": [a.to_dict() for a in allocs]}), 200

    # Student can ONLY see their own allocation
    student = user.student_profile
    if not student or not student.allocation:
        return jsonify({"allocations": []}), 200
    return jsonify({"allocations": [student.allocation.to_dict()]}), 200


@allocations_bp.get("/me")
@role_required("student")
def get_my_transport():
    student = g.current_user.student_profile
    if not student:
        return jsonify({"error": "Student profile not found."}), 404

    alloc = student.allocation
    if not alloc:
        return jsonify({"allocated": False, "allocation": None, "route": None, "active_trip": None, "eta": None}), 200

    settings = get_tracking_settings()
    route = alloc.route
    schedules = Schedule.query.filter_by(route_id=route.id, is_active=True).all()
    active_trip = (
        Trip.query.filter(
            Trip.route_id == route.id,
            Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"]),
        )
        .order_by(Trip.started_at.desc())
        .first()
    )

    eta_info = None
    if active_trip:
        is_stale, _ = active_trip.compute_gps_freshness(settings["stale_gps_timeout_sec"])
        eta_info = compute_stop_etas(
            current_lat=active_trip.current_lat,
            current_lng=active_trip.current_lng,
            ema_speed_kmh=active_trip.ema_speed_kmh,
            current_speed_kmh=active_trip.current_speed_kmh,
            accuracy_m=active_trip.current_accuracy_m,
            is_gps_stale=is_stale,
            polyline=route.get_polyline(),
            stops=route.stops,
            default_avg_speed_kmh=settings["default_avg_speed_kmh"],
            min_moving_speed_kmh=settings["min_moving_speed_kmh"],
        )

    return (
        jsonify({
            "allocated": True,
            "allocation": alloc.to_dict(),
            "route": route.to_dict(include_stops=True),
            "schedules": [s.to_dict() for s in schedules],
            "active_trip": active_trip.to_dict(stale_timeout_sec=settings["stale_gps_timeout_sec"]) if active_trip else None,
            "eta": eta_info,
        }),
        200,
    )


@allocations_bp.get("/student/<int:student_id>")
@auth_required
def get_student_allocation(student_id: int):
    user = g.current_user
    if user.role == "student":
        if not user.student_profile or user.student_profile.id != student_id:
            return jsonify({"error": "Students cannot access another student's transport details."}), 403
    elif user.role != "admin":
        return jsonify({"error": "Permission denied."}), 403

    alloc = StudentTransportAllocation.query.filter_by(student_id=student_id).first()
    if not alloc:
        return jsonify({"error": "Allocation not found."}), 404
    return jsonify({"allocation": alloc.to_dict()}), 200


@allocations_bp.post("")
@role_required("admin")
def allocate_student():
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    route_id = data.get("route_id")
    if not student_id or not route_id:
        return jsonify({"error": "student_id and route_id are required."}), 400

    student = db.session.get(Student, int(student_id))
    route = db.session.get(Route, int(route_id))
    if not student or not route:
        return jsonify({"error": "Student or Route not found."}), 404

    bus_id = data.get("bus_id")
    if bus_id and not db.session.get(Bus, int(bus_id)):
        return jsonify({"error": "Bus not found."}), 404

    pickup_stop_id = data.get("pickup_stop_id")
    if pickup_stop_id:
        ps = db.session.get(RouteStop, int(pickup_stop_id))
        if not ps or ps.route_id != route.id:
            return jsonify({"error": "Pickup stop does not belong to the selected route."}), 400

    dropoff_stop_id = data.get("dropoff_stop_id")
    if dropoff_stop_id:
        ds = db.session.get(RouteStop, int(dropoff_stop_id))
        if not ds or ds.route_id != route.id:
            return jsonify({"error": "Dropoff stop does not belong to the selected route."}), 400

    batch = (data.get("batch") or "morning").strip().lower()
    if batch not in ("morning", "evening"):
        return jsonify({"error": "batch must be 'morning' or 'evening'."}), 400

    alloc = StudentTransportAllocation.query.filter_by(student_id=student.id).first()
    if alloc:
        alloc.route_id = route.id
        alloc.bus_id = int(bus_id) if bus_id else None
        alloc.pickup_stop_id = int(pickup_stop_id) if pickup_stop_id else None
        alloc.dropoff_stop_id = int(dropoff_stop_id) if dropoff_stop_id else None
        alloc.batch = batch
        alloc.academic_year = (data.get("academic_year") or alloc.academic_year).strip()
        alloc.status = data.get("status") or "active"
        status_code = 200
    else:
        alloc = StudentTransportAllocation(
            student_id=student.id,
            route_id=route.id,
            bus_id=int(bus_id) if bus_id else None,
            pickup_stop_id=int(pickup_stop_id) if pickup_stop_id else None,
            dropoff_stop_id=int(dropoff_stop_id) if dropoff_stop_id else None,
            batch=batch,
            academic_year=(data.get("academic_year") or "2026-27").strip(),
            status=data.get("status") or "active",
        )
        db.session.add(alloc)
        status_code = 201

    db.session.commit()
    return jsonify({"allocation": alloc.to_dict()}), status_code


@allocations_bp.delete("/<int:alloc_id>")
@role_required("admin")
def delete_allocation(alloc_id: int):
    alloc = db.session.get(StudentTransportAllocation, alloc_id)
    if not alloc:
        return jsonify({"error": "Allocation not found."}), 404
    db.session.delete(alloc)
    db.session.commit()
    return jsonify({"deleted": True}), 200
