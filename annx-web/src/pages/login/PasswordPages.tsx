import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ErrorBanner } from "@lifeannx/components/ui";
import { authApi } from "../../api/client";
import { useAuth } from "../../auth";
import { AuthLayout } from "./Brand";

/** The password rules the server enforces (LA-ACC-03), shown as a live checklist. */
export function passwordChecks(pw: string) {
  return [
    { label: "At least 8 characters", ok: pw.length >= 8 },
    { label: "An upper-case letter", ok: /[A-Z]/.test(pw) },
    { label: "A lower-case letter", ok: /[a-z]/.test(pw) },
    { label: "A number", ok: /\d/.test(pw) },
    { label: "A special character", ok: /[^A-Za-z0-9]/.test(pw) },
  ];
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setSent((await authApi.forgot(email.trim())).message);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <div className="auth-card">
        <h1>Reset your password</h1>
        {sent ? (
          <div className="banner banner-success" role="status" data-testid="reset-sent">
            {sent}
          </div>
        ) : (
          <form onSubmit={submit} className="auth-form" aria-label="Request a reset link">
            <p className="muted">Enter your email address and we will send you a link to choose a new password.</p>
            <label htmlFor="forgot-email">Email address</label>
            <input id="forgot-email" type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
            <ErrorBanner error={error} />
            <button className="btn btn-primary auth-submit" disabled={busy || !email.trim()}>
              {busy ? "Sending…" : "Send reset link"}
            </button>
          </form>
        )}
        <p className="small">
          <Link to="/login">Back to sign in</Link>
        </p>
        <p className="small muted">
          Accounts that sign in with SSO change their password with the identity provider, not here.
        </p>
      </div>
    </AuthLayout>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [pw, setPw] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const checks = passwordChecks(pw);
  const ready = checks.every((c) => c.ok) && pw === again;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authApi.reset(token, pw);
      setDone(true);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <div className="auth-card">
        <h1>Choose a new password</h1>
        {!token ? (
          <div className="banner banner-danger" role="alert">
            This page needs the link from your reset email.
          </div>
        ) : done ? (
          <div className="banner banner-success" role="status" data-testid="reset-done">
            Your password has been changed and other sessions were signed out.
          </div>
        ) : (
          <form onSubmit={submit} className="auth-form" aria-label="New password">
            <label htmlFor="new-password">New password</label>
            <input id="new-password" type="password" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} />
            <ul className="pw-checks" aria-live="polite">
              {checks.map((c) => (
                <li key={c.label} className={c.ok ? "ok" : ""}>
                  {c.ok ? "✓" : "○"} {c.label}
                </li>
              ))}
            </ul>
            <label htmlFor="again-password">Repeat the new password</label>
            <input id="again-password" type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} />
            {again && pw !== again && <span className="field-error">The passwords do not match.</span>}
            <ErrorBanner error={error} />
            <button className="btn btn-primary auth-submit" disabled={busy || !ready}>
              {busy ? "Saving…" : "Save new password"}
            </button>
          </form>
        )}
        <p className="small">
          <Link to="/login">Back to sign in</Link>
        </p>
      </div>
    </AuthLayout>
  );
}

/** The SSO callback lands here with the session token in the URL fragment (never sent to a server). */
export function SsoComplete() {
  const { signInWithToken } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    const fragment = new URLSearchParams(window.location.hash.slice(1));
    const token = fragment.get("token");
    window.history.replaceState(null, "", window.location.pathname); // drop the token from the address bar
    if (!token) {
      navigate("/login?sso_error=" + encodeURIComponent("no session was returned"), { replace: true });
      return;
    }
    signInWithToken(token)
      .then(() => navigate("/", { replace: true }))
      .catch(setError);
  }, [signInWithToken, navigate]);

  return (
    <AuthLayout>
      <div className="auth-card">
        <h1>Signing you in…</h1>
        {error ? (
          <>
            <ErrorBanner error={error} />
            <Link to="/login">Back to sign in</Link>
          </>
        ) : (
          <p className="muted">
            <span className="spinner" aria-hidden="true" /> Completing single sign-on.
          </p>
        )}
      </div>
    </AuthLayout>
  );
}
