"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  Code2,
  Database,
  FilePlus2,
  GitBranch,
  GitCompareArrows,
  Layers,
  Scale,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Structure-Aware Parsing",
    plain: "Documents are split by headings — never blindly chopped every 500 tokens — keeping breadcrumb paths and exact character offsets intact.",
    tech: "Markdown & reST heading parser · ignores code-fence comments",
    icon: Layers,
    accent: "text-sky-400 bg-sky-500/10 border-sky-500/25",
  },
  {
    step: "02",
    title: "Fingerprint & Structural Diff",
    plain: "Each new version is hashed with SHA-256 to avoid duplicates, then compared section-by-section line-by-line against the prior version.",
    tech: "Myers diff · ADDED / REMOVED / MODIFIED delta units",
    icon: GitBranch,
    accent: "text-violet-400 bg-violet-500/10 border-violet-500/25",
  },
  {
    step: "03",
    title: "Bitemporal SQLite Storage",
    plain: "Old versions are never overwritten. Every snapshot keeps two separate clocks: when a fact was true in the world, and when our DB learned it.",
    tech: "Half-open [valid_from, valid_to) & [recorded_from, recorded_to)",
    icon: Database,
    accent: "text-emerald-400 bg-emerald-500/10 border-emerald-500/25",
  },
  {
    step: "04",
    title: "Dual-Path Retrieval + RRF",
    plain: "Current and historical questions search active sections only. Change questions search both sections and pre-computed diffs, blended fairly by rank.",
    tech: "SQLite FTS5 BM25 · Reciprocal Rank Fusion (1 / (60 + rank))",
    icon: SearchCheck,
    accent: "text-cyan-400 bg-cyan-500/10 border-cyan-500/25",
  },
  {
    step: "05",
    title: "Evidence Reconstruction",
    plain: "Before calling any AI, each side of a change is explicitly labeled as found, proven absent across the full snapshot, or unknown.",
    tech: "PRESENT · VERIFIED_ABSENT · UNKNOWN with source provenance",
    icon: ShieldAlert,
    accent: "text-amber-400 bg-amber-500/10 border-amber-500/25",
  },
  {
    step: "06",
    title: "Structured Answer Generation",
    plain: "An LLM reads only the time-verified evidence and responds in a tight, predictable 5-key JSON structure instead of a rambling paragraph.",
    tech: "{ change, before, after, effective_version, evidence_ids }",
    icon: Sparkles,
    accent: "text-pink-400 bg-pink-500/10 border-pink-500/25",
  },
  {
    step: "07",
    title: "Deterministic Validation",
    plain: "Python checks every answer before displaying it: valid JSON keys, real cited evidence IDs, and an effective version that matches the cited snippet.",
    tech: "Strict schema + citation + temporal-version guard",
    icon: ShieldCheck,
    accent: "text-emerald-400 bg-emerald-500/10 border-emerald-500/25",
  },
];

const NOVELTY_ITEMS = [
  {
    title: "Deterministic-First Indexing",
    desc: "Parsing, SHA-256 deduplication, structural diffing, and FTS5 indexing never depend on an LLM or GPU. Same input always yields the exact same index and exact character offsets.",
    icon: Layers,
  },
  {
    title: "Two-Clock Bitemporal Lineage",
    desc: "Separating valid time (reality) from recorded time (system knowledge) lets you audit why an AI gave a specific answer in the past — even after late updates arrive.",
    icon: Clock,
  },
  {
    title: "Verified Absence ≠ Missing Search Hit",
    desc: "Standard RAG treats 'not retrieved' as 'doesn't exist.' VeriDiff checks the entire version snapshot before labeling anything VERIFIED_ABSENT; otherwise it honestly stays UNKNOWN.",
    icon: ShieldCheck,
  },
  {
    title: "Supersession Before Contradiction",
    desc: "By resolving same-document version history first, VeriDiff stops old and new releases of the same doc from looking like contradictory facts — keeping temporal changes distinct from disagreements.",
    icon: Scale,
  },
];

