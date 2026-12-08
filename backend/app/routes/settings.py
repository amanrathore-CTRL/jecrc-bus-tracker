from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import SystemSetting
from app.utils.auth import auth_required, role_required

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@settings_bp.get("")
@auth_required
def get_settings():
    rows = SystemSetting.query.order_by(SystemSetting.key).all()
    return (
        jsonify({
            "settings": {r.key: r.value for r in rows},
            "items": [r.to_dict() for r in rows],
        }),
        200,
    )


@settings_bp.put("")
@role_required("admin")
def update_settings():
    data = request.get_json(silent=True) or {}
    updates = data.get("settings") if isinstance(data.get("settings"), dict) else data
    if not isinstance(updates, dict) or not updates:
        return jsonify({"error": "Provide a key-value map of settings to update."}), 400

    numeric_bounds = {
        "deviation_threshold_m": (25, 2000),
        "deviation_consecutive_points": (1, 10),
        "stale_gps_timeout_sec": (10, 600),
        "default_avg_speed_kmh": (5, 90),
        "min_moving_speed_kmh": (0.5, 20),
        "gps_update_interval_sec": (1, 60),
    }

    for key, raw_val in updates.items():
        if key in numeric_bounds:
            lo, hi = numeric_bounds[key]
            try:
                num = float(raw_val)
            except (TypeError, ValueError):
                return jsonify({"error": f"{key} must be a numeric value."}), 400
            if not (lo <= num <= hi):
                return jsonify({"error": f"{key} must be between {lo} and {hi}."}), 400
            val_str = str(int(num)) if num.is_integer() else str(num)
        else:
            val_str = str(raw_val).strip()
            if not val_str:
                return jsonify({"error": f"{key} cannot be empty."}), 400

        row = db.session.get(SystemSetting, key)
        if row:
            row.value = val_str
        else:
            db.session.add(SystemSetting(key=key, value=val_str))

    db.session.commit()
    rows = SystemSetting.query.order_by(SystemSetting.key).all()
    return jsonify({"settings": {r.key: r.value for r in rows}, "items": [r.to_dict() for r in rows]}), 200
