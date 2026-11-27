"""Initial QueryLens relational schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-17 18:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(140), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"])

    op.create_table(
        "workspace_members",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="member"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"])
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])

    op.create_table(
        "database_connections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False, server_default="5432"),
        sa.Column("database_name", sa.String(128), nullable=False),
        sa.Column("username", sa.String(128), nullable=False),
        sa.Column("encrypted_password", sa.Text(), nullable=False),
        sa.Column("ssl_mode", sa.String(32), nullable=False, server_default="prefer"),
        sa.Column("monitoring_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("poll_interval_seconds", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("pg_version", sa.String(120), nullable=True),
        sa.Column("last_connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "name", name="uq_workspace_connection_name"),
    )
    op.create_index("ix_database_connections_workspace_id", "database_connections", ["workspace_id"])

    op.create_table(
        "monitoring_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("db_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("total_connections", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active_connections", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("idle_connections", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("waiting_connections", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_connections", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("cache_hit_ratio", sa.Float(), nullable=False, server_default="0"),
        sa.Column("transactions_committed", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("transactions_rolled_back", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tps", sa.Float(), nullable=False, server_default="0"),
        sa.Column("deadlocks", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tup_returned", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tup_fetched", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tup_inserted", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tup_updated", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tup_deleted", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("seq_scans", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("idx_scans", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("health_score", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
    )
    op.create_index("ix_monitoring_snapshots_connection_id", "monitoring_snapshots", ["connection_id"])
    op.create_index("ix_monitoring_snapshots_captured_at", "monitoring_snapshots", ["captured_at"])

    op.create_table(
        "query_statistics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("query_id", sa.String(64), nullable=False),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("calls", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("total_exec_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mean_exec_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("min_exec_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("max_exec_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("stddev_exec_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("rows", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("shared_blks_hit", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("shared_blks_read", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("temp_blks_written", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("stats_reset_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_query_statistics_connection_id", "query_statistics", ["connection_id"])
    op.create_index("ix_query_statistics_captured_at", "query_statistics", ["captured_at"])
    op.create_index("ix_query_statistics_query_id", "query_statistics", ["query_id"])

    op.create_table(
        "query_analysis",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sql_text", sa.Text(), nullable=False),
        sa.Column("execution_mode", sa.String(32), nullable=False, server_default="explain"),
        sa.Column("estimated_startup_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("estimated_total_cost", sa.Float(), nullable=False, server_default="0"),
        sa.Column("estimated_rows", sa.Float(), nullable=False, server_default="0"),
        sa.Column("actual_time_ms", sa.Float(), nullable=True),
        sa.Column("actual_rows", sa.Float(), nullable=True),
        sa.Column("plan_json", sa.JSON(), nullable=False),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.Column("recommendations_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_query_analysis_connection_id", "query_analysis", ["connection_id"])
    op.create_index("ix_query_analysis_created_at", "query_analysis", ["created_at"])

    op.create_table(
        "index_analysis",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schema_name", sa.String(128), nullable=False),
        sa.Column("table_name", sa.String(128), nullable=False),
        sa.Column("index_name", sa.String(128), nullable=False),
        sa.Column("index_type", sa.String(64), nullable=False),
        sa.Column("index_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("idx_scan", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("idx_tup_read", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("idx_tup_fetch", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("is_unique", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("table_seq_scan", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("table_idx_scan", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("table_live_tuples", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("recommendation_note", sa.Text(), nullable=True),
    )
    op.create_index("ix_index_analysis_connection_id", "index_analysis", ["connection_id"])
    op.create_index("ix_index_analysis_captured_at", "index_analysis", ["captured_at"])

    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("metric_type", sa.String(64), nullable=False),
        sa.Column("threshold_value", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(24), nullable=False, server_default="warning"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_alerts_workspace_id", "alerts", ["workspace_id"])
    op.create_index("ix_alerts_connection_id", "alerts", ["connection_id"])

    op.create_table(
        "alert_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("alert_id", sa.Uuid(as_uuid=True), sa.ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", sa.String(24), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("threshold_value", sa.Float(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_alert_events_alert_id", "alert_events", ["alert_id"])
    op.create_index("ix_alert_events_connection_id", "alert_events", ["connection_id"])
    op.create_index("ix_alert_events_status", "alert_events", ["status"])
    op.create_index("ix_alert_events_triggered_at", "alert_events", ["triggered_at"])

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", sa.Uuid(as_uuid=True), sa.ForeignKey("database_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("period_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_reports_workspace_id", "reports", ["workspace_id"])
    op.create_index("ix_reports_connection_id", "reports", ["connection_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_workspace_id", "audit_logs", ["workspace_id"])
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("reports")
    op.drop_table("alert_events")
    op.drop_table("alerts")
    op.drop_table("index_analysis")
    op.drop_table("query_analysis")
    op.drop_table("query_statistics")
    op.drop_table("monitoring_snapshots")
    op.drop_table("database_connections")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
    op.drop_table("users")
