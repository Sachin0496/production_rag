"use client";

import { useEffect, useState } from "react";

import { Card, ErrorBanner, Tag } from "@/components/ui";
import { api } from "@/lib/api";
import type {
  ImportantFilesResponse,
  MaintenanceResponse,
  StyleResponse,
  TestsResponse,
} from "@/lib/types";

/** Aggregated repository insights: maintenance, files, style, tests. */
export function InsightsPanel({ repoId }: { repoId: string }) {
  const [maintenance, setMaintenance] = useState<MaintenanceResponse>();
  const [files, setFiles] = useState<ImportantFilesResponse>();
  const [style, setStyle] = useState<StyleResponse>();
  const [tests, setTests] = useState<TestsResponse>();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Load each insight independently so one slow/failed call never blanks the
    // whole panel; surface an error banner only if every call fails.
    const calls = [
      api.maintenance(repoId).then(setMaintenance),
      api.importantFiles(repoId).then(setFiles),
      api.style(repoId).then(setStyle),
      api.tests(repoId).then(setTests),
    ];
    Promise.allSettled(calls).then((results) => {
      if (results.every((r) => r.status === "rejected")) {
        const reason = results[0] as PromiseRejectedResult;
        setError(reason.reason?.message ?? "Failed to load insights.");
      }
    });
  }, [repoId]);

  if (error) return <ErrorBanner message={error} />;

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card>
        <h3 className="mb-3 font-semibold">Maintenance</h3>
        {maintenance ? (
          <>
            <div className="flex items-center gap-3">
              <span className="text-lg font-medium capitalize">{maintenance.verdict}</span>
              <Tag>score {maintenance.score.toFixed(2)}</Tag>
            </div>
            <ul className="mt-3 list-inside list-disc text-sm text-[var(--color-muted)]">
              {maintenance.signals.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </>
        ) : (
          <Skeleton />
        )}
      </Card>

      <Card>
        <h3 className="mb-3 font-semibold">Coding style</h3>
        {style ? (
          <div className="space-y-2 text-sm">
            <Row label="Linters" values={style.linters} />
            <Row label="Formatters" values={style.formatters} />
            <Row label="Conventions" values={style.conventions} />
            <Row label="Config" values={style.config_files} />
          </div>
        ) : (
          <Skeleton />
        )}
      </Card>

      <Card>
        <h3 className="mb-3 font-semibold">Important files</h3>
        {files ? (
          <ul className="space-y-1.5 text-sm">
            {files.files.slice(0, 10).map((f) => (
              <li key={f.path} className="flex items-center justify-between gap-3">
                <span className="font-mono text-xs">{f.path}</span>
                <Tag>{f.importance_score.toFixed(2)}</Tag>
              </li>
            ))}
            {files.files.length === 0 && (
              <li className="text-[var(--color-muted)]">No standout files detected.</li>
            )}
          </ul>
        ) : (
          <Skeleton />
        )}
      </Card>

      <Card>
        <h3 className="mb-3 font-semibold">How to run tests</h3>
        {tests ? (
          tests.commands.length > 0 ? (
            <ul className="space-y-2 text-sm">
              {tests.commands.map((c) => (
                <li key={c.command}>
                  <code className="rounded bg-[var(--color-bg)] px-2 py-1 font-mono text-xs">
                    {c.command}
                  </code>
                  <span className="ml-2 text-xs text-[var(--color-muted)]">({c.evidence})</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-[var(--color-muted)]">{tests.notes.join(" ")}</p>
          )
        ) : (
          <Skeleton />
        )}
      </Card>
    </div>
  );
}

/** A label + chip-list row used inside the style card. */
function Row({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="flex items-start gap-2">
      <span className="w-24 shrink-0 text-[var(--color-muted)]">{label}</span>
      <div className="flex flex-wrap gap-1.5">
        {values.length ? values.map((v) => <Tag key={v}>{v}</Tag>) : <span className="text-[var(--color-muted)]">—</span>}
      </div>
    </div>
  );
}

/** A minimal loading placeholder. */
function Skeleton() {
  return <p className="text-sm text-[var(--color-muted)]">Loading…</p>;
}
