import type { Citation } from "@/lib/types";

/** Renders one source behind an answer as a compact, linkable card. */
export function CitationCard({ citation, index }: { citation: Citation; index: number }) {
  const location =
    citation.file_path != null
      ? `${citation.file_path}${
          citation.start_line ? `:${citation.start_line}-${citation.end_line}` : ""
        }`
      : citation.number != null
        ? `#${citation.number}`
        : citation.content_type;

  return (
    <div className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg)] p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[var(--color-accent)]">
          [{index}] {location}
        </span>
        <span className="rounded bg-[var(--color-accent-soft)] px-1.5 py-0.5 text-[var(--color-muted)]">
          {citation.content_type}
        </span>
      </div>
      <p className="mt-2 line-clamp-3 whitespace-pre-wrap font-mono text-[var(--color-muted)]">
        {citation.snippet}
      </p>
      {citation.url && (
        <a
          href={citation.url}
          target="_blank"
          rel="noreferrer"
          className="mt-2 inline-block text-[var(--color-accent)] hover:underline"
        >
          Open on GitHub →
        </a>
      )}
    </div>
  );
}
