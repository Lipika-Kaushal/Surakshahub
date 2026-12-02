import { describe, expect, it } from "vitest";
import { ApiError } from "../api/client";
import type { Citation } from "../api/types";
import { citationLabel, describeMissingDetail, friendlyAssistantError } from "./assistant";

describe("assistant helpers", () => {
  it("maps assistant error codes to friendly messages and keeps the correlation id", () => {
    const err = friendlyAssistantError(new ApiError(503, "ASSISTANT_BUSY", "busy", "cid"));
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ code: "ASSISTANT_BUSY", correlationId: "cid" });
    expect((err as ApiError).message).toMatch(/try again shortly/);
  });

  it("passes other errors through unchanged", () => {
    const original = new ApiError(404, "POLICY_NOT_FOUND", "Policy not found", null);
    expect(friendlyAssistantError(original)).toBe(original);
  });

  it("describes missing details in plain words", () => {
    expect(describeMissingDetail("sum_insured")).toMatch(/how much cover/);
    expect(describeMissingDetail("something_else")).toBe("something else");
  });

  it("builds a citation label", () => {
    const c: Citation = {
      clause_id: "c1", product_id: "p1", product_name: "Suraksha Health Optima", document_version: 1,
      section_ref: "4.2", heading: "Waiting Periods", label: "Section 4.2, Waiting Periods", excerpt: "x",
    };
    expect(citationLabel(c)).toBe("Section 4.2, Waiting Periods · Suraksha Health Optima v1");
  });
});
