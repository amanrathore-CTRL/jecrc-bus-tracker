from __future__ import annotations

import os
from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import event, inspect
from sqlalchemy.engine import Engine

from app.config import CONFIG_MAP, ProductionConfig
from app.extensions import db, migrate, socketio


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    module_name = type(dbapi_connection).__module__
    if "sqlite" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    if cfg_cls is ProductionConfig:
        ProductionConfig.validate()

    app = Flask(__name__)
    app.config.from_object(cfg_cls)
    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)

    cors_origins = app.config.get("CORS_ORIGINS", ["*"])
    CORS(
        app,
        resources={r"/api/*": {"origins": cors_origins}},
        supports_credentials=False,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    # Import models and socket handlers BEFORE socketio.init_app so handlers are queued on SocketIO for every app instance
    from app import models  # noqa: F401
    from app.sockets import events  # noqa: F401

    async_mode = app.config.get("SOCKETIO_ASYNC_MODE", "gevent")
    socketio.init_app(
        app,
        async_mode=async_mode,
        cors_allowed_origins=cors_origins,
        ping_timeout=60,
        ping_interval=25,
    )

    from app.routes.health import health_bp
    from app.routes.auth import auth_bp
    from app.routes.fleet import fleet_bp
    from app.routes.routes_stops import routes_bp
    from app.routes.allocations import allocations_bp
    from app.routes.schedules_trips import schedules_trips_bp
    from app.routes.tracking import tracking_bp
    from app.routes.notifications import notifications_bp
    from app.routes.simulator import simulator_bp
    from app.routes.reports import reports_bp
    from app.routes.settings import settings_bp

    for bp in (
        health_bp,
        auth_bp,
        fleet_bp,
        routes_bp,
        allocations_bp,
        schedules_trips_bp,
        tracking_bp,
        notifications_bp,
        simulator_bp,
        reports_bp,
        settings_bp,
    ):
        app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Endpoint not found."}), 404

    @app.errorhandler(500)
    def internal_error(_err):
        db.session.rollback()
        return jsonify({"error": "Internal server error."}), 500

    @app.cli.command("seed")
    def seed_command():
        from app.seed import seed_demo_data
        result = seed_demo_data()
        print(result)

    # Auto-seed optional demo data if tables exist and AUTO_SEED_DEMO is enabled
    if app.config.get("AUTO_SEED_DEMO"):
        with app.app_context():
            try:
                inspector = inspect(db.engine)
                if inspector.has_table("users"):
                    from app.seed import seed_demo_data
                    seed_demo_data()
            except Exception:
                pass

    return app
