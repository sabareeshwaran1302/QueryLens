from typing import Any, Dict, List, Tuple

import psycopg
import sqlglot
from sqlglot import exp

from app.core.config import get_settings
from app.schemas.analyzer import FindingItem, PlanNode, RecommendationItem

DISALLOWED_FUNCTIONS = {
    "pg_sleep",
    "pg_sleep_for",
    "pg_sleep_until",
    "pg_terminate_backend",
    "pg_cancel_backend",
    "pg_reload_conf",
    "pg_rotate_logfile",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "lo_import",
    "lo_export",
    "dblink",
    "dblink_exec",
    "nextval",
    "setval",
    "pg_advisory_lock",
    "pg_advisory_lock_shared",
    "pg_try_advisory_lock",
    "pg_try_advisory_lock_shared",
    "pg_advisory_xact_lock",
    "pg_advisory_xact_lock_shared",
    "pg_try_advisory_xact_lock",
    "pg_try_advisory_xact_lock_shared",
    "pg_notify",
    "set_config",
    "pg_stat_reset",
    "pg_stat_reset_shared",
    "pg_stat_reset_single_table_counters",
    "pg_stat_reset_single_function_counters",
    "pg_stat_statements_reset",
}

ALLOWED_ROOT_EXPRESSIONS = (exp.Select, exp.Union, exp.Subquery)


class UnsafeSQLError(ValueError):
    """Raised when SQL input is syntactically invalid, multi-statement, or potentially mutating."""


def validate_read_only_sql(sql_text: str) -> str:
    """Parse SQL with sqlglot AST and permit only a single read-only SELECT/CTE query."""
    settings = get_settings()
    cleaned = (sql_text or "").strip()
    if not cleaned:
        raise UnsafeSQLError("SQL statement cannot be empty")
    if len(cleaned) > settings.analyzer_max_sql_length:
        raise UnsafeSQLError(
            f"SQL statement exceeds maximum length of {settings.analyzer_max_sql_length} characters"
        )

    try:
        statements = sqlglot.parse(cleaned, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise UnsafeSQLError(f"SQL syntax error: {exc}") from exc

    non_empty = [stmt for stmt in statements if stmt is not None]
    if len(non_empty) != 1:
        raise UnsafeSQLError("Only a single SQL statement may be analyzed at a time")

    root = non_empty[0]
    if not isinstance(root, ALLOWED_ROOT_EXPRESSIONS):
        raise UnsafeSQLError(
            f"Statement type '{type(root).__name__}' is not allowed. "
            "Only read-only SELECT / WITH / UNION queries can be analyzed."
        )

    # Ensure no mutating DML/DDL nodes appear inside CTEs or subqueries (e.g., WITH d AS (DELETE ...) SELECT ...)
    disallowed_nodes = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Create,
        exp.Drop,
        exp.Alter,
        exp.Command,
        exp.Transaction,
        exp.Commit,
        exp.Rollback,
    )
    for node in root.walk():
        if isinstance(node, disallowed_nodes):
            raise UnsafeSQLError(
                f"Potentially state-modifying clause '{type(node).__name__}' is forbidden in SQL Analyzer"
            )
        if isinstance(node, (exp.Anonymous, exp.Func)):
            raw_name = (
                str(node.this)
                if isinstance(node, exp.Anonymous) and node.this
                else (node.name or node.sql_name() or "")
            )
            func_name = raw_name.strip().lower()
            if func_name in DISALLOWED_FUNCTIONS:
                raise UnsafeSQLError(f"Function '{func_name}()' is disallowed in SQL Analyzer")

    return cleaned.rstrip(";")


