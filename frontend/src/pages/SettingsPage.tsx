import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Shield, Users } from "lucide-react";

import { Badge, Button, Card, LoadingSpinner } from "@/components/ui/Primitives";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/apiClient";
import { auditApi, authApi, workspacesApi } from "@/services/endpoints";
import { formatDateTime } from "@/utils/format";

export function SettingsPage() {
  const { user, activeWorkspaceId, refreshContext } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [newWorkspaceName, setNewWorkspaceName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("member");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const { data: wsDetail, refetch: refetchWs } = useQuery({
    queryKey: ["workspace-detail", activeWorkspaceId],
    queryFn: () => workspacesApi.detail(activeWorkspaceId!),
    enabled: Boolean(activeWorkspaceId),
  });

  const { data: auditLogs, isLoading: logsLoading } = useQuery({
    queryKey: ["audit-logs", activeWorkspaceId],
    queryFn: auditApi.list,
    enabled: Boolean(activeWorkspaceId),
  });

  const profileMutation = useMutation({
    mutationFn: () => authApi.updateMe(fullName),
    onSuccess: async () => {
      await refreshContext();
      setStatusMessage("Profile updated.");
    },
  });

  const wsCreateMutation = useMutation({
    mutationFn: () => workspacesApi.create({ name: newWorkspaceName }),
    onSuccess: async () => {
      setNewWorkspaceName("");
      await refreshContext();
      setStatusMessage("Workspace created.");
    },
  });

  const inviteMutation = useMutation({
    mutationFn: () =>
      workspacesApi.addMember(activeWorkspaceId!, { email: inviteEmail, role: inviteRole }),
    onSuccess: () => {
      setInviteEmail("");
      void refetchWs();
      setStatusMessage("Member added to workspace.");
    },
    onError: (err) => setStatusMessage(extractErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-100">Workspace, Account & Security</h1>
        <p className="mt-1 text-xs text-slate-400">
          Manage team access, workspaces, profile settings, and security audit history.
        </p>
      </div>

      {statusMessage && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2 text-xs text-cyan-200">
          {statusMessage}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-200">Account Profile</h3>
          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Email</label>
              <input
                disabled
                value={user?.email ?? ""}
                className="w-full rounded-lg border border-slate-800 bg-surface-950/50 px-3 py-2 text-xs text-slate-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Full Name</label>
              <div className="flex gap-2">
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100"
                />
                <Button size="sm" onClick={() => profileMutation.mutate()}>
                  Save
                </Button>
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-200">Create New Workspace</h3>
          <div className="flex gap-2">
            <input
              value={newWorkspaceName}
              onChange={(e) => setNewWorkspaceName(e.target.value)}
              placeholder="e.g. Staging Cluster"
              className="flex-1 rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs text-slate-100"
            />
            <Button
              size="sm"
              disabled={!newWorkspaceName.trim()}
              onClick={() => wsCreateMutation.mutate()}
            >
              Create
            </Button>
          </div>
        </Card>
      </div>

      {wsDetail && (
        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
            <Users className="h-4 w-4 text-cyan-400" />
            <span>Workspace Members — {wsDetail.name}</span>
          </div>

          <div className="flex flex-wrap gap-2">
            <input
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="Registered user email"
              className="w-64 rounded-lg border border-slate-800 bg-surface-950 px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-1.5 text-xs text-slate-100"
            >
              <option value="viewer">viewer</option>
              <option value="member">member</option>
              <option value="admin">admin</option>
            </select>
            <Button
              size="sm"
              disabled={!inviteEmail.trim()}
              onClick={() => inviteMutation.mutate()}
            >
              Add Member
            </Button>
          </div>

          <div className="divide-y divide-slate-800/70">
            {wsDetail.members.map((m) => (
              <div key={m.id} className="flex items-center justify-between py-2.5 text-xs">
                <div>
                  <span className="font-medium text-slate-200">{m.full_name}</span>
                  <span className="ml-2 text-slate-500">{m.email}</span>
                </div>
                <Badge variant="info">{m.role}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
          <Shield className="h-4 w-4 text-emerald-400" />
          <span>Recent Security Audit Logs</span>
        </div>
        {logsLoading ? (
          <LoadingSpinner />
        ) : !auditLogs || auditLogs.length === 0 ? (
          <p className="text-xs text-slate-500">No audit events recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 px-3">Resource</th>
                  <th className="py-2 px-3">IP</th>
                  <th className="py-2 pl-3 text-right">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="py-2 pr-3 font-mono text-cyan-300">{log.action}</td>
                    <td className="py-2 px-3 text-slate-300">{log.resource_type}</td>
                    <td className="py-2 px-3 font-mono text-slate-500">{log.ip_address ?? "—"}</td>
                    <td className="py-2 pl-3 text-right text-slate-400">
                      {formatDateTime(log.created_at)}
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
