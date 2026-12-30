"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, X } from "lucide-react";

const SCENARIOS = {
  historical: {
    label: "Historical query",
    question: "In Django 4.2, how does register_converter() handle overriding an existing converter?",
    naive:
      "Grabs the latest Django 5.2 page and leaks a 5.1 deprecation warning backwards into a 4.2 question.",
    veridiff:
      "Filters strictly to the [valid_from, valid_to) interval covering 2023-04-03, resolves the Django 4.2 alias, and keeps future rules out.",
  },
  change: {
    label: "Change query",
    question: "What template-context keyword changed between Flask 3.0.0 and 3.1.0?",
    naive:
      "Sees only Flask 3.1.0 (person=name). The old name=name line is gone, forcing the model to guess what changed.",
    veridiff:
      "Fuses the chunk and materialized delta showing exact BEFORE (name=name) and AFTER (person=name) with version provenance.",
  },
} as const;

type ScenarioKey = keyof typeof SCENARIOS;

export function ProblemDemo() {
  const [tab, setTab] = useState<ScenarioKey>("historical");
  const scenario = SCENARIOS[tab];

  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-4">
          <p className="eyebrow">The problem</p>
          <h2 className="text-3xl sm:text-4xl font-semibold tracking-[-0.03em] leading-tight text-fg text-balance">
            Why ordinary RAG gets time wrong
          </h2>
        </div>
        <div role="tablist" aria-label="Query type" className="flex gap-1 p-1 rounded-full border border-[var(--border)] bg-[var(--surface)]">
          {(Object.keys(SCENARIOS) as ScenarioKey[]).map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={`px-4 h-8 rounded-full text-xs font-medium transition ${
                tab === key
                  ? "bg-[var(--surface-2)] text-fg ring-1 ring-[var(--border-strong)]"
                  : "text-[var(--muted)] hover:text-fg"
              }`}
            >
              {SCENARIOS[key].label}
            </button>
          ))}
        </div>
      </div>

      <div className="card overflow-hidden" role="tabpanel">
        <div className="mono px-6 py-5 border-b border-[var(--border)] bg-[var(--surface-2)] text-sm text-fg leading-relaxed">
          <span className="text-accent select-none">Q › </span>
          {scenario.question}
        </div>
        <div className="grid md:grid-cols-2 md:divide-x divide-y md:divide-y-0 divide-[var(--border)]">
          <div className="p-5 sm:p-6 flex flex-col gap-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-removed">
              <span className="w-5 h-5 rounded grid place-items-center bg-removed/10" aria-hidden="true">
                <X className="w-3.5 h-3.5" />
              </span>
              Latest-only RAG
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">{scenario.naive}</p>
          </div>
          <div className="p-5 sm:p-6 flex flex-col gap-3 bg-added/[0.04]">
            <div className="flex items-center gap-2 text-xs font-semibold text-added">
              <span className="w-5 h-5 rounded grid place-items-center bg-added/10" aria-hidden="true">
                <Check className="w-3.5 h-3.5" />
              </span>
              VeriDiff-RAG
            </div>
            <p className="text-sm text-[var(--text-2)] leading-relaxed">{scenario.veridiff}</p>
          </div>
        </div>
      </div>

      <Link
        href="/ask?compare=1"
        className="self-end text-sm font-medium text-accent hover:underline underline-offset-4 inline-flex items-center gap-1.5"
      >
        Run a live side-by-side comparison <ArrowRight className="w-4 h-4" aria-hidden="true" />
      </Link>
    </section>
  );
}