def execute_explain_plan(
    pg_conn: psycopg.Connection,
    sql_text: str,
    run_analyze: bool = False,
) -> Dict[str, Any]:
    """Execute EXPLAIN (FORMAT JSON) safely inside a rolled-back read-only transaction."""
    settings = get_settings()
    validated_sql = validate_read_only_sql(sql_text)
    timeout_ms = settings.analyzer_analyze_timeout_ms if run_analyze else settings.analyzer_explain_timeout_ms
    explain_prefix = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)" if run_analyze else "EXPLAIN (FORMAT JSON)"

    try:
        with pg_conn.cursor() as cur:
            cur.execute("BEGIN READ ONLY")
            cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
            cur.execute(f"{explain_prefix} {validated_sql}")
            row = cur.fetchone()
        pg_conn.rollback()
    except Exception:
        pg_conn.rollback()
        raise

    if not row:
        raise RuntimeError("PostgreSQL returned an empty execution plan")

    raw_plan = next(iter(row.values()))
    if isinstance(raw_plan, list) and raw_plan:
        return raw_plan[0]
    if isinstance(raw_plan, dict):
        return raw_plan
    raise RuntimeError("Unexpected EXPLAIN JSON payload from PostgreSQL")


def _parse_plan_node(
    node_dict: Dict[str, Any],
    root_total_cost: float,
    counter: List[int],
) -> PlanNode:
    counter[0] += 1
    node_id = f"node-{counter[0]}"

    node_type = node_dict.get("Node Type", "Unknown")
    relation_name = node_dict.get("Relation Name")
    startup_cost = float(node_dict.get("Startup Cost") or 0.0)
    total_cost = float(node_dict.get("Total Cost") or 0.0)
    plan_rows = float(node_dict.get("Plan Rows") or 0.0)
    plan_width = int(node_dict.get("Plan Width") or 0)

    actual_startup = (
        float(node_dict["Actual Startup Time"]) if node_dict.get("Actual Startup Time") is not None else None
    )
    actual_total = (
        float(node_dict["Actual Total Time"]) if node_dict.get("Actual Total Time") is not None else None
    )
    actual_rows = float(node_dict["Actual Rows"]) if node_dict.get("Actual Rows") is not None else None
    actual_loops = int(node_dict["Actual Loops"]) if node_dict.get("Actual Loops") is not None else None

    warnings: List[str] = []
    cost_share = (total_cost / root_total_cost) if root_total_cost > 0 else 0.0
    is_expensive = False

    if node_type == "Seq Scan" and plan_rows >= 1000:
        is_expensive = True
        warnings.append(f"Sequential scan on ~{int(plan_rows):,} estimated rows")
    if node_type == "Sort" and "Disk" in str(node_dict.get("Sort Space Type", "")):
        is_expensive = True
        warnings.append("Sort spilled to disk")
    if cost_share >= 0.4 and total_cost >= 50.0:
        is_expensive = True
        warnings.append(f"Accounts for {cost_share * 100:.0f}% of estimated total plan cost")

    children = [_parse_plan_node(child, root_total_cost, counter) for child in node_dict.get("Plans", [])]

    sort_key = node_dict.get("Sort Key")
    if isinstance(sort_key, str):
        sort_key = [sort_key]

    return PlanNode(
        node_id=node_id,
        node_type=node_type,
        relation_name=relation_name,
        alias=node_dict.get("Alias"),
        index_name=node_dict.get("Index Name"),
        join_type=node_dict.get("Join Type"),
        startup_cost=startup_cost,
        total_cost=total_cost,
        plan_rows=plan_rows,
        plan_width=plan_width,
        actual_startup_time_ms=actual_startup,
        actual_total_time_ms=actual_total,
        actual_rows=actual_rows,
        actual_loops=actual_loops,
        shared_hit_blocks=node_dict.get("Shared Hit Blocks"),
        shared_read_blocks=node_dict.get("Shared Read Blocks"),
        filter_condition=node_dict.get("Filter"),
        index_cond=node_dict.get("Index Cond"),
        sort_key=sort_key,
        is_expensive=is_expensive,
        warnings=warnings,
        children=children,
    )


