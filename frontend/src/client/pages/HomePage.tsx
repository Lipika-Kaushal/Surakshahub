import { useMemo, useState } from "react";
import { Link } from "react-router";
import { catalogApi } from "../../shared/api/endpoints";
import type { Category } from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatINR } from "../../shared/utils/format";

const CATEGORIES: (Category | "ALL")[] = ["ALL", "HEALTH", "LIFE", "MOTOR", "TRAVEL"];

function compareAmounts(left: string, right: string): number {
  const [leftWhole = "0", leftFraction = ""] = left.split(".");
  const [rightWhole = "0", rightFraction = ""] = right.split(".");
  const wholeDifference = BigInt(leftWhole || "0") - BigInt(rightWhole || "0");
  if (wholeDifference !== 0n) return wholeDifference < 0n ? -1 : 1;
  const precision = Math.max(leftFraction.length, rightFraction.length);
  const leftMinor = BigInt(leftFraction.padEnd(precision, "0") || "0");
  const rightMinor = BigInt(rightFraction.padEnd(precision, "0") || "0");
  return leftMinor < rightMinor ? -1 : leftMinor > rightMinor ? 1 : 0;
}

export default function HomePage() {
  const [category, setCategory] = useState<Category | "ALL">("ALL");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState<"featured" | "name" | "cover">("featured");
  const { data, error, loading } = useAsync(
    () => catalogApi.list(category === "ALL" ? undefined : category),
    [category],
  );
  const plans = useMemo(() => {
    const term = search.trim().toLowerCase();
    const filtered = (data?.items ?? []).filter((plan) =>
      [plan.name, plan.insurer_name, plan.category, plan.description, ...plan.features]
        .join(" ")
        .toLowerCase()
        .includes(term),
    );
    if (sortBy === "name") return [...filtered].sort((a, b) => a.name.localeCompare(b.name));
    if (sortBy === "cover") {
      return [...filtered].sort((a, b) => compareAmounts(a.min_sum_insured, b.min_sum_insured));
    }
    return filtered;
  }, [data, search, sortBy]);

  return (
    <>
      <section className="hero marketplace-hero">
        <div className="hero-copy">
          <p className="eyebrow">COVER, MADE CLEAR</p>
          <h1>Find cover that fits your life.</h1>
          <p>Compare plans, understand your estimated premium, and complete your application online.</p>
          <a className="button hero-button" href="#plans">Explore plans <span aria-hidden="true">↓</span></a>
        </div>
        <div className="hero-visual" aria-hidden="true">
          <div className="hero-orbit orbit-one" />
          <div className="hero-orbit orbit-two" />
          <div className="hero-shield">✓</div>
          <div className="hero-caption">Your next step,<br /><strong>with confidence.</strong></div>
        </div>
      </section>

      <div className="trust-strip" aria-label="How SurakshaHub works">
        <div><span>01</span><strong>Compare plans</strong><small>Explore available cover</small></div>
        <div><span>02</span><strong>See an estimate</strong><small>Review the premium breakdown</small></div>
        <div><span>03</span><strong>Apply online</strong><small>Save your details securely</small></div>
        <div><span>04</span><strong>Manage your cover</strong><small>Track policies in one place</small></div>
      </div>

      <section className="plans-section" id="plans">
        <div className="section-heading">
          <div>
            <p className="eyebrow">A GOOD PLACE TO START</p>
            <h2>Explore insurance plans</h2>
            <p className="muted">Filter by cover type or search for a plan that matches your needs.</p>
          </div>
          <span className="result-count">{loading ? "Finding plans…" : `${plans.length} plan${plans.length === 1 ? "" : "s"}`}</span>
        </div>
        <div className="plan-controls">
          <label className="plan-search">
            <span className="sr-only">Search plans</span>
            <span aria-hidden="true">⌕</span>
            <input type="search" placeholder="Search plans, insurers, or benefits" value={search} onChange={(e) => setSearch(e.target.value)} />
          </label>
          <label className="sort-control">
            Sort by
            <select value={sortBy} onChange={(e) => setSortBy(e.target.value as typeof sortBy)}>
              <option value="featured">Featured</option>
              <option value="name">Plan name</option>
              <option value="cover">Lowest cover first</option>
            </select>
          </label>
        </div>
        <div className="tabs" role="tablist" aria-label="Filter by insurance type">
          {CATEGORIES.map((c) => (
            <button key={c} role="tab" aria-selected={category === c} className={category === c ? "tab active" : "tab"} onClick={() => setCategory(c)}>
              {c === "ALL" ? "All plans" : c.charAt(0) + c.slice(1).toLowerCase()}
            </button>
          ))}
        </div>
      <ErrorBanner error={error} />
      {loading ? <p aria-busy="true">Loading plans…</p> : null}
      {!loading && plans.length === 0 ? (
        <div className="empty-state card">
          <h3>{search ? "No plans match that search" : "No plans in this category yet"}</h3>
          <p className="muted">{search ? "Try a different search term or clear your filters." : "Check back soon for available plans."}</p>
          {search ? <button type="button" className="secondary" onClick={() => setSearch("")}>Clear search</button> : null}
        </div>
      ) : null}
        <div className="grid">
          {plans.map((p) => (
            <article key={p.id} className="card product product-card">
              <div className="product-card-top">
                <span className="pill">{p.category}</span>
                <span className="product-mark" aria-hidden="true">{p.category === "HEALTH" ? "+" : p.category === "LIFE" ? "♡" : p.category === "MOTOR" ? "↗" : "✦"}</span>
              </div>
              <h3>{p.name}</h3>
              <p className="muted insurer-name">{p.insurer_name}</p>
              <p>{p.description}</p>
              <ul>
                {p.features.slice(0, 3).map((f) => <li key={f}>{f}</li>)}
              </ul>
              <div className="product-meta">
                <span>Cover range</span>
                <strong>{formatINR(p.min_sum_insured)} – {formatINR(p.max_sum_insured)}</strong>
                <span>Eligible age</span>
                <strong>{p.min_age}–{p.max_age} years</strong>
              </div>
              <Link className="button product-cta" to={`/plans/${p.id}`}>View plan & estimate <span aria-hidden="true">→</span></Link>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}
