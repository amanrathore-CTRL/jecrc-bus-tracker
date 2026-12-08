from __future__ import annotations

import json
from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def isoformat_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(24), nullable=True)
    role = db.Column(db.String(20), nullable=False, index=True)  # admin | driver | student
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    student_profile = db.relationship("Student", back_populates="user", uselist=False, cascade="all, delete-orphan")
    driver_profile = db.relationship("Driver", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "phone": self.phone,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": isoformat_utc(self.created_at),
        }
        if self.role == "student" and self.student_profile:
            data["student"] = self.student_profile.to_dict()
        if self.role == "driver" and self.driver_profile:
            data["driver"] = self.driver_profile.to_dict()
        return data


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    roll_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    department = db.Column(db.String(80), nullable=False, default="CSE")
    semester = db.Column(db.Integer, nullable=False, default=7)
    emergency_contact = db.Column(db.String(24), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="student_profile")
    allocation = db.relationship(
        "StudentTransportAllocation",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_user: bool = False) -> dict:
        d = {
            "id": self.id,
            "user_id": self.user_id,
            "roll_number": self.roll_number,
            "department": self.department,
            "semester": self.semester,
            "emergency_contact": self.emergency_contact,
            "created_at": isoformat_utc(self.created_at),
        }
        if include_user and self.user:
            d["full_name"] = self.user.full_name
            d["email"] = self.user.email
            d["phone"] = self.user.phone
            d["is_active"] = self.user.is_active
        return d


class Driver(db.Model):
    __tablename__ = "drivers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    license_number = db.Column(db.String(50), unique=True, nullable=False)
    license_expiry = db.Column(db.String(20), nullable=True)
    badge_id = db.Column(db.String(30), unique=True, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="available")  # available | on_trip | off_duty
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="driver_profile")
    assigned_buses = db.relationship("Bus", back_populates="assigned_driver")
    trips = db.relationship("Trip", back_populates="driver")

    def to_dict(self, include_user: bool = False) -> dict:
        d = {
            "id": self.id,
            "user_id": self.user_id,
            "license_number": self.license_number,
            "license_expiry": self.license_expiry,
            "badge_id": self.badge_id,
            "status": self.status,
            "created_at": isoformat_utc(self.created_at),
        }
        if include_user and self.user:
            d["full_name"] = self.user.full_name
            d["email"] = self.user.email
            d["phone"] = self.user.phone
            d["is_active"] = self.user.is_active
        return d


class Bus(db.Model):
    __tablename__ = "buses"

    id = db.Column(db.Integer, primary_key=True)
    bus_number = db.Column(db.String(30), unique=True, nullable=False, index=True)
    registration_number = db.Column(db.String(40), unique=True, nullable=False)
    capacity = db.Column(db.Integer, nullable=False, default=45)
    model = db.Column(db.String(80), nullable=False, default="Tata Starbus Ultra 45S")
    bus_type = db.Column(db.String(16), nullable=False, default="AC")  # AC | Non-AC
    gps_device_label = db.Column(db.String(80), nullable=True, default="Driver Smartphone GPS")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    assigned_driver_id = db.Column(db.Integer, db.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    assigned_driver = db.relationship("Driver", back_populates="assigned_buses")
    trips = db.relationship("Trip", back_populates="bus")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "bus_number": self.bus_number,
            "registration_number": self.registration_number,
            "capacity": self.capacity,
            "model": self.model,
            "bus_type": self.bus_type,
            "gps_device_label": self.gps_device_label,
            "is_active": self.is_active,
            "assigned_driver_id": self.assigned_driver_id,
            "assigned_driver_name": self.assigned_driver.user.full_name if self.assigned_driver and self.assigned_driver.user else None,
            "created_at": isoformat_utc(self.created_at),
        }


