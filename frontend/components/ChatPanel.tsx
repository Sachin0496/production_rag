"use client";

import { useState } from "react";

import { CitationCard } from "@/components/CitationCard";
import { ErrorBanner } from "@/components/ui";
import { api } from "@/lib/api";
import type { Citation } from "@/lib/types";

interface Turn {
  role: "user" | "assistant";
  content: string;
  sources?: Citation[];
  grounded?: boolean;
}

const SUGGESTIONS = [
  "Explain this project for a beginner.",
  "Where is the main entry point and how does it start?",
  "Show the architecture and data flow.",
];

/** Conversational, grounded Q&A over a single repository. */
export function ChatPanel({ repoId }: { repoId: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function ask(question: string) {
    if (!question.trim() || loading) return;
    setError(null);
    setInput("");
    setTurns((t) => [...t, { role: "user", content: question }]);
    setLoading(true);
    try {
      const res = await api.chat(repoId, question, conversationId);
      setConversationId(res.conversation_id);
      setTurns((t) => [
        ...t,
        { role: "assistant", content: res.answer, sources: res.sources, grounded: res.grounded },
      ]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      {turns.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => ask(s)}
              className="rounded-full border border-[var(--color-border)] px-3 py-1.5 text-xs text-[var(--color-muted)] hover:border-[var(--color-accent)]"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="space-y-4">
        {turns.map((turn, i) => (
          <div key={i}>
            {turn.role === "user" ? (
              <div className="ml-auto max-w-[80%] rounded-lg bg-[var(--color-accent-soft)] px-4 py-2.5 text-sm">
                {turn.content}
              </div>
            ) : (
              <div className="max-w-[90%] space-y-3">
                <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-panel)] px-4 py-3 text-sm whitespace-pre-wrap">
                  {turn.content}
                  {turn.grounded === false && (
                    <span className="mt-2 block text-xs text-amber-300">
                      No grounded context was found for this question.
                    </span>
                  )}
                </div>
                {turn.sources && turn.sources.length > 0 && (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {turn.sources.map((c, idx) => (
                      <CitationCard key={idx} citation={c} index={idx + 1} />
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
        {loading && <p className="text-sm text-[var(--color-muted)]">Thinking…</p>}
      </div>

      {error && <ErrorBanner message={error} />}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
        className="flex gap-3"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about this repository…"
          className="flex-1 rounded-md border border-[var(--color-border)] bg-[var(--color-bg)] px-4 py-2.5 text-sm outline-none focus:border-[var(--color-accent)]"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-md bg-[var(--color-accent)] px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </div>
  );
}
