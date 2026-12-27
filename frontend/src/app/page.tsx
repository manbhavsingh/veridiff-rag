"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Code2,
  Database,
  FilePlus2,
  GitBranch,
  GitCompareArrows,
  Layers,
  SearchCheck,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { api, type HealthResponse } from "@/lib/api";

const PIPELINE = [
  {
    step: "01",
    title: "Structure-Aware Parse",
    desc: "Splits Markdown & reST documents into exact heading paths while ignoring headings inside fenced code blocks.",
    icon: Layers,
    color: "text-sky-400 bg-sky-500/10 border-sky-500/25",
  },
  {
    step: "02",
    title: "Deterministic Diff",
    desc: "Computes Myers line diffs aligned by section with exact Python [start, end) character offsets.",
    icon: GitBranch,
    color: "text-violet-400 bg-violet-500/10 border-violet-500/25",
  },
  {
    step: "03",
    title: "Bitemporal SQLite/FTS5",
    desc: "Stores immutable snapshots, half-open [valid_from, valid_to) intervals, and materialized delta units.",
    icon: Database,
    color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/25",
  },
  {
    step: "04",
    title: "Grounded Verification",
    desc: "Enforces PRESENT / VERIFIED_ABSENT / UNKNOWN states and strict JSON schema + citation checks.",
    icon: ShieldCheck,
    color: "text-amber-400 bg-amber-500/10 border-amber-500/25",
  },
];

