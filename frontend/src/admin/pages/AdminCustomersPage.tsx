import { authApi, customerApi } from "../../shared/api/endpoints";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate } from "../../shared/utils/format";

export default function AdminCustomersPage() {
  const customers = useAsync(() => customerApi.list(100));
  const users = useAsync(() => authApi.listUsers(100));
  return (
    <section>
      <h1>Customers</h1>
      <ErrorBanner error={customers.error ?? users.error} />
      <table className="table">
        <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>City</th><th>Joined</th></tr></thead>
        <tbody>
          {customers.data?.items.map((c) => (
            <tr key={c.user_id}>
              <td>{c.full_name || "—"}</td>
              <td>{c.email}</td>
              <td>{c.phone || "—"}</td>
              <td>{c.city ?? "—"}</td>
              <td>{formatDate(c.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        Accounts: {users.data?.total ?? "…"} total ({users.data?.items.filter((u) => u.role === "ADMIN").length ?? 0} admin)
      </p>
    </section>
  );
}
