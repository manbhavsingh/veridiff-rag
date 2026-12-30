import Link from "next/link";
import { ArrowRight, ArrowUpRight, BarChart3, Code2, FilePlus2, GitCompareArrows, SearchCheck } from "lucide-react";

const PAGES = [
  {
    href: "/ask",
    title: "Ask & Verify",
    desc: "Current, historical, or change questions with citation highlighting and a live naive-vs-VeriDiff comparison.",
    icon: SearchCheck,
  },
  {
    href: "/corpus",
    title: "Version Lineage",
    desc: "Walk bitemporal timelines and PR-style diffs across real open-source documentation.",
    icon: GitCompareArrows,
  },
  {
    href: "/sandbox",
    title: "Diff Sandbox",
    desc: "Paste two revisions to inspect exact ADDED, REMOVED, and MODIFIED character spans.",
    icon: Code2,
  },
  {
    href: "/ingest",
    title: "Add Document",
    desc: "Upload Markdown, reST, or text to build your own versioned lineage.",
    icon: FilePlus2,
  },
];

export function WorkspaceLinks() {
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <p className="mono text-xs uppercase tracking-wider text-accent">Workspace</p>
        <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-fg">Explore the system</h2>
      </div>

      <div className="grid md:grid-cols-2 gap-3">
        {PAGES.map(({ href, title, desc, icon: Icon }) => (
          <Link key={href} href={href} className="card card-hover group p-5 flex items-start gap-4">
            <span className="w-9 h-9 shrink-0 rounded-md border border-[var(--border)] bg-[var(--surface-2)] grid place-items-center text-[var(--text-2)] group-hover:text-accent group-hover:border-accent/40 transition">
              <Icon className="w-4 h-4" aria-hidden="true" />
            </span>
            <span className="flex flex-col gap-1 min-w-0 flex-1">
              <span className="flex items-center justify-between gap-2 font-semibold text-fg">
                {title}
                <ArrowUpRight
                  className="w-4 h-4 text-[var(--faint)] group-hover:text-accent transition"
                  aria-hidden="true"
                />
              </span>
              <span className="text-sm text-[var(--muted)] leading-relaxed">{desc}</span>
            </span>
          </Link>
        ))}
      </div>

      <div className="card p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="flex gap-4 max-w-2xl">
          <span className="w-9 h-9 shrink-0 rounded-md bg-accent/10 text-accent grid place-items-center">
            <BarChart3 className="w-4 h-4" aria-hidden="true" />
          </span>
          <div className="flex flex-col gap-1.5">
            <h3 className="text-lg font-semibold text-fg text-balance">
              Inspect the real experiments, ablations, and failure cases
            </h3>
            <p className="text-sm text-[var(--muted)] leading-relaxed text-pretty">
              V10→V13 ablations, the rejected negative result, the expanded N=36 benchmark, and the
              frozen held-out split — archived with full methodology and per-question breakdowns.
            </p>
          </div>
        </div>
        <Link
          href="/benchmarks"
          className="btn-brand shrink-0 inline-flex items-center gap-2 h-11 px-5 rounded-md text-sm font-semibold"
        >
          Benchmarks Lab
          <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>
    </section>
  );
}
