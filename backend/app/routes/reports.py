from __future__ import annotations

import csv
import io
from flask import Blueprint, Response, jsonify
from sqlalchemy import func

from app.extensions import db
from app.models import (
    Bus,
    BusLocation,
    Driver,
    Route,
    RouteDeviationEvent,
    Student,
    StudentTransportAllocation,
    Trip,
    TripEvent,
)
from app.utils.auth import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.get("/overview")
@role_required("admin")
def reports_overview():
    total_students = Student.query.count()
    allocated_students = StudentTransportAllocation.query.filter_by(status="active").count()
    total_drivers = Driver.query.count()
    total_buses = Bus.query.count()
    active_buses = Bus.query.filter_by(is_active=True).count()
    total_routes = Route.query.count()
    total_trips = Trip.query.count()
    active_trips = Trip.query.filter(Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"])).count()
    completed_trips = Trip.query.filter_by(status="completed").count()
    total_gps_points = BusLocation.query.count()
    total_deviations = RouteDeviationEvent.query.count()
    delay_events = TripEvent.query.filter_by(event_type="delay").count()
    breakdown_events = TripEvent.query.filter_by(event_type="breakdown").count()

    avg_speed_row = db.session.query(func.avg(BusLocation.speed_kmh)).scalar()
    avg_speed_kmh = round(float(avg_speed_row), 1) if avg_speed_row is not None else 0.0

    # Route breakdown computed directly from DB
    route_stats = []
    for r in Route.query.order_by(Route.route_code).all():
        r_trips = Trip.query.filter_by(route_id=r.id).count()
        r_students = StudentTransportAllocation.query.filter_by(route_id=r.id, status="active").count()
        r_devs = RouteDeviationEvent.query.filter_by(route_id=r.id).count()
        route_stats.append({
            "route_id": r.id,
            "route_code": r.route_code,
            "route_name": r.name,
            "distance_km": round(r.total_distance_km or 0.0, 2),
            "stop_count": len(r.stops),
            "allocated_students": r_students,
            "total_trips": r_trips,
            "deviation_count": r_devs,
        })

    recent_deviations = [
        d.to_dict()
        for d in RouteDeviationEvent.query.order_by(RouteDeviationEvent.created_at.desc()).limit(20).all()
    ]

    return (
        jsonify({
            "summary": {
                "total_students": total_students,
                "allocated_students": allocated_students,
                "total_drivers": total_drivers,
                "total_buses": total_buses,
                "active_buses": active_buses,
                "total_routes": total_routes,
                "total_trips": total_trips,
                "active_trips": active_trips,
                "completed_trips": completed_trips,
                "total_gps_points": total_gps_points,
                "total_deviations": total_deviations,
                "delay_events": delay_events,
                "breakdown_events": breakdown_events,
                "average_speed_kmh": avg_speed_kmh,
            },
            "route_stats": route_stats,
            "recent_deviations": recent_deviations,
        }),
        200,
    )


@reports_bp.get("/trips.csv")
@role_required("admin")
def export_trips_csv():
    trips = Trip.query.order_by(Trip.created_at.desc()).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Trip ID",
        "Route Code",
        "Route Name",
        "Bus Number",
        "Driver",
        "Status",
        "Tracking Mode",
        "Started At",
        "Ended At",
        "Deviated",
        "Last Speed (km/h)",
    ])
    for t in trips:
        writer.writerow([
            t.id,
            t.route.route_code if t.route else "",
            t.route.name if t.route else "",
            t.bus.bus_number if t.bus else "",
            t.driver.user.full_name if t.driver and t.driver.user else "",
            t.status,
            t.tracking_mode,
            t.started_at.isoformat() if t.started_at else "",
            t.ended_at.isoformat() if t.ended_at else "",
            "Yes" if t.is_deviated else "No",
            round(t.current_speed_kmh, 1) if t.current_speed_kmh is not None else "",
        ])

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=jecrc_trips_report.csv"},
    )
