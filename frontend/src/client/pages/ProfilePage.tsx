import { useState, type FormEvent } from "react";
import { customerApi } from "../../shared/api/endpoints";
import type { NomineeIn, ProfileOut, ProfileUpdate, Relationship } from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";

const RELATIONSHIPS: Relationship[] = ["SPOUSE", "CHILD", "PARENT", "SIBLING", "OTHER"];

export default function ProfilePage() {
  const profile = useAsync(() => customerApi.me());
  if (!profile.data) {
    return profile.error ? <ErrorBanner error={profile.error} /> : <p aria-busy="true">Loading…</p>;
  }
  return <ProfileEditor key={profile.data.user_id} profile={profile.data} />;
}

function ProfileEditor({ profile }: { profile: ProfileOut }) {
  const nominees = useAsync(() => customerApi.nominees());
  const [form, setForm] = useState<ProfileUpdate>({
    full_name: profile.full_name,
    phone: profile.phone,
    date_of_birth: profile.date_of_birth,
    city: profile.city,
    smoker: profile.smoker,
  });
  const [nominee, setNominee] = useState<NomineeIn>({ name: "", relationship: "SPOUSE", share_percent: 100 });
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(false);

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);
    try {
      await customerApi.update({ ...form, date_of_birth: form.date_of_birth || null, city: form.city || null });
      setSaved(true);
    } catch (err) {
      setError(err);
    }
  }

  async function addNominee(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await customerApi.addNominee(nominee);
      setNominee({ name: "", relationship: "SPOUSE", share_percent: 100 });
      nominees.reload();
    } catch (err) {
      setError(err);
    }
  }

  async function removeNominee(id: string) {
    await customerApi.deleteNominee(id).catch(setError);
    nominees.reload();
  }

  return (
    <div className="two-col">
      <section className="card">
        <h1>My profile</h1>
        <ErrorBanner error={error} />
        {saved ? <div className="notice success" role="status">Profile saved.</div> : null}
        <form onSubmit={(e) => void save(e)}>
          <label>Full name<input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
          <label>Mobile<input required pattern="\+?[0-9]{10,15}" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
          <label>Date of birth<input type="date" value={form.date_of_birth ?? ""} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} /></label>
          <label>City<input value={form.city ?? ""} maxLength={80} onChange={(e) => setForm({ ...form, city: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={form.smoker} onChange={(e) => setForm({ ...form, smoker: e.target.checked })} /> Smoker</label>
          <button type="submit">Save profile</button>
        </form>
      </section>
      <section className="card">
        <h2>Nominees</h2>
        <ul className="list">
          {nominees.data?.map((n) => (
            <li key={n.id}>
              {n.name} · {n.relationship} · {n.share_percent}%{" "}
              <button type="button" className="link" onClick={() => void removeNominee(n.id)}>Remove</button>
            </li>
          ))}
        </ul>
        <form onSubmit={(e) => void addNominee(e)}>
          <label>Name<input required minLength={2} value={nominee.name} onChange={(e) => setNominee({ ...nominee, name: e.target.value })} /></label>
          <label>
            Relationship
            <select value={nominee.relationship} onChange={(e) => setNominee({ ...nominee, relationship: e.target.value as Relationship })}>
              {RELATIONSHIPS.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
          <label>Share %<input type="number" min={1} max={100} value={nominee.share_percent} onChange={(e) => setNominee({ ...nominee, share_percent: Number(e.target.value) })} /></label>
          <button type="submit">Add nominee</button>
        </form>
      </section>
    </div>
  );
}
