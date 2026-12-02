import { useState } from "react";
import { paymentApi, policyApi } from "../../shared/api/endpoints";
import type { PolicyStatus } from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { StatusBadge } from "../../shared/components/StatusBadge";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate, formatINR } from "../../shared/utils/format";

export default function AdminPoliciesPage() {
  const [status, setStatus] = useState<PolicyStatus | "">("");
  const policies = useAsync(() => policyApi.list(status || undefined), [status]);
  const payments = useAsync(() => paymentApi.list());
  const [error, setError] = useState<unknown>(null);

  async function cancel(id: string) {
    if (!window.confirm("Cancel this policy on behalf of the customer?")) return;
    try {
      await policyApi.cancel(id);
      policies.reload();
    } catch (err) {
      setError(err);
    }
  }

  return (
    <section>
      <h1>Policies</h1>
      <label className="inline">
        Status{" "}
        <select value={status} onChange={(e) => setStatus(e.target.value as PolicyStatus | "")}>
          <option value="">All</option>
          <option value="PENDING_PAYMENT">Pending payment</option>
          <option value="ACTIVE">Active</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </label>
      <ErrorBanner error={error ?? policies.error} />
      <table className="table">
        <thead><tr><th>Policy no.</th><th>Plan</th><th>Customer</th><th>Premium</th><th>Created</th><th>Status</th><th /></tr></thead>
        <tbody>
          {policies.data?.items.map((p) => (
            <tr key={p.id}>
              <td>{p.policy_number ?? "—"}</td>
              <td>{p.product_name}</td>
              <td><code>{p.user_id.slice(0, 8)}</code></td>
              <td>{formatINR(p.premium_amount)}</td>
              <td>{formatDate(p.created_at)}</td>
              <td><StatusBadge status={p.status} /></td>
              <td>{p.status !== "CANCELLED" ? <button type="button" className="link" onClick={() => void cancel(p.id)}>Cancel</button> : null}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>Payments</h2>
      <ErrorBanner error={payments.error} />
      <table className="table">
        <thead><tr><th>Reference</th><th>Policy</th><th>Amount</th><th>Method</th><th>Status</th><th>Date</th></tr></thead>
        <tbody>
          {payments.data?.items.map((p) => (
            <tr key={p.id}>
              <td>{p.gateway_reference}</td>
              <td><code>{p.policy_id.slice(0, 8)}</code></td>
              <td>{formatINR(p.amount)}</td>
              <td>{p.method}</td>
              <td><StatusBadge status={p.status} /></td>
              <td>{formatDate(p.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
