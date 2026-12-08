from __future__ import annotations

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_

from app.extensions import db
from app.models import Notification
from app.services.notification_service import create_notification
from app.utils.auth import auth_required, role_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
@auth_required
def list_notifications():
    user = g.current_user
    q = Notification.query

    if user.role == "student":
        alloc = user.student_profile.allocation if user.student_profile else None
        route_id = alloc.route_id if alloc else None
        filters = [
            Notification.user_id == user.id,
            ((Notification.user_id.is_(None)) & (Notification.route_id.is_(None)) & (Notification.target_role.is_(None))),
            ((Notification.user_id.is_(None)) & (Notification.target_role == "student") & (Notification.route_id.is_(None))),
        ]
        if route_id is not None:
            filters.append(Notification.route_id == route_id)
        q = q.filter(or_(*filters))
    elif user.role == "driver":
        q = q.filter(
            or_(
                Notification.user_id == user.id,
                ((Notification.user_id.is_(None)) & (Notification.target_role.is_(None))),
                ((Notification.user_id.is_(None)) & (Notification.target_role == "driver")),
            )
        )

    rows = q.order_by(Notification.created_at.desc()).limit(100).all()
    unread_count = sum(1 for n in rows if not n.is_read)
    return jsonify({"notifications": [n.to_dict() for n in rows], "unread_count": unread_count}), 200


@notifications_bp.post("")
@role_required("admin")
def send_announcement():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    if not title or not message:
        return jsonify({"error": "title and message are required."}), 400

    target_role = data.get("target_role") or None
    if target_role not in (None, "student", "driver", "admin"):
        return jsonify({"error": "Invalid target_role."}), 400

    route_id = data.get("route_id")
    route_id_int = int(route_id) if route_id else None

    notif = create_notification(
        title=title,
        message=message,
        category=data.get("category") or "announcement",
        severity=data.get("severity") or "info",
        target_role=target_role,
        route_id=route_id_int,
        created_by=g.current_user.id,
    )
    return jsonify({"notification": notif.to_dict()}), 201


@notifications_bp.patch("/<int:notif_id>/read")
@auth_required
def mark_read(notif_id: int):
    notif = db.session.get(Notification, notif_id)
    if not notif:
        return jsonify({"error": "Notification not found."}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({"notification": notif.to_dict()}), 200


@notifications_bp.post("/read-all")
@auth_required
def mark_all_read():
    user = g.current_user
    if user.role == "admin":
        Notification.query.filter_by(is_read=False).update({"is_read": True})
    else:
        Notification.query.filter(
            Notification.is_read.is_(False),
            or_(Notification.user_id == user.id, Notification.user_id.is_(None)),
        ).update({"is_read": True}, synchronize_session=False)
    db.session.commit()
    return jsonify({"ok": True}), 200
