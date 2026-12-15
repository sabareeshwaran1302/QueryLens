from fastapi.testclient import TestClient

from app.tests.conftest import register_and_login


def test_workspace_isolation_and_rbac(client: TestClient) -> None:
    user_a = register_and_login(client, email="alice@example.com", full_name="Alice", workspace_name="Alice Org")
    user_b = register_and_login(client, email="bob@example.com", full_name="Bob", workspace_name="Bob Org")
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    ws_a = client.get("/api/v1/workspaces", headers=headers_a).json()[0]

    # Alice creates a connection in her workspace
    conn_resp = client.post(
        "/api/v1/connections",
        headers={**headers_a, "X-Workspace-Id": ws_a["id"]},
        json={
            "name": "Orders Primary",
            "host": "db.internal.local",
            "port": 5432,
            "database_name": "orders",
            "username": "ql_monitor",
            "password": "SuperSecretPassword1!",
            "ssl_mode": "require",
        },
    )
    assert conn_resp.status_code == 201, conn_resp.text
    conn_data = conn_resp.json()
    assert "password" not in conn_data
    assert "encrypted_password" not in conn_data
    assert conn_data["has_password"] is True

    # Bob cannot read Alice's workspace or connection
    assert client.get(f"/api/v1/workspaces/{ws_a['id']}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/connections/{conn_data['id']}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/v1/connections/{conn_data['id']}", headers=headers_b).status_code == 403

    # Alice invites Bob as viewer
    invite = client.post(
        f"/api/v1/workspaces/{ws_a['id']}/members",
        headers=headers_a,
        json={"email": "bob@example.com", "role": "viewer"},
    )
    assert invite.status_code == 201

    # Bob can now view the connection, but cannot delete (requires admin) or create (requires member)
    assert client.get(f"/api/v1/connections/{conn_data['id']}", headers=headers_b).status_code == 200
    assert client.delete(f"/api/v1/connections/{conn_data['id']}", headers=headers_b).status_code == 403
    create_as_viewer = client.post(
        "/api/v1/connections",
        headers={**headers_b, "X-Workspace-Id": ws_a["id"]},
        json={
            "name": "Viewer Attempt",
            "host": "db.internal.local",
            "port": 5432,
            "database_name": "orders",
            "username": "ql_monitor",
            "password": "SuperSecretPassword1!",
        },
    )
    assert create_as_viewer.status_code == 403


def test_admin_cannot_grant_admin_role(client: TestClient) -> None:
    """Only owners may add another admin to a workspace."""
    owner = register_and_login(client, email="owner@example.com", full_name="Owner")
    admin = register_and_login(client, email="admin@example.com", full_name="Admin")
    member = register_and_login(client, email="newbie@example.com", full_name="Newbie")
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}
    admin_headers = {"Authorization": f"Bearer {admin['access_token']}"}
    ws_id = client.get("/api/v1/workspaces", headers=owner_headers).json()[0]["id"]

    add_admin = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=owner_headers,
        json={"email": "admin@example.com", "role": "admin"},
    )
    assert add_admin.status_code == 201

    denied = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=admin_headers,
        json={"email": "newbie@example.com", "role": "admin"},
    )
    assert denied.status_code == 403

    allowed = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=admin_headers,
        json={"email": "newbie@example.com", "role": "member"},
    )
    assert allowed.status_code == 201
    assert member["user"]["email"] == "newbie@example.com"
