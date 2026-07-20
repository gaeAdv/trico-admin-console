import React, { useEffect, useState } from "react";
import { api, getEnvironment } from "../lib/api";
import Layout from "../components/Layout";

const ATLAS_PROJECT_ID = "6a53bed57ea2f16c2914b084";
const ATLAS_CLUSTER_ID = "6a53bf5ba12aaad7edec50cb";
const ATLAS_PLATFORM_DB = { prod: "apptrico", test: "apptrico_test" };

function atlasAnalysisLink(idAnalysis) {
  if (!idAnalysis) return null;
  const dbName = ATLAS_PLATFORM_DB[getEnvironment()] || ATLAS_PLATFORM_DB.prod;
  const filter = encodeURIComponent(JSON.stringify({ id: idAnalysis }));
  return `https://cloud.mongodb.com/v2/${ATLAS_PROJECT_ID}#/explorer/${ATLAS_CLUSTER_ID}/${dbName}/analyses/find?filter=${filter}`;
}

function LogDetailModal({ log, onClose }) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-card usage-log-modal" onClick={(e) => e.stopPropagation()}>
        <h2>Dettaglio chiamata</h2>
        <dl className="log-detail-grid">
          <dt>Timestamp</dt><dd>{log.timestamp}</dd>
          <dt>Endpoint</dt><dd>{log.method} {log.endpoint}</dd>
          <dt>Status code</dt><dd>{log.status_code}</dd>
          <dt>Latenza</dt><dd>{log.latency_ms} ms</dd>
          <dt>Chiave chiamante</dt><dd>{log.caller_key_type || "—"}</dd>
          <dt>Brand</dt><dd>{log.brand_id || "unknown"}</dd>
          <dt>IP client</dt><dd>{log.client_ip || "—"}</dd>
          <dt>Rate limited</dt><dd>{log.rate_limited ? "sì" : "no"}</dd>
          <dt>Analysis ID</dt>
          <dd>
            {log.id_analysis ? (
              <>
                {log.id_analysis}{" "}
                <a className="atlas-link" href={atlasAnalysisLink(log.id_analysis)} target="_blank" rel="noreferrer">
                  Apri in Atlas
                </a>
              </>
            ) : (
              "—"
            )}
          </dd>
          <dt>Utente</dt><dd>{log.utente || "—"}</dd>
          <dt>Model</dt><dd>{log.model || "—"}</dd>
          <dt>Token input</dt><dd>{log.tokens_input ?? "—"}</dd>
          <dt>Token output</dt><dd>{log.tokens_output ?? "—"}</dd>
          <dt>Costo (USD)</dt><dd>{log.cost_usd != null ? `$${Number(log.cost_usd).toFixed(4)}` : "—"}</dd>
        </dl>

        <h3>Request</h3>
        {log.request ? (
          <pre className="json-viewer">{JSON.stringify(log.request, null, 2)}</pre>
        ) : (
          <p className="muted-note">Non disponibile per questo endpoint.</p>
        )}

        <h3>Response</h3>
        {log.response ? (
          <pre className="json-viewer">{JSON.stringify(log.response, null, 2)}</pre>
        ) : (
          <p className="muted-note">Non disponibile per questo endpoint.</p>
        )}

        <div className="modal-actions">
          <button type="button" onClick={onClose}>Chiudi</button>
        </div>
      </div>
    </div>
  );
}

const MONTH_OPTIONS = [
  { value: "01", label: "Gennaio" },
  { value: "02", label: "Febbraio" },
  { value: "03", label: "Marzo" },
  { value: "04", label: "Aprile" },
  { value: "05", label: "Maggio" },
  { value: "06", label: "Giugno" },
  { value: "07", label: "Luglio" },
  { value: "08", label: "Agosto" },
  { value: "09", label: "Settembre" },
  { value: "10", label: "Ottobre" },
  { value: "11", label: "Novembre" },
  { value: "12", label: "Dicembre" },
];

const CURRENT_YEAR = new Date().getFullYear();
const YEAR_OPTIONS = Array.from({ length: 2 }, (_, i) => String(CURRENT_YEAR - i));

