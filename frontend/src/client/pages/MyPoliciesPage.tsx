import { useState } from "react";
import { Link } from "react-router";
import { policyApi } from "../../shared/api/endpoints";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { StatusBadge } from "../../shared/components/StatusBadge";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate, formatINR } from "../../shared/utils/format";

export default function MyPoliciesPage() {
  const { data, error, loading, reload } = useAsync(() => policyApi.mine());
  const [actionError, setActionError] = useState<unknown>(null);

  async function cancel(id: string) {
    if (!window.confirm("Cancel this policy? This cannot be undone.")) return;
    setActionError(null);
    try {
      await policyApi.cancel(id);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <section>
      <div className="page-heading">
        <div>
          <p className="eyebrow">YOUR COVER</p>
          <h1>My policies</h1>
          <p className="muted">Track applications, payments, and policy documents in one place.</p>
        </div>
        <Link to="/" className="button">Explore plans</Link>
      </div>
      <ErrorBanner error={error} />
      <ErrorBanner error={actionError} />
      {loading ? <p aria-busy="true">Loading…</p> : null}
      {data && data.items.length === 0 ? (
        <div className="empty-state card">
          <span className="empty-icon" aria-hidden="true">＋</span>
          <h2>Your cover journey starts here</h2>
          <p className="muted">Compare plans, get an estimate, and complete an application when you are ready.</p>
          <Link to="/" className="button">Browse plans</Link>
        </div>
      ) : null}
      {data && data.items.length > 0 ? (
        <table className="table">
          <thead>
            <tr><th>Plan</th><th>Policy no.</th><th>Premium</th><th>Cover</th><th>Valid</th><th>Status</th><th /></tr>
          </thead>
          <tbody>
            {data.items.map((p) => (
              <tr key={p.id}>
                <td>{p.product_name}</td>
                <td>{p.policy_number ?? "—"}</td>
                <td>{formatINR(p.premium_amount)}</td>
                <td>{formatINR(p.sum_insured)}</td>
                <td>{p.start_date ? `${formatDate(p.start_date)} – ${formatDate(p.end_date)}` : "—"}</td>
                <td><StatusBadge status={p.status} /></td>
                <td>
                  {p.status === "PENDING_PAYMENT" ? <Link to={`/checkout/${p.id}`}>Pay</Link> : null}{" "}
                  <Link to={`/policies/${p.id}/document`}>View sample wording</Link>{" "}
                  <Link to={`/assistant?policy=${encodeURIComponent(p.id)}`}>Ask about this policy</Link>{" "}
                  {p.status !== "CANCELLED" ? <button type="button" className="link" onClick={() => void cancel(p.id)}>Cancel</button> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </section>
  );
}
