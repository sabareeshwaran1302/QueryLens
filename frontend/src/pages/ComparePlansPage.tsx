import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { GitCompare } from "lucide-react";

import { ExecutionPlanTree } from "@/components/analyzer/ExecutionPlanTree";
import { Badge, Button, Card, EmptyState } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/apiClient";
import { analyzerApi } from "@/services/endpoints";
import type { PlanComparisonResponse } from "@/types/api";

export function ComparePlansPage() {
  const { activeConnectionId } = useAuth();
  const [leftSql, setLeftSql] = useState("SELECT * FROM pg_class WHERE relkind = 'r';");
  const [rightSql, setRightSql] = useState(
    "SELECT oid, relname FROM pg_class WHERE relkind = 'r' ORDER BY relname LIMIT 50;"
  );
  const [comparison, setComparison] = useState<PlanComparisonResponse | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      analyzerApi.compare(activeConnectionId!, {
        left_sql: leftSql,
        right_sql: rightSql,
      }),
    onSuccess: (data) => setComparison(data),
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection to compare two SQL execution plans."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-100">Execution Plan Comparison</h1>
        <p className="mt-1 text-xs text-slate-400">
          Compare planner cost estimates and operator trees between two read-only SQL variants.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <label className="mb-2 block text-xs font-semibold text-slate-300">Query Variant A</label>
          <textarea
            rows={6}
            value={leftSql}
            onChange={(e) => setLeftSql(e.target.value)}
            className="w-full rounded-lg border border-slate-800 bg-surface-950 p-3 font-mono text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
        </Card>
        <Card className="p-4">
          <label className="mb-2 block text-xs font-semibold text-slate-300">Query Variant B</label>
          <textarea
            rows={6}
            value={rightSql}
            onChange={(e) => setRightSql(e.target.value)}
            className="w-full rounded-lg border border-slate-800 bg-surface-950 p-3 font-mono text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
        </Card>
      </div>

      <div className="flex items-center justify-between">
        {mutation.isError ? (
          <span className="text-xs text-rose-400">{extractErrorMessage(mutation.error)}</span>
        ) : (
          <span />
        )}
        <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
          <GitCompare className="h-4 w-4" />
          {mutation.isPending ? "Comparing plans..." : "Compare Execution Plans"}
        </Button>
      </div>

      {comparison && (
        <div className="space-y-6">
          <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">{comparison.summary}</h3>
              <p className="mt-1 text-xs text-slate-400">
                Variant A Cost: {comparison.left.estimated_total_cost.toFixed(2)} • Variant B Cost:{" "}
                {comparison.right.estimated_total_cost.toFixed(2)}
              </p>
            </div>
            <Badge variant={comparison.cost_delta <= 0 ? "success" : "warning"}>
              Cost Delta: {comparison.cost_delta > 0 ? `+${comparison.cost_delta}` : comparison.cost_delta}
              {comparison.cost_change_pct !== null ? ` (${comparison.cost_change_pct}%)` : ""}
            </Badge>
          </Card>

          <div className="space-y-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Variant A Plan
            </h4>
            <ExecutionPlanTree rootNode={comparison.left.root_node} />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 pt-2">
              Variant B Plan
            </h4>
            <ExecutionPlanTree rootNode={comparison.right.root_node} />
          </div>
        </div>
      )}
    </div>
  );
}
