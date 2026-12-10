import React from "react";
import { clsx } from "clsx";
import { AlertTriangle, Database, Info } from "lucide-react";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={clsx(
        "rounded-xl border border-slate-800/90 bg-surface-900/90 shadow-sm",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Badge({
  variant = "default",
  children,
  className,
}: {
  variant?: "default" | "success" | "warning" | "danger" | "info";
  children: React.ReactNode;
  className?: string;
}) {
  const palette: Record<string, string> = {
    default: "bg-slate-800 text-slate-300 border-slate-700",
    success: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
    warning: "bg-amber-500/10 text-amber-300 border-amber-500/30",
    danger: "bg-rose-500/10 text-rose-300 border-rose-500/30",
    info: "bg-cyan-500/10 text-cyan-300 border-cyan-500/30",
  };
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
        palette[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md";
}) {
  const variants: Record<string, string> = {
    primary:
      "bg-cyan-500 text-slate-950 font-semibold hover:bg-cyan-400 disabled:opacity-50",
    secondary:
      "bg-slate-800 text-slate-200 border border-slate-700 hover:bg-slate-700/80 disabled:opacity-50",
    danger:
      "bg-rose-600/90 text-white hover:bg-rose-500 disabled:opacity-50",
    ghost: "text-slate-300 hover:bg-slate-800/70 disabled:opacity-50",
  };
  const sizes: Record<string, string> = {
    sm: "px-2.5 py-1.5 text-xs",
    md: "px-3.5 py-2 text-sm",
  };
  return (
    <button
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-cyan-500/50",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="flex flex-col items-center justify-center p-12 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-slate-800 bg-surface-850 text-cyan-400">
        <Database className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-slate-100">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-slate-400">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </Card>
  );
}

export function FeatureNotice({
  title,
  reason,
  setupHint,
  tone = "warning",
}: {
  title: string;
  reason?: string | null;
  setupHint?: string | null;
  tone?: "warning" | "info";
}) {
  const isWarn = tone === "warning";
  return (
    <div
      className={clsx(
        "rounded-xl border p-4 text-sm",
        isWarn
          ? "border-amber-500/30 bg-amber-500/5 text-amber-200"
          : "border-cyan-500/30 bg-cyan-500/5 text-cyan-100"
      )}
    >
      <div className="flex items-start gap-3">
        {isWarn ? (
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
        ) : (
          <Info className="mt-0.5 h-5 w-5 shrink-0 text-cyan-400" />
        )}
        <div className="space-y-1">
          <p className="font-semibold">{title}</p>
          {reason && <p className="text-xs opacity-90">{reason}</p>}
          {setupHint && (
            <p className="mt-1 rounded bg-slate-950/60 px-2.5 py-1.5 font-mono text-xs text-slate-300">
              {setupHint}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export function LoadingSpinner({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-12 text-sm text-slate-400">
      <div className="h-5 w-5 animate-spin rounded-full border-2 border-slate-700 border-t-cyan-400" />
      <span>{label}</span>
    </div>
  );
}
