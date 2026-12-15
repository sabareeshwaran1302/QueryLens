from fastapi.testclient import TestClient

from app.core.security import hash_password, verify_password
from app.tests.conftest import register_and_login


def test_argon2id_hashing_and_verification() -> None:
    hashed = hash_password("QueryLensSecret99")
    assert hashed.startswith("$argon2id$")
    assert verify_password("QueryLensSecret99", hashed) is True
    assert verify_password("WrongPass123", hashed) is False


def test_register_login_refresh_and_profile(client: TestClient) -> None:
    data = register_and_login(client, email="engineer@querylens.io")
    access_token = data["access_token"]
    refresh_token = data["refresh_token"]
    assert data["user"]["email"] == "engineer@querylens.io"

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "engineer@querylens.io",
            "full_name": "Duplicate",
            "password": "StrongPass123",
        },
    )
    assert dup.status_code == 409

    # Login succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "engineer@querylens.io", "password": "StrongPass123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["email"] == "engineer@querylens.io"

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "engineer@querylens.io", "password": "IncorrectPassword1"},
    )
    assert bad_login.status_code == 401

    # /me protected route
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alex Mercer"

    # Unauthenticated /me rejected
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    # Refresh token flow
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]
