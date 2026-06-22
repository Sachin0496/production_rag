// Typed client for the DocuMind backend. Every call surfaces the backend's
// `{ detail }` error message so the UI can show something meaningful.

import type {
  ChatResponse,
  ContentType,
  ImportantFilesResponse,
  IssueFilter,
  IssueTriageResponse,
  MaintenanceResponse,
  RepoDetail,
  RepoSummary,
  StyleResponse,
  TestsResponse,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Perform a fetch and raise the backend's error detail on failure. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail ?? JSON.stringify(body);
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  /** Queue a repository for ingestion. */
  ingest: (url: string) =>
    request<{ repo_id: string; status: string }>("/repos/ingest", {
      method: "POST",
      body: JSON.stringify({ url }),
    }),

  /** List all ingested repositories. */
  listRepos: () => request<RepoSummary[]>("/repos"),

  /** Fetch one repository's detail and status. */
  getRepo: (id: string) => request<RepoDetail>(`/repos/${id}`),

  /** Ask a grounded question about a repository. */
  chat: (repoId: string, question: string, conversationId?: string, contentTypes?: ContentType[]) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify({
        repo_id: repoId,
        question,
        conversation_id: conversationId,
        content_types: contentTypes,
      }),
    }),

  /** Triage open issues into a bucket. */
  issues: (id: string, filter: IssueFilter) =>
    request<IssueTriageResponse>(`/repos/${id}/issues?filter=${filter}`),

  /** Maintenance verdict + signals. */
  maintenance: (id: string) => request<MaintenanceResponse>(`/repos/${id}/maintenance`),

  /** Most important files to read first. */
  importantFiles: (id: string) => request<ImportantFilesResponse>(`/repos/${id}/important-files`),

  /** Detected coding style. */
  style: (id: string) => request<StyleResponse>(`/repos/${id}/style`),

  /** Discovered test commands. */
  tests: (id: string) => request<TestsResponse>(`/repos/${id}/tests`),
};
