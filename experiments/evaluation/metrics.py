"""Deterministic multi-metric evaluator for VeriDiff-RAG answers.

Complements lexical Token F1 with metrics that reflect real documentation QA
correctness without hiding genuine failures:
- Multiset Token F1 (`[a-z0-9_]+`)
- Stopword-filtered Core Gold Recall (avoids unfairly zeroing short gold answers like "True.")
- Identifier / API Symbol Recall (dotted paths, snake_case, camelCase, versions)
- Exact-string AND semantic version accuracy (`v2.0.0` == `2.0.0`)
- Temporal leakage detection (flags historical answers mentioning future versions)
- Repository-cluster bootstrap 95% confidence intervals
"""

from __future__ import annotations

import random
import re
from collections import Counter
from typing import Any, Mapping, Sequence

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_IDENT_RE = re.compile(
    r"\b(?:[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z0-9_.]+|[A-Za-z]+_[A-Za-z0-9_]+|[A-Z][a-z]+[A-Z][A-Za-z0-9]*|v?\d+\.\d+(?:\.\d+)?)\b"
)
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
    "it", "of", "on", "or", "that", "the", "to", "was", "were", "with",
})


def tokenize_alnum(text: str | None) -> list[str]:
    return _TOKEN_RE.findall((text or "").casefold())


def token_f1(prediction: str | None, gold: str | None) -> float:
    pred_toks = tokenize_alnum(prediction)
    gold_toks = tokenize_alnum(gold)
    if not pred_toks and not gold_toks:
        return 1.0
    if not pred_toks or not gold_toks:
        return 0.0
    overlap = sum((Counter(pred_toks) & Counter(gold_toks)).values())
    if overlap == 0:
        return 0.0
    prec = overlap / len(pred_toks)
    rec = overlap / len(gold_toks)
    return 2.0 * prec * rec / (prec + rec)


def core_recall(prediction: str | None, gold: str | None) -> float:
    """Stopword-filtered token recall of gold content inside prediction."""
    gold_core = {t for t in tokenize_alnum(gold) if t not in _STOPWORDS}
    if not gold_core:
        return 1.0
    pred_set = set(tokenize_alnum(prediction))
    return len(gold_core & pred_set) / len(gold_core)


def extract_identifiers(text: str | None) -> set[str]:
    """Extract API-like identifiers and dotted/version tokens (lowercased)."""
    return {m.casefold() for m in _IDENT_RE.findall(text or "")}


def identifier_recall(prediction: str | None, gold: str | None) -> float | None:
    """Return recall over gold API/version identifiers, or None if gold has none."""
    gold_ids = extract_identifiers(gold)
    if not gold_ids:
        return None
    pred_text = (prediction or "").casefold()
    hits = sum(1 for ident in gold_ids if ident in pred_text)
    return hits / len(gold_ids)


def normalize_version_label(label: str | None) -> str:
    s = str(label or "").strip().casefold()
    s = re.sub(r"^(?:version|ver)\s+", "", s).strip()
    return s.lstrip("v")


def semantic_version_match(predicted: str | None, gold: str | None) -> bool:
    if not predicted or not gold:
        return False
    p = normalize_version_label(predicted)
    g = normalize_version_label(gold)
    if p == g:
        return True
    # Allow trailing .0 equivalence only when major.minor match (e.g. "2.0" vs "2.0.0").
    def _strip_zero(v: str) -> str:
        parts = v.split(".")
        while len(parts) > 2 and parts[-1] == "0":
            parts.pop()
        return ".".join(parts)

    return _strip_zero(p) == _strip_zero(g)


def check_temporal_leakage(
    answer_text: str | None,
    future_versions: Sequence[str],
) -> list[str]:
    """Flag future version labels mentioned inside a historical answer."""
    text = (answer_text or "").casefold()
    if not text:
        return []
    leaked: list[str] = []
    for ver in future_versions:
        norm = normalize_version_label(ver)
        if not norm:
            continue
        if re.search(rf"(?<![0-9.]){re.escape(norm)}(?![0-9.])", text):
            leaked.append(ver)
    return leaked


def repo_cluster_bootstrap_ci(
    scores_by_repo: Mapping[str, Sequence[float]],
    *,
    n_draws: int = 10_000,
    seed: int = 20261224,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Deterministic cluster bootstrap CI resampling repositories with replacement."""
    repos = sorted(k for k, v in scores_by_repo.items() if v)
    if not repos:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_draws):
        sample: list[float] = []
        for _ in range(len(repos)):
            chosen = repos[rng.randrange(len(repos))]
            sample.extend(scores_by_repo[chosen])
        means.append(sum(sample) / len(sample))
    means.sort()
    lo_idx = int((alpha / 2.0) * (len(means) - 1))
    hi_idx = int((1.0 - alpha / 2.0) * (len(means) - 1))
    return (round(means[lo_idx], 4), round(means[hi_idx], 4))


def evaluate_predictions(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate exact numerators, denominators, and spreads over evaluation rows.

    Expected row keys:
      - `repo`: repository name (str)
      - `pred_text`: predicted answer string (str | None)
      - `gold_text`: gold reference answer string (str)
      - `pred_version`: predicted effective_version (str | None)
      - `gold_version`: gold effective_version (str)
      - `json_valid`: bool
      - `future_versions`: optional list[str] for historical leakage check
    """
    n = len(rows)
    if n == 0:
        return {"n": 0}

    f1_scores: list[float] = []
    core_scores: list[float] = []
    id_scores: list[float] = []
    by_repo: dict[str, list[float]] = {}
    json_ok = 0
    exact_ver_ok = 0
    sem_ver_ok = 0
    leak_count = 0

    for r in rows:
        f1 = token_f1(r.get("pred_text"), r.get("gold_text"))
        f1_scores.append(f1)
        core_scores.append(core_recall(r.get("pred_text"), r.get("gold_text")))
        id_rec = identifier_recall(r.get("pred_text"), r.get("gold_text"))
        if id_rec is not None:
            id_scores.append(id_rec)
        repo = str(r.get("repo") or "unknown")
        by_repo.setdefault(repo, []).append(f1)
        if r.get("json_valid"):
            json_ok += 1
        pv = str(r.get("pred_version") or "")
        gv = str(r.get("gold_version") or "")
        if pv == gv and gv:
            exact_ver_ok += 1
        if semantic_version_match(pv, gv):
            sem_ver_ok += 1
        if check_temporal_leakage(r.get("pred_text"), r.get("future_versions") or ()):
            leak_count += 1

    return {
        "n": n,
        "mean_token_f1": round(sum(f1_scores) / n, 4),
        "token_f1_ci95": list(repo_cluster_bootstrap_ci(by_repo)),
        "mean_core_recall": round(sum(core_scores) / n, 4),
        "mean_identifier_recall": round(sum(id_scores) / len(id_scores), 4) if id_scores else None,
        "identifier_recall_n": len(id_scores),
        "json_valid": f"{json_ok}/{n}",
        "exact_version_accuracy": f"{exact_ver_ok}/{n}",
        "semantic_version_accuracy": f"{sem_ver_ok}/{n}",
        "temporal_leakage_count": leak_count,
    }
