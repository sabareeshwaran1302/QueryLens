import { useQuery } from "@tanstack/react-query";
import { Layers, Sparkles } from "lucide-react";

import {
  Badge,
  Card,
  EmptyState,
  FeatureNotice,
  LoadingSpinner,
} from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { monitoringApi } from "@/services/endpoints";
import { formatBytes, formatDateTime, formatNumber } from "@/utils/format";

export function IndexesPage() {
  const { activeConnectionId } = useAuth();

  const { data, isLoading } = useQuery({
    queryKey: ["indexes", activeConnectionId],
    queryFn: () => monitoringApi.indexes(activeConnectionId!),
    enabled: Boolean(activeConnectionId),
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection to inspect index scan activity and recommendations."
      />
    );
  }

  if (isLoading) return <LoadingSpinner label="Inspecting index catalogs..." />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Index Analysis</h1>
          <p className="mt-1 text-xs text-slate-400">
            Live statistics from <code className="text-cyan-300">pg_stat_user_indexes</code> and{" "}
            <code className="text-cyan-300">pg_stat_user_tables</code>.
          </p>
        </div>
        {data.stats_reset_at && (
          <Badge variant="info">Stats since {formatDateTime(data.stats_reset_at)}</Badge>
        )}
      </div>

      {!data.availability.available && (
        <FeatureNotice
          title="Index statistics unavailable"
          reason={data.availability.reason}
          setupHint={data.availability.setup_hint}
        />
      )}

      {data.recommendations.length > 0 && (
        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Sparkles className="h-4 w-4 text-amber-400" />
            <span>Evidence-Based Investigation Notes</span>
          </div>
          <div className="space-y-3">
            {data.recommendations.map((rec, i) => (
              <div
                key={i}
                className="rounded-lg border border-slate-800 bg-surface-950 p-3.5 text-xs space-y-1.5"
              >
                <div className="flex items-center gap-2">
                  <Badge variant={rec.severity === "warning" ? "warning" : "info"}>
                    {rec.category}
                  </Badge>
                  <span className="font-semibold text-slate-100">{rec.title}</span>
                </div>
                <p className="text-slate-300">{rec.rationale}</p>
                {rec.suggested_sql && (
                  <pre className="overflow-x-auto rounded bg-slate-900 p-2 font-mono text-[11px] text-cyan-300">
                    {rec.suggested_sql}
                  </pre>
                )}
                <p className="text-[11px] text-slate-500">Caveat: {rec.caveat}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3 text-sm font-semibold text-slate-200">
          <Layers className="h-4 w-4 text-cyan-400" />
          <span>Database Indexes ({data.indexes.length})</span>
        </div>
        {data.indexes.length === 0 ? (
          <p className="p-6 text-xs text-slate-500">No user-table indexes found in this database.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-surface-950/60 text-slate-400">
                <tr>
                  <th className="px-4 py-3">Table</th>
                  <th className="px-3 py-3">Index</th>
                  <th className="px-3 py-3">Type</th>
                  <th className="px-3 py-3 text-right">Scans</th>
                  <th className="px-3 py-3 text-right">Tuples Read</th>
                  <th className="px-3 py-3 text-right">Size</th>
                  <th className="px-3 py-3 text-right">Table Seq Scans</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {data.indexes.map((idx) => (
                  <tr key={`${idx.schema_name}.${idx.index_name}`} className="hover:bg-slate-800/30">
                    <td className="px-4 py-2.5 font-mono text-slate-300">
                      {idx.schema_name}.{idx.table_name}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-slate-100">
                      {idx.index_name}{" "}
                      {idx.is_primary && <Badge variant="info">PK</Badge>}
                      {!idx.is_primary && idx.is_unique && <Badge>UNIQUE</Badge>}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-slate-400">{idx.index_type}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-200">
                      {formatNumber(idx.idx_scan)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-400">
                      {formatNumber(idx.idx_tup_read)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-300">
                      {formatBytes(idx.index_size_bytes)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-400">
                      {formatNumber(idx.table_seq_scan)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
