import { notificationApi } from "../../shared/api/endpoints";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatDate } from "../../shared/utils/format";

export default function NotificationsPage() {
  const { data, error, loading, reload } = useAsync(() => notificationApi.mine());

  async function markRead(id: string) {
    await notificationApi.markRead(id).catch(() => undefined);
    reload();
  }

  return (
    <section>
      <h1>Notifications {data ? <small>({data.unread} unread)</small> : null}</h1>
      <ErrorBanner error={error} />
      {loading ? <p aria-busy="true">Loading…</p> : null}
      {data?.items.length === 0 ? <p>No notifications yet.</p> : null}
      <ul className="list">
        {data?.items.map((n) => (
          <li key={n.id} className={n.is_read ? "read" : "unread"}>
            <strong>{n.title}</strong> <small className="muted">{formatDate(n.created_at)}</small>
            <p>{n.body}</p>
            {!n.is_read ? <button type="button" className="link" onClick={() => void markRead(n.id)}>Mark as read</button> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
