import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { authApi } from "../../shared/api/endpoints";
import { useAuth } from "../../shared/auth/AuthContext";
import { ErrorBanner } from "../../shared/components/ErrorBanner";

export default function RegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", password: "" });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  function set<K extends keyof typeof form>(key: K, value: string) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authApi.register(form);
      await login({ email: form.email, password: form.password });
      navigate("/", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card narrow">
      <h1>Create your account</h1>
      <ErrorBanner error={error} />
      <form onSubmit={(e) => void onSubmit(e)}>
        <label>
          Full name
          <input required minLength={2} maxLength={120} value={form.full_name} onChange={(e) => set("full_name", e.target.value)} />
        </label>
        <label>
          Email
          <input type="email" required autoComplete="email" value={form.email} onChange={(e) => set("email", e.target.value)} />
        </label>
        <label>
          Mobile number
          <input required pattern="\+?[0-9]{10,15}" inputMode="tel" value={form.phone} onChange={(e) => set("phone", e.target.value)} />
        </label>
        <label>
          Password <small>(8+ characters, a letter and a digit)</small>
          <input type="password" required minLength={8} maxLength={72} autoComplete="new-password" value={form.password} onChange={(e) => set("password", e.target.value)} />
        </label>
        <button type="submit" disabled={busy}>{busy ? "Creating…" : "Sign up"}</button>
      </form>
      <p>Already registered? <Link to="/login">Log in</Link></p>
    </section>
  );
}
