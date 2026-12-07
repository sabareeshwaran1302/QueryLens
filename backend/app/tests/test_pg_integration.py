import os

import psycopg
import pytest
from psycopg.rows import dict_row

from app.monitoring.index_collector import collect_index_analysis
from app.monitoring.metrics import collect_connection_activity, collect_database_metrics
from app.monitoring.plan_analyzer import analyze_execution_plan, execute_explain_plan
from app.monitoring.query_collector import collect_query_statistics

TEST_PG_DSN = os.getenv("TEST_PG_DSN")


@pytest.mark.skipif(not TEST_PG_DSN, reason="TEST_PG_DSN not configured for live PostgreSQL integration")
def test_live_postgres_monitoring_and_explain() -> None:
    with psycopg.connect(TEST_PG_DSN, row_factory=dict_row) as pg_conn:
        metrics, server_info = collect_database_metrics(pg_conn)
        assert metrics.db_size_bytes > 0
        assert metrics.max_connections > 0
        assert 0.0 <= metrics.cache_hit_ratio <= 100.0
        assert server_info["pg_version"]

        activity = collect_connection_activity(pg_conn)
        assert activity.availability.available is True
        assert activity.total_connections >= 1

        indexes = collect_index_analysis(pg_conn)
        assert indexes.availability.available is True

        # Query stats either succeed when pg_stat_statements is enabled or report unavailability clearly
        queries, total, q_avail = collect_query_statistics(pg_conn, page=1, page_size=10)
        assert isinstance(q_avail.available, bool)
        if not q_avail.available:
            assert q_avail.reason
            assert q_avail.setup_hint
        else:
            assert total >= len(queries)

        plan_json = execute_explain_plan(pg_conn, "SELECT current_database(), version()", run_analyze=False)
        root, findings, _ = analyze_execution_plan(plan_json)
        assert root.node_type
        assert len(findings) >= 1
