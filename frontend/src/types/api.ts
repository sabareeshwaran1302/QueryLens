export type WorkspaceRole = "owner" | "admin" | "member" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  owner_id: string;
  role: WorkspaceRole | null;
  member_count: number;
  connection_count: number;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceMember {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: WorkspaceRole;
  created_at: string;
}

export interface WorkspaceDetail extends Workspace {
  members: WorkspaceMember[];
}

export type SSLMode =
  | "disable"
  | "allow"
  | "prefer"
  | "require"
  | "verify-ca"
  | "verify-full";

export interface DatabaseConnection {
  id: string;
  workspace_id: string;
  name: string;
  host: string;
  port: number;
  database_name: string;
  username: string;
  has_password: boolean;
  ssl_mode: SSLMode;
  monitoring_enabled: boolean;
  poll_interval_seconds: number;
  status: string;
  pg_version: string | null;
  last_connected_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConnectionTestResult {
  success: boolean;
  status: string;
  pg_version: string | null;
  database_name: string | null;
  server_encoding: string | null;
  pg_stat_statements_available: boolean;
  pg_stat_statements_message: string | null;
  latency_ms: number | null;
  error: string | null;
}

export interface FeatureAvailability {
  available: boolean;
  feature: string;
  reason: string | null;
  setup_hint: string | null;
}

export interface HealthBreakdown {
  score: number;
  status: string;
  factors: string[];
}

export interface MetricsSummary {
  captured_at: string;
  db_size_bytes: number;
  total_connections: number;
  active_connections: number;
  idle_connections: number;
  waiting_connections: number;
  max_connections: number;
  connection_utilization_pct: number;
  cache_hit_ratio: number;
  transactions_committed: number;
  transactions_rolled_back: number;
  tps: number;
  deadlocks: number;
  tup_returned: number;
  tup_fetched: number;
  tup_inserted: number;
  tup_updated: number;
  tup_deleted: number;
  seq_scans: number;
  idx_scans: number;
  health: HealthBreakdown;
}

export interface SnapshotPoint {
  captured_at: string;
  db_size_bytes: number;
  active_connections: number;
  idle_connections: number;
  total_connections: number;
  cache_hit_ratio: number;
  tps: number;
  health_score: number;
}

export interface QueryStatItem {
  query_id: string;
  query_text: string;
  calls: number;
  total_exec_time_ms: number;
  mean_exec_time_ms: number;
  min_exec_time_ms: number;
  max_exec_time_ms: number;
  stddev_exec_time_ms: number;
  rows: number;
  shared_blks_hit: number;
  shared_blks_read: number;
  temp_blks_written: number;
  cache_hit_pct: number | null;
  stats_reset_at: string | null;
}

export interface QueryStatsListResponse {
  items: QueryStatItem[];
  total: number;
  page: number;
  page_size: number;
  availability: FeatureAvailability;
  aggregation_note: string;
}

export interface QueryDetailResponse {
  stat: QueryStatItem;
  history: Array<{
    captured_at: string;
    calls: number;
    mean_exec_time_ms: number;
    total_exec_time_ms: number;
  }>;
  regression_detected: boolean;
  regression_pct: number | null;
  availability: FeatureAvailability;
}

export interface PlanNode {
  node_id: string;
  node_type: string;
  relation_name: string | null;
  alias: string | null;
  index_name: string | null;
  join_type: string | null;
  startup_cost: number;
  total_cost: number;
  plan_rows: number;
  plan_width: number;
  actual_startup_time_ms: number | null;
  actual_total_time_ms: number | null;
  actual_rows: number | null;
  actual_loops: number | null;
  shared_hit_blocks: number | null;
  shared_read_blocks: number | null;
  filter_condition: string | null;
  index_cond: string | null;
  sort_key: string[] | null;
  is_expensive: boolean;
  warnings: string[];
  children: PlanNode[];
}

export interface FindingItem {
  severity: "info" | "warning" | "critical";
  title: string;
  detail: string;
  node_type: string | null;
  relation_name: string | null;
}

export interface RecommendationItem {
  title: string;
  rationale: string;
  suggested_sql: string | null;
  caveat: string;
}

export interface AnalysisResponse {
  id: string;
  connection_id: string;
  sql_text: string;
  execution_mode: string;
  estimated_startup_cost: number;
  estimated_total_cost: number;
  estimated_rows: number;
  actual_time_ms: number | null;
  actual_rows: number | null;
  root_node: PlanNode;
  plan_json: Record<string, unknown>;
  findings: FindingItem[];
  recommendations: RecommendationItem[];
  disclaimer: string;
  created_at: string;
}

export interface PlanComparisonResponse {
  left: AnalysisResponse;
  right: AnalysisResponse;
  cost_delta: number;
  cost_change_pct: number | null;
  rows_delta: number;
  summary: string;
}

export interface IndexStatItem {
  schema_name: string;
  table_name: string;
  index_name: string;
  index_type: string;
  index_size_bytes: number;
  idx_scan: number;
  idx_tup_read: number;
  idx_tup_fetch: number;
  is_unique: boolean;
  is_primary: boolean;
  table_seq_scan: number;
  table_idx_scan: number;
  table_live_tuples: number;
  observation_note: string | null;
}

export interface IndexRecommendationItem {
  schema_name: string;
  table_name: string;
  category: string;
  severity: string;
  title: string;
  rationale: string;
  suggested_sql: string | null;
  caveat: string;
}

export interface IndexAnalysisResponse {
  captured_at: string;
  indexes: IndexStatItem[];
  recommendations: IndexRecommendationItem[];
  stats_reset_at: string | null;
  availability: FeatureAvailability;
}

export interface ActiveSessionItem {
  pid: number;
  username: string | null;
  application_name: string | null;
  client_addr: string | null;
  state: string | null;
  wait_event_type: string | null;
  wait_event: string | null;
  duration_seconds: number;
  query_preview: string | null;
}

export interface ConnectionActivityResponse {
  captured_at: string;
  total_connections: number;
  active_connections: number;
  idle_connections: number;
  idle_in_transaction: number;
  waiting_connections: number;
  max_connections: number;
  long_running_queries_count: number;
  sessions: ActiveSessionItem[];
  availability: FeatureAvailability;
}

export interface AnalyticsHistoryPoint {
  captured_at: string;
  db_size_bytes: number;
  total_connections: number;
  active_connections: number;
  idle_connections: number;
  waiting_connections: number;
  cache_hit_ratio: number;
  tps: number;
  deadlocks: number;
  seq_scans: number;
  idx_scans: number;
  health_score: number;
}

export interface AnalyticsSummaryResponse {
  connection_id: string;
  period_hours: number;
  snapshot_count: number;
  avg_cache_hit_ratio: number;
  min_cache_hit_ratio: number;
  avg_tps: number;
  peak_active_connections: number;
  db_size_start_bytes: number;
  db_size_end_bytes: number;
  db_size_growth_bytes: number;
  avg_health_score: number;
  regressions: Array<{
    query_id: string;
    query_text: string;
    baseline_mean_ms: number;
    current_mean_ms: number;
    change_pct: number;
    calls: number;
  }>;
  latest_captured_at: string | null;
}

export interface AlertRule {
  id: string;
  workspace_id: string;
  connection_id: string | null;
  name: string;
  metric_type: string;
  threshold_value: number;
  severity: "info" | "warning" | "critical";
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AlertEvent {
  id: string;
  alert_id: string;
  connection_id: string;
  alert_name: string | null;
  connection_name: string | null;
  severity: string;
  status: "open" | "resolved";
  metric_value: number;
  threshold_value: number;
  message: string;
  triggered_at: string;
  resolved_at: string | null;
}

export interface DashboardResponse {
  connection_id: string;
  connection_name: string;
  connection_status: string;
  pg_version: string | null;
  database_name: string;
  metrics: MetricsSummary;
  recent_history: SnapshotPoint[];
  top_slow_queries: QueryStatItem[];
  top_expensive_queries: QueryStatItem[];
  recent_alerts: AlertEvent[];
  query_stats_availability: FeatureAvailability;
  server_info: Record<string, string | null>;
}

export interface ReportItem {
  id: string;
  workspace_id: string;
  connection_id: string;
  title: string;
  format: "csv" | "pdf";
  period_hours: number;
  summary_json: Record<string, string | number>;
  created_at: string;
}
