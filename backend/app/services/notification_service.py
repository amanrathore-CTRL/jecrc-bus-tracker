from __future__ import annotations

from app.extensions import db, socketio
from app.models import Notification


def create_notification(
    *,
    title: str,
    message: str,
    category: str = "announcement",
    severity: str = "info",
    user_id: int | None = None,
    target_role: str | None = None,
    route_id: int | None = None,
    trip_id: int | None = None,
    created_by: int | None = None,
    commit: bool = True,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        route_id=route_id,
        trip_id=trip_id,
        title=title,
        message=message,
        category=category,
        severity=severity,
        created_by=created_by,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    else:
        db.session.flush()

    payload = notif.to_dict()
    if user_id:
        socketio.emit("notification:new", payload, to=f"user:{user_id}")
    elif route_id:
        socketio.emit("notification:new", payload, to=f"route:{route_id}")
        socketio.emit("notification:new", payload, to="admins")
    elif target_role == "driver":
        socketio.emit("notification:new", payload, to="drivers")
        socketio.emit("notification:new", payload, to="admins")
    elif target_role == "student":
        socketio.emit("notification:new", payload, to="students")
        socketio.emit("notification:new", payload, to="admins")
    else:
        socketio.emit("notification:new", payload)

    return notif