class Route(db.Model):
    __tablename__ = "routes"

    id = db.Column(db.Integer, primary_key=True)
    route_code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    name = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=True)
    origin_name = db.Column(db.String(120), nullable=False)
    destination_name = db.Column(db.String(120), nullable=False, default="JECRC University Campus")
    polyline_json = db.Column(db.Text, nullable=False, default="[]")  # JSON list of [lat, lng]
    total_distance_km = db.Column(db.Float, nullable=False, default=0.0)
    estimated_duration_min = db.Column(db.Integer, nullable=False, default=45)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    stops = db.relationship(
        "RouteStop",
        back_populates="route",
        order_by="RouteStop.stop_order",
        cascade="all, delete-orphan",
    )
    schedules = db.relationship("Schedule", back_populates="route", cascade="all, delete-orphan")
    trips = db.relationship("Trip", back_populates="route")

    def get_polyline(self) -> list[list[float]]:
        try:
            pts = json.loads(self.polyline_json or "[]")
            if isinstance(pts, list) and len(pts) >= 2:
                return pts
        except (ValueError, TypeError):
            pass
        return [[s.latitude, s.longitude] for s in sorted(self.stops, key=lambda x: x.stop_order)]

    def to_dict(self, include_stops: bool = True) -> dict:
        d = {
            "id": self.id,
            "route_code": self.route_code,
            "name": self.name,
            "description": self.description,
            "origin_name": self.origin_name,
            "destination_name": self.destination_name,
            "polyline": self.get_polyline(),
            "total_distance_km": round(self.total_distance_km or 0.0, 2),
            "estimated_duration_min": self.estimated_duration_min,
            "is_active": self.is_active,
            "stop_count": len(self.stops),
            "created_at": isoformat_utc(self.created_at),
        }
        if include_stops:
            d["stops"] = [s.to_dict() for s in sorted(self.stops, key=lambda x: x.stop_order)]
        return d


class RouteStop(db.Model):
    __tablename__ = "route_stops"
    __table_args__ = (
        db.UniqueConstraint("route_id", "stop_order", name="uq_route_stop_order"),
        db.Index("ix_route_stops_route_order", "route_id", "stop_order"),
    )

    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    stop_order = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    landmark = db.Column(db.String(160), nullable=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    offset_distance_km = db.Column(db.Float, nullable=False, default=0.0)
    scheduled_offset_min = db.Column(db.Integer, nullable=False, default=0)
    is_pickup = db.Column(db.Boolean, nullable=False, default=True)
    is_dropoff = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    route = db.relationship("Route", back_populates="stops")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "route_id": self.route_id,
            "stop_order": self.stop_order,
            "name": self.name,
            "landmark": self.landmark,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "offset_distance_km": round(self.offset_distance_km or 0.0, 2),
            "scheduled_offset_min": self.scheduled_offset_min,
            "is_pickup": self.is_pickup,
            "is_dropoff": self.is_dropoff,
        }


class StudentTransportAllocation(db.Model):
    __tablename__ = "student_transport_allocations"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_id = db.Column(db.Integer, db.ForeignKey("buses.id", ondelete="SET NULL"), nullable=True)
    pickup_stop_id = db.Column(db.Integer, db.ForeignKey("route_stops.id", ondelete="SET NULL"), nullable=True)
    dropoff_stop_id = db.Column(db.Integer, db.ForeignKey("route_stops.id", ondelete="SET NULL"), nullable=True)
    batch = db.Column(db.String(20), nullable=False, default="morning")  # morning (8:00-12:50) | evening (13:00-18:00)
    academic_year = db.Column(db.String(20), nullable=False, default="2026-27")
    status = db.Column(db.String(20), nullable=False, default="active")  # active | pending | suspended
    allocated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    student = db.relationship("Student", back_populates="allocation")
    route = db.relationship("Route")
    bus = db.relationship("Bus")
    pickup_stop = db.relationship("RouteStop", foreign_keys=[pickup_stop_id])
    dropoff_stop = db.relationship("RouteStop", foreign_keys=[dropoff_stop_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.user.full_name if self.student and self.student.user else None,
            "roll_number": self.student.roll_number if self.student else None,
            "department": self.student.department if self.student else None,
            "route_id": self.route_id,
            "route_code": self.route.route_code if self.route else None,
            "route_name": self.route.name if self.route else None,
            "bus_id": self.bus_id,
            "bus_number": self.bus.bus_number if self.bus else None,
            "bus_type": self.bus.bus_type if self.bus else None,
            "pickup_stop_id": self.pickup_stop_id,
            "pickup_stop": self.pickup_stop.to_dict() if self.pickup_stop else None,
            "dropoff_stop_id": self.dropoff_stop_id,
            "dropoff_stop": self.dropoff_stop.to_dict() if self.dropoff_stop else None,
            "batch": self.batch,
            "academic_year": self.academic_year,
            "status": self.status,
            "allocated_at": isoformat_utc(self.allocated_at),
        }


class Schedule(db.Model):
    __tablename__ = "schedules"

    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    bus_id = db.Column(db.Integer, db.ForeignKey("buses.id", ondelete="CASCADE"), nullable=False)
    driver_id = db.Column(db.Integer, db.ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False)
    batch = db.Column(db.String(20), nullable=False, default="morning")  # morning | evening
    shift_name = db.Column(db.String(60), nullable=False, default="Morning Pickup")
    departure_time = db.Column(db.String(10), nullable=False)  # HH:MM
    arrival_time = db.Column(db.String(10), nullable=False)    # HH:MM
    days_of_week = db.Column(db.String(40), nullable=False, default="Mon,Tue,Wed,Thu,Fri,Sat")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    route = db.relationship("Route", back_populates="schedules")
    bus = db.relationship("Bus")
    driver = db.relationship("Driver")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "route_id": self.route_id,
            "route_code": self.route.route_code if self.route else None,
            "route_name": self.route.name if self.route else None,
            "bus_id": self.bus_id,
            "bus_number": self.bus.bus_number if self.bus else None,
            "bus_type": self.bus.bus_type if self.bus else None,
            "driver_id": self.driver_id,
            "driver_name": self.driver.user.full_name if self.driver and self.driver.user else None,
            "batch": self.batch,
            "shift_name": self.shift_name,
            "departure_time": self.departure_time,
            "arrival_time": self.arrival_time,
            "days_of_week": self.days_of_week,
            "is_active": self.is_active,
            "created_at": isoformat_utc(self.created_at),
        }


