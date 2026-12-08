from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db, socketio
from app.seed import seed_demo_data


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        seed_demo_data()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login_token(client, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["token"]


@pytest.fixture
def admin_headers(client):
    token = login_token(client, "admin@jecrc.edu.in", "Admin@123")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def driver_headers(client):
    token = login_token(client, "driver1@jecrc.edu.in", "Driver@123")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def driver2_headers(client):
    token = login_token(client, "driver2@jecrc.edu.in", "Driver@123")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def student_headers(client):
    token = login_token(client, "aman@jecrc.edu.in", "Student@123")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def student2_headers(client):
    token = login_token(client, "priyal@jecrc.edu.in", "Student@123")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def socket_client_factory(app):
    clients = []

    def _make(token: str | None = None):
        auth = {"token": token} if token else None
        c = socketio.test_client(app, auth=auth)
        clients.append(c)
        return c

    yield _make
    for c in clients:
        if c.is_connected():
            c.disconnect()
