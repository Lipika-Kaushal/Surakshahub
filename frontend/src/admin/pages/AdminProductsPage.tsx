import { useState, type FormEvent } from "react";
import { catalogApi } from "../../shared/api/endpoints";
import type { Category, ProductIn, ProductOut } from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatINR } from "../../shared/utils/format";

const EMPTY: ProductIn = {
  code: "",
  name: "",
  category: "HEALTH",
  insurer_name: "",
  description: "",
  base_rate_per_thousand: "",
  min_sum_insured: "",
  max_sum_insured: "",
  min_age: 18,
  max_age: 65,
  allowed_terms: [1],
  features: [],
};

export default function AdminProductsPage() {
  const products = useAsync(() => catalogApi.list(undefined, true));
  const [editing, setEditing] = useState<ProductOut | null>(null);
  const [form, setForm] = useState<ProductIn>(EMPTY);
  const [terms, setTerms] = useState("1");
  const [features, setFeatures] = useState("");
  const [error, setError] = useState<unknown>(null);

  function startEdit(p: ProductOut | null) {
    setEditing(p);
    const base = p ?? EMPTY;
    setForm({ ...base });
    setTerms(base.allowed_terms.join(","));
    setFeatures(base.features.join("\n"));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const allowed_terms = terms.split(",").map((t) => Number(t.trim())).filter((n) => Number.isInteger(n) && n > 0);
    const featureList = features.split("\n").map((f) => f.trim()).filter(Boolean);
    try {
      if (editing) {
        const { code: _code, category: _category, ...rest } = form;
        void _code;
        void _category;
        await catalogApi.update(editing.id, { ...rest, allowed_terms, features: featureList });
      } else {
        await catalogApi.create({ ...form, allowed_terms, features: featureList });
      }
      startEdit(null);
      products.reload();
    } catch (err) {
      setError(err);
    }
  }

  async function toggle(p: ProductOut) {
    setError(null);
    try {
      if (p.is_active) await catalogApi.deactivate(p.id);
      else await catalogApi.update(p.id, { is_active: true });
      products.reload();
    } catch (err) {
      setError(err);
    }
  }

  const field = <K extends keyof ProductIn>(key: K, value: ProductIn[K]) => setForm((f) => ({ ...f, [key]: value }));

  return (
    <section>
      <h1>Products</h1>
      <ErrorBanner error={error ?? products.error} />
      <table className="table">
        <thead>
          <tr><th>Code</th><th>Name</th><th>Category</th><th>Rate / ₹1000</th><th>Cover</th><th>Status</th><th /></tr>
        </thead>
        <tbody>
          {products.data?.items.map((p) => (
            <tr key={p.id}>
              <td>{p.code}</td>
              <td>{p.name}</td>
              <td>{p.category}</td>
              <td>{p.base_rate_per_thousand}</td>
              <td>{formatINR(p.min_sum_insured)} – {formatINR(p.max_sum_insured)}</td>
              <td>{p.is_active ? "Active" : "Inactive"}</td>
              <td>
                <button type="button" className="link" onClick={() => startEdit(p)}>Edit</button>{" "}
                <button type="button" className="link" onClick={() => void toggle(p)}>{p.is_active ? "Deactivate" : "Activate"}</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <form className="card" onSubmit={(e) => void submit(e)}>
        <h2>{editing ? `Edit ${editing.code}` : "Add product"}</h2>
        <div className="form-grid">
          <label>Code<input required disabled={!!editing} pattern="[A-Z0-9\-]{3,20}" value={form.code} onChange={(e) => field("code", e.target.value.toUpperCase())} /></label>
          <label>Name<input required minLength={3} value={form.name} onChange={(e) => field("name", e.target.value)} /></label>
          <label>
            Category
            <select disabled={!!editing} value={form.category} onChange={(e) => field("category", e.target.value as Category)}>
              {["HEALTH", "LIFE", "MOTOR", "TRAVEL"].map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label>Insurer<input required value={form.insurer_name} onChange={(e) => field("insurer_name", e.target.value)} /></label>
          <label>Base rate per ₹1000<input required type="number" step="0.0001" min="0.0001" value={form.base_rate_per_thousand} onChange={(e) => field("base_rate_per_thousand", e.target.value)} /></label>
          <label>Min sum insured<input required type="number" min="1" value={form.min_sum_insured} onChange={(e) => field("min_sum_insured", e.target.value)} /></label>
          <label>Max sum insured<input required type="number" min="1" value={form.max_sum_insured} onChange={(e) => field("max_sum_insured", e.target.value)} /></label>
          <label>Min age<input required type="number" min={0} max={100} value={form.min_age} onChange={(e) => field("min_age", Number(e.target.value))} /></label>
          <label>Max age<input required type="number" min={0} max={100} value={form.max_age} onChange={(e) => field("max_age", Number(e.target.value))} /></label>
          <label>Allowed terms (years, comma-separated)<input required value={terms} onChange={(e) => setTerms(e.target.value)} /></label>
        </div>
        <label>Description<textarea maxLength={2000} value={form.description} onChange={(e) => field("description", e.target.value)} /></label>
        <label>Features (one per line)<textarea value={features} onChange={(e) => setFeatures(e.target.value)} /></label>
        <button type="submit">{editing ? "Save changes" : "Create product"}</button>{" "}
        {editing ? <button type="button" className="secondary" onClick={() => startEdit(null)}>Cancel</button> : null}
      </form>
    </section>
  );
}
