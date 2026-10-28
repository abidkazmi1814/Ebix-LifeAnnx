import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@lifeannx/api/client";

const annx = {
  lifeProducts: vi.fn(),
  lifeAdvisors: vi.fn(),
  createLifeCase: vi.fn(),
  saveLifeSection: vi.fn(),
  createLifeProduct: vi.fn(),
  reviseLifeProduct: vi.fn(),
  retireLifeProduct: vi.fn(),
  lifeDashboard: vi.fn(),
};
const lifeannx = { getCase: vi.fn() };
let role = "advisor";
let permissions = ["case:read", "case:edit"];
vi.mock("../auth", () => ({ useApi: () => annx, useAuth: () => ({ platform: { tenant_name: "Summit" } }) }));
vi.mock("@lifeannx/auth", () => ({
  useApi: () => lifeannx,
  useAuth: () => ({ me: { role }, can: (p: string) => permissions.includes(p) }),
}));

const { NewLifeCase } = await import("./NewLifeCase");
const { LifeApplication } = await import("./LifeApplication");
const { LifeProducts } = await import("./LifeProducts");
const { LifeDashboardPage } = await import("./LifeDashboard");

const PRODUCTS = [
  { id: "p1", code: "TERM-20", version: 1, name: "Level Term 20 (fictional)", carrier_name: "Example Mutual Life",
    product_type: "term_life", illustration_version: null, status: "active", retired_at: null, created_at: "x" },
  { id: "p2", code: "IUL-SUMMIT", version: 1, name: "Summit Index UL (fictional)", carrier_name: "Example Mutual Life",
    product_type: "iul", illustration_version: "2026.2", status: "active", retired_at: null, created_at: "x" },
];
const CASE = { id: "c1", case_number: "LA-2001", status: "draft", product_name: "Level Term 20 (fictional)",
               product_type: "term_life", carrier_name: "Example Mutual Life", advisor_name: "Alex Rivera",
               app_data: {}, data_version: 1 };

function at(path: string, element: React.ReactElement, route: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path={route} element={element} />
        <Route path="/admin/lifeannx/cases/:caseId/application" element={<p>application page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  Object.values(annx).forEach((f) => f.mockReset());
  lifeannx.getCase.mockReset();
  role = "advisor";
  permissions = ["case:read", "case:edit"];
  annx.lifeProducts.mockResolvedValue(PRODUCTS);
  annx.lifeAdvisors.mockResolvedValue([{ id: "u2", name: "Jordan Lee" }]);
});

