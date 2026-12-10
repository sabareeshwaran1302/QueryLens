import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Code2,
  Database,
  FileText,
  GitCompare,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  SearchCode,
  Settings,
  X,
} from "lucide-react";
import { clsx } from "clsx";

import { useAuth } from "@/context/AuthContext";

const navSections = [
  {
    label: "MONITORING",
    items: [
      { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { to: "/queries", label: "Query Performance", icon: SearchCode },
      { to: "/activity", label: "Database Activity", icon: Activity },
      { to: "/indexes", label: "Index Analysis", icon: Layers },
      { to: "/analytics", label: "Historical Trends", icon: BarChart3 },
    ],
  },
  {
    label: "ANALYSIS",
    items: [
      { to: "/analyzer", label: "SQL Analyzer", icon: Code2 },
      { to: "/compare", label: "Query Comparison", icon: GitCompare },
    ],
  },
  {
    label: "MANAGEMENT",
    items: [
      { to: "/connections", label: "Connections", icon: Database },
      { to: "/alerts", label: "Alerts", icon: Bell },
      { to: "/reports", label: "Reports", icon: FileText },
    ],
  },
  {
    label: "SETTINGS",
    items: [{ to: "/settings", label: "Workspace & Security", icon: Settings }],
  },
];

export function AppShell() {
  const navigate = useNavigate();
  const {
    user,
    workspaces,
    activeWorkspaceId,
    setActiveWorkspaceId,
    connections,
    activeConnectionId,
    setActiveConnectionId,
    logout,
  } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeConnection = connections.find((c) => c.id === activeConnectionId);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-slate-800/80 bg-surface-900">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/30">
            <Database className="h-4 w-4" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-wide text-slate-100">QUERYLENS</div>
            <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
              PG Observability
            </div>
          </div>
        </div>
        <button
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-slate-400 hover:bg-slate-800 lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="border-b border-slate-800/80 px-3 py-3">
        <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Workspace
        </label>
        <select
          value={activeWorkspaceId ?? ""}
          onChange={(e) => setActiveWorkspaceId(e.target.value)}
          className="w-full rounded-lg border border-slate-800 bg-surface-950 px-2.5 py-1.5 text-xs text-slate-200 focus:border-cyan-500 focus:outline-none"
        >
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>
              {ws.name} ({ws.role})
            </option>
          ))}
        </select>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navSections.map((section) => (
          <div key={section.label}>
            <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {section.label}
            </div>
            <div className="space-y-0.5">
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      clsx(
                        "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors",
                        isActive
                          ? "bg-cyan-500/10 text-cyan-300 ring-1 ring-cyan-500/20"
                          : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-slate-800/80 p-3">
        <div className="flex items-center justify-between gap-2 rounded-lg bg-surface-950/70 px-2.5 py-2">
          <div className="min-w-0">
            <div className="truncate text-xs font-medium text-slate-200">
              {user?.full_name}
            </div>
            <div className="truncate text-[11px] text-slate-500">{user?.email}</div>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-surface-950 text-slate-100">
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div
            className="flex-1 bg-black/60"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-800/80 bg-surface-900/70 px-4 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-slate-400">Database:</span>
              <select
                value={activeConnectionId ?? ""}
                onChange={(e) => setActiveConnectionId(e.target.value || null)}
                className="rounded-lg border border-slate-800 bg-surface-950 px-3 py-1.5 text-xs font-medium text-slate-100 focus:border-cyan-500 focus:outline-none"
              >
                {connections.length === 0 ? (
                  <option value="">No database connected</option>
                ) : (
                  connections.map((conn) => (
                    <option key={conn.id} value={conn.id}>
                      {conn.name} ({conn.host}:{conn.port}/{conn.database_name})
                    </option>
                  ))
                )}
              </select>

              {activeConnection && (
                <span
                  className={clsx(
                    "hidden items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium sm:inline-flex",
                    activeConnection.status === "connected"
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : activeConnection.status === "error"
                      ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      : "border-slate-700 bg-slate-800 text-slate-300"
                  )}
                >
                  <span
                    className={clsx(
                      "h-1.5 w-1.5 rounded-full",
                      activeConnection.status === "connected"
                        ? "bg-emerald-400"
                        : activeConnection.status === "error"
                        ? "bg-rose-400"
                        : "bg-slate-400"
                    )}
                  />
                  {activeConnection.status}
                </span>
              )}
            </div>
          </div>

          <button
            onClick={() => navigate("/connections")}
            className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-1.5 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/20"
          >
            + Connect Database
          </button>
        </header>

        <main className="flex-1 overflow-y-auto p-5 lg:p-6">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
