import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { TxAttachments, TxDetail } from "../../api/types";

const api = { attachments: vi.fn(), addAttachment: vi.fn(), removeAttachment: vi.fn() };
vi.mock("../../auth", () => ({ useApi: () => api }));

const { AttachmentsPanel } = await import("./ValidationPanel");

const list = (complete: boolean): TxAttachments => ({
  requirements: [{ code: "CLIENT_ID", label: "Client identification", reason: "every application", complete }],
  attachments: complete
    ? [{ id: "a1", requirement: "CLIENT_ID", filename: "client-id.pdf", content_type: "application/pdf", size: 2048,
         sha256: "x", uploaded_by_name: "Alex Rivera", created_at: "2026-10-28T10:00:00Z" }]
    : [],
  can_change: true,
});

const tx = (version: number) => ({ id: "t1", data_version: version }) as unknown as TxDetail;

describe("AttachmentsPanel", () => {
  it("keeps the upload's answer when an older refresh arrives after it", async () => {
    api.attachments.mockResolvedValueOnce(list(false)); // first load
    const { rerender } = render(<AttachmentsPanel tx={tx(1)} onChanged={() => {}} />);
    expect(await screen.findByText("missing")).toBeInTheDocument();

    // The application is saved: a refresh starts, and its (pre-upload) answer is held back.
    let releaseRefresh: (v: TxAttachments) => void = () => {};
    api.attachments.mockReturnValueOnce(new Promise<TxAttachments>((r) => (releaseRefresh = r)));
    rerender(<AttachmentsPanel tx={tx(2)} onChanged={() => {}} />);

    // The rep attaches the client ID; the upload answers first.
    api.addAttachment.mockResolvedValueOnce(list(true));
    await userEvent.selectOptions(screen.getByLabelText("Requirement"), "CLIENT_ID");
    await userEvent.upload(screen.getByLabelText("File"), new File(["%PDF"], "client-id.pdf", { type: "application/pdf" }));
    expect(await screen.findByText("complete")).toBeInTheDocument();
    expect(api.addAttachment).toHaveBeenCalledWith("t1", expect.any(File), "CLIENT_ID");

    // Now the out-of-date refresh arrives: it must not bring "missing" back.
    await act(async () => releaseRefresh(list(false)));
    expect(screen.getByText("complete")).toBeInTheDocument();
    expect(screen.queryByText("missing")).not.toBeInTheDocument();
  });

  it("still shows a newer refresh", async () => {
    api.attachments.mockResolvedValueOnce(list(false));
    const { rerender } = render(<AttachmentsPanel tx={tx(1)} onChanged={() => {}} />);
    expect(await screen.findByText("missing")).toBeInTheDocument();
    api.attachments.mockResolvedValueOnce(list(true));
    rerender(<AttachmentsPanel tx={tx(2)} onChanged={() => {}} />);
    expect(await screen.findByText("complete")).toBeInTheDocument();
  });
});
