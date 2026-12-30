import Link from "next/link";
import { ArrowRight, ShieldCheck } from "lucide-react";

const VERSIONS = [
  { label: "v2.3", at: 0 },
  { label: "v3.0.0", at: 38 },
  { label: "v3.1.0", at: 72 },
];

function DiffLine({
  n,
  kind,
  children,
}: {
  n: number;
  kind: "ctx" | "del" | "add";
  children: React.ReactNode;
}) {
  const row = kind === "del" ? "bg-removed/10" : kind === "add" ? "bg-added/10" : "";
  const sign = kind === "del" ? "−" : kind === "add" ? "+" : " ";
  const signColor = kind === "del" ? "text-removed" : kind === "add" ? "text-added" : "text-[var(--faint)]";
  const bar = kind === "del" ? "bg-removed" : kind === "add" ? "bg-added" : "bg-transparent";
  return (
    <div className={`relative flex ${row}`}>
      <span aria-hidden="true" className={`absolute left-0 inset-y-0 w-0.5 ${bar}`} />
      <span className="w-11 shrink-0 text-right pr-3 text-[var(--faint)] select-none" aria-hidden="true">
        {n}
      </span>
      <span className={`w-5 shrink-0 text-center select-none ${signColor}`} aria-hidden="true">
        {sign}
      </span>
      <span className={`pr-4 whitespace-pre overflow-x-auto ${kind === "ctx" ? "text-[var(--muted)]" : "text-fg"}`}>
        {children}
      </span>
    </div>
  );
}

function VersionDiffViewer() {
  return (
    <figure
      className="rise card card-glow overflow-hidden"
      style={{ animationDelay: "160ms" }}
      aria-label="Example: structural diff between Flask 3.0.0 and 3.1.0"
    >
      <div className="flex items-center gap-3 px-4 h-11 border-b border-[var(--border)] bg-[var(--surface-2)]">
        <span className="flex gap-1.5" aria-hidden="true">
          <span className="w-2.5 h-2.5 rounded-full bg-[var(--border-strong)]" />
          <span className="w-2.5 h-2.5 rounded-full bg-[var(--border-strong)]" />
          <span className="w-2.5 h-2.5 rounded-full bg-[var(--border-strong)]" />
        </span>
        <span className="mono flex-1 text-[12px] text-[var(--text-2)] truncate">
          flask/quickstart.rst<span className="text-[var(--faint)]"> › Rendering Templates</span>
        </span>
        <span className="mono shrink-0 text-[10px] font-medium uppercase tracking-wider px-2 py-0.5 rounded-full border border-accent/30 bg-accent/10 text-accent">
          Modified
        </span>
      </div>

      <div className="px-5 pt-5 pb-4">
        <div className="mono flex items-center justify-between text-[10px] uppercase tracking-[0.14em] text-[var(--faint)] mb-3">
          <span>valid time</span>
          <span className="normal-case tracking-normal text-[var(--muted)]">as-of 2024-12-02</span>
        </div>
        <div className="relative h-10">
          <div className="absolute inset-x-0 top-1/2 h-px bg-[var(--border-strong)]" aria-hidden="true" />
          <div
            className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-removed/40"
            style={{ left: "38%", width: "34%" }}
            aria-hidden="true"
          />
          <div
            className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-added/60"
            style={{ left: "72%", right: 0 }}
            aria-hidden="true"
          />
          {VERSIONS.map((v) => (
            <div
              key={v.label}
              className="absolute top-0 bottom-0 flex flex-col items-center justify-between -translate-x-1/2"
              style={{ left: `${Math.max(v.at, 3)}%` }}
            >
              <span className="mono text-[10px] text-[var(--muted)] leading-none">{v.label}</span>
              <span className="w-2 h-2 rounded-full border-2 border-[var(--surface)] bg-[var(--border-strong)] ring-1 ring-[var(--border-strong)]" />
              <span className="h-2" />
            </div>
          ))}
          <div
            className="as-of-cursor absolute -top-1 -bottom-1 w-px bg-accent"
            style={{ left: "85%" }}
            aria-hidden="true"
          >
            <span className="absolute -top-1 -left-[3px] w-[7px] h-[7px] rotate-45 bg-accent" />
          </div>
        </div>
      </div>

      <div className="mono text-[12.5px] leading-7 border-t border-[var(--border)] py-2">
        <DiffLine n={11} kind="ctx">@app.route(&apos;/hello/&lt;name&gt;&apos;)</DiffLine>
        <DiffLine n={12} kind="del">
          return render_template(&apos;hello.html&apos;,{" "}
          <mark className="bg-removed/25 text-fg rounded px-1">name</mark>=name)
        </DiffLine>
        <DiffLine n={12} kind="add">
          return render_template(&apos;hello.html&apos;,{" "}
          <mark className="bg-added/25 text-fg rounded px-1">person</mark>=name)
        </DiffLine>
        <DiffLine n={13} kind="ctx">{" "}</DiffLine>
      </div>

      <figcaption className="mono flex flex-wrap items-center justify-between gap-2 px-5 py-3 border-t border-[var(--border)] bg-[var(--surface-2)] text-[11px] text-[var(--muted)]">
        <span>
          state <span className="text-[var(--text-2)]">PRESENT</span> → <span className="text-[var(--text-2)]">PRESENT</span>
        </span>
        <span className="inline-flex items-center gap-1.5 text-added">
          <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
          citation [e2] verified
        </span>
      </figcaption>
    </figure>
  );
}

