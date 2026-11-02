import { useEffect, useId, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ErrorBanner, useLoad } from "@lifeannx/components/ui";
import { authApi } from "../../api/client";
import { rememberedEmail, useAuth } from "../../auth";
import { DEMO_USERS } from "../../demoUsers";
import { AuthLayout, PRODUCT_NAME } from "./Brand";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateLogin(email: string, password: string): { email?: string; password?: string } {
  const errors: { email?: string; password?: string } = {};
  if (!email.trim()) errors.email = "Enter your email address.";
  else if (!EMAIL_RE.test(email.trim())) errors.email = "Enter a valid email address, like name@ebix.com.";
  if (!password) errors.password = "Enter your password.";
  return errors;
}

export function LoginPage() {
  const { signInWithPassword, ended } = useAuth();
  const config = useLoad(() => authApi.config(), []);
  const [params] = useSearchParams();
  const ssoError = params.get("sso_error");
  const remembered = rememberedEmail();
  const [email, setEmail] = useState(remembered);
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [rememberMe, setRememberMe] = useState(!!remembered);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [redirecting, setRedirecting] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const ids = { email: useId(), password: useId(), emailErr: useId(), passwordErr: useId() };
  const errors = touched ? validateLogin(email, password) : {};
  const c = config.data;

  useEffect(() => {
    document.title = `Sign in · ${PRODUCT_NAME}`;
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (Object.keys(validateLogin(email, password)).length) return;
    setBusy(true);
    setError(null);
    try {
      await signInWithPassword(email, password, rememberMe);
    } catch (err) {
      setError(err);
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  function sso() {
    setRedirecting(true);
    window.location.assign(authApi.ssoStartUrl);
  }

  return (
    <AuthLayout hero={<LoginHero />}>
      <div className="auth-card">
        <h1>Sign in</h1>
        <p className="muted">to your {PRODUCT_NAME} account</p>

        {ended === "expired" && (
          <div className="banner banner-warning" role="status" data-testid="session-ended">
            Your session ended. Please sign in again.
          </div>
        )}
        {ssoError && (
          <div className="banner banner-danger" role="alert" data-testid="sso-error">
            SSO sign-in did not complete: {ssoError}
          </div>
        )}

        <section className="auth-section" aria-labelledby="sso-heading">
          <h2 id="sso-heading" className="auth-section-title">
            Corporate single sign-on
          </h2>
          <button
            type="button"
            className="btn auth-sso"
            onClick={sso}
            disabled={!c?.sso || redirecting}
            aria-describedby="sso-help"
            data-testid="sso-button"
          >
            {redirecting ? `Redirecting to ${c?.sso_provider_name}…` : "Sign in with SSO"}
          </button>
          <p id="sso-help" className="small muted">
            {c?.sso
              ? `Uses your ${c.sso_provider_name} account. No password is entered here.`
              : config.loading
                ? "Checking sign-in options…"
                : "SSO is not set up for this environment yet. Use your email and password."}
          </p>
        </section>

        <div className="auth-divider" role="separator">
          <span>or with email and password</span>
        </div>

        <form onSubmit={submit} noValidate aria-label="Email and password sign-in" className="auth-form">
          <label htmlFor={ids.email}>Email address</label>
          <input
            id={ids.email}
            type="email"
            autoComplete="username"
            inputMode="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={!!errors.email}
            aria-describedby={errors.email ? ids.emailErr : undefined}
          />
          {errors.email && (
            <span id={ids.emailErr} className="field-error">
              {errors.email}
            </span>
          )}

          <div className="row between">
            <label htmlFor={ids.password}>Password</label>
            <Link to="/forgot-password" className="small">
              Forgot password?
            </Link>
          </div>
          <div className="password-field">
            <input
              id={ids.password}
              type={show ? "text" : "password"}
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={!!errors.password}
              aria-describedby={errors.password ? ids.passwordErr : undefined}
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShow((s) => !s)}
              aria-pressed={show}
              aria-controls={ids.password}
            >
              {show ? "Hide" : "Show"}
            </button>
          </div>
          {errors.password && (
            <span id={ids.passwordErr} className="field-error">
              {errors.password}
            </span>
          )}

          <label className="check">
            <input type="checkbox" checked={rememberMe} onChange={(e) => setRememberMe(e.target.checked)} /> Remember my
            email on this device
          </label>

          <ErrorBanner error={error} />
          <button className="btn btn-primary auth-submit" type="submit" disabled={busy} aria-busy={busy}>
            {busy ? (
              <>
                <span className="spinner" aria-hidden="true" /> Signing in…
              </>
            ) : (
              "Sign In"
            )}
          </button>
        </form>

        {c?.developer_keys && <DeveloperSignIn />}
      </div>
    </AuthLayout>
  );
}

/** The tagline banner shown in the brand panel under the product name, on the sign-in page only. */
function LoginHero() {
  return (
    <section className="auth-hero" aria-label={`${PRODUCT_NAME} tagline`} data-testid="login-hero">
      <p className="auth-hero-line">Simplifying Insurance.</p>
      <p className="auth-hero-line">Accelerating Business.</p>
      <p className="auth-hero-sub">Digital AI Life Insurance &amp; Annuity Solutions</p>
    </section>
  );
}

/** The synthetic demo users (development keys), kept for development and QA; clearly separate from real sign-in. */
function DeveloperSignIn() {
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
    <details className="auth-dev" data-testid="developer-sign-in">
      <summary>Developer sign-in (synthetic users)</summary>
      <form onSubmit={submit} aria-label="Developer sign-in">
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
        <button className="btn" type="submit" disabled={busy || !key.trim()}>
          {busy ? "Signing in…" : "Use developer key"}
        </button>
        <p className="small muted">Development keys and synthetic data only. Not connected to any carrier or production system.</p>
      </form>
    </details>
  );
}
