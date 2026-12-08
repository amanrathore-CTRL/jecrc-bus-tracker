from __future__ import annotations

from datetime import datetime, timezone
from flask import current_app

from app.extensions import db, socketio
from app.models import (
    BusLocation,
    RouteDeviationEvent,
    SystemSetting,
    Trip,
    utcnow,
)
from app.services.notification_service import create_notification
from app.services.tracking_math import (
    bearing_degrees,
    compute_stop_etas,
    haversine_meters,
    project_point_onto_polyline,
    update_ema_speed,
)
from app.utils.validators import parse_iso_timestamp, validate_coordinates, validate_positive_float


def get_tracking_settings() -> dict:
    """Load configurable tracking thresholds from DB with config fallbacks."""
    rows = {s.key: s.value for s in SystemSetting.query.all()}

    def _float(key: str, default: float) -> float:
        try:
            return float(rows.get(key, default))
        except (TypeError, ValueError):
            return float(default)

    def _int(key: str, default: int) -> int:
        try:
            return int(float(rows.get(key, default)))
        except (TypeError, ValueError):
            return int(default)

    return {
        "deviation_threshold_m": _float("deviation_threshold_m", current_app.config.get("DEVIATION_THRESHOLD_M", 150.0)),
        "deviation_consecutive_points": _int("deviation_consecutive_points", current_app.config.get("DEVIATION_CONSECUTIVE_POINTS", 2)),
        "stale_gps_timeout_sec": _int("stale_gps_timeout_sec", current_app.config.get("STALE_GPS_TIMEOUT_SEC", 45)),
        "default_avg_speed_kmh": _float("default_avg_speed_kmh", current_app.config.get("DEFAULT_AVG_SPEED_KMH", 30.0)),
        "min_moving_speed_kmh": _float("min_moving_speed_kmh", current_app.config.get("MIN_MOVING_SPEED_KMH", 3.0)),
    }


