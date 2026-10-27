import { describe, expect, it, vi } from "vitest";
import { ApiClient, ApiError } from "./client";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

function mockFetch(...responses: Response[]) {
  const fn = vi.fn();
  responses.forEach((r) => fn.mockResolvedValueOnce(r));
  return fn;
}

describe("ApiClient", () => {
  it("sends the bearer key and JSON body to /api/v1", async () => {
    const fetchMock = mockFetch(jsonResponse({ id: "run-1", score: 40 }, 201));
    const api = new ApiClient("lax_dev_summit_cm", fetchMock);
    const run = await api.runReadiness("case-1");
    expect(run.score).toBe(40);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/cases/case-1/readiness-checks");
    expect(init.method).toBe("POST");
    expect(init.headers.Authorization).toBe("Bearer lax_dev_summit_cm");
    expect(init.headers["Content-Type"]).toBe("application/json");
    expect(init.body).toBe("{}");
  });

  it("turns the backend error envelope into an ApiError with details", async () => {
    const fetchMock = mockFetch(
      jsonResponse(
        { error: { code: "conflict", message: "2 open blocker(s)", details: { open_blockers: ["SIG-AGENT", "BENE-100"] } } },
        409,
      ),
    );
    const api = new ApiClient("k", fetchMock);
    const err = await api.submitCase("c1").catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.code).toBe("conflict");
    expect(err.details.open_blockers).toEqual(["SIG-AGENT", "BENE-100"]);
  });

  it("formats FastAPI validation errors", async () => {
    const fetchMock = mockFetch(
      jsonResponse({ detail: [{ loc: ["body", "reason"], msg: "Field required" }] }, 422),
    );
    const err = await new ApiClient("k", fetchMock).dismissJob("j1", "").catch((e) => e);
    expect(err.status).toBe(422);
    expect(err.message).toBe("reason: Field required");
  });

  it("returns null when there is no readiness check or review yet", async () => {
    const notFound = () => jsonResponse({ error: { code: "not_found", message: "none" } }, 404);
    const api = new ApiClient("k", mockFetch(notFound(), notFound()));
    expect(await api.latestReadiness("c1")).toBeNull();
    expect(await api.caseReview("c1")).toBeNull();
  });

  it("still throws other errors from optional lookups", async () => {
    const api = new ApiClient("k", mockFetch(jsonResponse({ error: { code: "unauthenticated", message: "no" } }, 401)));
    await expect(api.latestReadiness("c1")).rejects.toMatchObject({ status: 401 });
  });

  it("creates an AI job and polls until it is finished", async () => {
    const fetchMock = mockFetch(
      jsonResponse({ job_id: "j1", status: "queued" }, 202),
      jsonResponse({ id: "j1", status: "queued" }),
      jsonResponse({ id: "j1", status: "running" }),
      jsonResponse({ id: "j1", status: "succeeded", result: { ai_generated: true } }),
    );
    const api = new ApiClient("k", fetchMock);
    const { job_id } = await api.createAIJob("nigo_explain", "c1", "run-1");
    const job = await api.waitForJob(job_id, { intervalMs: 1 });
    expect(job.status).toBe("succeeded");
    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      task: "nigo_explain",
      case_id: "c1",
      subject_id: "run-1",
    });
  });

  it("uploads CSV as multipart without forcing a JSON content type", async () => {
    const fetchMock = mockFetch(jsonResponse({ applied: 5 }));
    await new ApiClient("k", fetchMock).importStatusCsv(new File(["a,b"], "events.csv"));
    const init = fetchMock.mock.calls[0][1];
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("returns text for non-JSON responses (evidence pack HTML)", async () => {
    const fetchMock = mockFetch(new Response("<html>pack</html>", { headers: { "content-type": "text/html" } }));
    expect(await new ApiClient("k", fetchMock).evidencePackHtml("r1")).toBe("<html>pack</html>");
  });
});
