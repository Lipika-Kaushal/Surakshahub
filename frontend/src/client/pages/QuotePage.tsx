import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { catalogApi, quoteApi } from "../../shared/api/endpoints";
import type { QuoteOut, Rider } from "../../shared/api/types";
import { useAuth } from "../../shared/auth/AuthContext";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate, formatINR, humanize } from "../../shared/utils/format";

const RIDERS: Rider[] = ["CRITICAL_ILLNESS", "ACCIDENTAL_DEATH"];

export default function QuotePage() {
  const { productId = "" } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const product = useAsync(() => catalogApi.get(productId), [productId]);
  const [form, setForm] = useState({ age: 30, sum_insured: "", term_years: 0, smoker: false, riders: [] as Rider[] });
  const [quote, setQuote] = useState<QuoteOut | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const p = product.data;
  const ridersAllowed = p?.category === "HEALTH" || p?.category === "LIFE";

  async function calculate(e: FormEvent) {
    e.preventDefault();
    if (!p) return;
    setBusy(true);
    setError(null);
    try {
      setQuote(
        await quoteApi.create({
          product_id: p.id,
          age: form.age,
          sum_insured: form.sum_insured || p.min_sum_insured,
          term_years: form.term_years || (p.allowed_terms[0] ?? 1),
          smoker: form.smoker,
          riders: ridersAllowed ? form.riders : [],
        }),
      );
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  async function buy() {
    if (!quote) return;
    if (!user) {
      navigate("/login", { state: { from: `/plans/${productId}` } });
      return;
    }
    navigate(`/apply/${quote.id}`);
  }

  if (product.loading) return <p aria-busy="true">Loading plan…</p>;
  if (!p) return <ErrorBanner error={product.error ?? new Error("Plan not found")} />;

  return (
    <div className="two-col">
      <section className="card">
        <span className="pill">{p.category}</span>
        <h1>{p.name}</h1>
        <p className="muted">{p.insurer_name}</p>
        {user?.role === "CLIENT" ? <p><Link to={`/assistant?plan=${encodeURIComponent(p.id)}`}>Ask about this plan</Link></p> : null}
        <form onSubmit={(e) => void calculate(e)}>
          <label>
            Age of insured ({p.min_age}–{p.max_age})
            <input type="number" min={p.min_age} max={p.max_age} required value={form.age} onChange={(e) => setForm({ ...form, age: Number(e.target.value) })} />
          </label>
          <label>
            Sum insured (₹)
            <input type="number" min={Number(p.min_sum_insured)} max={Number(p.max_sum_insured)} step="1000" required placeholder={p.min_sum_insured} value={form.sum_insured} onChange={(e) => setForm({ ...form, sum_insured: e.target.value })} />
          </label>
          <label>
            Policy term
            <select value={form.term_years || (p.allowed_terms[0] ?? 1)} onChange={(e) => setForm({ ...form, term_years: Number(e.target.value) })}>
              {p.allowed_terms.map((t) => <option key={t} value={t}>{t} year{t > 1 ? "s" : ""}</option>)}
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={form.smoker} onChange={(e) => setForm({ ...form, smoker: e.target.checked })} /> Smoker / tobacco user
          </label>
          {ridersAllowed ? (
            <fieldset>
              <legend>Riders</legend>
              {RIDERS.map((r) => (
                <label key={r} className="check">
                  <input
                    type="checkbox"
                    checked={form.riders.includes(r)}
                    onChange={(e) =>
                      setForm({ ...form, riders: e.target.checked ? [...form.riders, r] : form.riders.filter((x) => x !== r) })
                    }
                  />{" "}
                  {humanize(r)}
                </label>
              ))}
            </fieldset>
          ) : null}
          <button type="submit" disabled={busy}>Calculate premium</button>
        </form>
      </section>
      <section className="card">
        <h2>Your quote</h2>
        <ErrorBanner error={error} />
        {quote ? (
          <>
            <table className="breakdown">
              <tbody>
                <tr><td>Base premium</td><td>{formatINR(quote.base_premium)}</td></tr>
                <tr><td>Age loading</td><td>{formatINR(quote.age_loading)}</td></tr>
                <tr><td>Smoker loading</td><td>{formatINR(quote.smoker_loading)}</td></tr>
                <tr><td>Riders</td><td>{formatINR(quote.rider_premium)}</td></tr>
                <tr><th>Annual premium</th><th>{formatINR(quote.annual_premium)}</th></tr>
                <tr><td>GST (18%)</td><td>{formatINR(quote.gst)}</td></tr>
                <tr className="total"><th>Total payable</th><th>{formatINR(quote.total_payable)}</th></tr>
              </tbody>
            </table>
            <p className="muted">Quote valid until {formatDate(quote.valid_until)}.</p>
            <button type="button" onClick={() => void buy()} disabled={busy}>
              {user ? "Buy this policy" : "Log in to buy"}
            </button>
          </>
        ) : (
          <p className="muted">Fill in the details to see an itemised premium.</p>
        )}
      </section>
    </div>
  );
}
