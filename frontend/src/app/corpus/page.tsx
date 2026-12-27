"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, GitCommitHorizontal, Loader2 } from "lucide-react";
import { api, type DiffRow, type DocumentItem } from "@/lib/api";

export default function CorpusPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [deltas, setDeltas] = useState<DiffRow[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api
      .documents()
      .then((r) => {
        const list = r.documents || [];
        setDocs(list);
        if (list.length > 0) {
          setSelectedId(list[0].doc_id);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    api
      .diffs(selectedId, 50)
      .then((r) => setDeltas(r.deltas || []))
      .catch(() => setDeltas([]))
      .finally(() => setLoading(false));
  }, [selectedId]);

  const activeDoc = docs.find((d) => d.doc_id === selectedId);
  const addedCount = deltas.filter((d) => d.change_type === "ADDED").length;
  const modCount = deltas.filter((d) => d.change_type === "MODIFIED").length;
  const remCount = deltas.filter((d) => d.change_type === "REMOVED").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Version Lineage &amp; Diff Explorer</h1>
          <p className="text-sm text-[var(--muted)]">
            Inspect bitemporal version chains and PR-style structural diffs across every indexed repository.
          </p>
        </div>
        {activeDoc && (
          <Link
            href={`/ask?doc=${encodeURIComponent(activeDoc.doc_id)}`}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] text-xs font-medium text-white hover:bg-[var(--surface-2)] transition"
          >
            Query {activeDoc.project} <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        )}
      </div>

      {/* Repo Selector Grid */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {docs.map((doc) => {
          const isSel = doc.doc_id === selectedId;
          const badge =
            doc.split === "held_out"
              ? "bg-violet-500/15 text-violet-300 border-violet-500/30"
              : doc.split === "user"
                ? "bg-sky-500/15 text-sky-300 border-sky-500/30"
                : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
          return (
            <button
              key={doc.doc_id}
              type="button"
              onClick={() => setSelectedId(doc.doc_id)}
              className={`text-left p-4 rounded-xl border transition ${
                isSel
                  ? "bg-[var(--surface-2)] border-sky-400/60"
                  : "bg-[var(--surface)] border-[var(--border)] hover:border-[var(--border-strong)]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white">{doc.project}</span>
                <span className={`text-[10px] mono uppercase px-2 py-0.5 rounded-full border ${badge}`}>
                  {doc.split}
                </span>
              </div>
              <div className="text-[11px] mono text-[var(--muted)] mt-1 truncate">{doc.doc_id}</div>
              <div className="text-[11px] text-[var(--text-2)] mt-2">
                {doc.versions.map((v) => v.version_label).join(" → ")}
              </div>
            </button>
          );
        })}
      </div>

      {/* Visual Bitemporal Timeline */}
      {activeDoc && (
        <div className="card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-white">Bitemporal Version Timeline — {activeDoc.project}</h2>
              <p className="text-xs text-[var(--muted)]">Half-open [valid_from, valid_to) intervals stored in SQLite</p>
            </div>
            <div className="flex gap-2 text-[11px] mono">
              <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                +{addedCount} ADDED
              </span>
              <span className="px-2 py-0.5 rounded bg-violet-500/15 text-violet-300 border border-violet-500/30">
                ~{modCount} MODIFIED
              </span>
              <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30">
                -{remCount} REMOVED
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 overflow-x-auto pb-2">
            {activeDoc.versions.map((v, i) => (
              <React.Fragment key={`${v.version_label}-${v.valid_from}`}>
                <div className="min-w-[165px] rounded-xl border border-[var(--border-strong)] bg-[var(--bg-elevated)] p-3.5 space-y-1">
                  <div className="flex items-center gap-1.5 text-sky-300 mono text-sm font-bold">
                    <GitCommitHorizontal className="w-4 h-4" />
                    {v.version_label}
                  </div>
                  <div className="text-[11px] mono text-[var(--muted)]">
                    from {v.valid_from.slice(0, 10)}
                  </div>
                </div>
                {i < activeDoc.versions.length - 1 && (
                  <div className="text-[var(--faint)] mono text-xs">───▶</div>
                )}
              </React.Fragment>
            ))}
          </div>
        </div>
      )}

      {/* PR-Style Diffs */}
      <div className="card p-6 space-y-4">
        <div className="text-sm font-semibold text-white">
          Materialized Structural Deltas ({deltas.length})
        </div>
        {loading ? (
          <div className="flex items-center gap-2 text-xs text-[var(--muted)] py-6">
            <Loader2 className="w-4 h-4 animate-spin text-sky-400" /> Loading deltas…
          </div>
        ) : deltas.length === 0 ? (
          <div className="text-xs text-[var(--muted)] py-4">No structural deltas recorded for this document yet.</div>
        ) : (
          <div className="space-y-3">
            {deltas.map((d, idx) => {
              const cls =
                d.change_type === "ADDED"
                  ? "border-emerald-500/35"
                  : d.change_type === "REMOVED"
                    ? "border-rose-500/35"
                    : "border-violet-500/35";
              const tagCls =
                d.change_type === "ADDED"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : d.change_type === "REMOVED"
                    ? "bg-rose-500/15 text-rose-300"
                    : "bg-violet-500/15 text-violet-300";
              return (
                <div key={d.delta_id || idx} className={`rounded-xl border ${cls} overflow-hidden bg-[var(--bg-elevated)]`}>
                  <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 border-b border-[var(--border)] bg-[var(--surface-2)] text-xs">
                    <div className="flex items-center gap-2">
                      <span className={`mono font-semibold px-2 py-0.5 rounded text-[10px] ${tagCls}`}>
                        {d.change_type}
                      </span>
                      <span className="mono text-white">
                        {d.from_version} → {d.to_version}
                      </span>
                    </div>
                    <span className="mono text-[11px] text-[var(--muted)]">{d.section_path}</span>
                  </div>
                  <div className="grid md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-[var(--border)]">
                    <div className="p-3 bg-rose-500/[0.03]">
                      <div className="text-[10px] mono text-rose-300/80 mb-1">- old_text</div>
                      <pre className="text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap max-h-56 overflow-auto">
                        {d.old_text ? d.old_text.slice(0, 1200) : "(absent)"}
                      </pre>
                    </div>
                    <div className="p-3 bg-emerald-500/[0.03]">
                      <div className="text-[10px] mono text-emerald-300/80 mb-1">+ new_text</div>
                      <pre className="text-[11px] mono text-[var(--text-2)] whitespace-pre-wrap max-h-56 overflow-auto">
                        {d.new_text ? d.new_text.slice(0, 1200) : "(absent)"}
                      </pre>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
