"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Github, Menu, Moon, Sun, X } from "lucide-react";
import { api, type HealthResponse } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Overview" },
  { href: "/ask", label: "Ask & Verify" },
  { href: "/corpus", label: "Lineage" },
  { href: "/sandbox", label: "Diff Sandbox" },
  { href: "/ingest", label: "Add Document" },
  { href: "/benchmarks", label: "Benchmarks" },
];

const REPO_URL = "https://github.com/manbhavsingh/veridiff-rag";

function Wordmark() {
  return (
    <Link href="/" className="flex items-center gap-2.5 shrink-0" aria-label="VeriDiff-RAG home">
      <span
        aria-hidden="true"
        className="mono grid grid-cols-2 w-8 h-8 rounded-lg overflow-hidden border border-[var(--border-strong)] text-[11px] font-semibold leading-none"
      >
        <span className="grid place-items-center bg-removed/10 text-removed">−</span>
        <span className="grid place-items-center bg-added/10 text-added">+</span>
      </span>
      <span className="flex flex-col leading-tight">
        <span className="text-sm font-semibold tracking-tight text-fg">VeriDiff-RAG</span>
        <span className="mono text-[10px] text-[var(--muted)]">version-aware retrieval</span>
      </span>
    </Link>
  );
}

function HealthBadge({ health }: { health: HealthResponse | null }) {
  if (!health) {
    return (
      <span className="hidden sm:inline-flex items-center gap-2 h-9 px-3.5 rounded-full border border-[var(--border)] bg-[var(--surface)] mono text-[11px] text-[var(--muted)]">
        <span className="w-1.5 h-1.5 rounded-full bg-unknown animate-pulse" aria-hidden="true" />
        connecting
      </span>
    );
  }
  return (
    <span
      className="hidden sm:inline-flex items-center gap-2 h-9 px-3.5 rounded-full border border-[var(--border)] bg-[var(--surface)] mono text-[11px] text-[var(--text-2)]"
      title="API status"
    >
      <span className="w-1.5 h-1.5 rounded-full bg-added" aria-hidden="true" />
      {health.index_stats.documents} docs
      <span className="text-[var(--faint)]" aria-hidden="true">
        /
      </span>
      {health.llm_enabled ? health.llm_model : "evidence-only"}
    </span>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">("light");

  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "dark" ? "dark" : "light");
  }, []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("vd_theme", next);
    } catch {}
  }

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

  const iconButton =
    "w-9 h-9 rounded-full border border-[var(--border)] bg-[var(--surface)] grid place-items-center text-[var(--muted)] hover:text-fg hover:border-[var(--border-strong)] transition cursor-pointer";

  return (
    <div className="min-h-screen flex flex-col ruled">
      <header className="sticky top-0 z-40 px-3 sm:px-4 pt-3">
        <div
          className="max-w-7xl mx-auto h-14 pl-3 pr-2 sm:pl-4 flex items-center justify-between gap-6 rounded-2xl border border-[var(--border)] backdrop-blur-xl"
          style={{ background: "var(--header-bg)", boxShadow: "inset 0 1px 0 var(--highlight), var(--card-shadow)" }}
        >
          <Wordmark />

          <nav aria-label="Primary" className="hidden lg:flex items-center gap-0.5 p-1 rounded-full bg-[var(--bg)]/60 border border-[var(--border)]">
            {NAV_ITEMS.map(({ href, label }) => {
              const active = isActive(href);
              return (
                <Link
                  key={href}
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={`h-8 flex items-center whitespace-nowrap px-2.5 xl:px-3.5 rounded-full text-[13px] font-medium transition ${
                    active
                      ? "bg-[var(--surface)] text-fg shadow-sm ring-1 ring-[var(--border)]"
                      : "text-[var(--muted)] hover:text-fg"
                  }`}
                >
                  {label}
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2 shrink-0">
            <HealthBadge health={health} />

            <button
              type="button"
              onClick={toggleTheme}
              className={iconButton}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <a href={REPO_URL} target="_blank" rel="noopener noreferrer" className={iconButton} aria-label="GitHub repository">
              <Github className="w-4 h-4" />
            </a>

            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className={`lg:hidden ${iconButton}`}
              aria-label="Toggle navigation"
              aria-expanded={mobileOpen}
            >
              {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <nav
            aria-label="Mobile"
            className="lg:hidden max-w-7xl mx-auto mt-2 card p-2 grid grid-cols-2 gap-1"
          >
            {NAV_ITEMS.map(({ href, label }) => {
              const active = isActive(href);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setMobileOpen(false)}
                  aria-current={active ? "page" : undefined}
                  className={`px-3 py-2.5 rounded-md text-sm font-medium ${
                    active ? "bg-accent/10 text-accent" : "text-[var(--text-2)]"
                  }`}
                >
                  {label}
                </Link>
              );
            })}
          </nav>
        )}
      </header>

      <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 py-10 lg:py-14">{children}</main>

      <footer className="mt-16 border-t border-[var(--border)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[var(--muted)]">
          <p className="mono">Deterministic structural diffing · bitemporal SQLite/FTS5 retrieval</p>
          <div className="flex items-center gap-5">
            <Link href="/benchmarks" className="hover:text-fg transition">
              Benchmarks
            </Link>
            <Link href="/ask" className="hover:text-fg transition">
              Workbench
            </Link>
            <a href={REPO_URL} target="_blank" rel="noopener noreferrer" className="hover:text-fg transition">
              GitHub
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
