import { useState } from "react";
import { Link } from "react-router";
import type { AskOut, Citation, QuoteSummary } from "../api/types";
import { citationLabel, describeMissingDetail } from "../utils/assistant";
import { formatDate, formatINR } from "../utils/format";

export function CitationChip({ citation }: { citation: Citation }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="citation">
      <button type="button" className="citation-chip" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {citationLabel(citation)}
      </button>
      {open ? <blockquote className="citation-excerpt">{citation.excerpt}</blockquote> : null}
    </span>
  );
}

export function CitationList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) return null;
  return (
    <div className="citations" aria-label="Sources">
      {citations.map((c) => <CitationChip key={c.clause_id} citation={c} />)}
    </div>
  );
}

export function QuoteCard({ quote, applyLink }: { quote: QuoteSummary; applyLink?: boolean }) {
  return (
    <div className="card quote-card">
      <h3>{quote.product_name}</h3>
      <table className="breakdown">
        <tbody>
          <tr><td>Age</td><td>{quote.age}</td></tr>
          <tr><td>Sum insured</td><td>{formatINR(quote.sum_insured)}</td></tr>
          <tr><td>Term</td><td>{quote.term_years} year{quote.term_years === 1 ? "" : "s"}</td></tr>
          <tr><th>Annual premium</th><th>{formatINR(quote.annual_premium)}</th></tr>
          <tr><td>GST</td><td>{formatINR(quote.gst)}</td></tr>
          <tr className="total"><th>Total payable</th><th>{formatINR(quote.total_payable)}</th></tr>
        </tbody>
      </table>
      <p className="muted">Quote valid until {formatDate(quote.valid_until)}.</p>
      {applyLink ? <Link className="button" to={`/apply/${quote.quote_id}`}>Continue to application</Link> : null}
    </div>
  );
}

/** Renders one assistant answer: cited parts, support message, missing details, quote and disclaimer. */
export function AssistantAnswer({ answer, applyLink = false }: { answer: AskOut; applyLink?: boolean }) {
  return (
    <div className="assistant-answer">
      {answer.status === "NOT_IN_DOCUMENTS" ? (
        <div className="support-message" role="status">
          <strong>{answer.support_message ?? "We couldn't find this in the policy documents."}</strong>
        </div>
      ) : null}
      {answer.parts.length > 0 ? (
        answer.parts.map((part, i) => (
          <div key={i} className="answer-part">
            <p>{part.text}</p>
            <CitationList citations={part.citations} />
          </div>
        ))
      ) : answer.answer && (answer.status !== "NOT_IN_DOCUMENTS" || answer.answer !== answer.support_message) ? (
        <p>{answer.answer}</p>
      ) : null}
      {answer.status === "NEEDS_DETAILS" && answer.missing_details.length > 0 ? (
        <div className="missing-details">
          <p>To answer this, please tell us:</p>
          <ul>{answer.missing_details.map((d) => <li key={d}>{describeMissingDetail(d)}</li>)}</ul>
        </div>
      ) : null}
      {answer.quote ? <QuoteCard quote={answer.quote} applyLink={applyLink} /> : null}
      <p className="disclaimer">{answer.disclaimer}</p>
    </div>
  );
}
