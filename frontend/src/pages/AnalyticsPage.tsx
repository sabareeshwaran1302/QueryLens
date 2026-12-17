import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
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

import { Badge, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { monitoringApi } from "@/services/endpoints";
import { formatBytes, formatShortTime } from "@/utils/format";

export function AnalyticsPage() {
  const { activeConnectionId } = useAuth();
  const [periodHours, setPeriodHours] = useState(24);

  const { data: history, isLoading: histLoading } = useQuery({
    queryKey: ["analytics-history", activeConnectionId, periodHours],
    queryFn: () => monitoringApi.history(activeConnectionId!, periodHours),
    enabled: Boolean(activeConnectionId),
  });

  const { data: summary, isLoading: sumLoading } = useQuery({
    queryKey: ["analytics-summary", activeConnectionId, periodHours],
    queryFn: () => monitoringApi.summary(activeConnectionId!, periodHours),
    enabled: Boolean(activeConnectionId),
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection to view historical metric snapshots and query regressions."
      />
    );
  }

  if (histLoading || sumLoading) {
    return <LoadingSpinner label="Loading historical snapshots..." />;
  }

  const chartData =
    history?.points.map((pt) => ({
      time: formatShortTime(pt.captured_at),
      sizeMb: Number((pt.db_size_bytes / (1024 * 1024)).toFixed(2)),
      active: pt.active_connections,
      cacheHit: pt.cache_hit_ratio,
      tps: pt.tps,
      health: pt.health_score,
    })) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Historical Performance Analytics</h1>
          <p className="mt-1 text-xs text-slate-400">
            Persisted monitoring snapshots and query mean-latency regression tracking.
          </p>
        </div>

        <select
          value={periodHours}
          onChange={(e) => setPeriodHours(Number(e.target.value))}
          className="rounded-lg border border-slate-800 bg-surface-900 px-3 py-1.5 text-xs text-slate-200 focus:border-cyan-500 focus:outline-none"
        >
          <option value={6}>Last 6 hours</option>
          <option value={24}>Last 24 hours</option>
          <option value={168}>Last 7 days</option>
          <option value={720}>Last 30 days</option>
        </select>
      </div>

      {summary && (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <Card className="p-4">
            <div className="text-xs text-slate-400">Snapshots Captured</div>
            <div className="mt-1 font-mono text-xl font-bold text-slate-100">
              {summary.snapshot_count}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Avg Cache Hit Ratio</div>
            <div className="mt-1 font-mono text-xl font-bold text-emerald-400">
              {summary.avg_cache_hit_ratio.toFixed(2)}%
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Database Size Growth</div>
            <div className="mt-1 font-mono text-xl font-bold text-cyan-300">
              {formatBytes(Math.max(0, summary.db_size_growth_bytes))}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-400">Avg Health Score</div>
            <div className="mt-1 font-mono text-xl font-bold text-slate-100">
              {summary.avg_health_score} / 100
            </div>
          </Card>
        </div>
      )}

      {chartData.length === 0 ? (
        <Card className="p-8 text-center text-xs text-slate-400">
          No historical snapshots captured in the selected {periodHours}h window yet. Open the Dashboard or wait for the Celery monitoring sweep.
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-200">Database Size (MB)</h3>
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
                    dataKey="sizeMb"
                    name="Size (MB)"
                    stroke="#38bdf8"
                    fill="#38bdf8"
                    fillOpacity={0.2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-200">
              Health Score & Cache Hit Ratio (%)
            </h3>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f131b",
                      borderColor: "#334155",
                      fontSize: "12px",
                    }}
                  />
                  <Line type="monotone" dataKey="health" name="Health" stroke="#22d3ee" dot={false} />
                  <Line
                    type="monotone"
                    dataKey="cacheHit"
                    name="Cache Hit %"
                    stroke="#34d399"
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>
      )}

      {summary && summary.regressions.length > 0 && (
        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-200">
            Detected Query Performance Regressions
          </h3>
          <div className="space-y-2">
            {summary.regressions.map((reg) => (
              <div
                key={reg.query_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-rose-500/20 bg-rose-500/5 p-3 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-slate-200 truncate">{reg.query_text}</div>
                  <div className="mt-1 text-slate-400">
                    Baseline: {reg.baseline_mean_ms} ms → Current: {reg.current_mean_ms} ms ({reg.calls} calls)
                  </div>
                </div>
                <Badge variant="danger">+{reg.change_pct}% slower</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
