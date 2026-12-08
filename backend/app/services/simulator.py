from __future__ import annotations

import math
import threading
from datetime import datetime, timezone

from app.extensions import db, socketio
from app.models import Bus, Driver, Route, Trip, TripEvent, utcnow
from app.services.tracking_math import interpolate_along_polyline, polyline_length_meters
from app.services.tracking_pipeline import process_gps_update


class DemoSimulatorManager:
    """Controls realistic route-following GPS simulation using the real tracking pipeline."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._state: dict | None = None
        self._app = None

    def _status_unlocked(self) -> dict:
        if not self._state:
            return {
                "running": False,
                "paused": False,
                "trip_id": None,
                "route_id": None,
                "interval_sec": 2.0,
                "speed_kmh": 34.0,
                "progress_fraction": 0.0,
                "inject_deviation": False,
            }
        return {
            "running": self._state["running"],
            "paused": self._state["paused"],
            "trip_id": self._state["trip_id"],
            "route_id": self._state["route_id"],
            "interval_sec": self._state["interval_sec"],
            "speed_kmh": self._state["speed_kmh"],
            "progress_fraction": round(self._state["fraction"], 4),
            "inject_deviation": self._state["inject_deviation"],
        }

    def get_status(self) -> dict:
        with self._lock:
            return self._status_unlocked()

    def start(
        self,
        app,
        *,
        route_id: int,
        bus_id: int | None = None,
        driver_id: int | None = None,
        interval_sec: float = 2.0,
        speed_kmh: float = 34.0,
        inject_deviation: bool = False,
        started_by_user_id: int | None = None,
    ) -> tuple[bool, dict]:
        # Stop any previous simulation cleanly
        self.stop(app)

        route = db.session.get(Route, route_id)
        if not route:
            return (False, {"error": "Route not found."})
        polyline = route.get_polyline()
        if len(polyline) < 2:
            return (False, {"error": "Route must have at least 2 stops or polyline points to simulate."})

        # Ensure we do not hijack an active real_gps trip on this route/bus
        existing_real = Trip.query.filter(
            Trip.route_id == route.id,
            Trip.tracking_mode == "real_gps",
            Trip.status.in_(["in_progress", "paused", "delayed", "breakdown"]),
        ).first()
        if existing_real:
            return (
                False,
                {
                    "error": (
                        f"Route {route.route_code} already has an active REAL GPS trip (#{existing_real.id}). "
                        "End the real trip first before starting DEMO MODE on this route."
                    )
                },
            )

        bus = db.session.get(Bus, bus_id) if bus_id else Bus.query.filter_by(is_active=True).first()
        if not bus:
            return (False, {"error": "No active bus available for simulation."})

        driver = db.session.get(Driver, driver_id) if driver_id else (bus.assigned_driver or Driver.query.first())
        if not driver:
            return (False, {"error": "No driver profile available for simulation."})

        trip = Trip(
            route_id=route.id,
            bus_id=bus.id,
            driver_id=driver.id,
            status="in_progress",
            tracking_mode="demo_mode",
            started_at=utcnow(),
            driver_connected=True,
            notes="DEMO MODE automated GPS simulation",
        )
        db.session.add(trip)
        db.session.flush()
        db.session.add(
            TripEvent(
                trip_id=trip.id,
                event_type="started",
                description=f"DEMO MODE simulation started on route {route.route_code}.",
                reported_by=started_by_user_id,
            )
        )
        db.session.commit()

        interval = max(0.5, min(15.0, float(interval_sec)))
        spd = max(10.0, min(70.0, float(speed_kmh)))

        with self._lock:
            self._app = app
            self._state = {
                "running": True,
                "paused": False,
                "trip_id": trip.id,
                "route_id": route.id,
                "polyline": polyline,
                "total_m": max(200.0, polyline_length_meters(polyline)),
                "interval_sec": interval,
                "speed_kmh": spd,
                "fraction": 0.0,
                "seq": 0,
                "inject_deviation": bool(inject_deviation),
            }

        # Emit initial point immediately
        self.step_once(app)
        socketio.start_background_task(self._run_loop, app, trip.id)
        return (True, {"status": self.get_status(), "trip": trip.to_dict()})

    def pause(self) -> tuple[bool, dict]:
        with self._lock:
            if not self._state or not self._state["running"]:
                return (False, {"error": "No active simulation running."})
            self._state["paused"] = True
            trip_id = self._state["trip_id"]
        trip = db.session.get(Trip, trip_id)
        if trip and trip.is_active_trip():
            trip.status = "paused"
            db.session.commit()
            socketio.emit("trip:status_changed", trip.to_dict(), to=f"trip:{trip.id}")
            socketio.emit("trip:status_changed", trip.to_dict(), to="admins")
        return (True, self.get_status())

    def resume(self) -> tuple[bool, dict]:
        with self._lock:
            if not self._state or not self._state["running"]:
                return (False, {"error": "No active simulation running."})
            self._state["paused"] = False
            trip_id = self._state["trip_id"]
        trip = db.session.get(Trip, trip_id)
        if trip and trip.is_active_trip():
            trip.status = "in_progress"
            db.session.commit()
            socketio.emit("trip:status_changed", trip.to_dict(), to=f"trip:{trip.id}")
            socketio.emit("trip:status_changed", trip.to_dict(), to="admins")
        return (True, self.get_status())

    def set_deviation_mode(self, enabled: bool) -> tuple[bool, dict]:
        with self._lock:
            if not self._state or not self._state["running"]:
                return (False, {"error": "No active simulation running."})
            self._state["inject_deviation"] = bool(enabled)
        return (True, self.get_status())

    def stop(self, app=None) -> tuple[bool, dict]:
        with self._lock:
            if not self._state:
                return (True, self._status_unlocked())
            trip_id = self._state["trip_id"]
            self._state["running"] = False
            self._state = None

        trip = db.session.get(Trip, trip_id)
        if trip and trip.is_active_trip():
            trip.status = "completed"
            trip.ended_at = utcnow()
            trip.driver_connected = False
            db.session.add(
                TripEvent(
                    trip_id=trip.id,
                    event_type="ended",
                    description="DEMO MODE simulation stopped.",
                )
            )
            db.session.commit()
            socketio.emit("trip:status_changed", trip.to_dict(), to=f"trip:{trip.id}")
            socketio.emit("trip:status_changed", trip.to_dict(), to="admins")
        return (True, self.get_status())

    def step_once(self, app=None) -> dict | None:
        with self._lock:
            if not self._state or not self._state["running"] or self._state["paused"]:
                return None
            st = dict(self._state)

        trip = db.session.get(Trip, st["trip_id"])
        if not trip or not trip.is_active_trip():
            with self._lock:
                self._state = None
            return None

        lat, lng, brg = interpolate_along_polyline(st["polyline"], st["fraction"])

        # Optional live route-deviation demonstration (~260m perpendicular offset)
        if st["inject_deviation"]:
            lat += 0.00235  # ~261m north offset

        # Simulate realistic speed variations along stops
        jitter = 3.0 * math.sin(st["seq"] * 0.7)
        effective_speed = max(12.0, st["speed_kmh"] + jitter)

        seq = st["seq"] + 1
        ok, payload, _ = process_gps_update(
            trip=trip,
            lat=lat,
            lng=lng,
            speed_kmh=effective_speed,
            heading=brg,
            accuracy_m=8.0,
            recorded_at=datetime.now(timezone.utc).isoformat(),
            sequence_no=seq,
            source="simulator",
        )

        # Advance along route based on speed * interval
        step_m = (effective_speed / 3.6) * st["interval_sec"]
        next_frac = st["fraction"] + (step_m / st["total_m"])
        if next_frac >= 1.0:
            next_frac = 0.0  # Loop cleanly for continuous demonstration

        with self._lock:
            if self._state and self._state["trip_id"] == st["trip_id"]:
                self._state["seq"] = seq
                self._state["fraction"] = next_frac

        return payload if ok else None

    def _run_loop(self, app, trip_id: int) -> None:
        while True:
            with self._lock:
                if not self._state or not self._state["running"] or self._state["trip_id"] != trip_id:
                    break
                interval = self._state["interval_sec"]
                paused = self._state["paused"]
            socketio.sleep(interval)
            if paused:
                continue
            with app.app_context():
                self.step_once(app)


simulator_manager = DemoSimulatorManager()
