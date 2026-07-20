import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";

function StatCard({ label, value }) {
  return (
    <div className="stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}

export default function Stats() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    const { data } = await api.get("/stats");
    setStats(data);
    setLoading(false);
  }

  useEffect(() => {
    refresh();
  }, []);

  if (loading || !stats) {
    return (
      <Layout>
        <p>Caricamento...</p>
      </Layout>
    );
  }

  return (
    <Layout>
      <h2>Statistiche piattaforma</h2>
      <div className="stat-grid">
        <StatCard label="Utenti totali" value={stats.total_users} />
        <StatCard label="Utenti paganti" value={stats.paid_users} />
        <StatCard label="Analisi totali" value={stats.total_analyses} />
        <StatCard label="Prodotti venduti" value={stats.total_products_sold} />
        <StatCard label="MRR stimato" value={`€${stats.mrr_eur}`} />
        <StatCard label="Conversione" value={`${stats.conversion_rate}%`} />
        <StatCard label="Churn rate" value={`${stats.churn_rate}%`} />
        <StatCard label="ARPU" value={`€${stats.arpu_eur}`} />
        <StatCard label="Analisi/utente" value={stats.avg_analyses_per_user} />
        <StatCard label="Utenti inattivi" value={stats.inactive_users} />
        <StatCard label="Costo AI totale (USD)" value={`$${stats.ai_total_cost_eur}`} />
        <StatCard label="Profitto stimato" value={`€${stats.estimated_profit_eur} (MRR EUR − costo AI USD)`} />
      </div>
    </Layout>
  );
}
