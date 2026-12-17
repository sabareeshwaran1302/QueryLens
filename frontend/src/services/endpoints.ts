import { apiClient } from "@/services/apiClient";
import type {
  AlertEvent,
  AlertRule,
  AnalysisResponse,
  AnalyticsHistoryPoint,
  AnalyticsSummaryResponse,
  ConnectionActivityResponse,
  ConnectionTestResult,
  DashboardResponse,
  DatabaseConnection,
  IndexAnalysisResponse,
  PlanComparisonResponse,
  QueryDetailResponse,
  QueryStatsListResponse,
  ReportItem,
  TokenResponse,
  User,
  Workspace,
  WorkspaceDetail,
} from "@/types/api";

export const authApi = {
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    workspace_name?: string;
  }) => apiClient.post<TokenResponse>("/auth/register", payload).then((r) => r.data),
  login: (payload: { email: string; password: string }) =>
    apiClient.post<TokenResponse>("/auth/login", payload).then((r) => r.data),
  logout: () => apiClient.post("/auth/logout").then((r) => r.data),
  me: () => apiClient.get<User>("/auth/me").then((r) => r.data),
  updateMe: (full_name: string) =>
    apiClient.patch<User>("/auth/me", { full_name }).then((r) => r.data),
};

export const workspacesApi = {
  list: () => apiClient.get<Workspace[]>("/workspaces").then((r) => r.data),
  create: (payload: { name: string; description?: string }) =>
    apiClient.post<Workspace>("/workspaces", payload).then((r) => r.data),
  detail: (id: string) =>
    apiClient.get<WorkspaceDetail>(`/workspaces/${id}`).then((r) => r.data),
  addMember: (id: string, payload: { email: string; role: string }) =>
    apiClient.post(`/workspaces/${id}/members`, payload).then((r) => r.data),
};

export const connectionsApi = {
  list: () => apiClient.get<DatabaseConnection[]>("/connections").then((r) => r.data),
  create: (payload: {
    name: string;
    host: string;
    port: number;
    database_name: string;
    username: string;
    password: string;
    ssl_mode: string;
    monitoring_enabled: boolean;
    poll_interval_seconds: number;
  }) => apiClient.post<DatabaseConnection>("/connections", payload).then((r) => r.data),
  update: (id: string, payload: Record<string, unknown>) =>
    apiClient.patch<DatabaseConnection>(`/connections/${id}`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/connections/${id}`),
  test: (id: string) =>
    apiClient.post<ConnectionTestResult>(`/connections/${id}/test`).then((r) => r.data),
};

export const monitoringApi = {
  dashboard: (connId: string, refresh = true) =>
    apiClient
      .get<DashboardResponse>(`/connections/${connId}/dashboard`, { params: { refresh } })
      .then((r) => r.data),
  queries: (
    connId: string,
    params: {
      page?: number;
      page_size?: number;
      sort_by?: string;
      sort_dir?: string;
      search?: string;
    }
  ) =>
    apiClient
      .get<QueryStatsListResponse>(`/connections/${connId}/queries`, { params })
      .then((r) => r.data),
  queryDetail: (connId: string, queryId: string) =>
    apiClient
      .get<QueryDetailResponse>(`/connections/${connId}/queries/${encodeURIComponent(queryId)}`)
      .then((r) => r.data),
  indexes: (connId: string) =>
    apiClient.get<IndexAnalysisResponse>(`/connections/${connId}/indexes`).then((r) => r.data),
  activity: (connId: string) =>
    apiClient
      .get<ConnectionActivityResponse>(`/connections/${connId}/activity`)
      .then((r) => r.data),
  history: (connId: string, period_hours = 24) =>
    apiClient
      .get<{ connection_id: string; period_hours: number; points: AnalyticsHistoryPoint[] }>(
        `/connections/${connId}/analytics/history`,
        { params: { period_hours } }
      )
      .then((r) => r.data),
  summary: (connId: string, period_hours = 24) =>
    apiClient
      .get<AnalyticsSummaryResponse>(`/connections/${connId}/analytics/summary`, {
        params: { period_hours },
      })
      .then((r) => r.data),
};

export const analyzerApi = {
  analyze: (
    connId: string,
    payload: { sql: string; run_analyze: boolean; confirm_execution: boolean }
  ) => apiClient.post<AnalysisResponse>(`/connections/${connId}/analyze`, payload).then((r) => r.data),
  compare: (connId: string, payload: { left_sql: string; right_sql: string }) =>
    apiClient
      .post<PlanComparisonResponse>(`/connections/${connId}/compare-plans`, payload)
      .then((r) => r.data),
  history: (connId: string) =>
    apiClient.get<AnalysisResponse[]>(`/connections/${connId}/analysis`).then((r) => r.data),
};

export const alertsApi = {
  listRules: () => apiClient.get<AlertRule[]>("/alerts").then((r) => r.data),
  createRule: (payload: {
    connection_id?: string | null;
    name: string;
    metric_type: string;
    threshold_value: number;
    severity: string;
  }) => apiClient.post<AlertRule>("/alerts", payload).then((r) => r.data),
  toggleRule: (id: string, is_enabled: boolean) =>
    apiClient.patch<AlertRule>(`/alerts/${id}`, { is_enabled }).then((r) => r.data),
  deleteRule: (id: string) => apiClient.delete(`/alerts/${id}`),
  listEvents: (status?: string) =>
    apiClient.get<AlertEvent[]>("/alerts/events", { params: status ? { status } : {} }).then((r) => r.data),
  resolveEvent: (id: string) =>
    apiClient.post<AlertEvent>(`/alerts/events/${id}/resolve`).then((r) => r.data),
};

export const reportsApi = {
  list: () => apiClient.get<ReportItem[]>("/reports").then((r) => r.data),
  create: (payload: {
    connection_id: string;
    title?: string;
    format: "csv" | "pdf";
    period_hours: number;
  }) => apiClient.post<ReportItem>("/reports", payload).then((r) => r.data),
  downloadBlob: (id: string) =>
    apiClient.get<Blob>(`/reports/${id}/download`, { responseType: "blob" }).then((r) => r.data),
};

export const auditApi = {
  list: () =>
    apiClient
      .get<
        Array<{
          id: string;
          action: string;
          resource_type: string;
          resource_id: string | null;
          details: Record<string, unknown> | null;
          ip_address: string | null;
          created_at: string;
        }>
      >("/audit-logs")
      .then((r) => r.data),
};
