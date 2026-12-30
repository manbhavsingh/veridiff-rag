const STEPS = [
  {
    title: "Structure-aware parsing",
    plain:
      "Documents are split by headings — never blindly chopped every 500 tokens — keeping breadcrumb paths and exact character offsets intact.",
    tech: "Markdown & reST heading parser · ignores code-fence comments",
  },
  {
    title: "Fingerprint & structural diff",
    plain:
      "Each new version is hashed with SHA-256 to avoid duplicates, then compared section-by-section, line-by-line against the prior version.",
    tech: "Myers diff · ADDED / REMOVED / MODIFIED delta units",
  },
  {
    title: "Bitemporal SQLite storage",
    plain:
      "Old versions are never overwritten. Every snapshot keeps two clocks: when a fact was true in the world, and when the system learned it.",
    tech: "[valid_from, valid_to) · [recorded_from, recorded_to)",
  },
  {
    title: "Dual-path retrieval + RRF",
    plain:
      "Current and historical questions search active sections only. Change questions search sections and pre-computed diffs, fused by rank.",
    tech: "SQLite FTS5 BM25 · Reciprocal Rank Fusion 1 / (60 + rank)",
  },
  {
    title: "Evidence reconstruction",
    plain:
      "Before any model is called, each side of a change is labeled as found, proven absent across the full snapshot, or unknown.",
    tech: "PRESENT · VERIFIED_ABSENT · UNKNOWN with provenance",
  },
  {
    title: "Structured answer generation",
    plain:
      "An LLM reads only the time-verified evidence and responds in a strict 5-key JSON structure instead of a free-form paragraph.",
    tech: "{ change, before, after, effective_version, evidence_ids }",
  },
  {
    title: "Deterministic validation",
    plain:
      "Python checks every answer before display: valid keys, real cited evidence IDs, and an effective version that matches the cited snippet.",
    tech: "Schema + citation + temporal-version guard",
  },
];

export function Pipeline() {
  return (
    <section id="pipeline" className="scroll-mt-24 grid lg:grid-cols-12 gap-10">
      <div className="lg:col-span-4">
        <div className="lg:sticky lg:top-28 flex flex-col gap-3">
          <p className="mono text-xs uppercase tracking-wider text-accent">Pipeline</p>
          <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-fg text-balance">
            From evolving docs to verified answers
          </h2>
          <p className="text-sm text-[var(--muted)] leading-relaxed text-pretty">
            Every stage before the final answer is deterministic, inspectable, and CPU-only — so you
            always know which version and character span backed a claim.
          </p>
          <div className="mono mt-2 inline-flex w-fit items-center gap-2 text-[11px] text-[var(--muted)]">
            <span className="px-1.5 py-0.5 rounded border border-[var(--border)] bg-[var(--surface)]">1–5</span>
            deterministic
            <span className="px-1.5 py-0.5 rounded border border-accent/30 bg-accent/10 text-accent">6</span>
            model
            <span className="px-1.5 py-0.5 rounded border border-[var(--border)] bg-[var(--surface)]">7</span>
            guard
          </div>
        </div>
      </div>

      <ol className="lg:col-span-8 card divide-y divide-[var(--border)]">
        {STEPS.map(({ title, plain, tech }, i) => {
          const isModelStep = i === 5;
          return (
            <li key={title} className="grid grid-cols-[2.75rem_1fr] gap-4 p-5 sm:p-6">
              <span
                className={`mono w-9 h-9 rounded-md grid place-items-center text-xs font-semibold border ${
                  isModelStep
                    ? "border-accent/30 bg-accent/10 text-accent"
                    : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-2)]"
                }`}
                aria-hidden="true"
              >
                {i + 1}
              </span>
              <div className="flex flex-col gap-1.5 min-w-0">
                <h3 className="font-semibold text-fg">{title}</h3>
                <p className="text-sm text-[var(--text-2)] leading-relaxed">{plain}</p>
                <p className="mono text-[11.5px] text-[var(--muted)] pt-1 break-words">{tech}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
