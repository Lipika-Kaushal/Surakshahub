import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./client";
import { assistantApi } from "./endpoints";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => vi.unstubAllGlobals());

describe("assistantApi", () => {
  it("posts questions to /api/v1/assistant/ask", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { status: "ANSWERED" }));
    vi.stubGlobal("fetch", fetchMock);
    await assistantApi.ask({ question: "What is covered?", policy_id: "pol-1" });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/assistant\/ask$/);
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual({ question: "What is covered?", policy_id: "pol-1" });
  });

  it("lists documents filtered by product", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { items: [], total: 0 }));
    vi.stubGlobal("fetch", fetchMock);
    await assistantApi.listDocuments("p-1");
    const [url] = fetchMock.mock.calls[0] as [string];
    const parsed = new URL(url);
    expect(parsed.pathname).toBe("/api/v1/assistant/documents");
    expect(parsed.searchParams.get("product_id")).toBe("p-1");
    expect(parsed.searchParams.get("limit")).toBe("50");
  });

  it("hits clauses, reindex and consistency-check paths", async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse(200, {})));
    vi.stubGlobal("fetch", fetchMock);
    await assistantApi.syncBlobStorage();
    await assistantApi.clauses("doc-1");
    await assistantApi.reindex();
    await assistantApi.consistencyCheck({ product_id: "p-1" });
    const urls = fetchMock.mock.calls.map((c) => new URL(c[0] as string).pathname);
    expect(urls).toEqual([
      "/api/v1/assistant/documents/sync-blob-storage",
      "/api/v1/assistant/documents/doc-1/clauses",
      "/api/v1/assistant/documents/reindex",
      "/api/v1/assistant/consistency-check",
    ]);
  });

  it("surfaces DOCUMENT_UNCHANGED as an ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse(409, { error: { code: "DOCUMENT_UNCHANGED", message: "Same content" } })),
    );
    const err = await assistantApi
      .uploadDocument({ product_id: "p-1", title: "T", content: "x".repeat(30) })
      .catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 409, code: "DOCUMENT_UNCHANGED" });
  });
});
