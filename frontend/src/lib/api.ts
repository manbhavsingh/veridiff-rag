export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "";

export interface IndexStats {
  documents: number;
  versions: number;
  chunks: number;
  deltas: number;
  logical_documents?: number;
  indexed_snapshots?: number;
  indexing_seconds?: number;
}

export interface HealthResponse {
  status: string;
  index_stats: IndexStats;
  llm_enabled: boolean;
  llm_provider: string;
  llm_model: string;
}

export interface DocVersion {
  version_label: string;
  valid_from: string;
}

export interface DocumentItem {
  doc_id: string;
  project: string;
  title: string;
  source_id: string;
  split: "development" | "held_out" | "user" | string;
  versions: DocVersion[];
}

export interface EvidenceCard {
  evidence_id: string;
  evidence_type: string;
  document_id: string;
  section_path: string | null;
  change_type: string;
  from_version_label: string;
  to_version_label: string;
  before_status: string;
  before_text: string | null;
  after_status: string;
  after_text: string | null;
  retrieval_channel?: string;
}

export interface QueryResponse {
  question: string;
  category: string;
  target_valid_time: string;
  retrieval_ms: number;
  llm_ms: number | null;
  llm_status: string;
  llm_model: string | null;
  answer: {
    change: string | null;
    before: string | null;
    after: string | null;
    effective_version: string | null;
    evidence_ids: string[];
  } | null;
  validation: { valid: boolean; status: string } | null;
  evidence: EvidenceCard[];
}

export interface CompareHit {
  rank: number;
  evidence_type: "chunk" | "delta";
  change_type: string;
  document_id: string;
  section_path: string | null;
  from_version: string | null;
  to_version: string;
  snippet: string;
  old_snippet: string | null;
}

export interface CompareResponse {
  question: string;
  category: string;
  naive: {
    label: string;
    queried_time: string;
    versions_returned: string[];
    hits: CompareHit[];
  };
  veridiff: {
    label: string;
    queried_time: string;
    versions_returned: string[];
    hits: CompareHit[];
  };
  version_divergence: boolean;
  delta_hits_in_veridiff: number;
}

export interface DiffRow {
  delta_id?: string;
  section_path: string | null;
  change_type: string;
  old_text: string | null;
  new_text: string | null;
  effective_at?: string;
  from_version?: string;
  to_version?: string;
  old_start?: number;
  old_end?: number;
  new_start?: number;
  new_end?: number;
}

export interface BenchmarkAblationItem {
  id: string;
  label: string;
  split: string;
  token_f1: number;
  json_valid: number;
  strict_valid: number;
  ver_acc: number;
  n: number;
  latency_s: number;
  note: string;
}

export interface BenchmarkResponse {
  hardware: string;
  model: string;
  ablation: BenchmarkAblationItem[];
  dev_vs_held_out: {
    dev: Record<string, unknown>;
    held_out: Record<string, unknown>;
  };
  held_out_questions: {
    query_id: string;
    category: string;
    f1: number;
    pred_ver: string;
    gold_ver: string;
    verdict: string;
  }[];
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  const isJson = (res.headers.get("content-type") || "").includes("application/json");
  const data = isJson ? await res.json().catch(() => null) : null;
  if (!res.ok) {
    throw new Error(data?.detail || `The VeriDiff API returned HTTP ${res.status}. Please try again shortly.`);
  }
  if (!isJson || data === null) {
    throw new Error("The VeriDiff API is unreachable or returned an unexpected response.");
  }
  return data as T;
}

export const api = {
  health: () => fetchJson<HealthResponse>("/api/health"),
  documents: () => fetchJson<{ documents: DocumentItem[] }>("/api/documents"),
  diffs: (docId: string, limit = 40) =>
    fetchJson<{ doc_id: string; project: string; count: number; deltas: DiffRow[] }>(
      `/api/diff?doc_id=${encodeURIComponent(docId)}&limit=${limit}`
    ),
  query: (body: {
    question: string;
    category: string;
    doc_id?: string | null;
    as_of?: string | null;
    use_llm?: boolean;
  }) => fetchJson<QueryResponse>("/api/query", { method: "POST", body: JSON.stringify(body) }),
  compare: (body: {
    question: string;
    category: string;
    doc_id?: string | null;
    as_of?: string | null;
    top_k?: number;
  }) => fetchJson<CompareResponse>("/api/compare", { method: "POST", body: JSON.stringify(body) }),
  sandbox: (old_text: string, new_text: string) =>
    fetchJson<{ count: number; deltas: DiffRow[] }>("/api/diff/sandbox", {
      method: "POST",
      body: JSON.stringify({ old_text, new_text }),
    }),
  ingest: (body: {
    doc_id: string;
    title?: string;
    project?: string;
    version_label: string;
    valid_from?: string | null;
    content: string;
    source_id?: string;
  }) =>
    fetchJson<{
      external_doc_id: string;
      version_label: string;
      version_seq: number;
      changed: boolean;
      delta_count: number;
      valid_from: string;
      index_stats: IndexStats;
    }>("/api/documents", { method: "POST", body: JSON.stringify(body) }),
  benchmarks: () => fetchJson<BenchmarkResponse>("/api/benchmarks"),
};
