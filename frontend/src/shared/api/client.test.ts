import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, configureTokens } from "./client";

function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

afterEach(() => {
  vi.unstubAllGlobals();
  configureTokens({ getAccessToken: () => null, refresh: async () => false });
});

describe("api client", () => {
  it("sends bearer token and correlation id, parses JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    configureTokens({ getAccessToken: () => "tok", refresh: async () => false });
    await expect(api("/api/v1/auth/me")).resolves.toEqual({ ok: true });
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers.Authorization).toBe("Bearer tok");
    expect(headers["X-Correlation-ID"]).toMatch(/[0-9a-f-]{36}/);
  });

  it("maps the backend error envelope to ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(400, { error: { code: "QUOTE_EXPIRED", message: "Quote has expired" } }, { "X-Correlation-ID": "cid" }),
      ),
    );
    const err = await api("/api/v1/policies", { method: "POST", body: {} }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 400, code: "QUOTE_EXPIRED", correlationId: "cid" });
  });

  it("refreshes once on 401 and retries", async () => {
    let token = "old";
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: "TOKEN_EXPIRED", message: "expired" } }))
      .mockResolvedValueOnce(jsonResponse(200, { ok: 1 }));
    vi.stubGlobal("fetch", fetchMock);
    configureTokens({
      getAccessToken: () => token,
      refresh: async () => {
        token = "new";
        return true;
      },
    });
    await expect(api("/api/v1/policies/mine")).resolves.toEqual({ ok: 1 });
    const [, init] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer new");
  });

  it("reports network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await expect(api("/x")).rejects.toMatchObject({ code: "NETWORK_ERROR" });
  });
});
