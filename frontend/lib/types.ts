// Mirrors the backend Pydantic response models (app/schemas/*).

export type ContentType =
  | "code"
  | "doc"
  | "config"
  | "issue"
  | "pr"
  | "commit_msg"
  | "release_note";

export type IssueFilter = "beginner" | "stale" | "meaningful";

export interface RepoSummary {
  repo_id: string;
  owner: string;
  name: string;
  url: string;
  status: string;
  primary_language: string | null;
  stars: number;
  num_files: number;
  num_chunks: number;
  ingested_at: string | null;
}

export interface RepoDetail extends RepoSummary {
  description: string | null;
  default_branch: string;
  license_name: string | null;
  open_issues_count: number;
  error_message: string | null;
  pushed_at: string | null;
}

export interface Citation {
  content_type: ContentType;
  file_path: string | null;
  start_line: number | null;
  end_line: number | null;
  number: number | null;
  url: string | null;
  snippet: string;
  score: number | null;
}

export interface ChatResponse {
  answer: string;
  sources: Citation[];
  conversation_id: string;
  grounded: boolean;
}

export interface TriagedIssue {
  number: number;
  title: string;
  url: string;
  labels: string[];
  comments_count: number;
  state: string;
  created_at: string | null;
  updated_at: string | null;
  age_days: number | null;
  score: number;
  reasons: string[];
}

export interface IssueTriageResponse {
  repo_id: string;
  filter: string;
  count: number;
  issues: TriagedIssue[];
}

export interface MaintenanceResponse {
  repo_id: string;
  verdict: string;
  score: number;
  signals: string[];
  days_since_last_commit: number | null;
  days_since_last_release: number | null;
  commits_last_90_days: number;
  open_issue_ratio: number | null;
  contributor_count: number;
}

export interface ImportantFile {
  path: string;
  language: string | null;
  importance_score: number;
  reasons: string[];
}

export interface ImportantFilesResponse {
  repo_id: string;
  files: ImportantFile[];
}

export interface StyleResponse {
  repo_id: string;
  formatters: string[];
  linters: string[];
  config_files: string[];
  conventions: string[];
}

export interface TestCommand {
  framework: string;
  command: string;
  evidence: string;
}

export interface TestsResponse {
  repo_id: string;
  commands: TestCommand[];
  notes: string[];
}
