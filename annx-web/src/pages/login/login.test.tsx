import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../../auth";
import { DEMO_USERS } from "../../demoUsers";
import { LoginPage, validateLogin } from "./LoginPage";
import { passwordChecks } from "./PasswordPages";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const PLATFORM_ME = { name: "QA User", tenant_name: "Summit", businesses: [{ id: "annuity", label: "Annuity — Annx" }] };

const CONFIG = { password: true, sso: false, sso_provider_name: "Corporate SSO", idle_minutes: 20, developer_keys: true };

/** fetch stub: /auth/config, /auth/login and /me answer from the given handlers. */
function stubApi(handlers: Record<string, (init?: RequestInit) => Response | Promise<Response>>) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace("/api/annx/v1", "");
    const h = handlers[path];
    return h ? h(init) : json({ error: { code: "not_found", message: "nope" } }, 404);
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function renderLogin(initial = "/login") {
  return render(
    <MemoryRouter initialEntries={[initial]}>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
  localStorage.clear();
});

describe("LoginPage", () => {
  it("shows the product name, the official logo slot, email/password and a separate SSO option", async () => {
    stubApi({ "/auth/config": () => json(CONFIG) });
    renderLogin();
    expect(screen.getByTestId("product-name")).toHaveTextContent("Ebix LifeAnnx");
    expect(screen.getByTestId("brand-logo")).toHaveAttribute("src", "/brand/ebix-logo.svg");
    expect(screen.getByTestId("login-hero")).toHaveTextContent(
      "Simplifying Insurance.Accelerating Business.Digital AI Life Insurance & Annuity Solutions",
    );
    expect(screen.getByLabelText("Email address")).toHaveAttribute("type", "email");
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "password");
    expect(screen.getByRole("link", { name: "Forgot password?" })).toHaveAttribute("href", "/forgot-password");
    expect(screen.getByRole("heading", { name: "Corporate single sign-on" })).toBeInTheDocument();
    expect(await screen.findByText(/SSO is not set up for this environment/)).toBeInTheDocument();
    expect(screen.getByTestId("sso-button")).toBeDisabled();
  });

  it("validates before calling the server", async () => {
    const fetchMock = stubApi({ "/auth/config": () => json(CONFIG) });
    renderLogin();
    await userEvent.click(screen.getByRole("button", { name: "Sign In" }));
    expect(screen.getByText("Enter your email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith("/auth/login"))).toBe(false);
    expect(validateLogin("not-an-email", "x").email).toMatch(/valid email/);
  });

  it("shows and hides the password", async () => {
    stubApi({ "/auth/config": () => json(CONFIG) });
    renderLogin();
    const toggle = screen.getByRole("button", { name: "Show" });
    await userEvent.click(toggle);
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Hide" })).toHaveAttribute("aria-pressed", "true");
  });

  it("signs in through the server, keeps the session for the tab and remembers only the email", async () => {
    const fetchMock = stubApi({
      "/auth/config": () => json(CONFIG),
      "/auth/login": () => json({ token: "annx_s_abc", expires_at: "x", idle_minutes: 20, method: "password" }),
      "/platform/me": () => json(PLATFORM_ME),
      "/me": () => json({ name: "QA User", actions: [] }),
    });
    renderLogin();
    await userEvent.type(screen.getByLabelText("Email address"), "qa@ebix.example");
    await userEvent.type(screen.getByLabelText("Password"), "Secret!123");
    await userEvent.click(screen.getByRole("checkbox", { name: /Remember my email/ }));
    await userEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => expect(sessionStorage.getItem("annx.apiKey")).toBe("annx_s_abc"));
    expect(localStorage.getItem("annx.rememberedEmail")).toBe("qa@ebix.example");
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain("Secret!123");
    const login = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/auth/login"));
    expect(JSON.parse(String(login?.[1]?.body))).toEqual({ email: "qa@ebix.example", password: "Secret!123" });
  });

  it("shows the server's error and clears the password", async () => {
    stubApi({
      "/auth/config": () => json(CONFIG),
      "/auth/login": () => json({ error: { code: "unauthenticated", message: "The email or password is incorrect." } }, 401),
    });
    renderLogin();
    await userEvent.type(screen.getByLabelText("Email address"), "qa@ebix.example");
    await userEvent.type(screen.getByLabelText("Password"), "Wrong!123");
    await userEvent.click(screen.getByRole("button", { name: "Sign In" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The email or password is incorrect.");
    expect(screen.getByLabelText("Password")).toHaveValue("");
  });

  it("starts SSO with a full-page redirect when SSO is configured", async () => {
    stubApi({ "/auth/config": () => json({ ...CONFIG, sso: true, sso_provider_name: "Ebix Microsoft Entra ID" }) });
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    renderLogin();
    const button = await screen.findByRole("button", { name: "Sign in with SSO" });
    await waitFor(() => expect(button).toBeEnabled());
    expect(screen.getByText(/Uses your Ebix Microsoft Entra ID account/)).toBeInTheDocument();
    await userEvent.click(button);
    expect(assign).toHaveBeenCalledWith("/api/annx/v1/auth/sso/start");
  });

  it("explains an SSO failure returned by the server", () => {
    stubApi({ "/auth/config": () => json(CONFIG) });
    renderLogin("/login?sso_error=Your%20account%20is%20not%20set%20up%20for%20SSO");
    expect(screen.getByTestId("sso-error")).toHaveTextContent("Your account is not set up for SSO");
  });

  it("keeps the developer sign-in for synthetic users, separate from real sign-in", async () => {
    const fetchMock = stubApi({
      "/auth/config": () => json(CONFIG),
      "/platform/me": () => json(PLATFORM_ME),
      "/me": () => json({ name: "Morgan Chen", actions: [] }),
    });
    renderLogin();
    const dev = await screen.findByTestId("developer-sign-in");
    await userEvent.click(screen.getByText("Developer sign-in (synthetic users)"));
    expect(dev.querySelectorAll("option")).toHaveLength(DEMO_USERS.length);
    await userEvent.selectOptions(screen.getByLabelText("Demo user"), "annx_dev_reviewer");
    await userEvent.click(screen.getByRole("button", { name: "Use developer key" }));
    await waitFor(() => expect(sessionStorage.getItem("annx.apiKey")).toBe("annx_dev_reviewer"));
    const me = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/platform/me"));
    expect((me?.[1]?.headers as Record<string, string>).Authorization).toBe("Bearer annx_dev_reviewer");
  });
});

describe("passwordChecks (LA-ACC-03)", () => {
  it("lists what a new password still needs", () => {
    expect(passwordChecks("abc").filter((c) => !c.ok).map((c) => c.label)).toEqual([
      "At least 8 characters",
      "An upper-case letter",
      "A number",
      "A special character",
    ]);
    expect(passwordChecks("Valid!pass9").every((c) => c.ok)).toBe(true);
  });
});
