import { useState } from "react";
import Editor from "@monaco-editor/react";
import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Play, ShieldAlert, Sparkles } from "lucide-react";

import { ExecutionPlanTree } from "@/components/analyzer/ExecutionPlanTree";
import { Badge, Button, Card, EmptyState } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/apiClient";
import { analyzerApi } from "@/services/endpoints";
import type { AnalysisResponse } from "@/types/api";

const DEFAULT_SQL = `SELECT *
FROM pg_stat_user_tables
ORDER BY seq_scan DESC
LIMIT 20;`;

export function AnalyzerPage() {
  const { activeConnectionId } = useAuth();
  const [sql, setSql] = useState(DEFAULT_SQL);
  const [runAnalyze, setRunAnalyze] = useState(false);
  const [confirmExecution, setConfirmExecution] = useState(false);
  const [showRawJson, setShowRawJson] = useState(false);
  const [result, setResult] = useState<AnalysisResponse | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      analyzerApi.analyze(activeConnectionId!, {
        sql,
        run_analyze: runAnalyze,
        confirm_execution: confirmExecution,
      }),
    onSuccess: (data) => setResult(data),
  });

  if (!activeConnectionId) {
    return (
      <EmptyState
        title="No database selected"
        description="Select a PostgreSQL connection to run read-only EXPLAIN analysis and visualize execution plans."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-100">SQL Query Analyzer & Execution Plans</h1>
        <p className="mt-1 text-xs text-slate-400">
          AST-validated read-only <code className="text-cyan-300">EXPLAIN (FORMAT JSON)</code>{" "}
          inspection. Mutating statements (INSERT/UPDATE/DELETE/DDL) are blocked before reaching PostgreSQL.
        </p>
      </div>

      <Card className="p-4 space-y-4">
        <div className="overflow-hidden rounded-lg border border-slate-800">
          <Editor
            height="210px"
            defaultLanguage="sql"
            theme="vs-dark"
            value={sql}
            onChange={(val) => setSql(val ?? "")}
            options={{
              minimap: { enabled: false },
              fontSize: 13,
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              automaticLayout: true,
            }}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <label className="flex items-center gap-2 text-slate-300">
              <input
                type="checkbox"
                checked={runAnalyze}
                onChange={(e) => {
                  setRunAnalyze(e.target.checked);
                  if (!e.target.checked) setConfirmExecution(false);
                }}
                className="rounded border-slate-700 bg-surface-950"
              />
              <span>Include EXPLAIN ANALYZE (executes query in rolled-back READ ONLY txn)</span>
            </label>

            {runAnalyze && (
              <label className="flex items-center gap-2 text-amber-300">
                <input
                  type="checkbox"
                  checked={confirmExecution}
                  onChange={(e) => setConfirmExecution(e.target.checked)}
                  className="rounded border-amber-500 bg-surface-950"
                />
                <span>I confirm running this query under strict timeout</span>
              </label>
            )}
          </div>

          <Button
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending || (runAnalyze && !confirmExecution)}
          >
            <Play className="h-3.5 w-3.5" />
            {mutation.isPending
              ? "Analyzing..."
              : runAnalyze
              ? "Run EXPLAIN ANALYZE"
              : "Run EXPLAIN"}
          </Button>
        </div>

        {mutation.isError && (
          <div className="flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            <ShieldAlert className="h-4 w-4 shrink-0" />
            <span>{extractErrorMessage(mutation.error)}</span>
          </div>
        )}
      </Card>

      {result && (
        <div className="space-y-5">
          <div className="rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-4 py-2.5 text-xs text-cyan-200">
            {result.disclaimer}
          </div>

          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Card className="p-4">
              <div className="text-xs text-slate-400">Mode</div>
              <div className="mt-1 font-mono text-sm font-semibold text-cyan-300">
                {result.execution_mode.toUpperCase()}
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-400">Estimated Total Cost</div>
              <div className="mt-1 font-mono text-lg font-bold text-slate-100">
                {result.estimated_total_cost.toFixed(2)}
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-400">Estimated Rows</div>
              <div className="mt-1 font-mono text-lg font-bold text-slate-100">
                {Math.round(result.estimated_rows)}
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-400">Measured Execution Time</div>
              <div className="mt-1 font-mono text-lg font-bold text-slate-100">
                {result.actual_time_ms !== null
                  ? `${result.actual_time_ms.toFixed(3)} ms`
                  : "Estimate Only"}
              </div>
            </Card>
          </div>

          <ExecutionPlanTree key={result.id} rootNode={result.root_node} />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card className="p-5 space-y-3">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                <span>Plan Findings</span>
              </h3>
              <div className="space-y-2.5">
                {result.findings.map((f, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-slate-800 bg-surface-950 p-3 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={
                          f.severity === "critical"
                            ? "danger"
                            : f.severity === "warning"
                            ? "warning"
                            : "info"
                        }
                      >
                        {f.severity}
                      </Badge>
                      <span className="font-semibold text-slate-100">{f.title}</span>
                    </div>
                    <p className="mt-1.5 text-slate-400">{f.detail}</p>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-5 space-y-3">
              <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <Sparkles className="h-4 w-4 text-cyan-400" />
                <span>Optimization Recommendations</span>
              </h3>
              {result.recommendations.length === 0 ? (
                <div className="flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 text-xs text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>No immediate index or operator adjustments flagged for this plan.</span>
                </div>
              ) : (
                <div className="space-y-3">
                  {result.recommendations.map((rec, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-800 bg-surface-950 p-3 text-xs space-y-2"
                    >
                      <div className="font-semibold text-slate-100">{rec.title}</div>
                      <p className="text-slate-300">{rec.rationale}</p>
                      {rec.suggested_sql && (
                        <pre className="overflow-x-auto rounded bg-slate-900 p-2 font-mono text-[11px] text-cyan-300">
                          {rec.suggested_sql}
                        </pre>
                      )}
                      <p className="text-[11px] text-slate-500">Note: {rec.caveat}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <Card className="p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-300">Raw PostgreSQL JSON Plan</span>
              <Button variant="ghost" size="sm" onClick={() => setShowRawJson((v) => !v)}>
                {showRawJson ? "Hide JSON" : "Show JSON"}
              </Button>
            </div>
            {showRawJson && (
              <pre className="mt-3 max-h-80 overflow-auto rounded-lg bg-surface-950 p-3 font-mono text-[11px] text-slate-300">
                {JSON.stringify(result.plan_json, null, 2)}
              </pre>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
