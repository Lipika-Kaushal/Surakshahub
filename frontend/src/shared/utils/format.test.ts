import { describe, expect, it } from "vitest";
import { formatDate, formatINR, humanize } from "./format";

describe("formatINR", () => {
  it("formats decimal strings in Indian grouping", () => {
    expect(formatINR("1250000.50")).toBe("₹12,50,000.50");
    expect(formatINR("2360.00")).toBe("₹2,360.00");
  });
  it("handles empty and invalid values", () => {
    expect(formatINR(null)).toBe("—");
    expect(formatINR("abc")).toBe("—");
  });
});

describe("formatDate / humanize", () => {
  it("formats dates and enum labels", () => {
    expect(formatDate("2026-12-01")).toContain("2026");
    expect(formatDate(null)).toBe("—");
    expect(humanize("PENDING_PAYMENT")).toBe("Pending Payment");
    expect(humanize("payment.completed")).toBe("Payment Completed");
  });
});
