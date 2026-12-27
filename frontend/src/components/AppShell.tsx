"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Code2,
  FilePlus2,
  GitCompareArrows,
  Github,
  Home,
  Menu,
  SearchCheck,
  X,
} from "lucide-react";
import { api, type HealthResponse } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: Home },
  { href: "/ask", label: "Ask & Verify", icon: SearchCheck },
  { href: "/corpus", label: "Version Lineage", icon: GitCompareArrows },
  { href: "/benchmarks", label: "Benchmarks Lab", icon: BarChart3 },
  { href: "/ingest", label: "Add Document", icon: FilePlus2 },
  { href: "/sandbox", label: "Diff Sandbox", icon: Code2 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .health()
      .then((h) => active && setHealth(h))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [pathname]);

  const isActive = (href: string) => {
    const clean = (pathname || "/").replace(/\/$/, "") || "/";
    return clean === href;
  };

  return (
    <div className="min-h-screen flex flex-col dot-grid">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-40 h-16 border-b border-[var(--border)] bg-[var(--bg)]/85 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto h-full px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6 min-w-0">
            <Link href="/" className="flex items-center gap-2.5 shrink-0 group">
              <div className="w-8 h-8 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-2)] grid place-items-center group-hover:border-sky-400/50 transition">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <path
                    d="M4 7h16M4 12h9M4 17h12"
                    stroke="#f4f6fb"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                  />
                  <circle cx="18.5" cy="12" r="2.8" fill="#10b981" />
                </svg>
              </div>
              <div className="leading-tight">
                <div className="text-sm font-bold tracking-tight text-white">VeriDiff-RAG</div>
                <div className="text-[10px] mono text-[var(--muted)]">bitemporal engine</div>
              </div>
            </Link>

            <nav className="hidden lg:flex items-center gap-1">
              {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
                const active = isActive(href);
                return (
                  <Link
                    key={href}
                    href={href}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      active
                        ? "bg-[var(--surface-2)] text-white border border-[var(--border-strong)]"
                        : "text-[var(--muted)] hover:text-white hover:bg-[var(--surface)] border border-transparent"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {health ? (
              <div className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] mono border border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                <Activity className="w-3 h-3" />
                {health.index_stats.documents} docs · {health.llm_enabled ? health.llm_model : "evidence-only"}
              </div>
            ) : (
              <div className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] mono border border-[var(--border)] bg-[var(--surface)] text-[var(--muted)]">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                Connecting API
              </div>
            )}

            <a
              href="https://github.com/manbhavsingh/veridiff-rag"
              target="_blank"
              rel="noopener noreferrer"
              className="w-8 h-8 rounded-lg border border-[var(--border)] bg-[var(--surface)] grid place-items-center text-[var(--muted)] hover:text-white hover:border-[var(--border-strong)] transition"
              title="GitHub repository"
            >
              <Github className="w-4 h-4" />
            </a>

            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="lg:hidden w-8 h-8 rounded-lg border border-[var(--border)] bg-[var(--surface)] grid place-items-center text-[var(--muted)] hover:text-white"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Mobile Menu */}
        {mobileOpen && (
          <div className="lg:hidden border-t border-[var(--border)] bg-[var(--bg-elevated)] px-4 py-3 grid grid-cols-2 gap-1.5">
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const active = isActive(href);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium ${
                    active
                      ? "bg-[var(--surface-2)] text-white border border-[var(--border-strong)]"
                      : "text-[var(--muted)] border border-transparent"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {label}
                </Link>
              );
            })}
          </div>
        )}
      </header>

      <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 py-8">{children}</main>

      <footer className="border-t border-[var(--border)] py-6 mt-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[var(--muted)]">
          <div className="mono">
            VeriDiff-RAG · Deterministic structural diffing &amp; bitemporal SQLite/FTS5 retrieval
          </div>
          <div className="flex items-center gap-4">
            <Link href="/benchmarks" className="hover:text-white transition">
              Verified Benchmarks
            </Link>
            <Link href="/ask" className="hover:text-white transition">
              Workbench
            </Link>
            <a
              href="https://github.com/manbhavsingh/veridiff-rag"
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-white transition"
            >
              GitHub ↗
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
