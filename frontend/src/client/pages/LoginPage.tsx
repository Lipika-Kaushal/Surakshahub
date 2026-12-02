import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { useAuth } from "../../shared/auth/AuthContext";
import { ErrorBanner } from "../../shared/components/ErrorBanner";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const showDemoCredentials =
    import.meta.env.DEV || import.meta.env.VITE_SHOW_DEMO_CREDENTIALS === "true";

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = await login({ email, password });
      navigate(user.role === "ADMIN" ? "/admin" : (from ?? "/"), { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card narrow">
      <h1>Log in</h1>
      {showDemoCredentials && (
        <aside className="demo-credentials" aria-label="Development demo account">
          <strong>Try the demo account</strong>
          <dl>
            <dt>Email</dt>
            <dd>demo@surakshahub.example.com</dd>
            <dt>Password</dt>
            <dd>DemoUser123</dd>
          </dl>
          <button
            type="button"
            className="secondary"
            onClick={() => {
              setEmail("demo@surakshahub.example.com");
              setPassword("DemoUser123");
              setError(null);
            }}
          >
            Use demo credentials
          </button>
          <p>For local development only.</p>
        </aside>
      )}
      <ErrorBanner error={error} />
      <form onSubmit={(e) => void onSubmit(e)}>
        <label>
          Email
          <input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button type="submit" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
      </form>
      <p>New here? <Link to="/register">Create an account</Link></p>
    </section>
  );
}