def process_gps_update(
    *,
    trip: Trip,
    lat,
    lng,
    speed_kmh=0.0,
    heading=None,
    accuracy_m=None,
    recorded_at=None,
    sequence_no: int | None = None,
    source: str = "driver_gps",
) -> tuple[bool, dict, int]:
    """
    Unified real-time GPS ingestion pipeline used identically by Smartphone GPS & Simulator.
    Returns (ok, payload_dict, http_status).
    """
    if not trip.is_active_trip():
        return (False, {"error": f"Trip #{trip.id} is not active (status={trip.status})."}, 409)

    if source == "driver_gps" and trip.tracking_mode == "demo_mode":
        return (False, {"error": "Trip is running in DEMO MODE and cannot accept real driver GPS updates."}, 409)
    if source == "simulator" and trip.tracking_mode != "demo_mode":
        return (False, {"error": "Simulator cannot write to a real GPS trip."}, 409)

    valid, lat_f, lng_f, err = validate_coordinates(lat, lng)
    if not valid:
        return (False, {"error": err}, 400)

    rec_dt = parse_iso_timestamp(recorded_at)

    # Reject out-of-order sequence numbers
    if sequence_no is not None:
        try:
            seq_i = int(sequence_no)
        except (TypeError, ValueError):
            return (False, {"error": "sequence_no must be an integer."}, 400)
        if seq_i <= trip.last_sequence_no and trip.last_sequence_no > 0:
            return (False, {"error": "Out-of-order or duplicate GPS sequence_no ignored.", "ignored": True}, 200)
    else:
        seq_i = trip.last_sequence_no + 1

    # Reject out-of-order or duplicate exact updates by timestamp + coordinate
    if trip.last_gps_at is not None:
        prev_dt = trip.last_gps_at if trip.last_gps_at.tzinfo else trip.last_gps_at.replace(tzinfo=timezone.utc)
        if rec_dt < prev_dt:
            return (False, {"error": "Out-of-order GPS timestamp ignored.", "ignored": True}, 200)
        if (
            rec_dt == prev_dt
            and trip.current_lat is not None
            and trip.current_lng is not None
            and abs(trip.current_lat - lat_f) < 1e-7
            and abs(trip.current_lng - lng_f) < 1e-7
        ):
            return (False, {"error": "Duplicate GPS coordinate ignored.", "ignored": True}, 200)

    settings = get_tracking_settings()

    # Compute speed/heading fallback if browser Geolocation omits speed or heading
    speed_f = validate_positive_float(speed_kmh, default=0.0, max_val=140.0)
    if speed_f == 0.0 and trip.current_lat is not None and trip.last_gps_at is not None:
        prev_dt = trip.last_gps_at if trip.last_gps_at.tzinfo else trip.last_gps_at.replace(tzinfo=timezone.utc)
        dt_sec = (rec_dt - prev_dt).total_seconds()
        if 1.0 <= dt_sec <= 120.0:
            moved_m = haversine_meters(trip.current_lat, trip.current_lng, lat_f, lng_f)
            if moved_m >= 5.0:
                inferred_kmh = (moved_m / dt_sec) * 3.6
                if inferred_kmh <= 120.0:
                    speed_f = inferred_kmh

    if heading is not None:
        try:
            heading_f = float(heading) % 360.0
        except (TypeError, ValueError):
            heading_f = None
    elif trip.current_lat is not None and trip.current_lng is not None and (
        abs(trip.current_lat - lat_f) > 1e-5 or abs(trip.current_lng - lng_f) > 1e-5
    ):
        heading_f = bearing_degrees(trip.current_lat, trip.current_lng, lat_f, lng_f)
    else:
        heading_f = trip.current_heading

    accuracy_f = None
    if accuracy_m is not None:
        accuracy_f = validate_positive_float(accuracy_m, default=20.0, max_val=5000.0)

    # Persist raw GPS location row
    loc = BusLocation(
        trip_id=trip.id,
        bus_id=trip.bus_id,
        latitude=lat_f,
        longitude=lng_f,
        speed_kmh=speed_f,
        heading=heading_f,
        accuracy_m=accuracy_f,
        sequence_no=seq_i,
        source=source,
        recorded_at=rec_dt,
        received_at=utcnow(),
    )
    db.session.add(loc)

    # Update trip live snapshot & EMA speed
    trip.current_lat = lat_f
    trip.current_lng = lng_f
    trip.current_speed_kmh = speed_f
    trip.ema_speed_kmh = update_ema_speed(
        trip.ema_speed_kmh,
        speed_f,
        min_moving_kmh=settings["min_moving_speed_kmh"],
    )
    trip.current_heading = heading_f
    trip.current_accuracy_m = accuracy_f
    trip.last_gps_at = rec_dt
    trip.last_sequence_no = seq_i
    trip.driver_connected = True

    # Route deviation evaluation
    route = trip.route
    polyline = route.get_polyline() if route else []
    proj = project_point_onto_polyline(lat_f, lng_f, polyline)
    trip.current_deviation_m = proj.perpendicular_distance_m

    threshold_m = settings["deviation_threshold_m"]
    req_consecutive = max(1, settings["deviation_consecutive_points"])
    deviation_triggered = False
    deviation_resolved = False

    poor_accuracy = accuracy_f is not None and accuracy_f > 100.0
    if not poor_accuracy:
        if proj.perpendicular_distance_m > threshold_m:
            trip.consecutive_deviation_count += 1
            if trip.consecutive_deviation_count >= req_consecutive and not trip.is_deviated:
                trip.is_deviated = True
                deviation_triggered = True
                dev_event = RouteDeviationEvent(
                    trip_id=trip.id,
                    bus_id=trip.bus_id,
                    route_id=trip.route_id,
                    latitude=lat_f,
                    longitude=lng_f,
                    distance_from_route_m=proj.perpendicular_distance_m,
                    threshold_m=threshold_m,
                )
                db.session.add(dev_event)
                create_notification(
                    title=f"Route Deviation Alert: Bus {trip.bus.bus_number if trip.bus else trip.bus_id}",
                    message=(
                        f"Bus on route {route.route_code if route else trip.route_id} is "
                        f"{round(proj.perpendicular_distance_m)}m off the assigned corridor "
                        f"(threshold: {round(threshold_m)}m)."
                    ),
                    category="deviation",
                    severity="warning",
                    route_id=trip.route_id,
                    trip_id=trip.id,
                    commit=False,
                )
        elif proj.perpendicular_distance_m <= threshold_m * 0.75:
            trip.consecutive_deviation_count = 0
            if trip.is_deviated:
                trip.is_deviated = False
                deviation_resolved = True
                open_dev = (
                    RouteDeviationEvent.query.filter_by(trip_id=trip.id, resolved_at=None)
                    .order_by(RouteDeviationEvent.created_at.desc())
                    .first()
                )
                if open_dev:
                    open_dev.resolved_at = utcnow()

    db.session.commit()

    eta_info = compute_stop_etas(
        current_lat=trip.current_lat,
        current_lng=trip.current_lng,
        ema_speed_kmh=trip.ema_speed_kmh,
        current_speed_kmh=trip.current_speed_kmh,
        accuracy_m=trip.current_accuracy_m,
        is_gps_stale=False,
        polyline=polyline,
        stops=route.stops if route else [],
        default_avg_speed_kmh=settings["default_avg_speed_kmh"],
        min_moving_speed_kmh=settings["min_moving_speed_kmh"],
    )

    trip_dict = trip.to_dict(stale_timeout_sec=settings["stale_gps_timeout_sec"])
    update_payload = {
        "trip": trip_dict,
        "location": loc.to_dict(),
        "eta": eta_info,
        "deviation_triggered": deviation_triggered,
        "deviation_resolved": deviation_resolved,
    }

    # Broadcast real-time update to subscribed trip watchers, route watchers, and admins
    socketio.emit("bus:location_update", update_payload, to=f"trip:{trip.id}")
    socketio.emit("bus:location_update", update_payload, to=f"route:{trip.route_id}")
    socketio.emit("bus:location_update", update_payload, to="admins")

    return (True, update_payload, 200)
