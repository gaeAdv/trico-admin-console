import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";

export default function ScoreEngineMetrics() {
  const [rows, setRows] = useState([]);
  const [brandFilter, setBrandFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/scoreengine/usage/summary");
      setRows(data.rows);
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
  }, []);

  const brands = Array.from(new Set(rows.map((r) => r.brand_id))).sort();
  const filtered = brandFilter ? rows.filter((r) => r.brand_id === brandFilter) : rows;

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
            {filtered.map((r, i) => (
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
      )}
    </Layout>
  );
}