def analyze_execution_plan(
    plan_envelope: Dict[str, Any],
) -> Tuple[PlanNode, List[FindingItem], List[RecommendationItem]]:
    plan_root_dict = plan_envelope.get("Plan") or plan_envelope
    root_total_cost = float(plan_root_dict.get("Total Cost") or 0.0)
    root_node = _parse_plan_node(plan_root_dict, root_total_cost, [0])

    findings: List[FindingItem] = []
    recommendations: List[RecommendationItem] = []
    seen_rec_keys = set()

    def walk_nodes(node: PlanNode) -> None:
        if node.node_type == "Seq Scan":
            rel = node.relation_name or node.alias or "table"
            severity = "warning" if node.plan_rows >= 1000 or node.filter_condition else "info"
            findings.append(
                FindingItem(
                    severity=severity,
                    title=f"Sequential Scan on '{rel}'",
                    detail=(
                        f"Planner estimates {int(node.plan_rows):,} rows at cost "
                        f"{node.startup_cost:.2f}..{node.total_cost:.2f}"
                        + (f" with filter {node.filter_condition}" if node.filter_condition else "")
                    ),
                    node_type=node.node_type,
                    relation_name=node.relation_name,
                )
            )
            if node.filter_condition and node.relation_name and ("seq", node.relation_name) not in seen_rec_keys:
                seen_rec_keys.add(("seq", node.relation_name))
                recommendations.append(
                    RecommendationItem(
                        title=f"Evaluate an index on '{node.relation_name}'",
                        rationale=(
                            f"A filtered Sequential Scan ({node.filter_condition}) is estimated to inspect "
                            f"{int(node.plan_rows):,} rows on '{node.relation_name}'."
                        ),
                        suggested_sql=(
                            f"-- Review column selectivity before creating:\n"
                            f"CREATE INDEX CONCURRENTLY idx_{node.relation_name}_filter "
                            f"ON {node.relation_name} (<filtered_column>);"
                        ),
                        caveat=(
                            "PostgreSQL often prefers a sequential scan for small tables or predicates matching "
                            "a high percentage of rows. Indexes also add write amplification and storage overhead."
                        ),
                    )
                )

        if node.node_type == "Sort" and node.sort_key:
            findings.append(
                FindingItem(
                    severity="warning" if node.is_expensive else "info",
                    title="Explicit Sort Operation",
                    detail=f"Sorting by {', '.join(node.sort_key)} (est. cost {node.total_cost:.2f}).",
                    node_type=node.node_type,
                    relation_name=node.relation_name,
                )
            )

        if node.node_type == "Nested Loop" and node.plan_rows >= 5000:
            findings.append(
                FindingItem(
                    severity="warning",
                    title="High-cardinality Nested Loop Join",
                    detail=(
                        f"Nested Loop estimates {int(node.plan_rows):,} output rows "
                        f"(est. cost {node.total_cost:.2f}). Verify join keys are indexed."
                    ),
                    node_type=node.node_type,
                )
            )

        if (
            node.actual_rows is not None
            and node.plan_rows > 0
            and (node.actual_rows / node.plan_rows >= 10 or node.plan_rows / max(1.0, node.actual_rows) >= 10)
        ):
            findings.append(
                FindingItem(
                    severity="warning",
                    title=f"Row Estimate Mismatch on {node.node_type}",
                    detail=(
                        f"Planner estimated {int(node.plan_rows):,} rows, but observed "
                        f"{int(node.actual_rows):,} actual rows. Consider running ANALYZE on involved tables."
                    ),
                    node_type=node.node_type,
                    relation_name=node.relation_name,
                )
            )

        for child in node.children:
            walk_nodes(child)

    walk_nodes(root_node)

    if not findings:
        findings.append(
            FindingItem(
                severity="info",
                title="Efficient Plan Shape",
                detail=(
                    f"Root node '{root_node.node_type}' has estimated total cost "
                    f"{root_node.total_cost:.2f} for {int(root_node.plan_rows):,} estimated rows."
                ),
                node_type=root_node.node_type,
                relation_name=root_node.relation_name,
            )
        )

    return root_node, findings, recommendations
