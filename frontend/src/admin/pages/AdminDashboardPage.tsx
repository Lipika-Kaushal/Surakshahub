import { adminApi } from "../../shared/api/endpoints";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate, formatINR } from "../../shared/utils/format";

export default function AdminDashboardPage() {
  const { data, error, loading } = useAsync(() => adminApi.dashboard());
  const tiles = data
    ? [
        ["Premium collected", formatINR(data.premium_collected)],
        ["Users registered", data.users_registered],
        ["Policies issued", data.policies_issued],
        ["Policies pending (created)", data.policies_created],
        ["Policies cancelled", data.policies_cancelled],
        ["Payments completed", data.payments_completed],
        ["Payments failed", data.payments_failed],
      ]
    : [];
  return (
    <section>
      <h1>Dashboard</h1>
      <ErrorBanner error={error} />
      {loading ? <p aria-busy="true">Loading…</p> : null}
      <div className="tiles">
        {tiles.map(([label, value]) => (
          <div key={label} className="tile">
            <span className="muted">{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      {data ? <p className="muted">Last event: {formatDate(data.last_event_at)} · figures are built from domain events and may lag by a few seconds.</p> : null}
    </section>
  );
}
