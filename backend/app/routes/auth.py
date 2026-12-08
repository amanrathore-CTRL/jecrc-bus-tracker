from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.models import Route, RouteStop, Student, StudentTransportAllocation, User
from app.utils.auth import auth_required, create_access_token, hash_password, verify_password
from app.utils.rate_limit import limit_requests
from app.utils.validators import validate_email

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
@limit_requests(limit=15, window_sec=60, scope="register")
def register_student():
    data = request.get_json(silent=True) or {}
    email = validate_email(data.get("email"))
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip() or None
    roll_number = (data.get("roll_number") or "").strip().upper()
    department = (data.get("department") or "CSE").strip()
    semester = data.get("semester", 7)
    emergency_contact = (data.get("emergency_contact") or "").strip() or None

    if not email:
        return jsonify({"error": "A valid email address is required."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400
    if len(full_name) < 2:
        return jsonify({"error": "Full name is required."}), 400
    if not roll_number:
        return jsonify({"error": "Student roll number is required."}), 400

    try:
        semester_int = max(1, min(10, int(semester)))
    except (TypeError, ValueError):
        return jsonify({"error": "Semester must be a number between 1 and 10."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409
    if Student.query.filter_by(roll_number=roll_number).first():
        return jsonify({"error": "A student with this roll number is already registered."}), 409

    # Public registration strictly creates student accounts (never admin/driver)
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        phone=phone,
        role="student",
    )
    db.session.add(user)
    db.session.flush()

    student = Student(
        user_id=user.id,
        roll_number=roll_number,
        department=department,
        semester=semester_int,
        emergency_contact=emergency_contact,
    )
    db.session.add(student)
    db.session.flush()

    # Optional self-service route preference during registration
    route_id = data.get("route_id")
    pickup_stop_id = data.get("pickup_stop_id")
    if route_id:
        route = db.session.get(Route, int(route_id))
        if route:
            stop = db.session.get(RouteStop, int(pickup_stop_id)) if pickup_stop_id else None
            if stop and stop.route_id != route.id:
                stop = None
            last_stop = (
                RouteStop.query.filter_by(route_id=route.id)
                .order_by(RouteStop.stop_order.desc())
                .first()
            )
            db.session.add(
                StudentTransportAllocation(
                    student_id=student.id,
                    route_id=route.id,
                    pickup_stop_id=stop.id if stop else None,
                    dropoff_stop_id=last_stop.id if last_stop else None,
                    status="pending",
                )
            )

    db.session.commit()
    token = create_access_token(user)
    return jsonify({"token": token, "user": user.to_dict()}), 201


@auth_bp.post("/login")
@limit_requests(limit=20, window_sec=60, scope="login")
def login():
    data = request.get_json(silent=True) or {}
    email = validate_email(data.get("email"))
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not verify_password(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401
    if not user.is_active:
        return jsonify({"error": "This account is deactivated. Contact transport admin."}), 403

    token = create_access_token(user)
    return jsonify({"token": token, "user": user.to_dict()}), 200


@auth_bp.get("/me")
@auth_required
def get_me():
    user: User = g.current_user
    payload = {"user": user.to_dict()}
    if user.role == "student" and user.student_profile and user.student_profile.allocation:
        payload["allocation"] = user.student_profile.allocation.to_dict()
    return jsonify(payload), 200


@auth_bp.put("/me")
@auth_required
def update_me():
    user: User = g.current_user
    data = request.get_json(silent=True) or {}

    if "full_name" in data:
        name = (data.get("full_name") or "").strip()
        if len(name) < 2:
            return jsonify({"error": "Full name must be at least 2 characters."}), 400
        user.full_name = name

    if "phone" in data:
        user.phone = (data.get("phone") or "").strip() or None

    if data.get("new_password"):
        cur_pw = data.get("current_password") or ""
        if not verify_password(user.password_hash, cur_pw):
            return jsonify({"error": "Current password is incorrect."}), 400
        if len(data["new_password"]) < 6:
            return jsonify({"error": "New password must be at least 6 characters."}), 400
        user.password_hash = hash_password(data["new_password"])

    db.session.commit()
    return jsonify({"user": user.to_dict()}), 200
