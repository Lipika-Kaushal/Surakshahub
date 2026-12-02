import { useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { paymentApi, policyApi } from "../../shared/api/endpoints";
import type { PaymentMethod, PaymentOut } from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { StatusBadge } from "../../shared/components/StatusBadge";
import { useAsync } from "../../shared/components/useAsync";
import { formatINR } from "../../shared/utils/format";

const METHODS: PaymentMethod[] = ["UPI", "CARD", "NETBANKING"];

export default function CheckoutPage() {
  const { policyId = "" } = useParams();
  const policy = useAsync(() => policyApi.get(policyId), [policyId]);
  const [method, setMethod] = useState<PaymentMethod>("UPI");
  const [payment, setPayment] = useState<PaymentOut | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  // One idempotency key per pay attempt; retried network failures reuse it.
  const attemptKey = useRef<string>(crypto.randomUUID());

  async function pay(simulateFailure = false) {
    setBusy(true);
    setError(null);
    try {
      const result = await paymentApi.pay({ policy_id: policyId, method, simulate_failure: simulateFailure }, attemptKey.current);
      setPayment(result);
      attemptKey.current = crypto.randomUUID();
      // Policy activation is asynchronous (payment.completed event) — poll briefly.
      if (result.status === "SUCCESS") setTimeout(() => policy.reload(), 1500);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  const p = policy.data;
  if (policy.loading && !p) return <p aria-busy="true">Loading…</p>;
  if (!p) return <ErrorBanner error={policy.error} />;

  return (
    <section className="card narrow">
      <h1>Checkout</h1>
      <p>
        <strong>{p.product_name}</strong> · {p.term_years} year term · <StatusBadge status={p.status} />
      </p>
      <p className="amount">{formatINR(p.premium_amount)}</p>
      <ErrorBanner error={error} />
      {payment ? (
        <div className={payment.status === "SUCCESS" ? "notice success" : "alert"} role="status">
          Payment {payment.status === "SUCCESS" ? "successful" : `failed (${payment.failure_reason ?? "declined"})`} · Ref {payment.gateway_reference}
        </div>
      ) : null}
      {p.status === "PENDING_PAYMENT" ? (
        <>
          <fieldset>
            <legend>Payment method</legend>
            {METHODS.map((m) => (
              <label key={m} className="check">
                <input type="radio" name="method" value={m} checked={method === m} onChange={() => setMethod(m)} /> {m}
              </label>
            ))}
          </fieldset>
          <button type="button" disabled={busy} onClick={() => void pay()}>Pay {formatINR(p.premium_amount)}</button>{" "}
          <button type="button" className="secondary" disabled={busy} onClick={() => void pay(true)} title="Demo only">
            Simulate failed payment
          </button>
          <p className="muted">This is a demo gateway. No real money is charged and no card details are collected.</p>
        </>
      ) : (
        <p>
          {p.policy_number ? <>Policy number <strong>{p.policy_number}</strong>. </> : null}
          <Link to="/policies">Go to my policies →</Link>
        </p>
      )}
    </section>
  );
}
