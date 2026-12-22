from app.core.config import settings
from app.core.database import SessionLocal
from app.models import User


def register_user(client, username="member", password="Member@123", display_name="测试用户"):
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": password,
            "display_name": display_name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_health_and_root(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ok"

    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "RoboVision API"


def test_public_config(client):
    response = client.get("/api/config")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_name"] == "RoboVision API"
    assert payload["max_process_frames"] == settings.max_process_frames
    assert payload["max_upload_mb"] == settings.max_upload_mb
    assert payload["allowed_video_extensions"]


def test_register_login_refresh_and_me(client):
    session = register_user(client, username="Alice_01", display_name="Alice")
    assert session["token_type"] == "bearer"
    assert session["user"]["username"] == "alice_01"
    assert session["user"]["role"] == "user"
    assert session["user"]["is_active"] is True

    duplicate = client.post(
        "/api/auth/register",
        json={
            "username": "alice_01",
            "password": "Another@123",
            "display_name": "重复用户",
        },
    )
    assert duplicate.status_code == 409

    wrong_password = client.post(
        "/api/auth/login",
        json={"username": "alice_01", "password": "Wrong@123"},
    )
    assert wrong_password.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"username": "ALICE_01", "password": "Member@123"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["display_name"] == "Alice"

    refreshed = client.post("/api/auth/refresh", json={"token": token})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    unauthorized = client.get("/api/auth/me", headers=auth_headers("not-a-token"))
    assert unauthorized.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_disabled_account_cannot_login(client):
    session = register_user(client, username="sleepy")
    with SessionLocal() as db:
        user = db.get(User, session["user"]["id"])
        user.is_active = False
        db.commit()

    response = client.post(
        "/api/auth/login",
        json={"username": "sleepy", "password": "Member@123"},
    )
    assert response.status_code == 403
    assert "禁用" in response.json()["detail"]


def test_admin_user_management_and_self_protection(client, admin_headers, admin_user):
    member = register_user(client, username="member", display_name="成员")
    member_id = member["user"]["id"]
    member_headers = auth_headers(member["access_token"])

    assert client.get("/api/users", headers=member_headers).status_code == 403
    assert client.get("/api/users").status_code == 401

    listing = client.get(
        "/api/users",
        headers=admin_headers,
        params={"keyword": "member"},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["username"] == "member"

    updated = client.patch(
        f"/api/users/{member_id}",
        headers=admin_headers,
        json={"display_name": "新成员", "role": "admin", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "新成员"
    assert updated.json()["role"] == "admin"
    assert updated.json()["is_active"] is False

    self_disable = client.patch(
        f"/api/users/{admin_user['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_disable.status_code == 400
    assert "不能禁用或降级" in self_disable.json()["detail"]