class Trip(db.Model):
    __tablename__ = "trips"
    __table_args__ = (
        db.Index("ix_trips_status_driver", "status", "driver_id"),
        db.Index("ix_trips_route_status", "route_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey("schedules.id", ondelete="SET NULL"), nullable=True)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    bus_id = db.Column(db.Integer, db.ForeignKey("buses.id", ondelete="CASCADE"), nullable=False)
    driver_id = db.Column(db.Integer, db.ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False)
    batch = db.Column(db.String(20), nullable=False, default="morning")  # morning | evening
    status = db.Column(db.String(24), nullable=False, default="scheduled", index=True)
    # scheduled | in_progress | paused | delayed | breakdown | completed | cancelled
    tracking_mode = db.Column(db.String(20), nullable=False, default="real_gps")  # real_gps | demo_mode
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ended_at = db.Column(db.DateTime(timezone=True), nullable=True)
    current_lat = db.Column(db.Float, nullable=True)
    current_lng = db.Column(db.Float, nullable=True)
    current_speed_kmh = db.Column(db.Float, nullable=True)
    ema_speed_kmh = db.Column(db.Float, nullable=True)
    current_heading = db.Column(db.Float, nullable=True)
    current_accuracy_m = db.Column(db.Float, nullable=True)
    last_gps_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_sequence_no = db.Column(db.Integer, nullable=False, default=0)
    is_deviated = db.Column(db.Boolean, nullable=False, default=False)
    current_deviation_m = db.Column(db.Float, nullable=False, default=0.0)
    consecutive_deviation_count = db.Column(db.Integer, nullable=False, default=0)
    driver_connected = db.Column(db.Boolean, nullable=False, default=False)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    schedule = db.relationship("Schedule")
    route = db.relationship("Route", back_populates="trips")
    bus = db.relationship("Bus", back_populates="trips")
    driver = db.relationship("Driver", back_populates="trips")
    locations = db.relationship("BusLocation", back_populates="trip", cascade="all, delete-orphan")
    events = db.relationship("TripEvent", back_populates="trip", cascade="all, delete-orphan")
    deviation_events = db.relationship("RouteDeviationEvent", back_populates="trip", cascade="all, delete-orphan")

    def is_active_trip(self) -> bool:
        return self.status in ("in_progress", "paused", "delayed", "breakdown")

    def compute_gps_freshness(self, stale_timeout_sec: int = 45) -> tuple[bool, int | None]:
        if not self.last_gps_at:
            return (True, None)
        last = self.last_gps_at
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        age = max(0, int((utcnow() - last).total_seconds()))
        return (age > stale_timeout_sec, age)

    def to_dict(self, stale_timeout_sec: int = 45) -> dict:
        is_stale, age_sec = self.compute_gps_freshness(stale_timeout_sec)
        return {
            "id": self.id,
            "schedule_id": self.schedule_id,
            "route_id": self.route_id,
            "route_code": self.route.route_code if self.route else None,
            "route_name": self.route.name if self.route else None,
            "bus_id": self.bus_id,
            "bus_number": self.bus.bus_number if self.bus else None,
            "bus_type": self.bus.bus_type if self.bus else None,
            "driver_id": self.driver_id,
            "batch": self.batch,
            "driver_name": self.driver.user.full_name if self.driver and self.driver.user else None,
            "driver_phone": self.driver.user.phone if self.driver and self.driver.user else None,
            "status": self.status,
            "tracking_mode": self.tracking_mode,
            "is_demo": self.tracking_mode == "demo_mode",
            "started_at": isoformat_utc(self.started_at),
            "ended_at": isoformat_utc(self.ended_at),
            "current_lat": self.current_lat,
            "current_lng": self.current_lng,
            "current_speed_kmh": round(self.current_speed_kmh, 1) if self.current_speed_kmh is not None else None,
            "ema_speed_kmh": round(self.ema_speed_kmh, 1) if self.ema_speed_kmh is not None else None,
            "current_heading": round(self.current_heading, 1) if self.current_heading is not None else None,
            "current_accuracy_m": round(self.current_accuracy_m, 1) if self.current_accuracy_m is not None else None,
            "last_gps_at": isoformat_utc(self.last_gps_at),
            "gps_age_sec": age_sec,
            "is_gps_stale": is_stale,
            "last_sequence_no": self.last_sequence_no,
            "is_deviated": self.is_deviated,
            "current_deviation_m": round(self.current_deviation_m or 0.0, 1),
            "driver_connected": self.driver_connected,
            "notes": self.notes,
            "created_at": isoformat_utc(self.created_at),
        }


class BusLocation(db.Model):
    __tablename__ = "bus_locations"
    __table_args__ = (
        db.Index("ix_bus_locations_trip_recorded", "trip_id", "recorded_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    bus_id = db.Column(db.Integer, db.ForeignKey("buses.id", ondelete="CASCADE"), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    speed_kmh = db.Column(db.Float, nullable=False, default=0.0)
    heading = db.Column(db.Float, nullable=True)
    accuracy_m = db.Column(db.Float, nullable=True)
    sequence_no = db.Column(db.Integer, nullable=False, default=0)
    source = db.Column(db.String(20), nullable=False, default="driver_gps")  # driver_gps | simulator
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False)
    received_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    trip = db.relationship("Trip", back_populates="locations")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "trip_id": self.trip_id,
            "bus_id": self.bus_id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "speed_kmh": round(self.speed_kmh, 1),
            "heading": self.heading,
            "accuracy_m": self.accuracy_m,
            "sequence_no": self.sequence_no,
            "source": self.source,
            "recorded_at": isoformat_utc(self.recorded_at),
            "received_at": isoformat_utc(self.received_at),
        }


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (
        db.Index("ix_notifications_user_read", "user_id", "is_read"),
        db.Index("ix_notifications_route_created", "route_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    target_role = db.Column(db.String(20), nullable=True)  # null=all | student | driver | admin
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(30), nullable=False, default="announcement")
    # announcement | delay | breakdown | deviation | route_change | arrival | system
    severity = db.Column(db.String(20), nullable=False, default="info")  # info | warning | critical
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    route = db.relationship("Route")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "target_role": self.target_role,
            "route_id": self.route_id,
            "route_code": self.route.route_code if self.route else None,
            "trip_id": self.trip_id,
            "title": self.title,
            "message": self.message,
            "category": self.category,
            "severity": self.severity,
            "is_read": self.is_read,
            "created_by": self.created_by,
            "created_at": isoformat_utc(self.created_at),
        }


class TripEvent(db.Model):
    __tablename__ = "trip_events"
    __table_args__ = (
        db.Index("ix_trip_events_trip_created", "trip_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    event_type = db.Column(db.String(30), nullable=False)
    # started | ended | delay | breakdown | route_change | paused | resumed | gps_stale | driver_disconnected
    description = db.Column(db.Text, nullable=False)
    reported_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    trip = db.relationship("Trip", back_populates="events")

    def to_dict(self) -> dict:
        meta = None
        if self.metadata_json:
            try:
                meta = json.loads(self.metadata_json)
            except ValueError:
                meta = self.metadata_json
        return {
            "id": self.id,
            "trip_id": self.trip_id,
            "event_type": self.event_type,
            "description": self.description,
            "reported_by": self.reported_by,
            "metadata": meta,
            "created_at": isoformat_utc(self.created_at),
        }


class RouteDeviationEvent(db.Model):
    __tablename__ = "route_deviation_events"
    __table_args__ = (
        db.Index("ix_deviation_trip_created", "trip_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False)
    bus_id = db.Column(db.Integer, db.ForeignKey("buses.id", ondelete="CASCADE"), nullable=False)
    route_id = db.Column(db.Integer, db.ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    distance_from_route_m = db.Column(db.Float, nullable=False)
    threshold_m = db.Column(db.Float, nullable=False)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    trip = db.relationship("Trip", back_populates="deviation_events")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "trip_id": self.trip_id,
            "bus_id": self.bus_id,
            "route_id": self.route_id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "distance_from_route_m": round(self.distance_from_route_m, 1),
            "threshold_m": round(self.threshold_m, 1),
            "resolved_at": isoformat_utc(self.resolved_at),
            "created_at": isoformat_utc(self.created_at),
        }


class SystemSetting(db.Model):
    __tablename__ = "system_settings"

    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.Text, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "value": self.value,
            "description": self.description,
            "updated_at": isoformat_utc(self.updated_at),
        }