const WORKSPACE_PAGES = [
  {
    href: "/ask",
    title: "Ask & Verify Workbench",
    desc: "Test current, historical, or change questions with session history, citation highlighting, and a live Naive RAG vs. VeriDiff comparison.",
    icon: SearchCheck,
  },
  {
    href: "/corpus",
    title: "Version Lineage Explorer",
    desc: "Walk through bitemporal timelines and PR-style red/green diffs across real open-source documentation.",
    icon: GitCompareArrows,
  },
  {
    href: "/ingest",
    title: "Add & Version Documents",
    desc: "Upload Markdown, reST, or text files to build your own versioned lineage with instant structural diffing.",
    icon: FilePlus2,
  },
  {
    href: "/sandbox",
    title: "Live Structural Diff IDE",
    desc: "Paste any two revisions side by side to inspect exact ADDED, REMOVED, and MODIFIED character spans.",
    icon: Code2,
  },
  {
    href: "/benchmarks",
    title: "Benchmarks & Ablations",
    desc: "Explore full reproducible evaluation charts, negative ablation results, and per-question error analyses.",
    icon: BarChart3,
  },
];

export default function HomePage() {
  const [demoTab, setDemoTab] = useState<"historical" | "change">("historical");

  return (
    <div className="space-y-20">
      {/* 1. Product Hero — Story First, Not Numbers First */}
      <section className="relative overflow-hidden rounded-2xl border border-[var(--border)] hero-surface p-8 sm:p-12 lg:p-14">
        <div className="pointer-events-none absolute -top-28 -right-24 w-96 h-96 rounded-full bg-sky-500/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 -left-20 w-80 h-80 rounded-full bg-emerald-500/15 blur-3xl" />
        <div className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-72 h-72 rounded-full bg-violet-500/10 blur-3xl" />

        <div className="relative grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text-2)] text-xs">
              <GitCompareArrows className="w-3.5 h-3.5 text-emerald-400" />
              Version-aware retrieval for evolving documentation
            </div>

            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-[1.08] text-white">
              Answers grounded in the{" "}
              <span className="bg-gradient-to-r from-sky-500 via-emerald-500 to-violet-500 bg-clip-text text-transparent">
                exact version you asked about.
              </span>
            </h1>

            <p className="text-base sm:text-lg text-[var(--text-2)] leading-relaxed max-w-2xl">
              Documentation changes every release, yet ordinary RAG overwrites or blends history
              together. VeriDiff-RAG preserves every snapshot, computes exact structural diffs,
              tracks two temporal clocks, and verifies every citation before returning an answer.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/ask"
                className="btn-brand inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold transition"
              >
                Try Ask &amp; Verify
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#workflow"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] text-white text-sm font-medium hover:bg-[var(--surface-2)] transition"
              >
                See How It Works
              </a>
            </div>
          </div>

          {/* Minimal Visual Illustration */}
          <div className="lg:col-span-5">
            <div className="rounded-xl border border-[var(--border-strong)] bg-[var(--bg)]/90 overflow-hidden shadow-2xl">
              <div className="flex items-center justify-between px-4 py-2.5 border-b border-[var(--border)] bg-[var(--surface)] text-[11px] mono">
                <span className="text-[var(--muted)]">flask_quickstart_templates</span>
                <span className="px-2 py-0.5 rounded bg-violet-500/15 text-violet-300 border border-violet-500/30">
                  MODIFIED
                </span>
              </div>
              <div className="p-4 space-y-3 text-xs mono">
                <div className="rounded-lg border border-rose-500/25 bg-rose-500/[0.06] p-3 space-y-1">
                  <div className="text-[10px] text-rose-300">BEFORE · v3.0.0 · valid 2023-09-30</div>
                  <div className="text-rose-100">- render_template(&apos;hello.html&apos;, name=name)</div>
                </div>
                <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/[0.06] p-3 space-y-1">
                  <div className="text-[10px] text-emerald-300">AFTER · v3.1.0 · valid 2024-11-13</div>
                  <div className="text-emerald-100">+ render_template(&apos;hello.html&apos;, person=name)</div>
                </div>
                <div className="flex items-center justify-between pt-1 text-[10px] text-[var(--muted)]">
                  <span>state: PRESENT → PRESENT</span>
                  <span className="text-emerald-400">verified citation [e2]</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Complete Workflow Walkthrough */}
      <section id="workflow" className="space-y-8 scroll-mt-24">
        <div className="max-w-2xl space-y-2">
          <div className="text-xs mono uppercase tracking-wider text-sky-400">Architecture &amp; Workflow</div>
          <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
            How VeriDiff-RAG turns evolving docs into verified answers
          </h2>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            Every step before the final answer is deterministic, inspectable, and CPU-friendly —
            so you always know exactly which document version and character span backed a claim.
          </p>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {WORKFLOW_STEPS.map(({ step, title, plain, tech, icon: Icon, accent }) => (
            <div key={step} className="card card-hover p-6 flex flex-col justify-between gap-4">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className={`w-10 h-10 rounded-xl border grid place-items-center ${accent}`}>
                    <Icon className="w-4.5 h-4.5" />
                  </div>
                  <span className="text-xs mono font-semibold text-[var(--faint)]">STEP {step}</span>
                </div>
                <h3 className="font-semibold text-base text-white">{title}</h3>
                <p className="text-sm text-[var(--text-2)] leading-relaxed">{plain}</p>
              </div>
              <div className="pt-3 border-t border-[var(--border)] text-[11px] mono text-[var(--muted)]">
                {tech}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. Interactive Problem Demo */}
      <section className="card p-6 sm:p-8 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs mono uppercase tracking-wider text-amber-400 mb-1">The Problem</div>
            <h2 className="text-xl font-bold text-white">Why ordinary RAG gets time wrong</h2>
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
              Change Query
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
              Ordinary Latest-Only RAG
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">
              {demoTab === "historical"
                ? "Grabs the latest Django 5.2 page and leaks a 5.1 deprecation warning backwards into a 4.2 question."
                : "Sees only Flask 3.1.0 (`person=name`). The old `name=name` line is gone, forcing the model to guess what changed."}
            </p>
          </div>

          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-2.5">
            <div className="flex items-center gap-2 text-emerald-300 text-xs font-semibold mono uppercase">
              <CheckCircle2 className="w-4 h-4" />
              VeriDiff-RAG
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">
              {demoTab === "historical"
                ? "Filters strictly to the [valid_from, valid_to) interval covering 2023-04-03, resolves the Django 4.2 alias, and keeps future rules out."
                : "Fuses the chunk and materialized delta showing exact BEFORE (`name=name`) and AFTER (`person=name`) with version provenance."}
            </p>
          </div>
        </div>

        <div className="flex justify-end">
          <Link
            href="/ask?compare=1"
            className="text-xs font-medium text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
          >
            Run a live side-by-side comparison <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </section>

      {/* 4. Novelty & Research Contributions */}
      <section className="space-y-8">
        <div className="max-w-2xl space-y-2">
          <div className="text-xs mono uppercase tracking-wider text-violet-400">Research Novelty</div>
          <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
            What makes this different from another RAG wrapper
          </h2>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            Built around four explicit guarantees that ordinary vector-store pipelines skip.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          {NOVELTY_ITEMS.map(({ title, desc, icon: Icon }) => (
            <div key={title} className="card card-hover p-6 flex gap-4">
              <div className="w-10 h-10 shrink-0 rounded-xl border border-violet-500/25 bg-violet-500/10 grid place-items-center text-violet-300">
                <Icon className="w-4.5 h-4.5" />
              </div>
              <div className="space-y-1.5">
                <h3 className="font-semibold text-base text-white">{title}</h3>
                <p className="text-sm text-[var(--muted)] leading-relaxed">{desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 5. Explore the App */}
      <section className="space-y-6">
        <div className="space-y-1">
          <div className="text-xs mono uppercase tracking-wider text-emerald-400">Interactive Workspace</div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Explore every part of the system</h2>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {WORKSPACE_PAGES.map(({ href, title, desc, icon: Icon }) => (
            <Link key={href} href={href} className="card card-hover p-5 flex flex-col justify-between gap-4 group">
              <div className="space-y-2.5">
                <div className="w-9 h-9 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] grid place-items-center text-sky-400 group-hover:border-sky-400/40 transition">
                  <Icon className="w-4 h-4" />
                </div>
                <div className="font-semibold text-white group-hover:text-sky-300 transition">{title}</div>
                <p className="text-xs text-[var(--muted)] leading-relaxed">{desc}</p>
              </div>
              <div className="text-xs font-medium text-sky-400 inline-flex items-center gap-1">
                Open <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition" />
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* 6. Calm Evidence Footer CTA (Numbers Live in Benchmarks Lab) */}
      <section className="card cta-surface p-7 sm:p-9 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <div className="text-xs mono uppercase tracking-wider text-[var(--muted)]">Reproducible Evaluation</div>
          <h3 className="text-xl font-bold text-white">
            Want to inspect the real experiments, ablations, and failure cases?
          </h3>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            Every experiment — including the V10→V13 ablations, our rejected negative result, the
            expanded N=36 benchmark, and the frozen blind held-out split — is archived with full
            methodology and per-question breakdowns.
          </p>
        </div>
        <Link
          href="/benchmarks"
          className="btn-brand shrink-0 inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold transition"
        >
          View Benchmarks Lab
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>
    </div>
  );
}