describe("New life case (PRD Phase 3)", () => {
  it("an advisor picks a catalogue product and the case is created once, then the application opens", async () => {
    annx.createLifeCase.mockResolvedValue({ case_id: "c1", case_number: "LA-2001", product_code: "TERM-20",
                                           product_version: 1, created: true });
    at("/admin/lifeannx/new", <NewLifeCase />, "/admin/lifeannx/new");
    const create = screen.getByRole("button", { name: "Create case and continue" });
    expect(create).toBeDisabled();
    await userEvent.click(await screen.findByRole("radio", { name: /Level Term 20/ }));
    expect(screen.queryByTestId("life-advisor")).not.toBeInTheDocument(); // advisors create their own cases
    await userEvent.click(create);
    expect(await screen.findByText("application page")).toBeInTheDocument();
    const [body, key] = annx.createLifeCase.mock.calls[0];
    expect(body).toEqual({ product_code: "TERM-20" });
    expect(key).toMatch(/[0-9a-f-]{36}/);
  });

  it("a case manager also chooses the advisor", async () => {
    role = "case_manager";
    annx.createLifeCase.mockResolvedValue({ case_id: "c1" });
    at("/admin/lifeannx/new", <NewLifeCase />, "/admin/lifeannx/new");
    await userEvent.click(await screen.findByRole("radio", { name: /Summit Index UL/ }));
    expect(screen.getByText(/illustration 2026.2/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create case and continue" })).toBeDisabled();
    await userEvent.selectOptions(await screen.findByLabelText("The case belongs to"), "u2");
    await userEvent.click(screen.getByRole("button", { name: "Create case and continue" }));
    await waitFor(() => expect(annx.createLifeCase).toHaveBeenCalled());
    expect(annx.createLifeCase.mock.calls[0][0]).toEqual({ product_code: "IUL-SUMMIT", advisor_user_id: "u2" });
  });
});

describe("Guided life application", () => {
  const open = () => {
    lifeannx.getCase.mockResolvedValue(CASE);
    return at("/admin/lifeannx/cases/c1/application", <LifeApplication />, "/admin/lifeannx/cases/:caseId/application");
  };

  it("saves each changed section with the case version and moves on", async () => {
    annx.saveLifeSection.mockResolvedValue({ data_version: 2, app_data: {} });
    open();
    await userEvent.type(await screen.findByLabelText("Insured full name"), "Dana Whitfield");
    await userEvent.type(screen.getByLabelText("State (e.g. OH)"), "oh");
    await userEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await waitFor(() => expect(screen.getByTestId("life-step")).toHaveTextContent("Policy and payment"));
    expect(annx.saveLifeSection).toHaveBeenCalledTimes(1); // the owner section did not change
    expect(annx.saveLifeSection).toHaveBeenCalledWith("c1", "insured", { name: "Dana Whitfield", state: "OH" }, 1);
    expect(screen.getByTestId("life-version")).toHaveTextContent("2");
  });

  it("shows the server's field errors and keeps the input", async () => {
    annx.saveLifeSection.mockRejectedValue(new ApiError(422, "validation_failed", "insured: email invalid",
                                                       { fields: { email: "String should match pattern" } }));
    open();
    await userEvent.type(await screen.findByLabelText("Insured full name"), "Dana");
    await userEvent.type(screen.getByLabelText("Email"), "not-an-email");
    await userEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    expect(await screen.findByTestId("life-field-errors")).toHaveTextContent("email");
    expect(screen.getByLabelText("Email")).toHaveValue("not-an-email");
    expect(screen.getByTestId("life-step")).toHaveTextContent("Insured and owner");
  });

  it("asks before unsaved changes are lost", async () => {
    open();
    await userEvent.type(await screen.findByLabelText("Insured full name"), "Dana");
    await userEvent.click(screen.getByRole("button", { name: /Beneficiaries/ }));
    expect(screen.getByTestId("life-unsaved-guard")).toHaveTextContent("unsaved changes in Insured and owner");
    await userEvent.click(screen.getByRole("button", { name: "Discard changes" }));
    expect(screen.getByTestId("life-step")).toHaveTextContent("Beneficiaries");
    expect(annx.saveLifeSection).not.toHaveBeenCalled();
  });

  it("opens read-only once the case is no longer a draft", async () => {
    lifeannx.getCase.mockResolvedValue({ ...CASE, status: "submitted" });
    at("/admin/lifeannx/cases/c1/application", <LifeApplication />, "/admin/lifeannx/cases/:caseId/application");
    expect(await screen.findByTestId("life-read-only")).toHaveTextContent("submitted");
    expect(screen.queryByRole("button", { name: "Save and continue" })).not.toBeInTheDocument();
  });
});

describe("Create new application on the Life dashboard", () => {
  const counts = { cases: 0, by_status: {}, open_requirements: 0, overdue_requirements: 0, cases_with_overdue: 0,
                   open_tasks: 0, legacy_annuity_cases: 0 };

  it("sits in the dashboard header and opens the life workflow, never the annuity one", async () => {
    annx.lifeDashboard.mockResolvedValue({ scope: "mine", counts, recent: [], attention: [], legacy_annuity: [] });
    render(
      <MemoryRouter initialEntries={["/admin/lifeannx"]}>
        <Routes>
          <Route path="/admin/lifeannx" element={<LifeDashboardPage />} />
          <Route path="/admin/lifeannx/new" element={<p>life new case</p>} />
          <Route path="/transactions/new" element={<p>annuity new application</p>} />
        </Routes>
      </MemoryRouter>,
    );
    const button = screen.getByRole("link", { name: "Create new application" });
    expect(button).toHaveClass("btn", "btn-primary"); // the annuity page's button style
    expect(button).toHaveAttribute("href", "/admin/lifeannx/new");
    expect(await screen.findByTestId("life-tiles")).toBeInTheDocument(); // the dashboard is still there
    await userEvent.click(button);
    expect(await screen.findByText("life new case")).toBeInTheDocument();
    expect(screen.queryByText("annuity new application")).not.toBeInTheDocument();
  });

  it("is not offered to LifeAnnx roles that cannot create cases", () => {
    permissions = ["case:read"]; // e.g. a LifeAnnx administrator or reviewer
    annx.lifeDashboard.mockResolvedValue({ scope: "all", counts, recent: [], attention: [], legacy_annuity: [] });
    render(<MemoryRouter><LifeDashboardPage /></MemoryRouter>);
    expect(screen.queryByRole("link", { name: "Create new application" })).not.toBeInTheDocument();
  });
});

describe("Life product catalogue", () => {
  it("adds a product and asks for the illustration version only for illustrated types", async () => {
    annx.createLifeProduct.mockResolvedValue(PRODUCTS[0]);
    render(<MemoryRouter><LifeProducts /></MemoryRouter>);
    expect(await screen.findByText("Level Term 20 (fictional)")).toBeInTheDocument();
    await userEvent.type(screen.getByPlaceholderText("TERM-10"), "wl-1");
    await userEvent.type(screen.getByLabelText("Product name"), "Whole Life One");
    await userEvent.type(screen.getByLabelText("Carrier"), "Example Mutual Life");
    expect(screen.queryByLabelText("Current illustration version")).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Type"), "ul");
    expect(screen.getByLabelText("Current illustration version")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Type"), "whole_life");
    await userEvent.click(screen.getByRole("button", { name: "Add product" }));
    await waitFor(() => expect(annx.createLifeProduct).toHaveBeenCalled());
    expect(annx.createLifeProduct.mock.calls[0][0]).toEqual({
      code: "WL-1", name: "Whole Life One", carrier_name: "Example Mutual Life", product_type: "whole_life",
      illustration_version: null });
  });
});
