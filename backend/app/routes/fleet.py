from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import Bus, Driver, Student, User
from app.utils.auth import hash_password, role_required
from app.utils.validators import validate_email

fleet_bp = Blueprint("fleet", __name__, url_prefix="/api")


# --- Buses ---
@fleet_bp.get("/buses")
@role_required("admin", "driver")
def list_buses():
    buses = Bus.query.order_by(Bus.bus_number).all()
    return jsonify({"buses": [b.to_dict() for b in buses]}), 200


@fleet_bp.post("/buses")
@role_required("admin")
def create_bus():
    data = request.get_json(silent=True) or {}
    bus_number = (data.get("bus_number") or "").strip().upper()
    reg = (data.get("registration_number") or "").strip().upper()
    if not bus_number or not reg:
        return jsonify({"error": "bus_number and registration_number are required."}), 400
    if Bus.query.filter((Bus.bus_number == bus_number) | (Bus.registration_number == reg)).first():
        return jsonify({"error": "Bus number or registration number already exists."}), 409

    try:
        capacity = max(10, min(100, int(data.get("capacity", 45))))
    except (TypeError, ValueError):
        return jsonify({"error": "capacity must be an integer."}), 400

    assigned_driver_id = data.get("assigned_driver_id")
    if assigned_driver_id is not None and not db.session.get(Driver, int(assigned_driver_id)):
        return jsonify({"error": "Assigned driver not found."}), 404

    bus_type = (data.get("bus_type") or "AC").strip()
    if bus_type not in ("AC", "Non-AC"):
        return jsonify({"error": "bus_type must be 'AC' or 'Non-AC'."}), 400

    bus = Bus(
        bus_number=bus_number,
        registration_number=reg,
        capacity=capacity,
        model=(data.get("model") or "Tata Starbus Ultra 45S").strip(),
        bus_type=bus_type,
        gps_device_label=(data.get("gps_device_label") or "Driver Smartphone GPS").strip(),
        is_active=bool(data.get("is_active", True)),
        assigned_driver_id=int(assigned_driver_id) if assigned_driver_id else None,
    )
    db.session.add(bus)
    db.session.commit()
    return jsonify({"bus": bus.to_dict()}), 201


@fleet_bp.put("/buses/<int:bus_id>")
@role_required("admin")
def update_bus(bus_id: int):
    bus = db.session.get(Bus, bus_id)
    if not bus:
        return jsonify({"error": "Bus not found."}), 404
    data = request.get_json(silent=True) or {}

    if "bus_number" in data and data["bus_number"]:
        bus.bus_number = str(data["bus_number"]).strip().upper()
    if "registration_number" in data and data["registration_number"]:
        bus.registration_number = str(data["registration_number"]).strip().upper()
    if "capacity" in data:
        bus.capacity = max(10, min(100, int(data["capacity"])))
    if "model" in data and data["model"]:
        bus.model = str(data["model"]).strip()
    if "bus_type" in data and data["bus_type"] in ("AC", "Non-AC"):
        bus.bus_type = data["bus_type"]
    if "gps_device_label" in data:
        bus.gps_device_label = (data["gps_device_label"] or "").strip() or None
    if "is_active" in data:
        bus.is_active = bool(data["is_active"])
    if "assigned_driver_id" in data:
        drv_id = data["assigned_driver_id"]
        if drv_id is None or drv_id == "":
            bus.assigned_driver_id = None
        else:
            if not db.session.get(Driver, int(drv_id)):
                return jsonify({"error": "Assigned driver not found."}), 404
            bus.assigned_driver_id = int(drv_id)

    db.session.commit()
    return jsonify({"bus": bus.to_dict()}), 200


@fleet_bp.delete("/buses/<int:bus_id>")
@role_required("admin")
def delete_bus(bus_id: int):
    bus = db.session.get(Bus, bus_id)
    if not bus:
        return jsonify({"error": "Bus not found."}), 404
    db.session.delete(bus)
    db.session.commit()
    return jsonify({"deleted": True}), 200


# --- Drivers ---
@fleet_bp.get("/drivers")
@role_required("admin")
def list_drivers():
    drivers = Driver.query.all()
    return jsonify({"drivers": [d.to_dict(include_user=True) for d in drivers]}), 200


