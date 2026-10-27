import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ProfileMessageDetail } from "../../api/types";
import { productActions } from "./common";
import { MessageResult } from "./MessagesPanel";

const hist = (...statuses: string[]) =>
  statuses.map((s) => ({ from_status: null, to_status: s, actor_id: null, note: "", created_at: "2026-10-27T10:00:00Z" }));

const message: ProfileMessageDetail = {
  id: "m1",
  filename: "with_errors.json",
  environment: "test",
  status: "accepted",
  sha256: "a".repeat(64),
  uploaded_by: "u1",
  errors: [],
  summary: { distributor_profiles: 1, product_profiles: 2, valid: 1, invalid: 2 },
  created_at: "2026-10-27T10:00:00Z",
  history: hist("new", "in_process", "accepted"),
  distributor_profiles: [
    {
      id: "d1",
      environment: "test",
      code: "DP-XYZ",
      version: "1",
      name: "Unknown",
      distributor_partner_code: "NOPE01",
      status: "invalid",
      validation_errors: [{ field: "distributor_partner_code", message: "no distributor partner with code 'NOPE01'" }],
      activated_at: null,
      promoted_from_id: null,
      linked_products: 0,
    },
  ],
  product_profiles: [
    {
      id: "p1",
      environment: "test",
      carrier_product_code: "EAC-VA-1",
      version: "2026.1",
      name: "VA",
      product_type: "va",
      status: "invalid",
      validation_errors: [
        { field: "product_type", message: "outside the MVP scope" },
        { field: "rules[0].logic", message: "unknown operator 'regex'" },
      ],
      scheduled_activation: null,
      activated_at: null,
      promoted_from_id: null,
      message_id: "m1",
      distributor_profiles: [],
      blocking_profiles: [],
    },
    {
      id: "p2",
      environment: "test",
      carrier_product_code: "EAC-MYGA-3",
      version: "2026.1",
      name: "MYGA",
      product_type: "myga",
      status: "ready",
      validation_errors: [],
      scheduled_activation: null,
      activated_at: null,
      promoted_from_id: null,
      message_id: "m1",
      distributor_profiles: [],
      blocking_profiles: [],
    },
  ],
};

describe("MessageResult (US-11)", () => {
  it("shows the status sequence New → In process → Accepted", () => {
    render(<MessageResult message={message} />);
    expect(screen.getByTestId("message-chain")).toHaveTextContent(/new.*in process.*accepted/i);
  });

  it("shows every profile as valid or invalid with its error count and errors", () => {
    render(<MessageResult message={message} />);
    const rows = screen.getAllByTestId("profile-result");
    expect(rows).toHaveLength(3);
    expect(within(rows[0]).getByText("invalid · 1 error")).toBeInTheDocument();
    expect(within(rows[1]).getByText("invalid · 2 errors")).toBeInTheDocument();
    expect(within(rows[1]).getByText(/unknown operator 'regex'/)).toBeInTheDocument();
    expect(within(rows[2]).getByText("valid")).toBeInTheDocument();
  });

  it("shows message-level errors for a failed file", () => {
    render(
      <MessageResult
        message={{
          ...message,
          status: "failed",
          errors: [{ field: "", message: "file is not valid JSON (line 1, column 2)" }],
          history: hist("new", "in_process", "failed"),
          distributor_profiles: [],
          product_profiles: [],
        }}
      />,
    );
    expect(screen.getByTestId("validation-errors")).toHaveTextContent("not valid JSON");
    expect(screen.queryAllByTestId("profile-result")).toHaveLength(0);
  });
});

describe("productActions", () => {
  it("offers activation only before a profile is active, retire and promote only once deployed", () => {
    expect(productActions("ready", "test")).toEqual({ activate: true, retire: true, promote: true });
    expect(productActions("scheduled", "test")).toEqual({ activate: true, retire: true, promote: true });
    expect(productActions("active", "test")).toEqual({ activate: false, retire: true, promote: true });
    expect(productActions("active", "prod").promote).toBe(false);
    expect(productActions("invalid", "test")).toEqual({ activate: false, retire: false, promote: false });
    expect(productActions("inactive", "test")).toEqual({ activate: false, retire: false, promote: false });
  });
});
