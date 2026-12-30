const GUARANTEES = [
  {
    title: "Deterministic-first indexing",
    desc: "Parsing, SHA-256 deduplication, structural diffing, and FTS5 indexing never depend on an LLM or GPU. The same input always yields the same index and character offsets.",
  },
  {
    title: "Two-clock bitemporal lineage",
    desc: "Separating valid time from recorded time lets you audit why an answer was given in the past — even after late updates arrive.",
  },
  {
    title: "Verified absence ≠ missing search hit",
    desc: "Standard RAG treats “not retrieved” as “doesn’t exist.” VeriDiff checks the full version snapshot before labeling anything VERIFIED_ABSENT; otherwise it stays UNKNOWN.",
  },
  {
    title: "Supersession before contradiction",
    desc: "Resolving same-document version history first stops old and new releases from looking like contradictory facts.",
  },
];

export function Guarantees() {
  return (
    <section className="flex flex-col gap-8">
      <div className="max-w-2xl flex flex-col gap-2">
        <p className="mono text-xs uppercase tracking-wider text-accent">Research contributions</p>
        <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-fg text-balance">
          Four guarantees ordinary vector pipelines skip
        </h2>
      </div>

      <div className="grid sm:grid-cols-2 border-t border-l border-[var(--border)] rounded-lg overflow-hidden bg-[var(--surface)]">
        {GUARANTEES.map(({ title, desc }) => (
          <div key={title} className="p-6 sm:p-8 border-r border-b border-[var(--border)] flex flex-col gap-2">
            <h3 className="font-semibold text-fg">{title}</h3>
            <p className="text-sm text-[var(--muted)] leading-relaxed">{desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
