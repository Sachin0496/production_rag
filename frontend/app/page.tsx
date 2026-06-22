"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Card, ErrorBanner, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import type { RepoSummary } from "@/lib/types";

const PROCESSING = new Set(["queued", "cloning", "indexing"]);

/** Dashboard: ingest a repository and watch the list of ingested repos. */
export default function DashboardPage() {
  const [url, setUrl] = useState("");
  const [repos, setRepos] = useState<RepoSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setRepos(await api.listRepos());
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  // Poll while any repository is still being processed.
  useEffect(() => {
    refresh();
    const id = setInterval(() => {
      if (repos.some((r) => PROCESSING.has(r.status))) refresh();
    }, 3000);
    return () => clearInterval(id);
  }, [refresh, repos]);

  async function onIngest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.ingest(url.trim());
      setUrl("");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-2xl font-semibold">Ingest a repository</h1>
        <p className="mt-1 text-sm text-[var(--color-muted)]">
          Paste a GitHub URL. DocuMind clones it, indexes the code, docs, issues, PRs and
          releases, then lets you ask grounded questions and run repository insights.
        </p>
        <form onSubmit={onIngest} className="mt-4 flex gap-3">
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://github.com/owner/repo"
            className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg)] px-4 py-2.5 text-sm outline-none focus:border-[var(--color-accent)]"
          />
          <button
            type="submit"
            disabled={submitting || !url.trim()}
            className="rounded-md bg-[var(--color-accent)] px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50"
          >
            {submitting ? "Queuing…" : "Ingest"}
          </button>
        </form>
        {error && <div className="mt-3"><ErrorBanner message={error} /></div>}
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold">Repositories</h2>
        {repos.length === 0 ? (
          <Card>
            <p className="text-sm text-[var(--color-muted)]">No repositories yet. Ingest one above.</p>
          </Card>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {repos.map((repo) => (
              <RepoCard key={repo.repo_id} repo={repo} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

/** A single repository row in the dashboard grid. */
function RepoCard({ repo }: { repo: RepoSummary }) {
  const ready = repo.status === "ready";
  const inner = (
    <Card className={ready ? "transition hover:border-[var(--color-accent)]" : "opacity-90"}>
      <div className="flex items-center justify-between">
        <span className="font-medium">
          {repo.owner}/{repo.name}
        </span>
        <StatusBadge status={repo.status} />
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-xs text-[var(--color-muted)]">
        {repo.primary_language && <span>{repo.primary_language}</span>}
        <span>★ {repo.stars}</span>
        <span>{repo.num_files} files</span>
        <span>{repo.num_chunks} chunks</span>
      </div>
    </Card>
  );
  return ready ? <Link href={`/repos/${repo.repo_id}`}>{inner}</Link> : inner;
}
