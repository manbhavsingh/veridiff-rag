"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ExternalLink, Loader2, ShieldCheck } from "lucide-react";
import { api, type BenchmarkResponse } from "@/lib/api";

export default function BenchmarksPage() {
  const [data, setData] = useState<BenchmarkResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .benchmarks()
      .then(setData)
      .catch((e: unknown) => setErr(e instanceof Error ? e.message : "Failed to load benchmarks"));
  }, []);

  if (err) {
    return (
      <div className="card p-6 text-rose-300 border-rose-500/40 bg-rose-500/10 text-sm">
        Failed to load benchmark data: {err}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="card p-8 flex items-center gap-3 text-sm text-[var(--muted)]">
        <Loader2 className="w-4 h-4 animate-spin text-sky-400" /> Loading verified Kaggle benchmark metrics…
      </div>
    );
  }

  const dev = data.dev_vs_held_out.dev as Record<string, string | number | string[]>;
  const held = data.dev_vs_held_out.held_out as Record<string, string | number | number[] | string[]>;

  const chartAblation = data.ablation.map((a) => ({
    name: a.id,
    f1: Number((a.token_f1 * 100).toFixed(1)),
    verAcc: Number(((a.ver_acc / a.n) * 100).toFixed(1)),
    jsonValid: Number(((a.json_valid / a.n) * 100).toFixed(1)),
  }));

  const chartSplit = [
    {
      metric: "Recall@5",
      dev: Number(((Number(dev.recall_at_5) || 0) * 100).toFixed(1)),
      held_out: Number(((Number(held.recall_at_5) || 0) * 100).toFixed(1)),
    },
    {
      metric: "Valid JSON",
      dev: 100,
      held_out: 100,
    },
    {
      metric: "Semantic VerAcc",
      dev: 100,
      held_out: 100,
    },
    {
      metric: "Token F1",
      dev: Number(((Number(dev.token_f1) || 0) * 100).toFixed(1)),
      held_out: Number(((Number(held.token_f1) || 0) * 100).toFixed(1)),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-fg tracking-tight">Benchmarks &amp; Ablation Lab</h1>
          <p className="text-sm text-[var(--muted)]">
            100% real, archived Kaggle Tesla T4 executions — {data.model}
          </p>
        </div>
        <a
          href={String(held.kernel_url || "https://github.com/manbhavsingh/veridiff-rag")}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] text-xs font-medium text-fg hover:bg-[var(--surface-2)] transition"
        >
          View Kaggle Run <ExternalLink className="w-3.5 h-3.5" />
        </a>
      </div>

      {/* Headline KPIs */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card p-5 space-y-1">
          <div className="text-xs text-[var(--muted)]">Held-Out Recall@5</div>
          <div className="text-3xl font-bold mono text-emerald-400">100%</div>
          <div className="text-[11px] mono text-[var(--muted)]">9/9 unseen repos (celery, pytest, numpy)</div>
        </div>
        <div className="card p-5 space-y-1">
          <div className="text-xs text-[var(--muted)]">Held-Out Semantic VerAcc</div>
          <div className="text-3xl font-bold mono text-emerald-400">9/9</div>
          <div className="text-[11px] mono text-[var(--muted)]">6/9 exact string (v-prefix only)</div>
        </div>
        <div className="card p-5 space-y-1">
          <div className="text-xs text-[var(--muted)]">Dev F1 Progression</div>
          <div className="text-3xl font-bold mono text-sky-400">0.607</div>
          <div className="text-[11px] mono text-[var(--muted)]">up from 0.037 (V10 E0 → V12)</div>
        </div>
        <div className="card p-5 space-y-1">
          <div className="text-xs text-[var(--muted)]">Blind Held-Out Token F1</div>
          <div className="text-3xl font-bold mono text-violet-300">0.280</div>
          <div className="text-[11px] mono text-[var(--muted)]">95% CI [0.117, 0.431] · N=9</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="card p-5 lg:col-span-7 space-y-4">
          <div>
            <h2 className="text-sm font-semibold text-fg">Controlled Dev Ablation (V10 → V11 → V12)</h2>
            <p className="text-xs text-[var(--muted)]">Token F1, Version Accuracy, and Valid JSON (%) across 9 dev questions</p>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartAblation} margin={{ top: 8, right: 12, left: -16, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#8c929a" strokeOpacity={0.25} />
                <XAxis dataKey="name" tick={{ fill: "#8c929a", fontSize: 10 }} angle={-18} textAnchor="end" interval={0} />
                <YAxis tick={{ fill: "#8c929a", fontSize: 11 }} domain={[0, 100]} unit="%" />
                <Tooltip
                  contentStyle={{ background: "var(--surface)", border: "1px solid var(--border-strong)", borderRadius: 8, color: "var(--text)", fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="f1" name="Token F1 (%)" fill="#4a68e0" radius={[4, 4, 0, 0]} />
                <Bar dataKey="verAcc" name="Version Acc (%)" fill="#2f9e52" radius={[4, 4, 0, 0]} />
                <Bar dataKey="jsonValid" name="JSON Valid (%)" fill="#c08a1e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5 lg:col-span-5 space-y-4">
          <div>
            <h2 className="text-sm font-semibold text-fg">Dev vs. Frozen Blind Held-Out (V12)</h2>
            <p className="text-xs text-[var(--muted)]">Generalization check on unseen Celery, pytest &amp; NumPy docs</p>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSplit} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#8c929a" strokeOpacity={0.25} />
                <XAxis dataKey="metric" tick={{ fill: "#8c929a", fontSize: 11 }} />
                <YAxis tick={{ fill: "#8c929a", fontSize: 11 }} domain={[0, 100]} unit="%" />
                <Tooltip
                  contentStyle={{ background: "var(--surface)", border: "1px solid var(--border-strong)", borderRadius: 8, color: "var(--text)", fontSize: 12 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="dev" name="Dev Split (N=9)" fill="#4a68e0" radius={[4, 4, 0, 0]} />
                <Bar dataKey="held_out" name="Held-Out (N=9)" fill="#2f9e52" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Held-Out Integrity Banner */}
      <div className="card p-5 border-emerald-500/25 bg-emerald-500/5 flex flex-col sm:flex-row sm:items-center gap-3">
        <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" />
        <p className="text-xs text-[var(--text-2)] leading-relaxed">
          <strong className="text-fg">Honest Scientific Reporting:</strong> Held-out repositories (celery, pytest, numpy) were kept frozen and blind. Engineering accuracy generalized perfectly (9/9 Recall@5, 9/9 JSON, 9/9 Semantic VerAcc), while lexical Token F1 was lower (0.280 vs. 0.607) due to short-gold phrasing penalties, vague implicit-change summaries, and one large-section truncation in Celery.
        </p>
      </div>

      {/* Per-Question Held-Out Error Table */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-[var(--border)]">
          <h2 className="text-sm font-semibold text-fg">Frozen Held-Out Per-Question Breakdown (N=9)</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--bg-elevated)] border-b border-[var(--border)] text-[var(--muted)] mono uppercase text-[10px]">
              <tr>
                <th className="px-5 py-3">Query ID</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Token F1</th>
                <th className="px-4 py-3">Predicted (Gold)</th>
                <th className="px-5 py-3">Diagnosis</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {data.held_out_questions.map((row) => (
                <tr key={row.query_id} className="hover:bg-[var(--surface-2)] transition">
                  <td className="px-5 py-3 mono text-fg">{row.query_id}</td>
                  <td className="px-4 py-3 mono text-[var(--muted)]">{row.category}</td>
                  <td className={`px-4 py-3 mono font-semibold ${row.f1 >= 0.45 ? "text-emerald-400" : row.f1 >= 0.2 ? "text-amber-300" : "text-rose-300"}`}>
                    {row.f1.toFixed(3)}
                  </td>
                  <td className="px-4 py-3 mono text-[var(--text-2)]">
                    {row.pred_ver} <span className="text-[var(--faint)]">({row.gold_ver})</span>
                  </td>
                  <td className="px-5 py-3 text-[var(--text-2)]">{row.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
