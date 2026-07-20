import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [saved, setSaved] = useState(false);

  async function refresh() {
    const { data } = await api.get("/settings");
    setSettings(data);
  }

  useEffect(() => {
    refresh();
  }, []);

  async function toggleObservationsCache() {
    const next = !settings.observations_cache_enabled;
    const { data } = await api.patch("/settings", { observations_cache_enabled: next });
    setSettings(data);
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  }

  async function toggleGuidaConsulenza() {
    const next = !settings.guida_consulenza_enabled;
    const { data } = await api.patch("/settings", { guida_consulenza_enabled: next });
    setSettings(data);
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  }

  if (!settings) {
    return (
      <Layout>
        <p>Caricamento...</p>
      </Layout>
    );
  }

  return (
    <Layout>
      <h2>Impostazioni sistema</h2>
      <label className="toggle-row">
        <input
          type="checkbox"
          checked={settings.observations_cache_enabled}
          onChange={toggleObservationsCache}
        />
        Cache osservazioni AI
      </label>
      <label className="toggle-row">
        <input
          type="checkbox"
          checked={settings.guida_consulenza_enabled}
          onChange={toggleGuidaConsulenza}
        />
        Guida consulenza (in AnalysisDetail)
      </label>
      {saved && <span className="saved-flash">Salvato ✓</span>}
    </Layout>
  );
}
