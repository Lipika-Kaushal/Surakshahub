import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { customerApi, policyApi, quoteApi } from "../../shared/api/endpoints";
import type {
  NomineeIn,
  NomineeOut,
  ProfileOut,
  ProfileUpdate,
  QuoteOut,
  Relationship,
} from "../../shared/api/types";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { useAsync } from "../../shared/components/useAsync";
import { formatINR, humanize } from "../../shared/utils/format";

const STEPS = ["Your details", "Nominee", "Review & consent"] as const;
const RELATIONSHIPS: Relationship[] = ["SPOUSE", "CHILD", "PARENT", "SIBLING", "OTHER"];

export default function ApplicationPage() {
  const { quoteId = "" } = useParams();
  const application = useAsync(
    () => Promise.all([quoteApi.get(quoteId), customerApi.me(), customerApi.nominees()]),
    [quoteId],
  );

  if (application.loading) return <p aria-busy="true">Loading your application…</p>;
  if (application.error || !application.data) {
    return <ErrorBanner error={application.error ?? new Error("Application details unavailable")} />;
  }

  return (
    <ApplicationWizard
      key={quoteId}
      quote={application.data[0]}
      profile={application.data[1]}
      savedNominees={application.data[2]}
    />
  );
}

function ApplicationWizard({
  quote,
  profile,
  savedNominees,
}: {
  quote: QuoteOut;
  profile: ProfileOut;
  savedNominees: NomineeOut[];
}) {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<ProfileUpdate>({
    full_name: profile.full_name,
    phone: profile.phone,
    date_of_birth: profile.date_of_birth,
    city: profile.city,
    smoker: profile.smoker,
  });
  const [nominees, setNominees] = useState(savedNominees);
  const [nomineeMode, setNomineeMode] = useState<"existing" | "new" | "skip">(
    savedNominees.length ? "existing" : "skip",
  );
  const [selectedNominee, setSelectedNominee] = useState(savedNominees[0]?.id ?? "");
  const remainingShare = Math.max(
    0,
    100 - nominees.reduce((total, nominee) => total + nominee.share_percent, 0),
  );
  const [nominee, setNominee] = useState<NomineeIn>({
    name: "",
    relationship: "SPOUSE",
    share_percent: Math.max(1, remainingShare),
  });
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  function updateProfile<K extends keyof ProfileUpdate>(key: K, value: ProfileUpdate[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (step < STEPS.length - 1) {
      setStep((current) => current + 1);
      return;
    }

    setBusy(true);
    setError(null);
    try {
      await customerApi.update({
        ...form,
        date_of_birth: form.date_of_birth || null,
        city: form.city?.trim() || null,
      });
      if (nomineeMode === "new") {
        const created = await customerApi.addNominee(nominee);
        setNominees((current) => [...current, created]);
        setSelectedNominee(created.id);
        setNomineeMode("existing");
      }
      const policy = await policyApi.purchase(quote.id);
      navigate(`/checkout/${policy.id}`);
    } catch (submitError) {
      setError(submitError);
    } finally {
      setBusy(false);
    }
  }

  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="application-layout">
      <section className="application-main">
        <div className="application-heading">
          <div>
            <p className="eyebrow">APPLICATION · {humanize(quote.category)}</p>
            <h1>Tell us a little about yourself</h1>
            <p className="muted">Complete these steps to prepare your proposal.</p>
          </div>
          <Link to={`/plans/${quote.product_id}`} className="text-link">Back to quote</Link>
        </div>

        <ol className="application-steps" aria-label="Application progress">
          {STEPS.map((label, index) => (
            <li key={label} className={index === step ? "current" : index < step ? "complete" : ""}>
              <span className="step-number">{index < step ? "✓" : index + 1}</span>
              <span>{label}</span>
            </li>
          ))}
        </ol>

        <ErrorBanner error={error} />
        <form className="card application-card" onSubmit={(e) => void submit(e)}>
          {step === 0 ? (
            <>
              <h2>Policyholder details</h2>
              <p className="muted">Use your legal details. These are saved to your SurakshaHub profile.</p>
              <div className="form-grid">
                <label>
                  Full legal name
                  <input required minLength={2} maxLength={120} autoComplete="name" value={form.full_name} onChange={(e) => updateProfile("full_name", e.target.value)} />
                </label>
                <label>
                  Mobile number
                  <input required pattern="\+?[0-9]{10,15}" inputMode="tel" autoComplete="tel" value={form.phone} onChange={(e) => updateProfile("phone", e.target.value)} />
                </label>
                <label>
                  Date of birth
                  <input type="date" required max={today} autoComplete="bday" value={form.date_of_birth ?? ""} onChange={(e) => updateProfile("date_of_birth", e.target.value || null)} />
                  <small>Applicants must be at least 18 years old for this demo.</small>
                </label>
                <label>
                  City of residence
                  <input required maxLength={80} autoComplete="address-level2" value={form.city ?? ""} onChange={(e) => updateProfile("city", e.target.value)} />
                </label>
              </div>
              {(quote.category === "HEALTH" || quote.category === "LIFE") && (
                <label className="check declaration-check">
                  <input type="checkbox" checked={form.smoker} onChange={(e) => updateProfile("smoker", e.target.checked)} />
                  I use tobacco or nicotine products
                </label>
              )}
            </>
          ) : null}

          {step === 1 ? (
            <>
              <h2>Nominee details</h2>
              <p className="muted">A nominee is the person you identify to receive benefits where applicable. You can manage nominees later in your profile.</p>
              {nominees.length ? (
                <fieldset className="choice-list">
                  <legend>Choose a saved nominee or add one</legend>
                  {nominees.map((item) => (
                    <label className="choice-card" key={item.id}>
                      <input type="radio" name="nominee-mode" checked={nomineeMode === "existing" && selectedNominee === item.id} onChange={() => { setNomineeMode("existing"); setSelectedNominee(item.id); }} />
                      <span><strong>{item.name}</strong><small>{humanize(item.relationship)} · {item.share_percent}% share</small></span>
                    </label>
                  ))}
                  {remainingShare > 0 && (
                    <label className="choice-card">
                      <input type="radio" name="nominee-mode" checked={nomineeMode === "new"} onChange={() => setNomineeMode("new")} />
                      <span><strong>Add a nominee</strong><small>Up to {remainingShare}% share available</small></span>
                    </label>
                  )}
                  <label className="choice-card">
                    <input type="radio" name="nominee-mode" checked={nomineeMode === "skip"} onChange={() => setNomineeMode("skip")} />
                    <span><strong>Choose later</strong><small>You can add a nominee from your profile.</small></span>
                  </label>
                </fieldset>
              ) : (
                <div className="notice">
                  <label className="check">
                    <input type="checkbox" checked={nomineeMode === "new"} onChange={(e) => setNomineeMode(e.target.checked ? "new" : "skip")} />
                    Add a nominee now (optional)
                  </label>
                </div>
              )}
              {nomineeMode === "new" ? (
                <div className="form-grid nominee-fields">
                  <label>
                    Nominee full name
                    <input required minLength={2} maxLength={120} value={nominee.name} onChange={(e) => setNominee({ ...nominee, name: e.target.value })} />
                  </label>
                  <label>
                    Relationship
                    <select value={nominee.relationship} onChange={(e) => setNominee({ ...nominee, relationship: e.target.value as Relationship })}>
                      {RELATIONSHIPS.map((relationship) => <option key={relationship} value={relationship}>{humanize(relationship)}</option>)}
                    </select>
                  </label>
                  <label>
                    Benefit share (%)
                    <input type="number" required min={1} max={remainingShare} value={nominee.share_percent} onChange={(e) => setNominee({ ...nominee, share_percent: Number(e.target.value) })} />
                  </label>
                </div>
              ) : null}
            </>
          ) : null}

          {step === 2 ? (
            <>
              <h2>Review and declarations</h2>
              <dl className="review-list">
                <div><dt>Applicant</dt><dd>{form.full_name} · {form.phone}</dd></div>
                <div><dt>Product</dt><dd>{quote.product_name}</dd></div>
                <div><dt>Cover amount</dt><dd>{formatINR(quote.sum_insured)}</dd></div>
                <div><dt>Term</dt><dd>{quote.term_years} year{quote.term_years === 1 ? "" : "s"}</dd></div>
                <div><dt>Nominee</dt><dd>{nomineeMode === "existing" ? nominees.find((item) => item.id === selectedNominee)?.name ?? "Saved nominee" : nomineeMode === "new" ? nominee.name : "Choose later"}</dd></div>
                <div className="review-total"><dt>Premium including tax</dt><dd>{formatINR(quote.total_payable)}</dd></div>
              </dl>
              <fieldset className="declarations">
                <legend>Before you continue</legend>
                <label className="check">
                  <input type="checkbox" required checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                  I confirm the details I provided are accurate to the best of my knowledge.
                </label>
                <label className="check">
                  <input type="checkbox" required />
                  I understand this is a demonstration flow and the sample policy wording is not an insurance contract.
                </label>
              </fieldset>
              <p className="muted">Your information is saved to your demo profile before the payment step. No real payment is collected.</p>
            </>
          ) : null}

          <div className="application-actions">
            <button type="button" className="secondary" disabled={step === 0 || busy} onClick={() => setStep((current) => current - 1)}>Back</button>
            <span className="muted">Step {step + 1} of {STEPS.length}</span>
            <button type="submit" disabled={busy}>{busy ? "Saving…" : step === STEPS.length - 1 ? "Continue to payment" : "Continue"}</button>
          </div>
        </form>
      </section>

      <aside className="card application-summary">
        <span className="pill">{humanize(quote.category)}</span>
        <h2>{quote.product_name}</h2>
        <p>Cover amount <strong>{formatINR(quote.sum_insured)}</strong></p>
        <p>Policy term <strong>{quote.term_years} year{quote.term_years === 1 ? "" : "s"}</strong></p>
        <hr />
        <p className="summary-total"><span>Total payable</span><strong>{formatINR(quote.total_payable)}</strong></p>
        <p className="muted">This is an illustrative quote for the demo environment. Review the insurer's official documents before purchasing real cover.</p>
      </aside>
    </div>
  );
}
