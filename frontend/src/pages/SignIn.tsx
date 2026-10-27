import { useState, type FormEvent } from "react";
import { useAuth } from "../auth";
import { ErrorBanner } from "../components/ui";

// Fictional seed users (backend app/seed.py). Development keys only.
export const DEMO_USERS = [
  { key: "lax_dev_summit_advisor", label: "Alex Rivera — advisor (Summit)" },
  { key: "lax_dev_summit_advisor2", label: "Jordan Lee — advisor (Summit)" },
  { key: "lax_dev_summit_cm", label: "Priya Shah — case manager (Summit)" },
  { key: "lax_dev_summit_reviewer", label: "Morgan Chen — reviewer (Summit)" },
  { key: "lax_dev_summit_admin", label: "Sam Okafor — admin (Summit)" },
  { key: "lax_dev_summit_admin2", label: "Taylor Brooks — admin (Summit)" },
  { key: "lax_dev_harbor_cm", label: "Riley Adams — case manager (Harbor)" },
  { key: "lax_dev_harbor_admin", label: "Jamie Ortiz — admin (Harbor)" },
];

export function SignIn() {
  const { signIn } = useAuth();
  const [key, setKey] = useState(DEMO_USERS[2].key);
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
        <div className="brand-lg">LifeAnnx</div>
        <p className="muted">Get cases in good order the first time. Rules decide, AI assists, people approve.</p>
        <label htmlFor="demo-user">Demo user</label>
        <select id="demo-user" value={key} onChange={(e) => setKey(e.target.value)}>
          {DEMO_USERS.map((u) => (
            <option key={u.key} value={u.key}>
              {u.label}
            </option>
          ))}
        </select>
        <label htmlFor="api-key">API key</label>
        <input id="api-key" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" />
        <ErrorBanner error={error} />
        <button className="btn btn-primary" type="submit" disabled={busy || !key.trim()}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="small muted">
          Development API keys only. All people, carriers and cases are fictional.
        </p>
      </form>
    </main>
  );
}
