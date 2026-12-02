import { useState } from "react";
import { adminApi } from "../../shared/api/endpoints";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate } from "../../shared/utils/format";

const TYPES = ["", "user.registered", "catalog.plan.changed", "policy.created", "policy.issued", "policy.cancelled", "payment.completed", "payment.failed"];

export default function AdminAuditPage() {
  const [type, setType] = useState("");
  const { data, error, loading } = useAsync(() => adminApi.auditEvents(type || undefined), [type]);
  return (
    <section>
      <h1>Audit log</h1>
      <label className="inline">
        Event type{" "}
        <select value={type} onChange={(e) => setType(e.target.value)}>
          {TYPES.map((t) => <option key={t} value={t}>{t || "All"}</option>)}
        </select>
      </label>
      <ErrorBanner error={error} />
      {loading ? <p aria-busy="true">Loading…</p> : null}
      <table className="table">
        <thead><tr><th>When</th><th>Event</th><th>Producer</th><th>Correlation</th><th>Payload</th></tr></thead>
        <tbody>
          {data?.items.map((e) => (
            <tr key={e.event_id}>
              <td>{formatDate(e.occurred_at)}</td>
              <td>{e.event_type}</td>
              <td>{e.producer}</td>
              <td><code>{e.correlation_id?.slice(0, 8) ?? "—"}</code></td>
              <td><code className="payload">{JSON.stringify(e.payload)}</code></td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
