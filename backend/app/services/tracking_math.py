from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

EARTH_RADIUS_M = 6_371_000.0


@dataclass
class PolylineProjection:
    perpendicular_distance_m: float
    along_route_m: float
    total_route_m: float
    projected_lat: float
    projected_lng: float
    segment_bearing_deg: float


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS84 coordinates in meters."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def bearing_degrees(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Forward azimuth bearing from point 1 to point 2 in degrees [0, 360)."""
    if abs(lat1 - lat2) < 1e-9 and abs(lng1 - lng2) < 1e-9:
        return 0.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlambda = math.radians(lng2 - lng1)
    y = math.sin(dlambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlambda)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _to_local_xy(lat: float, lng: float, ref_lat: float, ref_lng: float) -> tuple[float, float]:
    """Local tangent-plane projection in meters around reference point."""
    cos_ref = math.cos(math.radians(ref_lat))
    x = math.radians(lng - ref_lng) * EARTH_RADIUS_M * cos_ref
    y = math.radians(lat - ref_lat) * EARTH_RADIUS_M
    return (x, y)


def _from_local_xy(x: float, y: float, ref_lat: float, ref_lng: float) -> tuple[float, float]:
    cos_ref = max(1e-6, math.cos(math.radians(ref_lat)))
    lat = ref_lat + math.degrees(y / EARTH_RADIUS_M)
    lng = ref_lng + math.degrees(x / (EARTH_RADIUS_M * cos_ref))
    return (lat, lng)


def polyline_length_meters(polyline: list[list[float]]) -> float:
    if len(polyline) < 2:
        return 0.0
    total = 0.0
    for i in range(len(polyline) - 1):
        total += haversine_meters(polyline[i][0], polyline[i][1], polyline[i + 1][0], polyline[i + 1][1])
    return total


def project_point_onto_polyline(lat: float, lng: float, polyline: list[list[float]]) -> PolylineProjection:
    """Project (lat, lng) onto a polyline and compute perpendicular + along-route distance."""
    if not polyline:
        return PolylineProjection(0.0, 0.0, 0.0, lat, lng, 0.0)
    if len(polyline) == 1:
        p = polyline[0]
        dist = haversine_meters(lat, lng, p[0], p[1])
        return PolylineProjection(dist, 0.0, 0.0, p[0], p[1], 0.0)

    ref_lat, ref_lng = lat, lng
    px, py = 0.0, 0.0  # point is origin in local tangent plane

    best_dist = float("inf")
    best_along = 0.0
    best_proj_xy = (0.0, 0.0)
    best_bearing = 0.0
    cumulative_m = 0.0

    for i in range(len(polyline) - 1):
        a_lat, a_lng = polyline[i][0], polyline[i][1]
        b_lat, b_lng = polyline[i + 1][0], polyline[i + 1][1]
        ax, ay = _to_local_xy(a_lat, a_lng, ref_lat, ref_lng)
        bx, by = _to_local_xy(b_lat, b_lng, ref_lat, ref_lng)

        dx = bx - ax
        dy = by - ay
        seg_len_sq = dx * dx + dy * dy
        seg_len = math.sqrt(seg_len_sq)

        if seg_len_sq < 1e-6:
            t = 0.0
        else:
            t = ((px - ax) * dx + (py - ay) * dy) / seg_len_sq
            t = max(0.0, min(1.0, t))

        proj_x = ax + t * dx
        proj_y = ay + t * dy
        dist = math.hypot(px - proj_x, py - proj_y)

        if dist < best_dist:
            best_dist = dist
            best_along = cumulative_m + t * seg_len
            best_proj_xy = (proj_x, proj_y)
            best_bearing = bearing_degrees(a_lat, a_lng, b_lat, b_lng)

        cumulative_m += seg_len

    proj_lat, proj_lng = _from_local_xy(best_proj_xy[0], best_proj_xy[1], ref_lat, ref_lng)
    return PolylineProjection(
        perpendicular_distance_m=best_dist,
        along_route_m=best_along,
        total_route_m=cumulative_m,
        projected_lat=proj_lat,
        projected_lng=proj_lng,
        segment_bearing_deg=best_bearing,
    )


def interpolate_along_polyline(polyline: list[list[float]], fraction: float) -> tuple[float, float, float]:
    """Return (lat, lng, bearing_deg) at fraction in [0, 1] along the polyline."""
    if not polyline:
        return (0.0, 0.0, 0.0)
    if len(polyline) == 1:
        return (polyline[0][0], polyline[0][1], 0.0)

    fraction = max(0.0, min(1.0, fraction))
    total = polyline_length_meters(polyline)
    if total < 1e-3:
        return (polyline[0][0], polyline[0][1], 0.0)

    target_m = fraction * total
    accum = 0.0
    for i in range(len(polyline) - 1):
        a_lat, a_lng = polyline[i][0], polyline[i][1]
        b_lat, b_lng = polyline[i + 1][0], polyline[i + 1][1]
        seg = haversine_meters(a_lat, a_lng, b_lat, b_lng)
        if accum + seg >= target_m or i == len(polyline) - 2:
            t = (target_m - accum) / seg if seg > 1e-6 else 0.0
            t = max(0.0, min(1.0, t))
            lat = a_lat + t * (b_lat - a_lat)
            lng = a_lng + t * (b_lng - a_lng)
            brg = bearing_degrees(a_lat, a_lng, b_lat, b_lng)
            return (lat, lng, brg)
        accum += seg
    return (polyline[-1][0], polyline[-1][1], 0.0)


