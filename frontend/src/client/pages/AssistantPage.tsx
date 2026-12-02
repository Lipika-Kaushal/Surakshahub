import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { catalogApi, policyApi } from "../../shared/api/endpoints";
import type { AskIn } from "../../shared/api/types";
import { AssistantHistory } from "../../shared/components/AssistantHistory";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAssistantSession } from "../../shared/components/useAssistantSession";
import { useAsync } from "../../shared/components/useAsync";
import { humanize } from "../../shared/utils/format";

type ScopeMode = "ALL" | "PLANS" | "POLICY";
const MAX_PLANS = 5;

export default function AssistantPage() {
  const [params] = useSearchParams();
  const initialPolicy = params.get("policy") ?? "";
  const initialPlan = params.get("plan") ?? "";
  const products = useAsync(() => catalogApi.list());
  const policies = useAsync(() => policyApi.mine());
  const session = useAssistantSession();

  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<ScopeMode>(initialPolicy ? "POLICY" : initialPlan ? "PLANS" : "ALL");
  const [planIds, setPlanIds] = useState<string[]>(initialPlan ? [initialPlan] : []);
  const [policyId, setPolicyId] = useState(initialPolicy);

  function togglePlan(id: string, checked: boolean) {
    setPlanIds((ids) => (checked ? [...ids, id].slice(0, MAX_PLANS) : ids.filter((x) => x !== id)));
  }

  function scopeLabel(): string {
    if (mode === "POLICY") {
      const p = policies.data?.items.find((x) => x.id === policyId);
      return p ? `Policy ${p.policy_number ?? p.product_name}` : "One of my policies";
    }
    if (mode === "PLANS") {
      const names = (products.data?.items ?? []).filter((p) => planIds.includes(p.id)).map((p) => p.name);
      return names.length ? names.join(", ") : "Selected plans";
    }
    return "All plans";
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: AskIn = { question: question.trim() };
    if (mode === "PLANS") body.product_ids = planIds;
    if (mode === "POLICY") body.policy_id = policyId;
    if (await session.ask(body, scopeLabel())) setQuestion("");
  }

  const scopeIncomplete = (mode === "PLANS" && planIds.length === 0) || (mode === "POLICY" && !policyId);

  return (
    <section className="assistant-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">ASK SURAKSHAHUB</p>
          <h1>Questions about your cover</h1>
          <p className="muted">Answers come from the policy wording, with the exact clauses quoted.</p>
        </div>
      </div>
      <ErrorBanner error={products.error ?? policies.error} />
      <form className="card" onSubmit={(e) => void submit(e)}>
        <label>
          Your question
          <textarea
            required
            minLength={3}
            maxLength={1000}
            placeholder="e.g. What is the waiting period for pre-existing diseases?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <fieldset>
          <legend>Search in</legend>
          <label className="check">
            <input type="radio" name="scope" checked={mode === "ALL"} onChange={() => setMode("ALL")} /> All plans
          </label>
          <label className="check">
            <input type="radio" name="scope" checked={mode === "PLANS"} onChange={() => setMode("PLANS")} /> Specific plans
          </label>
          <label className="check">
            <input type="radio" name="scope" checked={mode === "POLICY"} onChange={() => setMode("POLICY")} /> One of my policies
          </label>
          {mode === "PLANS" ? (
            <div className="scope-options">
              <p className="muted">Pick up to {MAX_PLANS} plans ({planIds.length} selected).</p>
              {products.loading ? <p aria-busy="true">Loading plans…</p> : null}
              {products.data?.items.map((p) => (
                <label key={p.id} className="check">
                  <input
                    type="checkbox"
                    checked={planIds.includes(p.id)}
                    disabled={!planIds.includes(p.id) && planIds.length >= MAX_PLANS}
                    onChange={(e) => togglePlan(p.id, e.target.checked)}
                  />{" "}
                  {p.name} <small className="muted">({humanize(p.category)})</small>
                </label>
              ))}
            </div>
          ) : null}
          {mode === "POLICY" ? (
            <div className="scope-options">
              {policies.loading ? <p aria-busy="true">Loading your policies…</p> : null}
              {policies.data && policies.data.items.length === 0 ? <p className="muted">You don't have any policies yet.</p> : null}
              {policies.data && policies.data.items.length > 0 ? (
                <label>
                  Policy
                  <select value={policyId} onChange={(e) => setPolicyId(e.target.value)}>
                    <option value="">Choose a policy…</option>
                    {policies.data.items.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.product_name} — {p.policy_number ?? humanize(p.status)}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
            </div>
          ) : null}
        </fieldset>
        <button type="submit" disabled={session.busy || scopeIncomplete || question.trim().length < 3}>
          {session.busy ? "Finding the answer…" : "Ask"}
        </button>
      </form>
      <ErrorBanner error={session.error} />
      {session.busy ? <p aria-busy="true">Reading the policy documents…</p> : null}
      <AssistantHistory history={session.history} applyLink />
    </section>
  );
}