export function Hero() {
  return (
    <section className="grid lg:grid-cols-12 gap-12 lg:gap-16 items-center pt-6 lg:pt-16">
      <div className="lg:col-span-6 flex flex-col gap-7 rise">
        <Link
          href="/benchmarks"
          className="group w-fit inline-flex items-center gap-2 h-8 pl-1 pr-3 rounded-full border border-[var(--border)] bg-[var(--surface)] text-xs text-[var(--text-2)] hover:border-[var(--border-strong)] transition"
        >
          <span className="mono px-2 h-6 inline-flex items-center rounded-full bg-accent/10 text-accent text-[10px] uppercase tracking-wider">
            New
          </span>
          Held-out benchmark results
          <ArrowRight className="w-3 h-3 text-[var(--faint)] group-hover:translate-x-0.5 transition" aria-hidden="true" />
        </Link>

        <h1 className="text-[2.6rem] sm:text-6xl lg:text-[4.25rem] font-semibold tracking-[-0.035em] leading-[1.02] text-fg text-balance">
          Answers grounded in the{" "}
          <span className="del" aria-hidden="true">latest</span>
          <span className="sr-only">exact</span>{" "}
          <span className="ins" aria-hidden="true">exact</span> version you asked about.
        </h1>

        <p className="text-base sm:text-lg text-[var(--muted)] leading-relaxed max-w-xl text-pretty">
          Documentation changes every release, yet ordinary RAG overwrites or blends history.
          VeriDiff-RAG keeps every snapshot, computes exact structural diffs, tracks two clocks,
          and <span className="text-fg">verifies each citation</span> before it answers.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/ask"
            className="btn-brand inline-flex items-center gap-2 h-11 px-5 rounded-full text-sm font-semibold"
          >
            Try Ask &amp; Verify
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
          <a href="#pipeline" className="btn-ghost inline-flex items-center h-11 px-5 rounded-full text-sm font-medium">
            How it works
          </a>
        </div>

        <p className="mono text-xs text-[var(--faint)]">
          <span className="text-accent">$</span> veridiff ask --as-of 2023-04-03 &quot;register_converter&quot;
        </p>
      </div>

      <div className="lg:col-span-6">
        <VersionDiffViewer />
      </div>
    </section>
  );
}
