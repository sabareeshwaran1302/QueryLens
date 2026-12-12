import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, Plus, Trash2 } from "lucide-react";

import { Badge, Button, Card, LoadingSpinner } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { alertsApi } from "@/services/endpoints";
import { formatDateTime } from "@/utils/format";

export function AlertsPage() {
  const queryClient = useQueryClient();
  const { connections } = useAuth();
  const [name, setName] = useState("");
  const [metricType, setMetricType] = useState("connection_utilization_pct");
  const [thresholdValue, setThresholdValue] = useState("80");
  const [severity, setSeverity] = useState("warning");
  const [connectionId, setConnectionId] = useState("");

  const { data: rules, isLoading: rulesLoading } = useQuery({
    queryKey: ["alert-rules"],
    queryFn: alertsApi.listRules,
  });

  const { data: events, isLoading: eventsLoading } = useQuery({
    queryKey: ["alert-events"],
    queryFn: () => alertsApi.listEvents(),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      alertsApi.createRule({
        name,
        metric_type: metricType,
        threshold_value: Number(thresholdValue),
        severity,
        connection_id: connectionId || null,
      }),
    onSuccess: () => {
      setName("");
      queryClient.invalidateQueries({ queryKey: ["alert-rules"] });
    },
  });

  const resolveMutation = useMutation({
    mutationFn: (id: string) => alertsApi.resolveEvent(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alert-events"] }),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => alertsApi.deleteRule(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["alert-rules"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-100">Alerts & Thresholds</h1>
        <p className="mt-1 text-xs text-slate-400">
          Configure automated threshold rules evaluated on every monitoring snapshot.
        </p>
      </div>

      <Card className="p-5">
        <h3 className="mb-4 text-sm font-semibold text-slate-200">Create Alert Rule</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="grid grid-cols-1 gap-3 md:grid-cols-5"
        >
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Rule name (e.g. High Connections)"
            className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
          <select
            value={metricType}
            onChange={(e) => setMetricType(e.target.value)}
            className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          >
            <option value="connection_utilization_pct">Connection Utilization (%)</option>
            <option value="active_connections">Active Connections</option>
            <option value="cache_hit_ratio_below">Cache Hit Ratio Below (%)</option>
            <option value="query_mean_time_ms">Top Query Mean Time (ms)</option>
            <option value="database_size_gb">Database Size (GB)</option>
            <option value="long_running_query_seconds">Long-Running Query (s)</option>
          </select>
          <input
            type="number"
            step="0.1"
            required
            value={thresholdValue}
            onChange={(e) => setThresholdValue(e.target.value)}
            placeholder="Threshold"
            className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
          <select
            value={connectionId}
            onChange={(e) => setConnectionId(e.target.value)}
            className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          >
            <option value="">All workspace databases</option>
            {connections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="rounded-lg border border-slate-800 bg-surface-950 px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
            >
              <option value="info">info</option>
              <option value="warning">warning</option>
              <option value="critical">critical</option>
            </select>
            <Button type="submit" size="sm" disabled={createMutation.isPending} className="flex-1">
              <Plus className="h-3.5 w-3.5" />
              Add
            </Button>
          </div>
        </form>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Bell className="h-4 w-4 text-cyan-400" />
            <span>Configured Rules</span>
          </h3>
          {rulesLoading ? (
            <LoadingSpinner />
          ) : !rules || rules.length === 0 ? (
            <p className="text-xs text-slate-500">No alert rules defined yet.</p>
          ) : (
            <div className="space-y-2.5">
              {rules.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-surface-950 p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-100">{r.name}</span>
                      <Badge variant={r.severity === "critical" ? "danger" : "warning"}>
                        {r.severity}
                      </Badge>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      {r.metric_type} • threshold: {r.threshold_value}
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => deleteMutation.mutate(r.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-200">Triggered Alert Events</h3>
          {eventsLoading ? (
            <LoadingSpinner />
          ) : !events || events.length === 0 ? (
            <p className="text-xs text-slate-500">No alert events triggered.</p>
          ) : (
            <div className="space-y-2.5">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-lg border border-slate-800 bg-surface-950 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant={ev.severity === "critical" ? "danger" : "warning"}>
                        {ev.severity}
                      </Badge>
                      <span className="font-semibold text-slate-200">
                        {ev.alert_name ?? "Alert"} ({ev.connection_name})
                      </span>
                    </div>
                    {ev.status === "open" ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => resolveMutation.mutate(ev.id)}
                      >
                        <Check className="h-3 w-3" />
                        Resolve
                      </Button>
                    ) : (
                      <Badge variant="success">resolved</Badge>
                    )}
                  </div>
                  <p className="mt-1.5 text-slate-300">{ev.message}</p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    Triggered: {formatDateTime(ev.triggered_at)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
