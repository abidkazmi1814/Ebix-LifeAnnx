import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth";
import { DEMO_USERS } from "../demoUsers";
import { SignIn } from "./SignIn";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("SignIn", () => {
  it("lists every synthetic demo user", () => {
    render(
      <AuthProvider>
        <SignIn />
      </AuthProvider>,
    );
    expect(screen.getAllByRole("option")).toHaveLength(DEMO_USERS.length);
    expect(screen.getByText(/synthetic data only/i)).toBeInTheDocument();
  });

  it("signs in with the chosen key, stores it for the tab and checks it only once", async () => {
    const fetchMock = vi.fn().mockImplementation(async () => json({ name: "Morgan Chen", partner_type: "distributor" }));
    vi.stubGlobal("fetch", fetchMock);
    render(
      <AuthProvider>
        <SignIn />
      </AuthProvider>,
    );
    await userEvent.selectOptions(screen.getByLabelText("Demo user"), "annx_dev_reviewer");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(sessionStorage.getItem("annx.apiKey")).toBe("annx_dev_reviewer"));
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer annx_dev_reviewer");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows the error when the key is refused", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(json({ error: { code: "unauthenticated", message: "invalid or revoked API key" } }, 401)),
    );
    render(
      <AuthProvider>
        <SignIn />
      </AuthProvider>,
    );
    await userEvent.clear(screen.getByLabelText("API key"));
    await userEvent.type(screen.getByLabelText("API key"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("invalid or revoked API key");
    expect(sessionStorage.getItem("annx.apiKey")).toBeNull();
  });
});
