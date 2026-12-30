import Link from "next/link";
import { ArrowRight } from "lucide-react";

function VersionDiffViewer() {
  return (
    <figure
      className="rise card overflow-hidden"
      style={{ animationDelay: "120ms" }}
      aria-label="Example: structural diff between Flask 3.0.0 and 3.1.0"
    >
      <div className="flex items-center justify-between gap-3 px-4 h-11 border-b border-[var(--border)] bg-[var(--surface-2)]">
        <span className="mono text-[12px] text-[var(--text-2)] truncate">
          flask_quickstart_templates<span className="text-[var(--faint)]"> › Rendering Templates</span>
        </span>
        <span className="mono shrink-0 text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded border border-accent/30 bg-accent/10 text-accent">
          Modified
        </span>
      </div>

      <div className="px-4 pt-4 pb-3">
        <div className="mono text-[10px] uppercase tracking-wider text-[var(--faint)] mb-2">
          valid time
        </div>
        <div className="relative h-9">
          <div className="absolute inset-y-0 left-0 w-[46%] rounded-l-md border border-removed/30 bg-removed/10 flex items-center px-2.5">
            <span className="mono text-[11px] text-removed">v3.0.0</span>
          </div>
          <div className="absolute inset-y-0 left-[46%] right-0 rounded-r-md border border-added/30 bg-added/10 flex items-center px-2.5">
            <span className="mono text-[11px] text-added">v3.1.0</span>
          </div>
        </div>
        <div className="mono flex justify-between text-[10px] text-[var(--muted)] mt-1.5">
          <span>[2023-09-30</span>
          <span>2024-11-13</span>
          <span>now)</span>
        </div>
      </div>

      <div className="mono text-[12.5px] leading-6 border-t border-[var(--border)]">
        <div className="flex bg-removed/10">
          <span className="w-10 shrink-0 text-right pr-2 text-[var(--faint)] select-none" aria-hidden="true">
            12
          </span>
          <span className="w-5 shrink-0 text-center text-removed select-none" aria-hidden="true">
            −
          </span>
          <span className="pr-4 text-fg overflow-x-auto whitespace-pre">
            render_template(&apos;hello.html&apos;, <mark className="bg-removed/25 text-fg rounded-sm px-0.5">name</mark>=name)
          </span>
        </div>
        <div className="flex bg-added/10">
          <span className="w-10 shrink-0 text-right pr-2 text-[var(--faint)] select-none" aria-hidden="true">
            12
          </span>
          <span className="w-5 shrink-0 text-center text-added select-none" aria-hidden="true">
            +
          </span>
          <span className="pr-4 text-fg overflow-x-auto whitespace-pre">
            render_template(&apos;hello.html&apos;, <mark className="bg-added/25 text-fg rounded-sm px-0.5">person</mark>=name)
          </span>
        </div>
      </div>

      <figcaption className="mono flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-t border-[var(--border)] text-[11px] text-[var(--muted)]">
        <span>state PRESENT → PRESENT</span>
        <span className="inline-flex items-center gap-1.5 text-added">
          <span className="w-1.5 h-1.5 rounded-full bg-added" aria-hidden="true" />
          citation [e2] verified
        </span>
      </figcaption>
    </figure>
  );
}

export function Hero() {
  return (
    <section className="grid lg:grid-cols-12 gap-10 lg:gap-14 items-center pt-4 lg:pt-10">
      <div className="lg:col-span-6 flex flex-col gap-6 rise">
        <p className="mono text-xs text-[var(--muted)]">
          <span className="text-accent">$</span> veridiff ask --as-of 2023-04-03
        </p>

        <h1 className="text-4xl sm:text-5xl lg:text-[3.4rem] font-semibold tracking-tight leading-[1.05] text-fg text-balance">
          Answers grounded in the <span className="text-accent">exact version</span> you asked about.
        </h1>

        <p className="text-base sm:text-lg text-[var(--text-2)] leading-relaxed max-w-xl text-pretty">
          Documentation changes every release, yet ordinary RAG overwrites or blends history.
          VeriDiff-RAG keeps every snapshot, computes exact structural diffs, tracks two clocks,
          and verifies each citation before it answers.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/ask"
            className="btn-brand inline-flex items-center gap-2 h-11 px-5 rounded-md text-sm font-semibold"
          >
            Try Ask &amp; Verify
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
          <a
            href="#pipeline"
            className="inline-flex items-center h-11 px-5 rounded-md border border-[var(--border-strong)] bg-[var(--surface)] text-fg text-sm font-medium hover:bg-[var(--surface-2)] transition"
          >
            How it works
          </a>
        </div>
      </div>

      <div className="lg:col-span-6">
        <VersionDiffViewer />
      </div>
    </section>
  );
}
