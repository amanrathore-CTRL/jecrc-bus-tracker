from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from app.services.simulator import simulator_manager
from app.utils.auth import role_required

simulator_bp = Blueprint("simulator", __name__, url_prefix="/api/simulator")


@simulator_bp.get("/status")
@role_required("admin")
def get_simulator_status():
    return jsonify({"simulator": simulator_manager.get_status()}), 200


@simulator_bp.post("/start")
@role_required("admin")
def start_simulator():
    data = request.get_json(silent=True) or {}
    route_id = data.get("route_id")
    if not route_id:
        return jsonify({"error": "route_id is required to start DEMO MODE simulation."}), 400

    ok, result = simulator_manager.start(
        current_app._get_current_object(),
        route_id=int(route_id),
        bus_id=int(data["bus_id"]) if data.get("bus_id") else None,
        driver_id=int(data["driver_id"]) if data.get("driver_id") else None,
        interval_sec=float(data.get("interval_sec", 2.0)),
        speed_kmh=float(data.get("speed_kmh", 34.0)),
        inject_deviation=bool(data.get("inject_deviation", False)),
        started_by_user_id=g.current_user.id,
    )
    if not ok:
        return jsonify(result), 409
    return jsonify(result), 200


@simulator_bp.post("/pause")
@role_required("admin")
def pause_simulator():
    ok, result = simulator_manager.pause()
    return jsonify(result), 200 if ok else 400


@simulator_bp.post("/resume")
@role_required("admin")
def resume_simulator():
    ok, result = simulator_manager.resume()
    return jsonify(result), 200 if ok else 400


@simulator_bp.post("/deviation")
@role_required("admin")
def toggle_simulator_deviation():
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get("enabled", False))
    ok, result = simulator_manager.set_deviation_mode(enabled)
    return jsonify(result), 200 if ok else 400


@simulator_bp.post("/stop")
@role_required("admin")
def stop_simulator():
    ok, result = simulator_manager.stop(current_app._get_current_object())
    return jsonify({"simulator": result}), 200 if ok else 400
