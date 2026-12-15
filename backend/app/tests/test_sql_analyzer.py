import pytest
from fastapi.testclient import TestClient

from app.monitoring.plan_analyzer import UnsafeSQLError, validate_read_only_sql
from app.tests.conftest import register_and_login


def test_sql_validator_allows_safe_queries() -> None:
    assert validate_read_only_sql("SELECT id, email FROM users WHERE id = 42;") == (
        "SELECT id, email FROM users WHERE id = 42"
    )
    cte_sql = (
        "WITH recent AS (SELECT user_id, COUNT(*) AS c FROM orders GROUP BY user_id) "
        "SELECT * FROM recent WHERE c > 5"
    )
    assert "WITH recent" in validate_read_only_sql(cte_sql)


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "DROP TABLE users",
        "DELETE FROM orders WHERE id = 1",
        "UPDATE users SET is_active = false",
        "INSERT INTO users (email) VALUES ('x@y.com')",
        "SELECT * FROM users; DROP TABLE orders;",
        "WITH deleted AS (DELETE FROM orders RETURNING *) SELECT * FROM deleted",
        "SELECT pg_sleep(10)",
        "SELECT pg_terminate_backend(1234)",
        "SELECT dblink('host=evil', 'SELECT 1')",
        "SELECT pg_advisory_lock(42)",
        "SELECT pg_try_advisory_xact_lock(7)",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT pg_stat_reset()",
        "TRUNCATE TABLE orders",
    ],
)
def test_sql_validator_rejects_unsafe_statements(bad_sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_read_only_sql(bad_sql)


def test_explain_analyze_requires_explicit_confirmation(client: TestClient) -> None:
    auth = register_and_login(client, email="analyzer@example.com")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    conn = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "name": "Local PG",
            "host": "localhost",
            "port": 5432,
            "database_name": "app",
            "username": "postgres",
            "password": "Password123",
        },
    ).json()

    resp = client.post(
        f"/api/v1/connections/{conn['id']}/analyze",
        headers=headers,
        json={"sql": "SELECT 1", "run_analyze": True, "confirm_execution": False},
    )
    assert resp.status_code == 400
    assert "confirm_execution" in resp.json()["detail"]
