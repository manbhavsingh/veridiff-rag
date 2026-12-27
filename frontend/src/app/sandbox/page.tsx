"use client";

import React, { useState } from "react";
import { Loader2, Play } from "lucide-react";
import { api, type DiffRow } from "@/lib/api";

const DEFAULT_OLD = `# API Config

Use timeout=30 by default.

## Legacy Option

\`enable_cache=True\` is deprecated.`;

const DEFAULT_NEW = `# API Config

Use timeout=60 by default.

## Retry Control

Use \`dont_autoretry_for\` to exclude exceptions.`;

export default function SandboxPage() {
  const [oldText, setOldText] = useState(DEFAULT_OLD);
  const [newText, setNewText] = useState(DEFAULT_NEW);
  const [deltas, setDeltas] = useState<DiffRow[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      const res = await api.sandbox(oldText, newText);
      setDeltas(res.deltas || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Diff failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Structural Diff Sandbox</h1>
          <p className="text-sm text-[var(--muted)]">
            Test VeriDiff-RAG&apos;s deterministic Myers line diff with exact Python character offsets [start, end).
          </p>
        </div>
        <button
          type="button"
          onClick={run}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-white text-black text-xs font-semibold hover:bg-slate-200 disabled:opacity-50 transition"
        >
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
          Compute Deterministic Diff
        </button>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <div className="card overflow-hidden">
          <div className="px-4 py-2.5 border-b border-[var(--border)] bg-[var(--bg-elevated)] text-[11px] mono text-rose-300">
            version_1.md (before)
          </div>
          <textarea
            rows={12}
            value={oldText}
            onChange={(e) => setOldText(e.target.value)}
            className="w-full bg-[var(--bg)] px-4 py-3 text-xs mono text-[var(--text-2)] focus:outline-none resize-y"
          />
        </div>
        <div className="card overflow-hidden">
          <div className="px-4 py-2.5 border-b border-[var(--border)] bg-[var(--bg-elevated)] text-[11px] mono text-emerald-300">
            version_2.md (after)
          </div>
          <textarea
            rows={12}
            value={newText}
            onChange={(e) => setNewText(e.target.value)}
            className="w-full bg-[var(--bg)] px-4 py-3 text-xs mono text-[var(--text-2)] focus:outline-none resize-y"
          />
        </div>
      </div>

      {error && (
        <div className="card p-4 border-rose-500/40 bg-rose-500/10 text-xs text-rose-200">{error}</div>
      )}

      {deltas && (
        <div className="card p-5 space-y-3">
          <div className="text-sm font-semibold text-white">
            {deltas.length} structural delta(s) detected
          </div>
          <div className="space-y-3">
            {deltas.map((d, i) => {
              const tagCls =
                d.change_type === "ADDED"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : d.change_type === "REMOVED"
                    ? "bg-rose-500/15 text-rose-300"
                    : "bg-violet-500/15 text-violet-300";
              return (
                <div key={i} className="rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 border-b border-[var(--border)] bg-[var(--surface-2)] text-xs">
                    <span className={`mono font-semibold px-2 py-0.5 rounded text-[10px] ${tagCls}`}>
                      {d.change_type}
                    </span>
                    <span className="mono text-[11px] text-[var(--muted)]">{d.section_path}</span>
                  </div>
                  <div className="grid md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-[var(--border)]">
                    <div className="p-3">
                      <div className="text-[10px] mono text-rose-300/80 mb-1">
                        old [{d.old_start}:{d.old_end})
                      </div>
                      <pre className="text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap">
                        {d.old_text || "(absent)"}
                      </pre>
                    </div>
                    <div className="p-3">
                      <div className="text-[10px] mono text-emerald-300/80 mb-1">
                        new [{d.new_start}:{d.new_end})
                      </div>
                      <pre className="text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap">
                        {d.new_text || "(absent)"}
                      </pre>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