def update_ema_speed(prev_ema: float | None, new_speed_kmh: float, min_moving_kmh: float = 3.0, alpha: float = 0.35) -> float:
    """Update Exponential Moving Average of speed while ignoring stationary noise."""
    clamped = max(0.0, min(90.0, new_speed_kmh))
    if clamped < min_moving_kmh:
        return prev_ema if prev_ema is not None else 0.0
    if prev_ema is None or prev_ema < min_moving_kmh:
        return clamped
    return alpha * clamped + (1.0 - alpha) * prev_ema


def compute_stop_etas(
    *,
    current_lat: float | None,
    current_lng: float | None,
    ema_speed_kmh: float | None,
    current_speed_kmh: float | None,
    accuracy_m: float | None,
    is_gps_stale: bool,
    polyline: list[list[float]],
    stops: list,
    default_avg_speed_kmh: float = 30.0,
    min_moving_speed_kmh: float = 3.0,
    now_utc: datetime | None = None,
) -> dict:
    """Compute intelligent per-stop ETA predictions along the assigned route."""
    now_utc = now_utc or datetime.now(timezone.utc)
    ordered_stops = sorted(stops, key=lambda s: s.stop_order)
    if not ordered_stops:
        return {"effective_speed_kmh": default_avg_speed_kmh, "confidence": "low", "stops": []}

    effective_polyline = polyline if len(polyline) >= 2 else [[s.latitude, s.longitude] for s in ordered_stops]

    # Pre-project stops onto route polyline so stop distances are consistent
    stop_alongs = []
    for s in ordered_stops:
        proj = project_point_onto_polyline(s.latitude, s.longitude, effective_polyline)
        stop_alongs.append(proj.along_route_m)

    if current_lat is None or current_lng is None:
        return {
            "effective_speed_kmh": round(default_avg_speed_kmh, 1),
            "confidence": "unavailable",
            "bus_along_route_m": 0.0,
            "total_route_m": round(polyline_length_meters(effective_polyline), 1),
            "stops": [
                {
                    "stop_id": s.id,
                    "stop_order": s.stop_order,
                    "name": s.name,
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "status": "upcoming",
                    "distance_remaining_m": None,
                    "eta_minutes": None,
                    "eta_iso": None,
                }
                for s in ordered_stops
            ],
        }

    bus_proj = project_point_onto_polyline(current_lat, current_lng, effective_polyline)
    bus_along_m = bus_proj.along_route_m

    # Choose effective speed & confidence
    raw_moving = ema_speed_kmh if (ema_speed_kmh and ema_speed_kmh >= min_moving_speed_kmh) else current_speed_kmh
    if is_gps_stale:
        speed_used = default_avg_speed_kmh
        confidence = "stale"
    elif raw_moving is not None and raw_moving >= min_moving_speed_kmh:
        blended = 0.75 * raw_moving + 0.25 * default_avg_speed_kmh
        speed_used = max(10.0, min(75.0, blended))
        confidence = "high" if (accuracy_m is None or accuracy_m <= 50.0) else "medium"
    else:
        speed_used = default_avg_speed_kmh
        confidence = "low"

    stop_results = []
    found_next = False
    upcoming_intermediate_count = 0

    for idx, s in enumerate(ordered_stops):
        stop_m = stop_alongs[idx]
        if stop_m <= bus_along_m - 60.0:
            stop_results.append({
                "stop_id": s.id,
                "stop_order": s.stop_order,
                "name": s.name,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "status": "passed",
                "distance_remaining_m": 0.0,
                "eta_minutes": 0.0,
                "eta_iso": now_utc.isoformat(),
            })
            continue

        remaining_m = max(0.0, stop_m - bus_along_m)
        if not found_next:
            status = "next"
            found_next = True
        else:
            status = "upcoming"
            upcoming_intermediate_count += 1

        # Add 0.5 min dwell allowance per intermediate stop ahead
        dwell_min = 0.5 * upcoming_intermediate_count
        travel_min = (remaining_m / 1000.0) / speed_used * 60.0
        eta_min = round(travel_min + dwell_min, 1)
        eta_dt = now_utc + timedelta(minutes=eta_min)

        stop_results.append({
            "stop_id": s.id,
            "stop_order": s.stop_order,
            "name": s.name,
            "latitude": s.latitude,
            "longitude": s.longitude,
            "status": status,
            "distance_remaining_m": round(remaining_m, 1),
            "eta_minutes": eta_min,
            "eta_iso": eta_dt.isoformat(),
        })

    return {
        "effective_speed_kmh": round(speed_used, 1),
        "confidence": confidence,
        "bus_along_route_m": round(bus_along_m, 1),
        "total_route_m": round(bus_proj.total_route_m, 1),
        "progress_pct": round(min(100.0, (bus_along_m / bus_proj.total_route_m * 100.0)) if bus_proj.total_route_m > 0 else 0.0, 1),
        "stops": stop_results,
    }
