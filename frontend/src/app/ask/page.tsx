"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  Copy,
  Download,
  GitCompareArrows,
  Loader2,
  Send,
  Sparkles,
  AlertTriangle,
} from "lucide-react";
import { api, type CompareResponse, type DocumentItem, type QueryResponse } from "@/lib/api";

const SAMPLES = [
  { label: "Django 5.2 · current", q: "In Django 5.2, what does the URL dispatcher documentation say about overriding existing converters with register_converter()?", cat: "current", doc: "django_url_dispatch", asof: "2025-04-02T12:56:34Z" },
  { label: "Django 4.2 · historical", q: "In Django 4.2, how does the URL dispatcher documentation say to register a custom path converter?", cat: "historical", doc: "django_url_dispatch", asof: "2023-04-03T08:24:35Z" },
  { label: "Django 5.0→5.2 · change", q: "What deprecation concerning custom URL converters appears by Django 5.2 compared with 5.0?", cat: "implicit_change", doc: "django_url_dispatch", asof: "2025-04-02T12:56:34Z" },
  { label: "Flask 3.0→3.1 · change", q: "How did the quickstart template-context keyword change between Flask 3.0.0 and 3.1.0?", cat: "implicit_change", doc: "flask_quickstart_templates", asof: "2024-11-13T18:29:05Z" },
  { label: "Celery 5.2→5.3 · held-out", q: "What new exception-based autoretry control was documented in Celery 5.3.0 compared with 5.2.0?", cat: "implicit_change", doc: "celery_task_retry_options", asof: "2023-06-06T06:02:33Z" },
  { label: "NumPy 1.26→2.0 · held-out", q: "What statement about row_stack was removed from the NumPy quickstart by version 2.0.0?", cat: "implicit_change", doc: "numpy_quickstart_arrays", asof: "2024-06-15T18:09:52Z" },
];

interface HistoryItem {
  id: number;
  question: string;
  category: string;
  docId: string;
  result: QueryResponse;
}

