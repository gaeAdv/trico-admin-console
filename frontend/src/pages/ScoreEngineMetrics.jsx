import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";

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
          <dt>Analysis ID</dt><dd>{log.id_analysis || "—"}</dd>
          <dt>Utente</dt><dd>{log.utente || "—"}</dd>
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

export default function ScoreEngineMetrics() {
  const [rows, setRows] = useState([]);
  const [logs, setLogs] = useState([]);
  const [brandFilter, setBrandFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [limit, setLimit] = useState(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedLog, setSelectedLog] = useState(null);

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [summaryRes, logsRes] = await Promise.all([
        api.get("/scoreengine/usage/summary"),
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
  }, [limit]);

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
          <table className="data-table">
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
                  <td>{l.id_analysis || "—"}</td>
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