export default function ScoreEngineMetrics() {
  const [rows, setRows] = useState([]);
  const [logs, setLogs] = useState([]);
  const [brandFilter, setBrandFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [monthFilter, setMonthFilter] = useState(""); // "YYYY-MM", vuoto = nessun filtro mese
  const [limit, setLimit] = useState(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedLog, setSelectedLog] = useState(null);

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [year, month] = monthFilter ? monthFilter.split("-").map(Number) : [];
      const [summaryRes, logsRes] = await Promise.all([
        api.get("/scoreengine/usage/summary", { params: year && month ? { year, month } : {} }),
        api.get("/scoreengine/usage", { params: { limit } }),
      ]);
      setRows(summaryRes.data.rows);
      setLogs(logsRes.data.entries);
    } catch (err) {
      setError(err.response?.data?.detail || "Errore nel caricamento metriche ScoreEngine");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 60_000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [limit, monthFilter]);

  const brands = Array.from(new Set(rows.map((r) => r.brand_id))).sort();
  const statusCodes = Array.from(new Set(logs.map((l) => l.status_code))).sort((a, b) => a - b);
  const filteredRows = brandFilter ? rows.filter((r) => r.brand_id === brandFilter) : rows;
  const filteredLogs = logs
    .filter((l) => !brandFilter || l.brand_id === brandFilter)
    .filter((l) => {
      if (!statusFilter) return true;
      if (statusFilter === "non_200") return l.status_code !== 200;
      return String(l.status_code) === statusFilter;
    });

  return (
    <Layout>
      <h2>ScoreEngine — Utilizzo API</h2>
      <div className="actions">
        <select value={brandFilter} onChange={(e) => setBrandFilter(e.target.value)}>
          <option value="">Tutti i brand</option>
          {brands.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
        <label>
          Mese di riferimento{" "}
          <select
            value={monthFilter ? monthFilter.split("-")[1] : ""}
            onChange={(e) => {
              const month = e.target.value;
              const year = monthFilter ? monthFilter.split("-")[0] : String(new Date().getFullYear());
              setMonthFilter(month ? `${year}-${month}` : "");
            }}
          >
            <option value="">Mese</option>
            {MONTH_OPTIONS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>{" "}
          <select
            value={monthFilter ? monthFilter.split("-")[0] : ""}
            onChange={(e) => {
              const year = e.target.value;
              const month = monthFilter ? monthFilter.split("-")[1] : String(new Date().getMonth() + 1).padStart(2, "0");
              setMonthFilter(year ? `${year}-${month}` : "");
            }}
          >
            <option value="">Anno</option>
            {YEAR_OPTIONS.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </label>
        {monthFilter && (
          <button type="button" onClick={() => setMonthFilter("")}>
            Rimuovi filtro mese
          </button>
        )}
        <button onClick={refresh}>Aggiorna</button>
      </div>
      {error && <div className="error">{error}</div>}
      {loading ? (
        <p>Caricamento...</p>
      ) : (
        <>
          <table className="data-table">
            <thead>
              <tr>
                <th>Brand</th>
                <th>Endpoint</th>
                <th>Chiamate</th>
                <th>Errori</th>
                <th>Rate limited</th>
                <th>Latenza media (ms)</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((r, i) => (
                <tr key={i}>
                  <td>{r.brand_id || "unknown"}</td>
                  <td>{r.endpoint}</td>
                  <td>{r.count}</td>
                  <td>{r.errors}</td>
                  <td>{r.rate_limited}</td>
                  <td>{r.avg_latency_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="actions" style={{ marginTop: 32 }}>
            <h2 style={{ margin: 0 }}>Log dettagliato</h2>
            <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
              <option value={50}>Ultime 50</option>
              <option value={100}>Ultime 100</option>
              <option value={200}>Ultime 200</option>
              <option value={500}>Ultime 500</option>
            </select>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">Tutti gli status</option>
              <option value="non_200">Solo errori (non 200)</option>
              {statusCodes.map((code) => (
                <option key={code} value={String(code)}>
                  Solo {code}
                </option>
              ))}
            </select>
          </div>
          <table className="data-table" style={{ fontSize: "8px" }}>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Endpoint</th>
                <th>Status</th>
                <th>Latenza (ms)</th>
                <th>Brand</th>
                <th>Analysis ID</th>
                <th>Utente</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filteredLogs.map((l) => (
                <tr key={l.id}>
                  <td>{l.timestamp}</td>
                  <td>{l.method} {l.endpoint}</td>
                  <td>{l.status_code}</td>
                  <td>{l.latency_ms}</td>
                  <td>{l.brand_id || "unknown"}</td>
                  <td>
                    {l.id_analysis ? (
                      <a className="atlas-link" href={atlasAnalysisLink(l.id_analysis)} target="_blank" rel="noreferrer" title={l.id_analysis}>
                        {l.id_analysis}
                      </a>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>{l.utente || "—"}</td>
                  <td className="actions">
                    <button className="link-button" onClick={() => setSelectedLog(l)}>Dettagli</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {selectedLog && <LogDetailModal log={selectedLog} onClose={() => setSelectedLog(null)} />}
    </Layout>
  );
}
