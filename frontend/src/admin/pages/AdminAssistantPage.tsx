import { useState, type ChangeEvent, type FormEvent } from "react";
import { assistantApi, catalogApi } from "../../shared/api/endpoints";
import type { BlobSyncOut, ClauseOut, ConsistencyOut, DocumentOut, ProductOut, ReindexOut } from "../../shared/api/types";
import { CitationList } from "../../shared/components/AssistantAnswer";
import { AssistantHistory } from "../../shared/components/AssistantHistory";
import { ErrorBanner } from "../../shared/components/ErrorBanner";
import { StatusBadge } from "../../shared/components/StatusBadge";
import { useAssistantSession } from "../../shared/components/useAssistantSession";
import { useAsync } from "../../shared/components/useAsync";
import { friendlyAssistantError } from "../../shared/utils/assistant";
import { formatDate } from "../../shared/utils/format";

function ProductSelect({ products, value, onChange }: { products: ProductOut[]; value: string; onChange: (id: string) => void }) {
  return (
    <select required value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Choose a product…</option>
      {products.map((p) => (
        <option key={p.id} value={p.id}>
          {p.name} ({p.code}){p.is_active ? "" : " — inactive"}
        </option>
      ))}
    </select>
  );
}

function DocumentsSection({ products }: { products: ProductOut[] }) {
  const [productId, setProductId] = useState("");
  const [title, setTitle] = useState("");
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [openDoc, setOpenDoc] = useState<string | null>(null);
  const [clauses, setClauses] = useState<Record<string, ClauseOut[]>>({});
  const [reindex, setReindex] = useState<ReindexOut | null>(null);
  const [blobSync, setBlobSync] = useState<BlobSyncOut | null>(null);
  const documents = useAsync(
    () => (productId ? assistantApi.listDocuments(productId) : Promise.resolve({ items: [] as DocumentOut[], total: 0 })),
    [productId],
  );

  function loadFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setContent(typeof reader.result === "string" ? reader.result : "");
      setTitle((t) => t || file.name.replace(/\.(txt|md)$/i, ""));
    };
    reader.onerror = () => setError(new Error("Could not read that file."));
    reader.readAsText(file);
  }

  async function upload(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const doc = await assistantApi.uploadDocument({
        product_id: productId,
        title: title.trim(),
        content,
        effective_from: effectiveFrom ? new Date(effectiveFrom).toISOString() : undefined,
      });
      setNotice(`Uploaded version ${doc.version} with ${doc.clause_count} clauses.`);
      setContent("");
      setTitle("");
      setEffectiveFrom("");
      documents.reload();
    } catch (err) {
      setError(friendlyAssistantError(err));
    } finally {
      setBusy(false);
    }
  }

  async function toggleClauses(id: string) {
    if (openDoc === id) {
      setOpenDoc(null);
      return;
    }
    setError(null);
    setOpenDoc(id);
    if (clauses[id]) return;
    try {
      const list = await assistantApi.clauses(id);
      setClauses((c) => ({ ...c, [id]: list }));
    } catch (err) {
      setError(err);
    }
  }

  async function runReindex() {
    setError(null);
    setBusy(true);
    try {
      setReindex(await assistantApi.reindex());
    } catch (err) {
      setError(friendlyAssistantError(err));
    } finally {
      setBusy(false);
    }
  }

  async function syncBlobStorage() {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const result = await assistantApi.syncBlobStorage();
      setBlobSync(result);
      setNotice(
        `Azure Blob sync complete: indexed ${result.imported.length}, unchanged ${result.unchanged_blobs.length}, skipped ${result.skipped_blobs.length}.`,
      );
      documents.reload();
    } catch (err) {
      setError(friendlyAssistantError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="docs-heading">
      <div className="section-heading">
        <h2 id="docs-heading">Policy documents</h2>
        <div className="button-row">
          <button type="button" className="secondary" disabled={busy} onClick={() => void syncBlobStorage()}>
            {busy ? "Syncing…" : "Sync from Azure Blob"}
          </button>
          <button type="button" className="secondary" disabled={busy} onClick={() => void runReindex()}>Reindex all</button>
        </div>
      </div>
      <p className="muted">
        Sync imports PDFs whose Azure blob metadata has a matching product_id. Select a product below to view
        its ID for the Azure metadata.
      </p>
      {reindex ? (
        <p className="notice success" role="status">
          Reindexed {reindex.clauses_reindexed} clauses with {reindex.embedding_model}.
        </p>
      ) : null}
      {notice ? <p className="notice success" role="status">{notice}</p> : null}
      {blobSync && blobSync.skipped_blobs.length > 0 ? (
        <details>
          <summary>Skipped Azure blobs</summary>
          <ul>
            {blobSync.skipped_blobs.map((blob) => (
              <li key={blob.blob_name}>{blob.blob_name}: {blob.reason}</li>
            ))}
          </ul>
        </details>
      ) : null}
      <ErrorBanner error={error ?? documents.error} />
      <form onSubmit={(e) => void upload(e)}>
        <div className="form-grid">
          <label>Product<ProductSelect products={products} value={productId} onChange={setProductId} /></label>
          <label>Title<input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label>
            Effective from (optional)
            <input type="datetime-local" value={effectiveFrom} onChange={(e) => setEffectiveFrom(e.target.value)} />
          </label>
          <label>
            Load .txt / .md file
            <input type="file" accept=".txt,.md,text/plain,text/markdown" onChange={loadFile} />
          </label>
        </div>
        {productId ? <p className="muted">Azure Blob product_id: <code>{productId}</code></p> : null}
        <label>
          Policy wording (plain text or Markdown)
          <textarea className="document-text" required minLength={20} value={content} onChange={(e) => setContent(e.target.value)} />
        </label>
        <button type="submit" disabled={busy || !productId}>Upload new version</button>
      </form>

      {productId ? (
        <>
          <h3>Versions</h3>
          {documents.loading ? <p aria-busy="true">Loading…</p> : null}
          {documents.data && documents.data.items.length === 0 ? <p className="muted">No documents for this product yet.</p> : null}
          {documents.data && documents.data.items.length > 0 ? (
            <table className="table">
              <thead>
                <tr><th>Version</th><th>Title</th><th>Clauses</th><th>Effective from</th><th>Uploaded</th><th /></tr>
              </thead>
              <tbody>
                {documents.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>v{d.version}</td>
                    <td>{d.title}</td>
                    <td>{d.clause_count}</td>
                    <td>{formatDate(d.effective_from)}</td>
                    <td>{formatDate(d.created_at)}</td>
                    <td>
                      <button type="button" className="link" aria-expanded={openDoc === d.id} onClick={() => void toggleClauses(d.id)}>
                        {openDoc === d.id ? "Hide clauses" : "View clauses"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
          {openDoc ? (
            clauses[openDoc] ? (
              <ol className="clause-list">
                {clauses[openDoc].map((c) => (
                  <li key={c.id}>
                    <strong>{c.section_ref ? `${c.section_ref} ` : ""}{c.heading}</strong>
                    <p>{c.text}</p>
                  </li>
                ))}
              </ol>
            ) : (
              <p aria-busy="true">Loading clauses…</p>
            )
          ) : null}
        </>
      ) : null}
    </section>
  );
}

function SearchSection() {
  const session = useAssistantSession();
  const [question, setQuestion] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await session.ask({ question: question.trim() }, "All plans (incl. inactive)")) setQuestion("");
  }

  return (
    <section className="card" aria-labelledby="search-heading">
      <h2 id="search-heading">Search across plans</h2>
      <form onSubmit={(e) => void submit(e)}>
        <label>
          Question
          <textarea required minLength={3} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} />
        </label>
        <button type="submit" disabled={session.busy || question.trim().length < 3}>
          {session.busy ? "Searching…" : "Search"}
        </button>
      </form>
      <ErrorBanner error={session.error} />
      <AssistantHistory history={session.history} />
    </section>
  );
}

function ConsistencySection({ products }: { products: ProductOut[] }) {
  const [productId, setProductId] = useState("");
  const [result, setResult] = useState<ConsistencyOut | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function run(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      setResult(await assistantApi.consistencyCheck({ product_id: productId }));
    } catch (err) {
      setResult(null);
      setError(friendlyAssistantError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="consistency-heading">
      <h2 id="consistency-heading">Consistency check</h2>
      <p className="muted">Compares the catalog description and features with the latest policy wording.</p>
      <form className="inline-form" onSubmit={(e) => void run(e)}>
        <label>Product<ProductSelect products={products} value={productId} onChange={setProductId} /></label>
        <button type="submit" disabled={busy || !productId}>{busy ? "Checking…" : "Run check"}</button>
      </form>
      <ErrorBanner error={error} />
      {result ? (
        <>
          <p className={result.contradictions > 0 ? "alert" : "notice success"} role="status">
            {result.product_name} (document v{result.document_version}):{" "}
            <strong>{result.contradictions} contradiction{result.contradictions === 1 ? "" : "s"}</strong> found
            in {result.findings.length} statement{result.findings.length === 1 ? "" : "s"}.
          </p>
          <table className="table">
            <thead>
              <tr><th>Statement</th><th>Verdict</th><th>Explanation & sources</th></tr>
            </thead>
            <tbody>
              {result.findings.map((f, i) => (
                <tr key={i} className={f.verdict === "CONTRADICTS" ? "row-flag" : undefined}>
                  <td>{f.statement}</td>
                  <td><StatusBadge status={f.verdict} /></td>
                  <td>
                    {f.explanation}
                    <CitationList citations={f.citations} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </section>
  );
}

export default function AdminAssistantPage() {
  const products = useAsync(() => catalogApi.list(undefined, true));
  const items = products.data?.items ?? [];
  return (
    <section>
      <h1>Assistant</h1>
      <ErrorBanner error={products.error} />
      <DocumentsSection products={items} />
      <SearchSection />
      <ConsistencySection products={items} />
    </section>
  );
}
