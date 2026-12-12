import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";

import { Badge, Button, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { reportsApi } from "@/services/endpoints";
import { formatDateTime } from "@/utils/format";

export function ReportsPage() {
  const queryClient = useQueryClient();
  const { activeConnectionId, connections } = useAuth();
  const [format, setFormat] = useState<"pdf" | "csv">("pdf");
  const [periodHours, setPeriodHours] = useState(24);

  const { data: reports, isLoading } = useQuery({
    queryKey: ["reports"],
    queryFn: reportsApi.list,
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      reportsApi.create({
        connection_id: activeConnectionId!,
        format,
        period_hours: periodHours,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reports"] }),
  });

  const handleDownload = async (id: string, fmt: string) => {
    const blob = await reportsApi.downloadBlob(id);
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `querylens-report-${id}.${fmt}`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  if (!activeConnectionId && connections.length === 0) {
    return (
      <EmptyState
        title="No database connected"
        description="Connect a PostgreSQL database before generating CSV or PDF performance reports."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Performance Reports</h1>
          <p className="mt-1 text-xs text-slate-400">
            Export PostgreSQL health summaries, query statistics, and alert events as CSV or PDF.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={periodHours}
            onChange={(e) => setPeriodHours(Number(e.target.value))}
            className="rounded-lg border border-slate-800 bg-surface-900 px-3 py-1.5 text-xs text-slate-200"
          >
            <option value={24}>24h window</option>
            <option value={168}>7d window</option>
            <option value={720}>30d window</option>
          </select>
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as "pdf" | "csv")}
            className="rounded-lg border border-slate-800 bg-surface-900 px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="pdf">PDF Report</option>
            <option value="csv">CSV Export</option>
          </select>
          <Button
            disabled={!activeConnectionId || generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
          >
            <FileText className="h-4 w-4" />
            {generateMutation.isPending ? "Generating..." : "Generate Report"}
          </Button>
        </div>
      </div>

      <Card className="p-5">
        {isLoading ? (
          <LoadingSpinner />
        ) : !reports || reports.length === 0 ? (
          <p className="text-xs text-slate-500">No reports generated yet.</p>
        ) : (
          <div className="space-y-3">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-800 bg-surface-950 p-4 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-100">{rep.title}</span>
                    <Badge variant="info">{rep.format.toUpperCase()}</Badge>
                  </div>
                  <div className="mt-1 text-[11px] text-slate-500">
                    Created {formatDateTime(rep.created_at)} • Window: {rep.period_hours}h
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => handleDownload(rep.id, rep.format)}
                >
                  <Download className="h-3.5 w-3.5" />
                  Download
                </Button>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