export default function AskPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [question, setQuestion] = useState("");
  const [category, setCategory] = useState("current");
  const [docId, setDocId] = useState("");
  const [asOf, setAsOf] = useState("");
  const [useLlm, setUseLlm] = useState(true);
  const [compareMode, setCompareMode] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [cmpResult, setCmpResult] = useState<CompareResponse | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [highlighted, setHighlighted] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.documents().then((r) => setDocs(r.documents || [])).catch(() => {});
    if (typeof window !== "undefined") {
      const p = new URLSearchParams(window.location.search);
      if (p.get("compare") === "1") setCompareMode(true);
      if (p.get("doc")) setDocId(p.get("doc") || "");
      if (p.get("q")) setQuestion(p.get("q") || "");
    }
  }, []);

  async function runQuery(override?: { q: string; cat: string; doc: string; asof: string }) {
    const q = (override?.q ?? question).trim();
    const cat = override?.cat ?? category;
    const d = override?.doc ?? docId;
    const t = (override?.asof ?? asOf).trim();
    if (q.length < 3) return;

    if (override) {
      setQuestion(q);
      setCategory(cat);
      setDocId(d);
      setAsOf(t);
    }

    setLoading(true);
    setError(null);
    try {
      const [qr, cr] = await Promise.all([
        api.query({ question: q, category: cat, doc_id: d || null, as_of: t || null, use_llm: useLlm }),
        compareMode ? api.compare({ question: q, category: cat, doc_id: d || null, as_of: t || null, top_k: 3 }) : Promise.resolve(null),
      ]);
      setResult(qr);
      setCmpResult(cr);
      setHistory((prev) => [{ id: Date.now(), question: q, category: cat, docId: d, result: qr }, ...prev.slice(0, 9)]);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Query failed");
    } finally {
      setLoading(false);
    }
  }

  function highlightEv(eid: string) {
    setHighlighted(eid);
    const el = document.getElementById(`ev-${eid}`);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => setHighlighted((cur) => (cur === eid ? null : cur)), 1800);
  }

  function copyJson() {
    if (!result?.answer) return;
    navigator.clipboard?.writeText(JSON.stringify(result.answer, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1400);
  }

  function exportReport() {
    if (!result) return;
    const md = [
      `# VeriDiff-RAG Verification Report`,
      `**Question:** ${result.question}`,
      `**Category:** ${result.category}`,
      `**As-of Valid Time:** ${result.target_valid_time}`,
      `**LLM:** ${result.llm_model ?? "none"} (${result.llm_status})`,
      `**Latency:** ${result.retrieval_ms}ms retrieval · ${result.llm_ms ?? "—"}ms LLM`,
      ``,
      `## Structured Answer`,
      "```json",
      JSON.stringify(result.answer, null, 2),
      "```",
      ``,
      `## Evidence (${result.evidence.length})`,
      ...result.evidence.map(
        (ev) => `### ${ev.evidence_id} · ${ev.change_type} · ${ev.document_id} (${ev.from_version_label} → ${ev.to_version_label})\n- Section: \`${ev.section_path ?? ""}\`\n- Before: ${ev.before_status}\n- After: ${ev.after_status}`
      ),
    ].join("\n");
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "veridiff_report.md";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Ask &amp; Verify Workbench</h1>
          <p className="text-sm text-[var(--muted)]">
            Run bitemporal FTS5 retrieval, inspect strict citations, or compare side-by-side against Naive RAG.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setCompareMode((v) => !v)}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold border transition ${
            compareMode
              ? "border-violet-400/50 bg-violet-500/15 text-violet-200"
              : "border-[var(--border)] bg-[var(--surface)] text-[var(--muted)] hover:text-white"
          }`}
        >
          <GitCompareArrows className="w-3.5 h-3.5" />
          Naive vs. VeriDiff Compare: {compareMode ? "ON" : "OFF"}
        </button>
      </div>

      {/* Split Pane */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        {/* Left: Composer + Session History */}
        <div className="lg:col-span-5 space-y-4">
          <div className="card p-5 space-y-4">
            <div className="flex flex-wrap gap-1.5">
              {SAMPLES.map((s) => (
                <button
                  key={s.label}
                  type="button"
                  onClick={() => runQuery(s)}
                  className="text-[11px] px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] text-[var(--text-2)] hover:border-sky-400/50 hover:text-sky-300 transition"
                >
                  {s.label}
                </button>
              ))}
            </div>

            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Question</label>
              <textarea
                rows={3}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    runQuery();
                  }
                }}
                placeholder="Ask about a current, historical, or changed behavior across versions…"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-white placeholder-[var(--faint)] focus:outline-none focus:border-sky-400"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-2.5 py-2 text-xs text-white focus:outline-none focus:border-sky-400"
                >
                  <option value="current">current</option>
                  <option value="historical">historical</option>
                  <option value="implicit_change">implicit_change</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Document</label>
                <select
                  value={docId}
                  onChange={(e) => setDocId(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-2.5 py-2 text-xs text-white focus:outline-none focus:border-sky-400"
                >
                  <option value="">All {docs.length || 6} repos</option>
                  {docs.map((d) => (
                    <option key={d.doc_id} value={d.doc_id}>
                      {d.project} ({d.split})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">As-of Valid Time (ISO-8601, optional)</label>
              <input
                type="text"
                value={asOf}
                onChange={(e) => setAsOf(e.target.value)}
                placeholder="e.g. 2023-04-03T08:24:35Z"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs mono text-white placeholder-[var(--faint)] focus:outline-none focus:border-sky-400"
              />
            </div>

            <div className="flex items-center justify-between pt-1">
              <label className="inline-flex items-center gap-2 text-xs text-[var(--muted)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => setUseLlm(e.target.checked)}
                  className="accent-emerald-500"
                />
                Use Gemini structured answer
              </label>

              <button
                type="button"
                disabled={loading || question.trim().length < 3}
                onClick={() => runQuery()}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-white text-black text-xs font-semibold hover:bg-slate-200 disabled:opacity-50 transition"
              >
                {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                {loading ? "Verifying…" : "Verify"}
              </button>
            </div>
          </div>

          {/* Session History */}
          {history.length > 0 && (
            <div className="card p-4 space-y-2.5">
              <div className="text-[11px] mono uppercase text-[var(--muted)] flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                Session History ({history.length})
              </div>
              <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                {history.map((h) => (
                  <button
                    key={h.id}
                    type="button"
                    onClick={() => {
                      setResult(h.result);
                      setQuestion(h.question);
                      setCategory(h.category);
                      setDocId(h.docId);
                    }}
                    className="w-full text-left p-2.5 rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] hover:border-sky-400/40 transition"
                  >
                    <div className="text-xs text-white line-clamp-1">{h.question}</div>
                    <div className="text-[10px] mono text-[var(--muted)] mt-0.5">
                      {h.category} · {h.result.answer?.effective_version ?? "—"} · {h.result.retrieval_ms}ms
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: Structured Answer + Compare + Evidence Inspector */}
        <div className="lg:col-span-7 space-y-4">
          {error && (
            <div className="card p-4 border-rose-500/40 bg-rose-500/10 text-rose-200 text-sm">
              Error: {error}
            </div>
          )}

          {!result && !loading && (
            <div className="card p-10 text-center space-y-2">
              <Sparkles className="w-8 h-8 mx-auto text-sky-400/70" />
              <div className="text-sm font-semibold text-white">Ready to verify a claim</div>
              <p className="text-xs text-[var(--muted)] max-w-sm mx-auto">
                Click any sample chip on the left or type a question to inspect bitemporal retrieval, provenance, and strict JSON validation.
              </p>
            </div>
          )}

          {loading && (
            <div className="card p-8 flex items-center gap-3 text-sm text-[var(--muted)]">
              <Loader2 className="w-4 h-4 animate-spin text-sky-400" />
              Running bitemporal FTS5 lookup{compareMode ? ", Naive baseline compare," : ""} and Gemini verification…
            </div>
          )}

          {result && !loading && (
            <>
              {/* Pipeline Trace Waterfall */}
              <div className="card p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] mono uppercase text-[var(--muted)]">Pipeline Trace</span>
                  <span className="text-[11px] mono text-[var(--muted)]">
                    as of {result.target_valid_time}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px] mono">
                  <div className="rounded-lg bg-[var(--bg-elevated)] border border-[var(--border)] p-2">
                    <div className="text-[var(--muted)]">FTS5 + Verify</div>
                    <div className="text-emerald-300 font-semibold">{result.retrieval_ms} ms</div>
                  </div>
                  <div className="rounded-lg bg-[var(--bg-elevated)] border border-[var(--border)] p-2">
                    <div className="text-[var(--muted)]">Gemini LLM</div>
                    <div className="text-sky-300 font-semibold">{result.llm_ms ?? "—"} ms</div>
                  </div>
                  <div className="rounded-lg bg-[var(--bg-elevated)] border border-[var(--border)] p-2">
                    <div className="text-[var(--muted)]">Schema Check</div>
                    <div className={result.validation?.valid ? "text-emerald-300 font-semibold" : "text-amber-300 font-semibold"}>
                      {result.validation?.valid ? "STRICT PASS" : result.llm_status}
                    </div>
                  </div>
                </div>
              </div>

              {/* Structured Answer */}
              {result.answer && (
                <div className="card p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {result.validation?.valid ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      ) : (
                        <AlertTriangle className="w-4 h-4 text-amber-400" />
                      )}
                      <span className="font-semibold text-sm text-white">Structured Grounded Answer</span>
                      <span className="text-[11px] mono text-[var(--muted)]">{result.llm_model}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={copyJson}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--surface-2)] text-[11px] text-[var(--text-2)] hover:text-white"
                      >
                        <Copy className="w-3 h-3" /> {copied ? "Copied" : "Copy JSON"}
                      </button>
                      <button
                        type="button"
                        onClick={exportReport}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--surface-2)] text-[11px] text-[var(--text-2)] hover:text-white"
                      >
                        <Download className="w-3 h-3" /> Export MD
                      </button>
                    </div>
                  </div>

                  <div className="rounded-lg border border-[var(--border)] divide-y divide-[var(--border)] overflow-hidden">
                    {(["change", "before", "after", "effective_version"] as const).map((k) => {
                      const val = result.answer?.[k];
                      return (
                        <div key={k} className="grid sm:grid-cols-4 gap-2 px-3.5 py-2.5 bg-[var(--bg-elevated)] text-sm">
                          <div className="mono text-xs text-[var(--muted)]">{k}</div>
                          <div className={`sm:col-span-3 ${k === "effective_version" ? "mono text-sky-300 font-semibold" : "text-white"}`}>
                            {val === null || val === undefined || val === "" ? (
                              <span className="mono text-xs italic text-[var(--faint)]">null</span>
                            ) : (
                              val
                            )}
                          </div>
                        </div>
                      );
                    })}
                    <div className="grid sm:grid-cols-4 gap-2 px-3.5 py-2.5 bg-[var(--bg-elevated)] text-sm">
                      <div className="mono text-xs text-[var(--muted)]">evidence_ids</div>
                      <div className="sm:col-span-3 flex flex-wrap gap-1.5">
                        {(result.answer.evidence_ids || []).map((id) => (
                          <button
                            key={id}
                            type="button"
                            onClick={() => highlightEv(id)}
                            className="mono text-[11px] px-2 py-0.5 rounded border border-emerald-500/35 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25 transition"
                          >
                            {id} ↓
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Naive vs VeriDiff Side-by-Side Comparison */}
              {cmpResult && (
                <div className="card p-5 space-y-3 border-violet-500/30">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-white">Naive RAG vs. VeriDiff-RAG Retrieval</span>
                    {cmpResult.version_divergence ? (
                      <span className="text-[11px] mono px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-300">
                        Version divergence detected
                      </span>
                    ) : (
                      <span className="text-[11px] mono px-2 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-300">
                        {cmpResult.delta_hits_in_veridiff} delta hit(s) surfaced
                      </span>
                    )}
                  </div>
                  <div className="grid md:grid-cols-2 gap-3">
                    <div className="rounded-lg border border-rose-500/25 bg-rose-500/5 p-3 space-y-2">
                      <div className="text-[11px] mono font-semibold text-rose-300">{cmpResult.naive.label}</div>
                      <div className="text-[10px] mono text-[var(--muted)]">
                        versions: {cmpResult.naive.versions_returned.join(", ") || "none"}
                      </div>
                      {cmpResult.naive.hits.map((h) => (
                        <div key={h.rank} className="rounded bg-[var(--bg)]/80 border border-[var(--border)] p-2 text-[11px] space-y-1">
                          <div className="mono text-[var(--muted)]">
                            #{h.rank} · {h.to_version} · {h.evidence_type}
                          </div>
                          <div className="text-[var(--text-2)] line-clamp-3">{h.snippet}</div>
                        </div>
                      ))}
                    </div>
                    <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-3 space-y-2">
                      <div className="text-[11px] mono font-semibold text-emerald-300">{cmpResult.veridiff.label}</div>
                      <div className="text-[10px] mono text-[var(--muted)]">
                        versions: {cmpResult.veridiff.versions_returned.join(", ") || "none"}
                      </div>
                      {cmpResult.veridiff.hits.map((h) => (
                        <div key={h.rank} className="rounded bg-[var(--bg)]/80 border border-[var(--border)] p-2 text-[11px] space-y-1">
                          <div className="mono text-emerald-300">
                            #{h.rank} · {h.from_version ? `${h.from_version}→` : ""}{h.to_version} · {h.change_type}
                          </div>
                          <div className="text-[var(--text-2)] line-clamp-3">{h.snippet}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* Evidence Cards */}
              <div className="card p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-white">
                    Retrieved Evidence &amp; Provenance ({result.evidence.length})
                  </span>
                </div>
                <div className="space-y-3">
                  {result.evidence.map((ev) => {
                    const isHi = highlighted === ev.evidence_id;
                    const borderCls =
                      ev.change_type === "ADDED"
                        ? "border-l-emerald-500"
                        : ev.change_type === "REMOVED"
                          ? "border-l-rose-500"
                          : ev.change_type === "MODIFIED"
                            ? "border-l-violet-500"
                            : "border-l-slate-600";
                    return (
                      <div
                        key={ev.evidence_id}
                        id={`ev-${ev.evidence_id}`}
                        className={`rounded-xl border border-l-4 ${borderCls} bg-[var(--surface-2)] p-4 space-y-2.5 transition ${
                          isHi ? "border-sky-400 ring-2 ring-sky-400/30" : "border-[var(--border)]"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="mono font-semibold px-2 py-0.5 rounded bg-[var(--bg)] border border-[var(--border)] text-white">
                              {ev.evidence_id} · {ev.change_type}
                            </span>
                            <span className="font-medium text-white">{ev.document_id}</span>
                            <span className="mono text-[var(--muted)]">
                              {ev.from_version_label} → {ev.to_version_label}
                            </span>
                          </div>
                          <span className="text-[11px] mono text-[var(--muted)] truncate max-w-xs">
                            {ev.section_path}
                          </span>
                        </div>
                        <div className={ev.change_type !== "UNCHANGED" ? "grid md:grid-cols-2 gap-3" : ""}>
                          {ev.change_type !== "UNCHANGED" && (
                            <div className="space-y-1">
                              <span className="text-[10px] mono px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/25">
                                BEFORE · {ev.before_status}
                              </span>
                              {ev.before_text && (
                                <pre className="p-2.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap max-h-48 overflow-auto">
                                  {ev.before_text}
                                </pre>
                              )}
                            </div>
                          )}
                          <div className="space-y-1">
                            <span className="text-[10px] mono px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/25">
                              AFTER ({ev.to_version_label}) · {ev.after_status}
                            </span>
                            {ev.after_text && (
                              <pre className="p-2.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap max-h-48 overflow-auto">
                                {ev.after_text}
                              </pre>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
