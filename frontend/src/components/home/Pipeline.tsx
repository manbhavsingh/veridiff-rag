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
    <section id="pipeline" className="scroll-mt-28 grid lg:grid-cols-12 gap-10 lg:gap-16">
      <div className="lg:col-span-4">
        <div className="lg:sticky lg:top-28 flex flex-col gap-4">
          <p className="eyebrow">Pipeline</p>
          <h2 className="text-3xl sm:text-4xl font-semibold tracking-[-0.03em] leading-tight text-fg text-balance">
            From evolving docs to verified answers
          </h2>
          <p className="text-[15px] text-[var(--muted)] leading-relaxed text-pretty">
            Every stage before the final answer is deterministic, inspectable, and CPU-only — so you
            always know which version and character span backed a claim.
          </p>
          <ul className="mono mt-2 flex flex-col gap-2 text-xs text-[var(--muted)]">
            <li className="flex items-center gap-2.5">
              <span className="w-2 h-2 rounded-full bg-[var(--border-strong)]" aria-hidden="true" />
              Steps 1–5 · deterministic
            </li>
            <li className="flex items-center gap-2.5">
              <span className="w-2 h-2 rounded-full bg-accent" aria-hidden="true" />
              Step 6 · language model
            </li>
            <li className="flex items-center gap-2.5">
              <span className="w-2 h-2 rounded-full bg-added" aria-hidden="true" />
              Step 7 · verification guard
            </li>
          </ul>
        </div>
      </div>

      <ol className="lg:col-span-8 relative flex flex-col">
        <span
          aria-hidden="true"
          className="absolute left-[19px] top-6 bottom-6 w-px bg-gradient-to-b from-[var(--border-strong)] via-[var(--border-strong)] to-transparent"
        />
        {STEPS.map(({ title, plain, tech }, i) => {
          const isModel = i === 5;
          const isGuard = i === 6;
          const node = isModel
            ? "border-accent/50 bg-accent/15 text-accent"
            : isGuard
              ? "border-added/50 bg-added/15 text-added"
              : "border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text-2)]";
          return (
            <li key={title} className="relative grid grid-cols-[2.5rem_1fr] gap-5 pb-4 last:pb-0">
              <span
                className={`mono relative z-10 mt-5 w-10 h-10 rounded-full grid place-items-center text-xs font-medium border ${node}`}
                aria-hidden="true"
              >
                {String(i + 1).padStart(2, "0")}
              </span>
              <div className="card card-hover p-5 sm:p-6 flex flex-col gap-2 min-w-0">
                <h3 className="text-[17px] font-semibold tracking-tight text-fg">{title}</h3>
                <p className="text-sm text-[var(--text-2)] leading-relaxed">{plain}</p>
                <p className="mono mt-1 w-fit max-w-full text-[11.5px] text-[var(--muted)] px-2 py-1 rounded-md bg-[var(--surface-2)] border border-[var(--border)] break-words">
                  {tech}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
