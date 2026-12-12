import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { CheckCircle2, Database, Play, Plus, Trash2, XCircle } from "lucide-react";

import { Badge, Button, Card } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/apiClient";
import { connectionsApi } from "@/services/endpoints";
import type { ConnectionTestResult, DatabaseConnection } from "@/types/api";
import { formatDateTime } from "@/utils/format";

const connectionSchema = z.object({
  name: z.string().min(2, "Connection name is required"),
  host: z.string().min(1, "Host is required"),
  port: z.coerce.number().int().min(1).max(65535),
  database_name: z.string().min(1, "Database name is required"),
  username: z.string().min(1, "Username is required"),
  password: z.string().min(1, "Password is required"),
  ssl_mode: z.enum(["disable", "allow", "prefer", "require", "verify-ca", "verify-full"]),
  monitoring_enabled: z.boolean(),
  poll_interval_seconds: z.coerce.number().int().min(15).max(3600),
});

type ConnectionFormValues = z.infer<typeof connectionSchema>;

export function ConnectionsPage() {
  const { connections, refreshContext, setActiveConnectionId } = useAuth();
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<Record<string, ConnectionTestResult>>({});

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ConnectionFormValues>({
    resolver: zodResolver(connectionSchema),
    defaultValues: {
      port: 5432,
      ssl_mode: "prefer",
      monitoring_enabled: true,
      poll_interval_seconds: 60,
    },
  });

  const onCreate = async (values: ConnectionFormValues) => {
    setFormError(null);
    try {
      const created = await connectionsApi.create(values);
      await refreshContext();
      setActiveConnectionId(created.id);
      reset();
      setShowForm(false);
    } catch (err) {
      setFormError(extractErrorMessage(err));
    }
  };

  const handleTest = async (conn: DatabaseConnection) => {
    setTestingId(conn.id);
    try {
      const res = await connectionsApi.test(conn.id);
      setTestResults((prev) => ({ ...prev, [conn.id]: res }));
      await refreshContext();
    } catch (err) {
      setTestResults((prev) => ({
        ...prev,
        [conn.id]: {
          success: false,
          status: "error",
          pg_version: null,
          database_name: null,
          server_encoding: null,
          pg_stat_statements_available: false,
          pg_stat_statements_message: null,
          latency_ms: null,
          error: extractErrorMessage(err),
        },
      }));
    } finally {
      setTestingId(null);
    }
  };

  const handleToggleMonitoring = async (conn: DatabaseConnection) => {
    setActionError(null);
    try {
      await connectionsApi.update(conn.id, { monitoring_enabled: !conn.monitoring_enabled });
      await refreshContext();
    } catch (err) {
      setActionError(extractErrorMessage(err));
    }
  };

  const handleDelete = async (conn: DatabaseConnection) => {
    setActionError(null);
    try {
      await connectionsApi.remove(conn.id);
      await refreshContext();
    } catch (err) {
      setActionError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Database Connections</h1>
          <p className="mt-1 text-xs text-slate-400">
            Credentials are encrypted at rest with Fernet authenticated encryption and never returned to the browser.
          </p>
        </div>

        <Button onClick={() => setShowForm((v) => !v)}>
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Connect Database"}
        </Button>
      </div>

      {actionError && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {actionError}
        </div>
      )}

      {showForm && (
        <Card className="p-6">
          <h2 className="mb-4 text-sm font-semibold text-slate-200">
            New PostgreSQL Connection
          </h2>
          {formError && (
            <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {formError}
            </div>
          )}

          <form onSubmit={handleSubmit(onCreate)} className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-slate-300">Connection Name</label>
              <input
                {...register("name")}
                placeholder="E-Commerce Production"
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
              {errors.name && <p className="mt-1 text-xs text-rose-400">{errors.name.message}</p>}
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Host</label>
              <input
                {...register("host")}
                placeholder="localhost"
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
              {errors.host && <p className="mt-1 text-xs text-rose-400">{errors.host.message}</p>}
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Port</label>
              <input
                type="number"
                {...register("port")}
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Database Name</label>
              <input
                {...register("database_name")}
                placeholder="ecommerce"
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
              {errors.database_name && (
                <p className="mt-1 text-xs text-rose-400">{errors.database_name.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Username (Read-Only Role Recommended)</label>
              <input
                {...register("username")}
                placeholder="querylens_monitor"
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
              {errors.username && (
                <p className="mt-1 text-xs text-rose-400">{errors.username.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Password</label>
              <input
                type="password"
                {...register("password")}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
              {errors.password && (
                <p className="mt-1 text-xs text-rose-400">{errors.password.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">SSL Mode</label>
              <select
                {...register("ssl_mode")}
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              >
                <option value="prefer">prefer</option>
                <option value="require">require</option>
                <option value="verify-ca">verify-ca</option>
                <option value="verify-full">verify-full</option>
                <option value="allow">allow</option>
                <option value="disable">disable</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Snapshot Interval (seconds)</label>
              <input
                type="number"
                {...register("poll_interval_seconds")}
                className="w-full rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="md:col-span-2 flex items-center justify-between pt-2">
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  {...register("monitoring_enabled")}
                  className="rounded border-slate-700 bg-surface-950"
                />
                Enable scheduled background monitoring
              </label>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Saving..." : "Save Connection"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      <div className="space-y-3">
        {connections.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-400">
            No PostgreSQL connections added to this workspace yet.
          </Card>
        ) : (
          connections.map((conn) => {
            const testResult = testResults[conn.id];
            return (
              <Card key={conn.id} className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2.5">
                      <Database className="h-4 w-4 text-cyan-400" />
                      <h3 className="text-base font-semibold text-slate-100">{conn.name}</h3>
                      <Badge
                        variant={
                          conn.status === "connected"
                            ? "success"
                            : conn.status === "error"
                            ? "danger"
                            : "default"
                        }
                      >
                        {conn.status}
                      </Badge>
                      <Badge variant="info">SSL: {conn.ssl_mode}</Badge>
                    </div>
                    <p className="font-mono text-xs text-slate-400">
                      {conn.username}@{conn.host}:{conn.port}/{conn.database_name}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {conn.pg_version ? `${conn.pg_version.split(",")[0]} • ` : ""}
                      Last connected: {formatDateTime(conn.last_connected_at)}
                    </p>
                    {conn.last_error && (
                      <p className="text-xs text-rose-400">Last error: {conn.last_error}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleTest(conn)}
                      disabled={testingId === conn.id}
                    >
                      <Play className="h-3.5 w-3.5" />
                      {testingId === conn.id ? "Testing..." : "Test Connection"}
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleToggleMonitoring(conn)}
                    >
                      {conn.monitoring_enabled ? "Pause Monitoring" : "Resume Monitoring"}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setActiveConnectionId(conn.id)}
                    >
                      Select
                    </Button>
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => handleDelete(conn)}
                      aria-label={`Delete ${conn.name}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>

                {testResult && (
                  <div
                    className={`mt-4 rounded-lg border p-3 text-xs ${
                      testResult.success
                        ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-200"
                        : "border-rose-500/30 bg-rose-500/5 text-rose-200"
                    }`}
                  >
                    <div className="flex items-center gap-2 font-semibold">
                      {testResult.success ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <XCircle className="h-4 w-4 text-rose-400" />
                      )}
                      <span>
                        {testResult.success
                          ? `Connection verified in ${testResult.latency_ms} ms`
                          : "Connection test failed"}
                      </span>
                    </div>
                    {testResult.success ? (
                      <div className="mt-1 space-y-0.5 text-[11px] text-slate-300">
                        <div>Version: {testResult.pg_version}</div>
                        <div>
                          pg_stat_statements:{" "}
                          {testResult.pg_stat_statements_available ? "Available" : "Not enabled"} —{" "}
                          {testResult.pg_stat_statements_message}
                        </div>
                      </div>
                    ) : (
                      <p className="mt-1 text-[11px]">{testResult.error}</p>
                    )}
                  </div>
                )}
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