@fleet_bp.post("/drivers")
@role_required("admin")
def create_driver():
    data = request.get_json(silent=True) or {}
    email = validate_email(data.get("email"))
    password = data.get("password") or "Driver@123"
    full_name = (data.get("full_name") or "").strip()
    license_number = (data.get("license_number") or "").strip().upper()
    badge_id = (data.get("badge_id") or "").strip().upper()

    if not email or not full_name or not license_number or not badge_id:
        return jsonify({"error": "email, full_name, license_number, and badge_id are required."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already registered."}), 409
    if Driver.query.filter((Driver.license_number == license_number) | (Driver.badge_id == badge_id)).first():
        return jsonify({"error": "Driver license number or badge ID already exists."}), 409

    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone=(data.get("phone") or "").strip() or None,
        role="driver",
    )
    db.session.add(user)
    db.session.flush()

    driver = Driver(
        user_id=user.id,
        license_number=license_number,
        license_expiry=(data.get("license_expiry") or "").strip() or None,
        badge_id=badge_id,
        status=(data.get("status") or "available"),
    )
    db.session.add(driver)
    db.session.commit()
    return jsonify({"driver": driver.to_dict(include_user=True)}), 201


@fleet_bp.put("/drivers/<int:driver_id>")
@role_required("admin")
def update_driver(driver_id: int):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"error": "Driver not found."}), 404
    data = request.get_json(silent=True) or {}

    if "full_name" in data and data["full_name"]:
        driver.user.full_name = str(data["full_name"]).strip()
    if "phone" in data:
        driver.user.phone = (data["phone"] or "").strip() or None
    if "is_active" in data:
        driver.user.is_active = bool(data["is_active"])
    if "license_number" in data and data["license_number"]:
        driver.license_number = str(data["license_number"]).strip().upper()
    if "license_expiry" in data:
        driver.license_expiry = (data["license_expiry"] or "").strip() or None
    if "badge_id" in data and data["badge_id"]:
        driver.badge_id = str(data["badge_id"]).strip().upper()
    if "status" in data and data["status"] in ("available", "on_trip", "off_duty"):
        driver.status = data["status"]

    db.session.commit()
    return jsonify({"driver": driver.to_dict(include_user=True)}), 200


@fleet_bp.delete("/drivers/<int:driver_id>")
@role_required("admin")
def delete_driver(driver_id: int):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"error": "Driver not found."}), 404
    user = driver.user
    db.session.delete(user)
    db.session.commit()
    return jsonify({"deleted": True}), 200


# --- Students (Admin Only - privacy protected) ---
@fleet_bp.get("/students")
@role_required("admin")
def list_students():
    students = Student.query.all()
    out = []
    for s in students:
        item = s.to_dict(include_user=True)
        item["allocation"] = s.allocation.to_dict() if s.allocation else None
        out.append(item)
    return jsonify({"students": out}), 200


@fleet_bp.post("/students")
@role_required("admin")
def create_student():
    data = request.get_json(silent=True) or {}
    email = validate_email(data.get("email"))
    password = data.get("password") or "Student@123"
    full_name = (data.get("full_name") or "").strip()
    roll_number = (data.get("roll_number") or "").strip().upper()

    if not email or not full_name or not roll_number:
        return jsonify({"error": "email, full_name, and roll_number are required."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already registered."}), 409
    if Student.query.filter_by(roll_number=roll_number).first():
        return jsonify({"error": "Roll number already registered."}), 409

    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone=(data.get("phone") or "").strip() or None,
        role="student",
    )
    db.session.add(user)
    db.session.flush()

    student = Student(
        user_id=user.id,
        roll_number=roll_number,
        department=(data.get("department") or "CSE").strip(),
        semester=int(data.get("semester", 7)),
        emergency_contact=(data.get("emergency_contact") or "").strip() or None,
    )
    db.session.add(student)
    db.session.commit()
    return jsonify({"student": student.to_dict(include_user=True)}), 201


@fleet_bp.delete("/students/<int:student_id>")
@role_required("admin")
def delete_student(student_id: int):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify({"error": "Student not found."}), 404
    db.session.delete(student.user)
    db.session.commit()
    return jsonify({"deleted": True}), 200
