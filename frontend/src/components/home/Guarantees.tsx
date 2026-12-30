import { Fingerprint, Clock3, SearchX, GitMerge } from "lucide-react";

const GUARANTEES = [
  {
    title: "Deterministic-first indexing",
    desc: "Parsing, SHA-256 deduplication, structural diffing, and FTS5 indexing never depend on an LLM or GPU. The same input always yields the same index and character offsets.",
    icon: Fingerprint,
  },
  {
    title: "Two-clock bitemporal lineage",
    desc: "Separating valid time from recorded time lets you audit why an answer was given in the past — even after late updates arrive.",
    icon: Clock3,
  },
  {
    title: "Verified absence ≠ missing search hit",
    desc: "Standard RAG treats “not retrieved” as “doesn’t exist.” VeriDiff checks the full version snapshot before labeling anything VERIFIED_ABSENT; otherwise it stays UNKNOWN.",
    icon: SearchX,
  },
  {
    title: "Supersession before contradiction",
    desc: "Resolving same-document version history first stops old and new releases from looking like contradictory facts.",
    icon: GitMerge,
  },
];

export function Guarantees() {
  return (
    <section className="flex flex-col gap-10">
      <div className="max-w-2xl flex flex-col gap-4">
        <p className="eyebrow">Research contributions</p>
        <h2 className="text-3xl sm:text-4xl font-semibold tracking-[-0.03em] leading-tight text-fg text-balance">
          Four guarantees ordinary vector pipelines skip
        </h2>
      </div>

      <div className="grid sm:grid-cols-2 gap-4">
        {GUARANTEES.map(({ title, desc, icon: Icon }) => (
          <div key={title} className="card card-hover group p-7 sm:p-8 flex flex-col gap-5">
            <span className="w-11 h-11 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] grid place-items-center text-[var(--text-2)] group-hover:text-accent group-hover:border-accent/40 transition">
              <Icon className="w-5 h-5" aria-hidden="true" />
            </span>
            <div className="flex flex-col gap-2">
              <h3 className="text-lg font-semibold tracking-tight text-fg">{title}</h3>
              <p className="text-sm text-[var(--muted)] leading-relaxed">{desc}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
