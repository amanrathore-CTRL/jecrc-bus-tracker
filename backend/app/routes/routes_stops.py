from __future__ import annotations

import json
from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
from app.models import Route, RouteStop
from app.services.osrm_routing import fetch_osrm_road_polyline
from app.services.tracking_math import polyline_length_meters
from app.utils.auth import auth_required, role_required
from app.utils.validators import validate_coordinates

routes_bp = Blueprint("routes_stops", __name__, url_prefix="/api/routes")


def _recompute_route_metrics(route: Route, custom_polyline: list | None = None) -> None:
    ordered_stops = sorted(route.stops, key=lambda s: s.stop_order)
    if custom_polyline and isinstance(custom_polyline, list) and len(custom_polyline) >= 2:
        poly = custom_polyline
    else:
        waypoints = [[s.latitude, s.longitude] for s in ordered_stops]
        if not current_app.config.get("TESTING") and len(waypoints) >= 2:
            poly = fetch_osrm_road_polyline(waypoints)
        else:
            poly = waypoints

    route.polyline_json = json.dumps(poly)
    route.total_distance_km = round(polyline_length_meters(poly) / 1000.0, 2)

    cum_km = 0.0
    prev = None
    for s in ordered_stops:
        if prev is not None:
            cum_km += polyline_length_meters([prev, [s.latitude, s.longitude]]) / 1000.0
        s.offset_distance_km = round(cum_km, 2)
        prev = [s.latitude, s.longitude]


@routes_bp.get("")
@auth_required
def list_routes():
    if g.current_user.role == "admin":
        routes = Route.query.order_by(Route.route_code).all()
    else:
        routes = Route.query.filter_by(is_active=True).order_by(Route.route_code).all()
    return jsonify({"routes": [r.to_dict(include_stops=True) for r in routes]}), 200


@routes_bp.get("/public")
def list_public_routes():
    """Public route & stop summary for student registration dropdowns (no sensitive data)."""
    routes = Route.query.filter_by(is_active=True).order_by(Route.route_code).all()
    return jsonify({"routes": [r.to_dict(include_stops=True) for r in routes]}), 200


@routes_bp.get("/<int:route_id>")
@auth_required
def get_route(route_id: int):
    route = db.session.get(Route, route_id)
    if not route:
        return jsonify({"error": "Route not found."}), 404
    return jsonify({"route": route.to_dict(include_stops=True)}), 200


