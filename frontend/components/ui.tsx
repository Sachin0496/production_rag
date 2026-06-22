// Small presentational primitives shared across pages.

import type { ReactNode } from "react";

/** A bordered surface used to group related content. */
export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={`rounded-lg border border-[var(--color-border)] bg-[var(--color-panel)] p-5 ${className}`}
    >
      {children}
    </div>
  );
}

/** A colored pill reflecting an ingestion status. */
export function StatusBadge({ status }: { status: string }) {
  const tone: Record<string, string> = {
    ready: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    failed: "bg-red-500/15 text-red-300 border-red-500/30",
    queued: "bg-slate-500/15 text-slate-300 border-slate-500/30",
    cloning: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    indexing: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  };
  const cls = tone[status] ?? "bg-slate-500/15 text-slate-300 border-slate-500/30";
  return (
    <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {status}
    </span>
  );
}

/** A subtle tag for labels and chips. */
export function Tag({ children }: { children: ReactNode }) {
  return (
    <span className="rounded border border-[var(--color-border)] bg-[var(--color-accent-soft)] px-2 py-0.5 text-xs text-[var(--color-muted)]">
      {children}
    </span>
  );
}

/** A small inline error banner. */
export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="rounded-md border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
      {message}
    </div>
  );
}
