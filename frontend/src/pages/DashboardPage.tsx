import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  Gauge,
  HardDrive,
  RefreshCw,
  ShieldCheck,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  FeatureNotice,
  LoadingSpinner,
} from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/apiClient";
import { monitoringApi } from "@/services/endpoints";
import {
  formatBytes,
  formatDateTime,
  formatDurationMs,
  formatNumber,
  formatShortTime,
} from "@/utils/format";

export function DashboardPage() {
  const navigate = useNavigate();
  const { activeConnectionId, connections } = useAuth();

  const { data, isLoading, isFetching, error, refetch } = useQuery({
    queryKey: ["dashboard", activeConnectionId],
    queryFn: () => monitoringApi.dashboard(activeConnectionId!, true),
    enabled: Boolean(activeConnectionId),
    refetchInterval: 30_000,
  });

  if (!activeConnectionId || connections.length === 0) {
    return (
      <EmptyState
        title="No PostgreSQL database connected"
        description="Connect a PostgreSQL instance to collect live server metrics, query statistics, index health, and execution plans."
        action={
          <Button onClick={() => navigate("/connections")}>+ Connect Database</Button>
        }
      />
    );
  }

  if (isLoading) {
    return <LoadingSpinner label="Collecting live PostgreSQL metrics..." />;
  }

  if (error || !data) {
    return (
      <Card className="border-rose-500/30 p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-5 w-5 text-rose-400" />
            <div>
              <h3 className="text-sm font-semibold text-rose-300">
                Unable to reach monitored PostgreSQL database
              </h3>
              <p className="mt-1 text-xs text-slate-400">{extractErrorMessage(error)}</p>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      </Card>
    );
  }

  const { metrics } = data;
  const chartData = data.recent_history.map((pt) => ({
    time: formatShortTime(pt.captured_at),
    active: pt.active_connections,
    idle: pt.idle_connections,
    cacheHit: pt.cache_hit_ratio,
    tps: pt.tps,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-bold text-slate-100">{data.connection_name}</h1>
            <Badge
              variant={
                metrics.health.status === "healthy"
                  ? "success"
                  : metrics.health.status === "degraded"
                  ? "warning"
                  : "danger"
              }
            >
              Health {metrics.health.score}/100 ({metrics.health.status})
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Database: <span className="font-mono text-slate-300">{data.database_name}</span> •{" "}
            {data.pg_version?.split(",")[0] ?? "PostgreSQL"} • Last updated{" "}
            {formatDateTime(metrics.captured_at)}
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() => refetch()}
          disabled={isFetching}
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
          {isFetching ? "Refreshing..." : "Refresh Snapshot"}
        </Button>
      </div>

      {/* Primary KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Database Size</span>
            <HardDrive className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-100">
            {formatBytes(metrics.db_size_bytes)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Seq scans: {formatNumber(metrics.seq_scans)} • Idx scans: {formatNumber(metrics.idx_scans)}
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Active / Total Connections</span>
            <Activity className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-100">
            {metrics.active_connections}{" "}
            <span className="text-sm font-normal text-slate-400">
              / {metrics.total_connections} (max {metrics.max_connections})
            </span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Idle: {metrics.idle_connections} • Waiting: {metrics.waiting_connections} (
            {metrics.connection_utilization_pct.toFixed(1)}%)
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Cache Hit Ratio</span>
            <Gauge className="h-4 w-4 text-cyan-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-100">
            {metrics.cache_hit_ratio.toFixed(2)}%
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Deadlocks recorded: {metrics.deadlocks}
          </div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Transactions / sec</span>
            <Zap className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-100">
            {metrics.tps.toFixed(2)} <span className="text-sm font-normal text-slate-400">TPS</span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            Commits: {formatNumber(metrics.transactions_committed)} • Rollbacks:{" "}
            {formatNumber(metrics.transactions_rolled_back)}
          </div>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="mb-4 text-sm font-semibold text-slate-200">
            Connection Activity Over Snapshots
          </h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f131b",
                    borderColor: "#334155",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="active"
                  name="Active"
                  stroke="#22d3ee"
                  fill="#22d3ee"
                  fillOpacity={0.2}
                />
                <Area
                  type="monotone"
                  dataKey="idle"
                  name="Idle"
                  stroke="#64748b"
                  fill="#64748b"
                  fillOpacity={0.15}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="mb-4 text-sm font-semibold text-slate-200">
            Cache Hit Ratio (%) & TPS Trend
          </h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f131b",
                    borderColor: "#334155",
                    fontSize: "12px",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="cacheHit"
                  name="Cache Hit %"
                  stroke="#34d399"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="tps"
                  name="TPS"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Query stats notice or tables */}
      {!data.query_stats_availability.available && (
        <FeatureNotice
          title="pg_stat_statements is not active on this database"
          reason={data.query_stats_availability.reason}
          setupHint={data.query_stats_availability.setup_hint}
        />
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-200">Top Slow Queries (Mean Time)</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate("/queries")}>
              View all
            </Button>
          </div>
          {data.top_slow_queries.length === 0 ? (
            <p className="py-6 text-xs text-slate-500">
              No query statistics recorded yet for this database.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Normalized SQL</th>
                    <th className="py-2 px-2 text-right">Calls</th>
                    <th className="py-2 px-2 text-right">Mean</th>
                    <th className="py-2 pl-2 text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {data.top_slow_queries.map((q) => (
                    <tr key={q.query_id} className="hover:bg-slate-800/30">
                      <td className="max-w-md truncate py-2.5 pr-3 font-mono text-slate-200">
                        {q.query_text}
                      </td>
                      <td className="py-2.5 px-2 text-right font-mono text-slate-300">
                        {formatNumber(q.calls)}
                      </td>
                      <td className="py-2.5 px-2 text-right font-mono text-amber-300">
                        {formatDurationMs(q.mean_exec_time_ms)}
                      </td>
                      <td className="py-2.5 pl-2 text-right font-mono text-slate-300">
                        {formatDurationMs(q.total_exec_time_ms)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              <span>Database Health Indicators</span>
            </div>
            <ul className="mt-3 space-y-1.5 text-xs text-slate-300">
              {metrics.health.factors.map((factor, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-cyan-400" />
                  <span>{factor}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="border-t border-slate-800 pt-4">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Recent Alerts
              </span>
              <button
                onClick={() => navigate("/alerts")}
                className="text-xs text-cyan-400 hover:text-cyan-300"
              >
                Manage
              </button>
            </div>
            {data.recent_alerts.length === 0 ? (
              <p className="text-xs text-slate-500">No triggered alerts for this connection.</p>
            ) : (
              <div className="space-y-2">
                {data.recent_alerts.slice(0, 4).map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-slate-800 bg-surface-950 p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <Badge variant={ev.severity === "critical" ? "danger" : "warning"}>
                        {ev.severity}
                      </Badge>
                      <span className="text-[11px] text-slate-500">{ev.status}</span>
                    </div>
                    <p className="mt-1 text-slate-300">{ev.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
