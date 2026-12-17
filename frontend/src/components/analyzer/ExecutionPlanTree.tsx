import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Cpu, Layers } from "lucide-react";
import { clsx } from "clsx";

import { Badge, Card } from "@/components/ui/Primitives";
import type { PlanNode } from "@/types/api";

function PlanNodeCard({
  node,
  selectedId,
  onSelect,
  depth = 0,
}: {
  node: PlanNode;
  selectedId: string;
  onSelect: (node: PlanNode) => void;
  depth?: number;
}) {
  const [expanded, setExpanded] = useState(true);
  const hasChildren = node.children && node.children.length > 0;
  const isSelected = node.node_id === selectedId;

  return (
    <div className="space-y-2">
      <div
        onClick={() => onSelect(node)}
        style={{ marginLeft: `${depth * 20}px` }}
        className={clsx(
          "cursor-pointer rounded-lg border p-3 transition-colors",
          isSelected
            ? "border-cyan-500/70 bg-cyan-500/10"
            : node.is_expensive
            ? "border-amber-500/40 bg-amber-500/5 hover:border-amber-400/60"
            : "border-slate-800 bg-surface-950/70 hover:border-slate-700"
        )}
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            {hasChildren ? (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setExpanded((v) => !v);
                }}
                className="rounded p-0.5 text-slate-400 hover:bg-slate-800"
              >
                {expanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </button>
            ) : (
              <span className="w-5" />
            )}

            <Cpu
              className={clsx(
                "h-4 w-4 shrink-0",
                node.is_expensive ? "text-amber-400" : "text-cyan-400"
              )}
            />
            <span className="font-mono text-sm font-semibold text-slate-100">
              {node.node_type}
            </span>
            {node.relation_name && (
              <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-cyan-300">
                on {node.relation_name}
              </span>
            )}
            {node.index_name && (
              <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-xs text-emerald-300">
                using {node.index_name}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0 text-xs font-mono">
            {node.is_expensive && <Badge variant="warning">High Cost</Badge>}
            <span className="text-slate-400">
              cost {node.startup_cost.toFixed(1)}..{node.total_cost.toFixed(1)}
            </span>
            <span className="text-slate-300">rows ~{Math.round(node.plan_rows)}</span>
            {node.actual_total_time_ms !== null && (
              <Badge variant="info">{node.actual_total_time_ms.toFixed(2)} ms</Badge>
            )}
          </div>
        </div>

        {node.warnings.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5 pl-7">
            {node.warnings.map((w, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1 rounded bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300"
              >
                <AlertTriangle className="h-3 w-3" />
                {w}
              </span>
            ))}
          </div>
        )}
      </div>

      {hasChildren && expanded && (
        <div className="space-y-2">
          {node.children.map((child) => (
            <PlanNodeCard
              key={child.node_id}
              node={child}
              selectedId={selectedId}
              onSelect={onSelect}
              depth={depth + 1}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function ExecutionPlanTree({ rootNode }: { rootNode: PlanNode }) {
  const [selected, setSelected] = useState<PlanNode>(rootNode);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Card className="p-4 lg:col-span-2">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Layers className="h-4 w-4 text-cyan-400" />
            <span>Execution Plan Tree</span>
          </div>
          <span className="text-xs text-slate-400">Click any operator node to inspect details</span>
        </div>
        <PlanNodeCard
          node={rootNode}
          selectedId={selected.node_id}
          onSelect={setSelected}
        />
      </Card>

      <Card className="p-4">
        <h4 className="text-sm font-semibold text-slate-200">Node Inspector</h4>
        <p className="mt-0.5 font-mono text-xs text-cyan-300">{selected.node_type}</p>

        <dl className="mt-4 space-y-2.5 text-xs">
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Relation / Alias</dt>
            <dd className="font-mono text-slate-200">
              {selected.relation_name ?? selected.alias ?? "—"}
            </dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Index Used</dt>
            <dd className="font-mono text-slate-200">{selected.index_name ?? "—"}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Estimated Startup Cost</dt>
            <dd className="font-mono text-slate-200">{selected.startup_cost.toFixed(2)}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Estimated Total Cost</dt>
            <dd className="font-mono text-slate-200">{selected.total_cost.toFixed(2)}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Estimated Rows</dt>
            <dd className="font-mono text-slate-200">{Math.round(selected.plan_rows)}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Actual Rows</dt>
            <dd className="font-mono text-slate-200">
              {selected.actual_rows !== null ? Math.round(selected.actual_rows) : "Not measured"}
            </dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Actual Time</dt>
            <dd className="font-mono text-slate-200">
              {selected.actual_total_time_ms !== null
                ? `${selected.actual_total_time_ms.toFixed(3)} ms`
                : "Not measured"}
            </dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Loops</dt>
            <dd className="font-mono text-slate-200">{selected.actual_loops ?? "—"}</dd>
          </div>
          <div className="flex justify-between border-b border-slate-800/80 pb-1.5">
            <dt className="text-slate-400">Shared Buffer Hits / Reads</dt>
            <dd className="font-mono text-slate-200">
              {selected.shared_hit_blocks !== null
                ? `${selected.shared_hit_blocks} / ${selected.shared_read_blocks ?? 0}`
                : "—"}
            </dd>
          </div>
          {selected.filter_condition && (
            <div className="pt-1">
              <dt className="text-slate-400 mb-1">Filter Predicate</dt>
              <dd className="rounded bg-surface-950 p-2 font-mono text-[11px] text-amber-300 break-all">
                {selected.filter_condition}
              </dd>
            </div>
          )}
          {selected.index_cond && (
            <div className="pt-1">
              <dt className="text-slate-400 mb-1">Index Condition</dt>
              <dd className="rounded bg-surface-950 p-2 font-mono text-[11px] text-emerald-300 break-all">
                {selected.index_cond}
              </dd>
            </div>
          )}
        </dl>
      </Card>
    </div>
  );
}
