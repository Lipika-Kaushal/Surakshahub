import { ApiError } from "../api/client";
import type { Citation } from "../api/types";

const FRIENDLY_ERRORS: Record<string, string> = {
  ASSISTANT_UNAVAILABLE: "The assistant is not available right now. Please try again in a few minutes.",
  ASSISTANT_BUSY: "The assistant is handling a lot of questions right now. Please try again shortly.",
  ASSISTANT_DECLINED: "The assistant can't help with that request. Try rephrasing your question about a plan or policy.",
  SCOPE_CONFLICT: "Ask about either one of your policies or specific plans, not both at once.",
};

/** Replace assistant-specific error codes with a friendly message, keeping the correlation id. */
export function friendlyAssistantError(err: unknown): unknown {
  const friendly = err instanceof ApiError ? FRIENDLY_ERRORS[err.code] : undefined;
  if (err instanceof ApiError && friendly) {
    return new ApiError(err.status, err.code, friendly, err.correlationId, err.details);
  }
  return err;
}

const MISSING_DETAIL_WORDS: Record<string, string> = {
  product_id: "which plan you'd like a price for",
  age: "the age of the person to be insured",
  sum_insured: "how much cover (sum insured) you want",
  term_years: "the policy term in years",
  smoker: "whether the insured person smokes or uses tobacco",
};

/** Turn a missing_details field name into plain words. */
export function describeMissingDetail(field: string): string {
  return MISSING_DETAIL_WORDS[field] ?? field.replace(/_/g, " ");
}

/** e.g. "Section 4.2, Waiting Periods · Suraksha Health Optima v1" */
export function citationLabel(c: Citation): string {
  return `${c.label} · ${c.product_name} v${c.document_version}`;
}
