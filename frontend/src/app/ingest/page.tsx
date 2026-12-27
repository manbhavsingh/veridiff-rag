"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Loader2, Upload } from "lucide-react";
import { api, type DocumentItem } from "@/lib/api";

export default function IngestPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [mode, setMode] = useState<"new" | "version">("new");
  const [docId, setDocId] = useState("");
  const [project, setProject] = useState("");
  const [versionLabel, setVersionLabel] = useState("1.0");
  const [validFrom, setValidFrom] = useState("");
  const [sourceId, setSourceId] = useState("user_upload");
  const [content, setContent] = useState("");
  const [dragging, setDragging] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    external_doc_id: string;
    version_label: string;
    version_seq: number;
    changed: boolean;
    delta_count: number;
    valid_from: string;
  } | null>(null);

  const loadDocs = () =>
    api
      .documents()
      .then((r) => setDocs(r.documents || []))
      .catch(() => {});

  useEffect(() => {
    loadDocs();
    setValidFrom(new Date().toISOString());
  }, []);

  function pickExisting(id: string) {
    setDocId(id);
    const found = docs.find((d) => d.doc_id === id);
    if (found) setProject(found.project);
  }

  function loadFile(file?: File) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setContent(String(reader.result || ""));
      const slug = file.name
        .replace(/\.(md|rst|txt|markdown)$/i, "")
        .replace(/[^a-zA-Z0-9_-]+/g, "_")
        .replace(/^_+|_+$/g, "");
      if (mode === "new" && slug) {
        if (!docId) setDocId(slug);
        if (!project) setProject(slug);
      }
    };
    reader.readAsText(file);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);
    if (!docId.trim() || !versionLabel.trim() || !content.trim()) {
      setError("Please fill Document ID, Version Label, and Document Content.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.ingest({
        doc_id: docId.trim(),
        title: (project || docId).trim(),
        project: (project || docId).trim(),
        version_label: versionLabel.trim(),
        valid_from: validFrom.trim() || null,
        content,
        source_id: sourceId.trim() || "user_upload",
      });
      setResult(res);
      await loadDocs();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight">Add &amp; Version Documents</h1>
        <p className="text-sm text-[var(--muted)]">
          Upload Markdown, reST, or plain text to create a new lineage or append a new version with automatic Myers diffing.
        </p>
      </div>

      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <form onSubmit={submit} className="lg:col-span-7 card p-6 space-y-5">
          {/* Mode Toggle */}
          <div className="flex gap-2 bg-[var(--bg-elevated)] p-1 rounded-lg border border-[var(--border)] w-fit">
            <button
              type="button"
              onClick={() => {
                setMode("new");
                setDocId("");
                setProject("");
                setVersionLabel("1.0");
                setValidFrom(new Date().toISOString());
              }}
              className={`px-3.5 py-1.5 rounded-md text-xs font-medium transition ${
                mode === "new" ? "bg-[var(--surface-2)] text-white" : "text-[var(--muted)] hover:text-white"
              }`}
            >
              New Document
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("version");
                if (docs.length > 0) pickExisting(docs[0].doc_id);
                setValidFrom(new Date().toISOString());
              }}
              className={`px-3.5 py-1.5 rounded-md text-xs font-medium transition ${
                mode === "version" ? "bg-[var(--surface-2)] text-white" : "text-[var(--muted)] hover:text-white"
              }`}
            >
              Add Version to Existing
            </button>
          </div>

          {/* Drag & Drop Zone */}
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              loadFile(e.dataTransfer.files?.[0]);
            }}
            className={`flex flex-col items-center justify-center gap-1.5 rounded-xl border-2 border-dashed p-6 cursor-pointer transition ${
              dragging
                ? "border-sky-400 bg-sky-500/10"
                : "border-[var(--border-strong)] bg-[var(--bg-elevated)] hover:border-sky-400/50"
            }`}
          >
            <Upload className="w-5 h-5 text-sky-400" />
            <span className="text-xs font-medium text-white">Drop a .md, .rst, or .txt file here, or click to browse</span>
            <span className="text-[11px] text-[var(--muted)]">File loads directly into the editor below</span>
            <input
              type="file"
              accept=".md,.rst,.txt,.markdown"
              className="hidden"
              onChange={(e) => loadFile(e.target.files?.[0])}
            />
          </label>

          {mode === "version" && (
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Target Document</label>
              <select
                value={docId}
                onChange={(e) => pickExisting(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-400"
              >
                {docs.map((d) => (
                  <option key={d.doc_id} value={d.doc_id}>
                    {d.project} ({d.doc_id}) — {d.versions.map((v) => v.version_label).join(", ")}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="grid sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Document ID</label>
              <input
                type="text"
                readOnly={mode === "version"}
                value={docId}
                onChange={(e) => setDocId(e.target.value)}
                placeholder="my_api_docs"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs mono text-white read-only:opacity-60 focus:outline-none focus:border-sky-400"
              />
            </div>
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Project / Title</label>
              <input
                type="text"
                readOnly={mode === "version"}
                value={project}
                onChange={(e) => setProject(e.target.value)}
                placeholder="My API"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs text-white read-only:opacity-60 focus:outline-none focus:border-sky-400"
              />
            </div>
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Version Label</label>
              <input
                type="text"
                value={versionLabel}
                onChange={(e) => setVersionLabel(e.target.value)}
                placeholder="1.0"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Valid From (ISO-8601 UTC)</label>
              <input
                type="text"
                value={validFrom}
                onChange={(e) => setValidFrom(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
            <div>
              <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Source ID</label>
              <input
                type="text"
                value={sourceId}
                onChange={(e) => setSourceId(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2 text-xs mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] mono uppercase text-[var(--muted)] mb-1.5">Content (Markdown or reST)</label>
            <textarea
              rows={9}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={"# Retry Policy\n\nDefault retry limit is 3."}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-2.5 text-xs mono text-white focus:outline-none focus:border-sky-400"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-[11px] text-[var(--muted)]">
              Session-scoped on Vercel (resets on serverless cold start).
            </span>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white text-black text-xs font-semibold hover:bg-slate-200 disabled:opacity-50 transition"
            >
              {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Ingest &amp; Index
            </button>
          </div>

          {error && (
            <div className="p-3 rounded-lg border border-rose-500/40 bg-rose-500/10 text-xs text-rose-200">
              {error}
            </div>
          )}

          {result && (
            <div className="p-4 rounded-xl border border-emerald-500/40 bg-emerald-500/10 space-y-2">
              <div className="flex items-center gap-2 text-emerald-300 text-sm font-semibold">
                <CheckCircle2 className="w-4 h-4" />
                {result.changed ? "Indexed" : "Deduplicated"} {result.external_doc_id} @ {result.version_label}
              </div>
              <div className="text-[11px] mono text-[var(--text-2)]">
                seq #{result.version_seq} · {result.delta_count} delta(s) · valid_from {result.valid_from}
              </div>
              <div className="flex gap-3 pt-1 text-xs">
                <Link href={`/ask?doc=${encodeURIComponent(result.external_doc_id)}`} className="text-sky-300 hover:underline inline-flex items-center gap-1">
                  Ask about this doc <ArrowRight className="w-3 h-3" />
                </Link>
                <Link href="/corpus" className="text-emerald-300 hover:underline inline-flex items-center gap-1">
                  Inspect diffs <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            </div>
          )}
        </form>

        {/* Right: Current Corpus Table */}
        <div className="lg:col-span-5 card overflow-hidden">
          <div className="px-5 py-4 border-b border-[var(--border)] text-sm font-semibold text-white">
            Currently Indexed ({docs.length})
          </div>
          <div className="divide-y divide-[var(--border)]">
            {docs.map((d) => (
              <div key={d.doc_id} className="px-5 py-3.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-white">{d.project}</span>
                  <span className="text-[10px] mono uppercase px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--bg-elevated)] text-[var(--muted)]">
                    {d.split}
                  </span>
                </div>
                <div className="text-[11px] mono text-[var(--muted)]">{d.doc_id}</div>
                <div className="text-[11px] text-[var(--text-2)]">
                  {d.versions.length} version(s): {d.versions.map((v) => v.version_label).join(", ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
