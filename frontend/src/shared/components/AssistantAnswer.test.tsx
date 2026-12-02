import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import type { AskOut, Citation } from "../api/types";
import { AssistantAnswer } from "./AssistantAnswer";

const citation: Citation = {
  clause_id: "cl-1",
  product_id: "p-1",
  product_name: "Suraksha Health Optima",
  document_version: 1,
  section_ref: "4.2",
  heading: "Waiting Periods",
  label: "Section 4.2, Waiting Periods",
  excerpt: "Pre-existing diseases are covered after 36 months of continuous coverage.",
};

const base: AskOut = {
  status: "ANSWERED",
  answer: "",
  parts: [],
  missing_details: [],
  quote: null,
  support_message: null,
  disclaimer: "This is general information, not advice.",
  scope: { policy_id: null, product_ids: [], document_versions: { "p-1": 1 } },
};

function renderAnswer(answer: AskOut, applyLink = false) {
  return render(
    <MemoryRouter>
      <AssistantAnswer answer={answer} applyLink={applyLink} />
    </MemoryRouter>,
  );
}

describe("AssistantAnswer", () => {
  it("renders ANSWERED parts with citation chips that expand to the excerpt", () => {
    renderAnswer({
      ...base,
      answer: "Pre-existing diseases have a 36-month waiting period.",
      parts: [{ text: "Pre-existing diseases have a 36-month waiting period.", citations: [citation] }],
    });
    expect(screen.getByText("Pre-existing diseases have a 36-month waiting period.")).toBeInTheDocument();
    const chip = screen.getByRole("button", { name: "Section 4.2, Waiting Periods · Suraksha Health Optima v1" });
    expect(chip).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(citation.excerpt)).not.toBeInTheDocument();
    fireEvent.click(chip);
    expect(chip).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(citation.excerpt)).toBeInTheDocument();
    expect(screen.getByText(base.disclaimer)).toBeInTheDocument();
  });

  it("shows the support message prominently for NOT_IN_DOCUMENTS", () => {
    renderAnswer({
      ...base,
      status: "NOT_IN_DOCUMENTS",
      answer: "I couldn't find this in the policy documents.",
      support_message: "Please contact support at 1800-000-000.",
    });
    expect(screen.getByRole("status")).toHaveTextContent("Please contact support at 1800-000-000.");
    expect(screen.getByText("I couldn't find this in the policy documents.")).toBeInTheDocument();
  });

  it("lists missing details in plain words for NEEDS_DETAILS", () => {
    renderAnswer({
      ...base,
      status: "NEEDS_DETAILS",
      answer: "I need a few details.",
      missing_details: ["age", "sum_insured"],
    });
    expect(screen.getByText("the age of the person to be insured")).toBeInTheDocument();
    expect(screen.getByText("how much cover (sum insured) you want")).toBeInTheDocument();
  });

  it("renders a quote card with an application link for QUOTED", () => {
    renderAnswer(
      {
        ...base,
        status: "QUOTED",
        answer: "Here is your premium from the calculator.",
        quote: {
          quote_id: "q-9",
          product_id: "p-1",
          product_name: "Suraksha Health Optima",
          age: 35,
          sum_insured: "500000.00",
          term_years: 1,
          smoker: false,
          annual_premium: "12000.00",
          gst: "2160.00",
          total_payable: "14160.00",
          valid_until: "2026-12-31T00:00:00Z",
        },
      },
      true,
    );
    expect(screen.getByRole("heading", { name: "Suraksha Health Optima" })).toBeInTheDocument();
    expect(screen.getByText("35")).toBeInTheDocument();
    expect(screen.getByText("₹5,00,000.00")).toBeInTheDocument();
    expect(screen.getByText("₹12,000.00")).toBeInTheDocument();
    expect(screen.getByText("₹2,160.00")).toBeInTheDocument();
    expect(screen.getByText("₹14,160.00")).toBeInTheDocument();
    expect(screen.getByText("1 year")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Continue to application" })).toHaveAttribute("href", "/apply/q-9");
  });

  it("omits the application link when not requested", () => {
    renderAnswer({
      ...base,
      status: "QUOTED",
      quote: {
        quote_id: "q-9", product_id: "p-1", product_name: "Plan", age: 30, sum_insured: "1", term_years: 2,
        smoker: false, annual_premium: "1", gst: "1", total_payable: "1", valid_until: "2026-12-31T00:00:00Z",
      },
    });
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});