@routes_bp.post("")
@role_required("admin")
def create_route():
    data = request.get_json(silent=True) or {}
    route_code = (data.get("route_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    origin_name = (data.get("origin_name") or "").strip()
    destination_name = (data.get("destination_name") or "JECRC University Campus").strip()

    if not route_code or not name or not origin_name:
        return jsonify({"error": "route_code, name, and origin_name are required."}), 400
    if Route.query.filter_by(route_code=route_code).first():
        return jsonify({"error": f"Route code {route_code} already exists."}), 409

    route = Route(
        route_code=route_code,
        name=name,
        description=(data.get("description") or "").strip() or None,
        origin_name=origin_name,
        destination_name=destination_name,
        estimated_duration_min=max(5, int(data.get("estimated_duration_min", 45))),
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(route)
    db.session.flush()

    stops_data = data.get("stops") or []
    for idx, st_data in enumerate(stops_data, start=1):
        ok, lat, lng, err = validate_coordinates(st_data.get("latitude"), st_data.get("longitude"))
        if not ok:
            db.session.rollback()
            return jsonify({"error": f"Stop #{idx}: {err}"}), 400
        stop = RouteStop(
            route_id=route.id,
            stop_order=idx,
            name=(st_data.get("name") or f"Stop {idx}").strip(),
            landmark=(st_data.get("landmark") or "").strip() or None,
            latitude=lat,
            longitude=lng,
            scheduled_offset_min=max(0, int(st_data.get("scheduled_offset_min", (idx - 1) * 7))),
            is_pickup=bool(st_data.get("is_pickup", True)),
            is_dropoff=bool(st_data.get("is_dropoff", True)),
        )
        db.session.add(stop)

    db.session.flush()
    _recompute_route_metrics(route, data.get("polyline"))
    db.session.commit()
    return jsonify({"route": route.to_dict(include_stops=True)}), 201


@routes_bp.put("/<int:route_id>")
@role_required("admin")
def update_route(route_id: int):
    route = db.session.get(Route, route_id)
    if not route:
        return jsonify({"error": "Route not found."}), 404
    data = request.get_json(silent=True) or {}

    if "route_code" in data and data["route_code"]:
        code = str(data["route_code"]).strip().upper()
        conflict = Route.query.filter(Route.route_code == code, Route.id != route.id).first()
        if conflict:
            return jsonify({"error": f"Route code {code} already exists."}), 409
        route.route_code = code
    if "name" in data and data["name"]:
        route.name = str(data["name"]).strip()
    if "description" in data:
        route.description = (data["description"] or "").strip() or None
    if "origin_name" in data and data["origin_name"]:
        route.origin_name = str(data["origin_name"]).strip()
    if "destination_name" in data and data["destination_name"]:
        route.destination_name = str(data["destination_name"]).strip()
    if "estimated_duration_min" in data:
        route.estimated_duration_min = max(5, int(data["estimated_duration_min"]))
    if "is_active" in data:
        route.is_active = bool(data["is_active"])
    if "polyline" in data and isinstance(data["polyline"], list):
        _recompute_route_metrics(route, data["polyline"])

    db.session.commit()
    return jsonify({"route": route.to_dict(include_stops=True)}), 200


@routes_bp.delete("/<int:route_id>")
@role_required("admin")
def delete_route(route_id: int):
    route = db.session.get(Route, route_id)
    if not route:
        return jsonify({"error": "Route not found."}), 404
    db.session.delete(route)
    db.session.commit()
    return jsonify({"deleted": True}), 200


# --- Stops ---
@routes_bp.post("/<int:route_id>/stops")
@role_required("admin")
def add_stop(route_id: int):
    route = db.session.get(Route, route_id)
    if not route:
        return jsonify({"error": "Route not found."}), 404
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Stop name is required."}), 400
    ok, lat, lng, err = validate_coordinates(data.get("latitude"), data.get("longitude"))
    if not ok:
        return jsonify({"error": err}), 400

    max_order = max([s.stop_order for s in route.stops], default=0)
    desired_order = data.get("stop_order")
    if desired_order is not None:
        desired_order = max(1, min(max_order + 1, int(desired_order)))
        # Two-pass shift avoids unique constraint clash during batched SQL UPDATE
        affected = [s for s in route.stops if s.stop_order >= desired_order]
        for s in affected:
            s.stop_order += 10000
        db.session.flush()
        for s in affected:
            s.stop_order -= 9999
        db.session.flush()
    else:
        desired_order = max_order + 1

    stop = RouteStop(
        route_id=route.id,
        stop_order=desired_order,
        name=name,
        landmark=(data.get("landmark") or "").strip() or None,
        latitude=lat,
        longitude=lng,
        scheduled_offset_min=max(0, int(data.get("scheduled_offset_min", (desired_order - 1) * 7))),
        is_pickup=bool(data.get("is_pickup", True)),
        is_dropoff=bool(data.get("is_dropoff", True)),
    )
    db.session.add(stop)
    db.session.flush()
    _recompute_route_metrics(route)
    db.session.commit()
    return jsonify({"stop": stop.to_dict(), "route": route.to_dict(include_stops=True)}), 201


@routes_bp.put("/<int:route_id>/stops/<int:stop_id>")
@role_required("admin")
def update_stop(route_id: int, stop_id: int):
    stop = db.session.get(RouteStop, stop_id)
    if not stop or stop.route_id != route_id:
        return jsonify({"error": "Stop not found on this route."}), 404
    data = request.get_json(silent=True) or {}

    if "name" in data and data["name"]:
        stop.name = str(data["name"]).strip()
    if "landmark" in data:
        stop.landmark = (data["landmark"] or "").strip() or None
    if "latitude" in data or "longitude" in data:
        ok, lat, lng, err = validate_coordinates(
            data.get("latitude", stop.latitude),
            data.get("longitude", stop.longitude),
        )
        if not ok:
            return jsonify({"error": err}), 400
        stop.latitude = lat
        stop.longitude = lng
    if "scheduled_offset_min" in data:
        stop.scheduled_offset_min = max(0, int(data["scheduled_offset_min"]))
    if "is_pickup" in data:
        stop.is_pickup = bool(data["is_pickup"])
    if "is_dropoff" in data:
        stop.is_dropoff = bool(data["is_dropoff"])

    db.session.flush()
    _recompute_route_metrics(stop.route)
    db.session.commit()
    return jsonify({"stop": stop.to_dict(), "route": stop.route.to_dict(include_stops=True)}), 200


@routes_bp.put("/<int:route_id>/stops/reorder")
@role_required("admin")
def reorder_stops(route_id: int):
    route = db.session.get(Route, route_id)
    if not route:
        return jsonify({"error": "Route not found."}), 404
    data = request.get_json(silent=True) or {}
    stop_ids = data.get("stop_ids")
    if not isinstance(stop_ids, list) or len(stop_ids) != len(route.stops):
        return jsonify({"error": "stop_ids must contain every stop ID of this route."}), 400

    stop_map = {s.id: s for s in route.stops}
    if set(map(int, stop_ids)) != set(stop_map.keys()):
        return jsonify({"error": "stop_ids do not match route stops."}), 400

    # Two-pass update avoids unique (route_id, stop_order) collisions
    for idx, sid in enumerate(stop_ids, start=1):
        stop_map[int(sid)].stop_order = 10000 + idx
    db.session.flush()
    for idx, sid in enumerate(stop_ids, start=1):
        stop_map[int(sid)].stop_order = idx
    db.session.flush()

    _recompute_route_metrics(route)
    db.session.commit()
    return jsonify({"route": route.to_dict(include_stops=True)}), 200


@routes_bp.delete("/<int:route_id>/stops/<int:stop_id>")
@role_required("admin")
def delete_stop(route_id: int, stop_id: int):
    stop = db.session.get(RouteStop, stop_id)
    if not stop or stop.route_id != route_id:
        return jsonify({"error": "Stop not found on this route."}), 404
    route = stop.route
    db.session.delete(stop)
    db.session.flush()

    # Re-sequence remaining stops 1..N
    for idx, s in enumerate(sorted(route.stops, key=lambda x: x.stop_order), start=1):
        s.stop_order = idx
    db.session.flush()
    _recompute_route_metrics(route)
    db.session.commit()
    return jsonify({"route": route.to_dict(include_stops=True)}), 200
