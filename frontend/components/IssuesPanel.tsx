"use client";

import { useCallback, useEffect, useState } from "react";

import { Card, ErrorBanner, Tag } from "@/components/ui";
import { api } from "@/lib/api";
import type { IssueFilter, TriagedIssue } from "@/lib/types";

const FILTERS: { key: IssueFilter; label: string; hint: string }[] = [
  { key: "beginner", label: "Beginner-friendly", hint: "Good first issues to pick up" },
  { key: "stale", label: "Stale but solvable", hint: "Quiet, actionable, still open" },
  { key: "meaningful", label: "Meaningful PR", hint: "High-impact, tractable work" },
];

/** Triages a repository's open issues into actionable buckets. */
export function IssuesPanel({ repoId }: { repoId: string }) {
  const [active, setActive] = useState<IssueFilter>("beginner");
  const [issues, setIssues] = useState<TriagedIssue[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (filter: IssueFilter) => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.issues(repoId, filter);
        setIssues(res.issues);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    },
    [repoId],
  );

  useEffect(() => {
    load(active);
  }, [active, load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setActive(f.key)}
            title={f.hint}
            className={`rounded-md border px-3 py-1.5 text-sm ${
              active === f.key
                ? "border-[var(--color-accent)] text-white"
                : "border-[var(--color-border)] text-[var(--color-muted)]"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {error && <ErrorBanner message={error} />}
      {loading ? (
        <p className="text-sm text-[var(--color-muted)]">Loading issues…</p>
      ) : issues.length === 0 ? (
        <Card>
          <p className="text-sm text-[var(--color-muted)]">No issues matched this bucket.</p>
        </Card>
      ) : (
        <div className="space-y-3">
          {issues.map((issue) => (
            <Card key={issue.number}>
              <div className="flex items-start justify-between gap-4">
                <a
                  href={issue.url}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium hover:text-[var(--color-accent)]"
                >
                  #{issue.number} {issue.title}
                </a>
                <span className="shrink-0 rounded bg-[var(--color-accent-soft)] px-2 py-0.5 text-xs text-[var(--color-accent)]">
                  score {issue.score.toFixed(2)}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {issue.labels.map((l) => (
                  <Tag key={l}>{l}</Tag>
                ))}
                {issue.age_days != null && <Tag>{issue.age_days}d old</Tag>}
                <Tag>{issue.comments_count} comments</Tag>
              </div>
              <ul className="mt-3 list-inside list-disc text-xs text-[var(--color-muted)]">
                {issue.reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
