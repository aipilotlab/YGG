"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch, basicAuth, responseError } from "../lib/api";

type QualityReport = {
  rows_accepted?: number;
  duplicate_booking_id_count?: number;
  totals?: Record<string, string>;
  disappearance_validation?: { performed?: boolean; reason?: string; new_flags?: number };
  issue_counts?: Record<string, number>;
};

type ImportBatch = {
  id: string;
  original_filename: string;
  status: string;
  uploaded_at: string;
  rows_received: number;
  rows_accepted: number;
  rows_with_warnings: number;
  rows_with_errors: number;
  duplicate_rows_excluded: number;
  distinct_booking_ids: number;
  missing_booking_id_rows: number;
  new_bookings: number;
  changed_bookings: number;
  disappearance_flags: number;
  quality_report: QualityReport | null;
  error_message: string | null;
};

const AUTH_KEY = "ygg-admin-authorization";

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  );
}

function QualityDetails({ batch }: { batch: ImportBatch }) {
  const report = batch.quality_report;
  if (!report) return <p className="muted">No quality report is available.</p>;
  return (
    <div className="quality-grid">
      <div>
        <h3>Reconciled totals</h3>
        <dl>
          {Object.entries(report.totals || {}).map(([field, value]) => (
            <div key={field}><dt>{field}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      </div>
      <div>
        <h3>Quality checks</h3>
        <p>Accepted rows: {report.rows_accepted ?? 0}</p>
        <p>Duplicate IDs: {report.duplicate_booking_id_count ?? 0}</p>
        <p>
          Disappearance validation: {report.disappearance_validation?.performed ? "performed" : "skipped"}
          {report.disappearance_validation?.reason ? ` (${report.disappearance_validation.reason})` : ""}
        </p>
        <h3>Issues</h3>
        <ul>
          {Object.entries(report.issue_counts || {}).map(([code, count]) => (
            <li key={code}><span>{code}</span><strong>{count}</strong></li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function ImportsPage() {
  const [authorization, setAuthorization] = useState("");
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadBatches = useCallback(async (auth: string) => {
    const response = await apiFetch("/api/imports", auth);
    if (response.status === 401) {
      sessionStorage.removeItem(AUTH_KEY);
      setAuthorization("");
      throw new Error("Your administrator session is no longer valid");
    }
    if (!response.ok) throw new Error(await responseError(response));
    setBatches(await response.json());
  }, []);

  useEffect(() => {
    const stored = sessionStorage.getItem(AUTH_KEY);
    if (!stored) return;
    setAuthorization(stored);
    loadBatches(stored).catch((reason: Error) => setError(reason.message));
  }, [loadBatches]);

  async function login(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const auth = basicAuth(username, password);
    try {
      const response = await apiFetch("/api/auth/login", auth, { method: "POST" });
      if (!response.ok) throw new Error(await responseError(response));
      sessionStorage.setItem(AUTH_KEY, auth);
      setAuthorization(auth);
      setPassword("");
      await loadBatches(auth);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Choose an .xlsx or .xlsm workbook first");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      const response = await apiFetch("/api/imports", authorization, { method: "POST", body });
      if (!response.ok) throw new Error(await responseError(response));
      const result = await response.json();
      setMessage(`Import ${result.batch_id} finished with status ${result.status}`);
      setFile(null);
      const input = document.getElementById("workbook") as HTMLInputElement | null;
      if (input) input.value = "";
      await loadBatches(authorization);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  if (!authorization) {
    return (
      <main className="login-shell">
        <section className="login-card">
          <p className="eyebrow">YGG · Phase 1</p>
          <h1>Booking imports</h1>
          <p className="muted">Sign in with the administrator account configured on the server.</p>
          <form onSubmit={login} className="stack">
            <label>Username<input value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" required /></label>
            <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label>
            {error && <p className="alert error">{error}</p>}
            <button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
          </form>
        </section>
      </main>
    );
  }

  return (
    <main>
      <header className="page-header">
        <div><p className="eyebrow">YGG · Booking intelligence</p><h1>YTD snapshot imports</h1></div>
        <button className="secondary" onClick={() => { sessionStorage.removeItem(AUTH_KEY); setAuthorization(""); setBatches([]); }}>Sign out</button>
      </header>

      <section className="panel upload-panel">
        <div>
          <h2>Upload a new snapshot</h2>
          <p className="muted">The original workbook is preserved. An identical file is rejected by its SHA-256 hash.</p>
        </div>
        <form onSubmit={upload} className="upload-form">
          <input id="workbook" type="file" accept=".xlsx,.xlsm" onChange={(event) => setFile(event.target.files?.[0] || null)} />
          <button disabled={busy || !file}>{busy ? "Importing…" : "Upload and import"}</button>
        </form>
        {message && <p className="alert success">{message}</p>}
        {error && <p className="alert error">{error}</p>}
      </section>

      <section className="panel">
        <div className="section-heading"><div><h2>Import history</h2><p className="muted">Booking counts use unique BookingsID values.</p></div><button className="secondary" onClick={() => loadBatches(authorization).catch((reason: Error) => setError(reason.message))}>Refresh</button></div>
        {batches.length === 0 ? <p className="empty">No import batches yet.</p> : (
          <div className="batch-list">
            {batches.map((batch) => (
              <article className="batch" key={batch.id}>
                <button className="batch-heading" onClick={() => setExpanded(expanded === batch.id ? null : batch.id)} aria-expanded={expanded === batch.id}>
                  <span><strong>{batch.original_filename}</strong><small>{formatDate(batch.uploaded_at)}</small></span>
                  <span className={`status ${batch.status.toLowerCase()}`}>{batch.status.replaceAll("_", " ")}</span>
                </button>
                <div className="metrics">
                  <div><strong>{batch.rows_received}</strong><span>Rows</span></div>
                  <div><strong>{batch.distinct_booking_ids}</strong><span>Unique IDs</span></div>
                  <div><strong>{batch.missing_booking_id_rows}</strong><span>Missing IDs</span></div>
                  <div><strong>{batch.duplicate_rows_excluded}</strong><span>Duplicates excluded</span></div>
                  <div><strong>{batch.changed_bookings}</strong><span>Changed</span></div>
                  <div><strong>{batch.disappearance_flags}</strong><span>Potentially disappeared</span></div>
                </div>
                {batch.error_message && <p className="alert error">{batch.error_message}</p>}
                {expanded === batch.id && <QualityDetails batch={batch} />}
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
