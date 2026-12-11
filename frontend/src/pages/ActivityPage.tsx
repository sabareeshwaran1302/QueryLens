import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  FeatureNotice,
  LoadingSpinner,
} from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { monitoringApi } from "@/services/endpoints";

export function ActivityPage() {
  const { activeConnectionId } = useAuth();

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ["activity", activeConnectionId],
    queryFn: () => monitoringApi.activity(activeConnectionId!),
    enabled: Boolean(activeConnectionId),
    refetchInterval: 10_000,
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection to view live pg_stat_activity sessions."
      />
    );
  }

  if (isLoading) return <LoadingSpinner label="Fetching active PostgreSQL sessions..." />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Database Activity</h1>
          <p className="mt-1 text-xs text-slate-400">
            Live sessions and wait events from <code className="text-cyan-300">pg_stat_activity</code>.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => refetch()} disabled={isFetching}>
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      {data.availability.reason && (
        <FeatureNotice
          title="PostgreSQL Session Visibility Note"
          reason={data.availability.reason}
          setupHint={data.availability.setup_hint}
          tone={data.availability.available ? "info" : "warning"}
        />
      )}

      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        <Card className="p-4">
          <div className="text-xs text-slate-400">Total / Max</div>
          <div className="mt-1 font-mono text-xl font-bold text-slate-100">
            {data.total_connections} / {data.max_connections}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Active</div>
          <div className="mt-1 font-mono text-xl font-bold text-emerald-400">
            {data.active_connections}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Idle</div>
          <div className="mt-1 font-mono text-xl font-bold text-slate-300">
            {data.idle_connections}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Idle in Tx</div>
          <div className="mt-1 font-mono text-xl font-bold text-amber-300">
            {data.idle_in_transaction}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Long-Running (&ge;5s)</div>
          <div className="mt-1 font-mono text-xl font-bold text-rose-400">
            {data.long_running_queries_count}
          </div>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-surface-950/60 text-slate-400">
              <tr>
                <th className="px-4 py-3">PID</th>
                <th className="px-3 py-3">User / App</th>
                <th className="px-3 py-3">State</th>
                <th className="px-3 py-3">Wait Event</th>
                <th className="px-3 py-3 text-right">Duration</th>
                <th className="px-4 py-3">Query Preview</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {data.sessions.map((s) => (
                <tr key={s.pid} className="hover:bg-slate-800/30">
                  <td className="px-4 py-2.5 font-mono text-slate-300">{s.pid}</td>
                  <td className="px-3 py-2.5">
                    <div className="font-mono text-slate-200">{s.username ?? "—"}</div>
                    <div className="text-[11px] text-slate-500">{s.application_name || s.client_addr}</div>
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge
                      variant={
                        s.state === "active"
                          ? "success"
                          : s.state?.includes("transaction")
                          ? "warning"
                          : "default"
                      }
                    >
                      {s.state ?? "unknown"}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 font-mono text-slate-400">
                    {s.wait_event_type ? `${s.wait_event_type}:${s.wait_event}` : "—"}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-slate-200">
                    {s.duration_seconds.toFixed(1)}s
                  </td>
                  <td className="max-w-md truncate px-4 py-2.5 font-mono text-slate-300">
                    {s.query_preview || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
