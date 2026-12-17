import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, TrendingUp } from "lucide-react";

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
import { formatDurationMs, formatNumber } from "@/utils/format";

export function QueriesPage() {
  const { activeConnectionId } = useAuth();
  const [search, setSearch] = useState("");
  const [submittedSearch, setSubmittedSearch] = useState("");
  const [sortBy, setSortBy] = useState("total_exec_time_ms");
  const [page, setPage] = useState(1);
  const [selectedQueryId, setSelectedQueryId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["queries", activeConnectionId, page, sortBy, submittedSearch],
    queryFn: () =>
      monitoringApi.queries(activeConnectionId!, {
        page,
        page_size: 20,
        sort_by: sortBy,
        sort_dir: "desc",
        search: submittedSearch || undefined,
      }),
    enabled: Boolean(activeConnectionId),
  });

  const { data: detailData } = useQuery({
    queryKey: ["query-detail", activeConnectionId, selectedQueryId],
    queryFn: () => monitoringApi.queryDetail(activeConnectionId!, selectedQueryId!),
    enabled: Boolean(activeConnectionId && selectedQueryId),
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection from the top bar to inspect query performance."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Query Performance</h1>
          <p className="mt-1 text-xs text-slate-400">
            Aggregated execution statistics from <code className="text-cyan-300">pg_stat_statements</code>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              setSubmittedSearch(search);
            }}
            className="flex items-center gap-2"
          >
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter normalized SQL..."
                className="w-56 rounded-lg border border-slate-800 bg-surface-900 py-1.5 pl-8 pr-3 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary" size="sm">
              Search
            </Button>
          </form>

          <select
            value={sortBy}
            onChange={(e) => {
              setSortBy(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-800 bg-surface-900 px-3 py-1.5 text-xs text-slate-200 focus:border-cyan-500 focus:outline-none"
          >
            <option value="total_exec_time_ms">Sort by Total Time</option>
            <option value="mean_exec_time_ms">Sort by Mean Time</option>
            <option value="max_exec_time_ms">Sort by Max Time</option>
            <option value="calls">Sort by Calls</option>
            <option value="rows">Sort by Rows Returned</option>
            <option value="shared_blks_read">Sort by Buffer Reads</option>
          </select>
        </div>
      </div>

      {isLoading ? (
        <LoadingSpinner label="Querying pg_stat_statements..." />
      ) : data && !data.availability.available ? (
        <FeatureNotice
          title="pg_stat_statements is unavailable"
          reason={data.availability.reason}
          setupHint={data.availability.setup_hint}
        />
      ) : data ? (
        <>
          <div className="rounded-lg border border-slate-800/80 bg-surface-900/60 px-4 py-2.5 text-xs text-slate-400">
            {data.aggregation_note}
          </div>

          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 bg-surface-950/60 text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Query ID & Normalized SQL</th>
                    <th className="px-3 py-3 text-right">Calls</th>
                    <th className="px-3 py-3 text-right">Mean</th>
                    <th className="px-3 py-3 text-right">Total</th>
                    <th className="px-3 py-3 text-right">Max</th>
                    <th className="px-3 py-3 text-right">Rows</th>
                    <th className="px-3 py-3 text-right">Buffer Hit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {data.items.map((item) => (
                    <tr
                      key={item.query_id}
                      onClick={() => setSelectedQueryId(item.query_id)}
                      className={`cursor-pointer hover:bg-slate-800/40 ${
                        selectedQueryId === item.query_id ? "bg-cyan-500/5" : ""
                      }`}
                    >
                      <td className="max-w-md px-4 py-3">
                        <div className="font-mono text-[11px] text-cyan-400">#{item.query_id}</div>
                        <div className="mt-0.5 truncate font-mono text-slate-200">
                          {item.query_text}
                        </div>
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-300">
                        {formatNumber(item.calls)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-amber-300">
                        {formatDurationMs(item.mean_exec_time_ms)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-200">
                        {formatDurationMs(item.total_exec_time_ms)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-400">
                        {formatDurationMs(item.max_exec_time_ms)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-300">
                        {formatNumber(item.rows)}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-slate-300">
                        {item.cache_hit_pct !== null ? `${item.cache_hit_pct.toFixed(1)}%` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
              <span>
                Showing page {data.page} ({data.total} total statements)
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page * data.page_size >= data.total}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          </Card>

          {detailData && (
            <Card className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-slate-100">
                    Query #{detailData.stat.query_id} Breakdown
                  </h3>
                  {detailData.regression_detected && (
                    <Badge variant="danger">
                      Regression +{detailData.regression_pct}%
                    </Badge>
                  )}
                </div>
                <span className="text-xs text-slate-400">
                  Stddev: {detailData.stat.stddev_exec_time_ms.toFixed(3)} ms • Temp blocks written:{" "}
                  {detailData.stat.temp_blks_written}
                </span>
              </div>
              <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-surface-950 p-3 font-mono text-xs text-slate-200">
                {detailData.stat.query_text}
              </pre>
            </Card>
          )}
        </>
      ) : null}
    </div>
  );
}
