from __future__ import annotations

from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db
from app.models import Trip, utcnow, isoformat_utc

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    db_ok = True
    dialect = db.engine.dialect.name
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    active_trips = 0
    if db_ok:
        active_trips = Trip.query.filter(Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"])).count()

    return (
        jsonify({
            "status": "ok" if db_ok else "degraded",
            "database": {"connected": db_ok, "dialect": dialect},
            "active_trips": active_trips,
            "timestamp": isoformat_utc(utcnow()),
        }),
        200 if db_ok else 503,
    )