const DESTINATIONS = [
  {
    href: "/ask",
    title: "Ask & Verify Workbench",
    desc: "Split-pane Q&A with Naive RAG vs. VeriDiff comparison, session history, and clickable citation highlighting.",
    icon: SearchCheck,
    badge: "Live Gemini + FTS5",
  },
  {
    href: "/corpus",
    title: "Version Lineage Explorer",
    desc: "Visual bitemporal timelines and PR-style red/green structural diffs across Django, Flask, SQLAlchemy, Celery, pytest & NumPy.",
    icon: GitCompareArrows,
    badge: "6 Repos · 17 Versions",
  },
  {
    href: "/benchmarks",
    title: "Benchmarks & Ablation Lab",
    desc: "Interactive charts from real Kaggle Tesla T4 executions: V10→V11→V12 dev ablation and blind held-out evaluation.",
    icon: BarChart3,
    badge: "100% Recall@5 Held-Out",
  },
  {
    href: "/ingest",
    title: "Add & Version Documents",
    desc: "Drag-and-drop Markdown, reST, or TXT files to add brand-new docs or append new versions with instant diffing.",
    icon: FilePlus2,
    badge: "Drag & Drop",
  },
  {
    href: "/sandbox",
    title: "Structural Diff IDE",
    desc: "Paste any two document revisions to inspect exact ADDED, REMOVED, and MODIFIED spans and character offsets.",
    icon: Code2,
    badge: "Exact Offsets",
  },
];

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [demoTab, setDemoTab] = useState<"historical" | "change">("historical");

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  const st = health?.index_stats;

  return (
    <div className="space-y-12">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-2xl border border-[var(--border)] bg-gradient-to-br from-[#121622] via-[#0e1118] to-[#0a0d12] p-8 sm:p-12">
        <div className="pointer-events-none absolute -top-28 -right-24 w-96 h-96 rounded-full bg-sky-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 -left-20 w-80 h-80 rounded-full bg-emerald-500/10 blur-3xl" />

        <div className="relative max-w-3xl space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-300 text-xs mono">
            <Sparkles className="w-3.5 h-3.5" />
            Verified on Kaggle Tesla T4 · 100% Held-Out Retrieval Recall@5
          </div>

          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-[1.08] text-white">
            Stop RAG from answering with{" "}
            <span className="bg-gradient-to-r from-sky-400 via-emerald-300 to-violet-400 bg-clip-text text-transparent">
              stale documentation.
            </span>
          </h1>

          <p className="text-base sm:text-lg text-[var(--text-2)] leading-relaxed max-w-2xl">
            VeriDiff-RAG is a deterministic-first, bitemporal retrieval engine for evolving docs.
            It indexes structural diffs, tracks exact version lineage, separates verified absence
            from unknown gaps, and grounds every answer with strict provenance.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              href="/ask"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white text-black text-sm font-semibold hover:bg-slate-200 transition"
            >
              Launch Ask &amp; Verify
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/benchmarks"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] text-white text-sm font-medium hover:bg-[var(--surface-2)] transition"
            >
              Explore Benchmarks Lab
            </Link>
          </div>
        </div>

        {/* Live Metric Strip */}
        <div className="relative grid grid-cols-2 sm:grid-cols-4 gap-3 mt-10 pt-8 border-t border-[var(--border)]">
          <div>
            <div className="text-2xl font-bold mono text-white">{st?.documents ?? "6"}</div>
            <div className="text-xs text-[var(--muted)]">Indexed Repositories</div>
          </div>
          <div>
            <div className="text-2xl font-bold mono text-white">{st?.versions ?? "17"}</div>
            <div className="text-xs text-[var(--muted)]">Immutable Versions</div>
          </div>
          <div>
            <div className="text-2xl font-bold mono text-white">{st?.chunks ?? "559"}</div>
            <div className="text-xs text-[var(--muted)]">FTS5 Section Chunks</div>
          </div>
          <div>
            <div className="text-2xl font-bold mono text-emerald-400">9/9</div>
            <div className="text-xs text-[var(--muted)]">Blind Held-Out Semantic VerAcc</div>
          </div>
        </div>
      </section>

      {/* Interactive "Why Standard RAG Fails" Card */}
      <section className="card p-6 sm:p-8 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-white">Why Standard RAG Fails on Evolving Docs</h2>
            <p className="text-sm text-[var(--muted)]">
              Compare naive latest-only retrieval against bitemporal VeriDiff-RAG.
            </p>
          </div>
          <div className="flex gap-1.5 bg-[var(--bg-elevated)] p-1 rounded-lg border border-[var(--border)]">
            <button
              type="button"
              onClick={() => setDemoTab("historical")}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                demoTab === "historical" ? "bg-[var(--surface-2)] text-white" : "text-[var(--muted)] hover:text-white"
              }`}
            >
              Historical Query
            </button>
            <button
              type="button"
              onClick={() => setDemoTab("change")}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                demoTab === "change" ? "bg-[var(--surface-2)] text-white" : "text-[var(--muted)] hover:text-white"
              }`}
            >
              Implicit Change Query
            </button>
          </div>
        </div>

        <div className="px-4 py-3 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border)] mono text-xs sm:text-sm text-[var(--text-2)]">
          {demoTab === "historical"
            ? 'Q: "In Django 4.2, how does register_converter() handle overriding an existing converter?"'
            : 'Q: "What template-context keyword changed between Flask 3.0.0 and 3.1.0?"'}
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/5 p-5 space-y-2.5">
            <div className="flex items-center gap-2 text-rose-300 text-xs font-semibold mono uppercase">
              <XCircle className="w-4 h-4" />
              Standard Latest-Only RAG
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">
              {demoTab === "historical"
                ? "Retrieves the latest Django 5.2 snapshot and warns about the 5.1 deprecation — leaking a future rule into a historical 4.2 question."
                : "Returns only the current Flask 3.1.0 paragraph (`person=name`). The old `name=name` parameter is gone, so the LLM has to guess what changed."}
            </p>
            <div className="text-[11px] mono text-rose-300/80">
              {demoTab === "historical" ? "Temporal leak · Wrong effective_version (5.2 ≠ 4.2)" : "No before-state · Unverified change"}
            </div>
          </div>

          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-2.5">
            <div className="flex items-center gap-2 text-emerald-300 text-xs font-semibold mono uppercase">
              <CheckCircle2 className="w-4 h-4" />
              VeriDiff-RAG (Bitemporal + Delta RRF)
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">
              {demoTab === "historical"
                ? "Filters strictly to [valid_from, valid_to) covering 2023-04-03, resolves the Django 4.2 alias cleanly, and excludes future 5.2 deprecation notes."
                : "Fuses chunk + materialized delta hit showing exact BEFORE (`name=name` in 3.0.0) and AFTER (`person=name` in 3.1.0) with strict provenance."}
            </p>
            <div className="text-[11px] mono text-emerald-300/80">
              {demoTab === "historical" ? "Exact as-of match · effective_version: 4.2" : "Verified MODIFIED delta · 3.0.0 → 3.1.0"}
            </div>
          </div>
        </div>

        <div className="flex justify-end">
          <Link
            href="/ask?compare=1"
            className="text-xs font-medium text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
          >
            Try live side-by-side comparison <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </section>

      {/* Architecture Pipeline */}
      <section className="space-y-4">
        <h2 className="text-lg font-bold text-white">Deterministic-First Pipeline</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {PIPELINE.map(({ step, title, desc, icon: Icon, color }) => (
            <div key={step} className="card card-hover p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className={`w-9 h-9 rounded-lg border grid place-items-center ${color}`}>
                  <Icon className="w-4 h-4" />
                </div>
                <span className="text-xs mono text-[var(--faint)]">{step}</span>
              </div>
              <div className="font-semibold text-sm text-white">{title}</div>
              <p className="text-xs text-[var(--muted)] leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Multi-Page Navigation Hub */}
      <section className="space-y-4">
        <h2 className="text-lg font-bold text-white">Explore the Workspace</h2>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {DESTINATIONS.map(({ href, title, desc, icon: Icon, badge }) => (
            <Link key={href} href={href} className="card card-hover p-5 flex flex-col justify-between gap-4 group">
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="w-9 h-9 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] grid place-items-center text-sky-400 group-hover:border-sky-400/40 transition">
                    <Icon className="w-4 h-4" />
                  </div>
                  <span className="text-[10px] mono px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--bg-elevated)] text-[var(--muted)]">
                    {badge}
                  </span>
                </div>
                <div className="font-semibold text-white group-hover:text-sky-300 transition">{title}</div>
                <p className="text-xs text-[var(--muted)] leading-relaxed">{desc}</p>
              </div>
              <div className="text-xs font-medium text-sky-400 inline-flex items-center gap-1">
                Open page <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition" />
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
