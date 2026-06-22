"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { ChatPanel } from "@/components/ChatPanel";
import { InsightsPanel } from "@/components/InsightsPanel";
import { IssuesPanel } from "@/components/IssuesPanel";
import { ErrorBanner, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import type { RepoDetail } from "@/lib/types";

type Tab = "chat" | "issues" | "insights";
const TABS: { key: Tab; label: string }[] = [
  { key: "chat", label: "Chat" },
  { key: "issues", label: "Issues" },
  { key: "insights", label: "Insights" },
];

/** Repository workspace: header + Chat / Issues / Insights tabs. */
export default function RepoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [repo, setRepo] = useState<RepoDetail | null>(null);
  const [tab, setTab] = useState<Tab>("chat");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getRepo(id).then(setRepo).catch((e) => setError((e as Error).message));
  }, [id]);

  if (error) return <ErrorBanner message={error} />;
  if (!repo) return <p className="text-sm text-[var(--color-muted)]">Loading repository…</p>;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/" className="text-sm text-[var(--color-muted)] hover:text-white">
          ← All repositories
        </Link>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold">
            {repo.owner}/{repo.name}
          </h1>
          <StatusBadge status={repo.status} />
          {repo.primary_language && (
            <span className="text-sm text-[var(--color-muted)]">{repo.primary_language}</span>
          )}
          <span className="text-sm text-[var(--color-muted)]">★ {repo.stars}</span>
        </div>
        {repo.description && (
          <p className="mt-1 text-sm text-[var(--color-muted)]">{repo.description}</p>
        )}
      </div>

      <div className="flex gap-1 border-b border-[var(--color-border)]">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm ${
              tab === t.key
                ? "border-[var(--color-accent)] text-white"
                : "border-transparent text-[var(--color-muted)] hover:text-white"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "chat" && <ChatPanel repoId={repo.repo_id} />}
      {tab === "issues" && <IssuesPanel repoId={repo.repo_id} />}
      {tab === "insights" && <InsightsPanel repoId={repo.repo_id} />}
    </div>
  );
}
