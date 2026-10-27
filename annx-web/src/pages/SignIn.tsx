import { useState, type FormEvent } from "react";
import { ErrorBanner } from "@lifeannx/components/ui";
import { useAuth } from "../auth";
import { DEMO_USERS } from "../demoUsers";

export function SignIn() {
  const { signIn } = useAuth();
  const [key, setKey] = useState(DEMO_USERS[0].key);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(key);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="signin">
      <form className="card signin-card" onSubmit={submit}>
        <div className="brand-lg">
          Annx <span className="annx-tag">prototype</span>
        </div>
        <p className="muted">Annuity order entry within the LifeAnnx platform. Rules decide, AI assists, people approve.</p>
        <label htmlFor="demo-user">Demo user</label>
        <select id="demo-user" value={key} onChange={(e) => setKey(e.target.value)}>
          {DEMO_USERS.map((u) => (
            <option key={u.key} value={u.key}>
              {u.name} — {u.persona} ({u.partner})
            </option>
          ))}
        </select>
        <label htmlFor="api-key">API key</label>
        <input id="api-key" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" />
        <ErrorBanner error={error} />
        <button className="btn btn-primary" type="submit" disabled={busy || !key.trim()}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="small muted">Development keys and synthetic data only. Not connected to any carrier or production system.</p>
      </form>
    </main>
  );
}
