from fastapi.testclient import TestClient

from app.tests.conftest import register_and_login


def test_connection_name_conflict_on_update(client: TestClient) -> None:
    user = register_and_login(client, email="rename@example.com")
    headers = {"Authorization": f"Bearer {user['access_token']}"}
    payload = {
        "host": "db.internal.local",
        "port": 5432,
        "database_name": "orders",
        "username": "ql_monitor",
        "password": "SuperSecretPassword1!",
    }
    first = client.post(
        "/api/v1/connections", headers=headers, json={**payload, "name": "Primary"}
    )
    second = client.post(
        "/api/v1/connections", headers=headers, json={**payload, "name": "Replica"}
    )
    assert first.status_code == 201
    assert second.status_code == 201

    conflict = client.patch(
        f"/api/v1/connections/{second.json()['id']}",
        headers=headers,
        json={"name": "Primary"},
    )
    assert conflict.status_code == 409

    renamed = client.patch(
        f"/api/v1/connections/{second.json()['id']}",
        headers=headers,
        json={"name": "Replica 2"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Replica 2"
