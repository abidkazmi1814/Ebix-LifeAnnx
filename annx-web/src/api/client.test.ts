import { describe, expect, it, vi } from "vitest";
import { ApiError as LifeAnnxApiError } from "@lifeannx/api/client";
import { AnnxClient, ApiError, fetchHealth } from "./client";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

describe("AnnxClient", () => {
  it("calls the Annx API prefix with the bearer key", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({ name: "Alex Rivera", partner_code: "SRS01" }));
    const me = await new AnnxClient("annx_dev_rep", fetchMock).me();
    expect(me.partner_code).toBe("SRS01");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/annx/v1/me");
    expect(init.headers.Authorization).toBe("Bearer annx_dev_rep");
  });

  it("raises the shared LifeAnnx ApiError with the backend error envelope", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      json({ error: { code: "forbidden", message: "not an Annx partner", details: {} } }, 403),
    );
    const err = await new AnnxClient("k", fetchMock).me().catch((e) => e);
    expect(ApiError).toBe(LifeAnnxApiError);
    expect(err).toBeInstanceOf(LifeAnnxApiError);
    expect(err.status).toBe(403);
    expect(err.message).toBe("not an Annx partner");
  });

  it("reads health from /healthz", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({ app: "annx", env: "dev", database: "sqlite:annx_dev.db" }));
    const h = await fetchHealth(fetchMock);
    expect(fetchMock.mock.calls[0][0]).toBe("/healthz");
    expect(h.database).toBe("sqlite:annx_dev.db");
  });
});
