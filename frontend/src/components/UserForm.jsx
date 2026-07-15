import React, { useEffect, useState } from "react";
import { api } from "../lib/api";

const EMPTY_CONTACTS = { phone: "", email: "", address: "", instagram: "" };

const EMPTY_FORM = {
  email: "",
  password: "",
  new_password: "",
  name: "",
  salon_name: "",
  brand_id: "MDV01",
  plan: "free",
  subscription_status: "none",
  billing_cycle: "",
  analyses_used_total: 0,
  analyses_used_current_period: 0,
  period_start: "",
  period_end: "",
  subscription_start: "",
  subscription_end: "",
  plan_activated_at: "",
  paypal_subscription_id: "",
  stripe_subscription_id: "",
  stripe_price_id: "",
  cancelled_at: "",
  brand_logo_base64: "",
  brand_contacts: EMPTY_CONTACTS,
};

// Converte "" -> null per i campi opzionali prima di inviarli al backend
// (i campi ISO date vuoti non vanno inviati come stringa vuota).
function toPayload(form, { isCreate }) {
  const payload = {};
  for (const [key, value] of Object.entries(form)) {
    if (key === "password" || key === "new_password") continue;
    if (key === "brand_contacts") {
      const hasAny = Object.values(value || {}).some((v) => v);
      if (hasAny) payload.brand_contacts = value;
      continue;
    }
    if (value === "" || value === null || value === undefined) continue;
    payload[key] = value;
  }
  if (isCreate) {
    payload.email = form.email;
    payload.password = form.password;
    payload.name = form.name;
  } else {
    if (form.email) payload.email = form.email;
    if (form.new_password) payload.new_password = form.new_password;
  }
  return payload;
}

export default function UserForm({ userId, onClose, onSaved }) {
  const isCreate = !userId;
  const [form, setForm] = useState(EMPTY_FORM);
  const [brandOptions, setBrandOptions] = useState([]);
  const [loading, setLoading] = useState(!isCreate);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get("/brands");
        setBrandOptions(data.brands || []);
      } catch {
        // Non bloccante: se /brands fallisce il form resta usabile col default.
      }
    })();
  }, []);

  useEffect(() => {
    if (isCreate) return;
    (async () => {
      try {
        const { data } = await api.get(`/users/${userId}`);
        setForm({
          ...EMPTY_FORM,
          ...data,
          password: "",
          new_password: "",
          brand_contacts: { ...EMPTY_CONTACTS, ...(data.brand_contacts || {}) },
        });
      } catch (err) {
        setError(err.response?.data?.detail || "Errore nel caricamento utente");
      } finally {
        setLoading(false);
      }
    })();
  }, [userId, isCreate]);

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  function setContact(field, value) {
    setForm((f) => ({ ...f, brand_contacts: { ...f.brand_contacts, [field]: value } }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = toPayload(form, { isCreate });
      if (isCreate) {
        await api.post("/users", payload);
      } else {
        await api.patch(`/users/${userId}`, payload);
      }
      onSaved();
    } catch (err) {
      setError(err.response?.data?.detail || "Errore nel salvataggio");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="modal-overlay">
        <div className="modal-card">Caricamento...</div>
      </div>
    );
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <form className="modal-card user-form" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <h2>{isCreate ? "Nuovo utente" : "Modifica utente"}</h2>
        {error && <div className="error">{error}</div>}

        <fieldset>
          <legend>Account</legend>
          <label>
            Email
            <input type="email" value={form.email} onChange={(e) => set("email", e.target.value)} required={isCreate} />
          </label>
          <label>
            Nome
            <input value={form.name} onChange={(e) => set("name", e.target.value)} required={isCreate} />
          </label>
          <label>
            Salone
            <input value={form.salon_name || ""} onChange={(e) => set("salon_name", e.target.value)} />
          </label>
          <label>
            Brand
            <select value={form.brand_id || "MDV01"} onChange={(e) => set("brand_id", e.target.value)}>
              {brandOptions.length > 0 ? (
                brandOptions.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))
              ) : (
                <option value={form.brand_id || "MDV01"}>{form.brand_id || "MDV01"}</option>
              )}
            </select>
          </label>
          {isCreate ? (
            <label>
              Password
              <input type="password" value={form.password} onChange={(e) => set("password", e.target.value)} required minLength={8} />
            </label>
          ) : (
            <label>
              Nuova password (lascia vuoto per non cambiare)
              <input type="password" value={form.new_password} onChange={(e) => set("new_password", e.target.value)} minLength={8} />
            </label>
          )}
        </fieldset>

        <fieldset>
          <legend>Abbonamento</legend>
          <label>
            Piano
            <select value={form.plan} onChange={(e) => set("plan", e.target.value)}>
              <option value="free">Free</option>
              <option value="basic">Basic</option>
              <option value="pro">Pro</option>
            </select>
          </label>
          <label>
            Stato abbonamento
            <select value={form.subscription_status} onChange={(e) => set("subscription_status", e.target.value)}>
              <option value="none">none</option>
              <option value="active">active</option>
              <option value="cancelled">cancelled</option>
              <option value="expired">expired</option>
            </select>
          </label>
          <label>
            Ciclo fatturazione
            <select value={form.billing_cycle || ""} onChange={(e) => set("billing_cycle", e.target.value)}>
              <option value="">—</option>
              <option value="monthly">monthly</option>
              <option value="yearly">yearly</option>
            </select>
          </label>
          <label>
            Analisi usate (totale, FREE)
            <input type="number" value={form.analyses_used_total} onChange={(e) => set("analyses_used_total", Number(e.target.value))} />
          </label>
          <label>
            Analisi usate (periodo corrente, BASIC/PRO)
            <input type="number" value={form.analyses_used_current_period} onChange={(e) => set("analyses_used_current_period", Number(e.target.value))} />
          </label>
        </fieldset>

        <fieldset>
          <legend>Date (ISO 8601, es. 2026-07-13T12:00:00+00:00)</legend>
          <label>
            Period start
            <input value={form.period_start || ""} onChange={(e) => set("period_start", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
          <label>
            Period end
            <input value={form.period_end || ""} onChange={(e) => set("period_end", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
          <label>
            Subscription start
            <input value={form.subscription_start || ""} onChange={(e) => set("subscription_start", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
          <label>
            Subscription end
            <input value={form.subscription_end || ""} onChange={(e) => set("subscription_end", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
          <label>
            Plan activated at
            <input value={form.plan_activated_at || ""} onChange={(e) => set("plan_activated_at", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
          <label>
            Cancelled at
            <input value={form.cancelled_at || ""} onChange={(e) => set("cancelled_at", e.target.value)} placeholder="YYYY-MM-DDTHH:MM:SS+00:00" />
          </label>
        </fieldset>

        <button type="button" className="link-button" onClick={() => setShowAdvanced((v) => !v)}>
          {showAdvanced ? "Nascondi campi avanzati" : "Mostra campi avanzati (pagamenti, branding)"}
        </button>

        {showAdvanced && (
          <>
            <fieldset>
              <legend>Pagamenti (placeholder — non usati nei flussi correnti di AITricoProtocol)</legend>
              <label>
                PayPal subscription id
                <input value={form.paypal_subscription_id || ""} onChange={(e) => set("paypal_subscription_id", e.target.value)} />
              </label>
              <label>
                Stripe subscription id
                <input value={form.stripe_subscription_id || ""} onChange={(e) => set("stripe_subscription_id", e.target.value)} />
              </label>
              <label>
                Stripe price id
                <input value={form.stripe_price_id || ""} onChange={(e) => set("stripe_price_id", e.target.value)} />
              </label>
            </fieldset>

            <fieldset>
              <legend>Branding (solo piano Pro)</legend>
              <label>
                Logo (base64, senza prefisso data:)
                <textarea rows={3} value={form.brand_logo_base64 || ""} onChange={(e) => set("brand_logo_base64", e.target.value)} />
              </label>
              <label>
                Telefono
                <input value={form.brand_contacts.phone} onChange={(e) => setContact("phone", e.target.value)} />
              </label>
              <label>
                Email contatto
                <input value={form.brand_contacts.email} onChange={(e) => setContact("email", e.target.value)} />
              </label>
              <label>
                Indirizzo
                <input value={form.brand_contacts.address} onChange={(e) => setContact("address", e.target.value)} />
              </label>
              <label>
                Instagram
                <input value={form.brand_contacts.instagram} onChange={(e) => setContact("instagram", e.target.value)} />
              </label>
            </fieldset>
          </>
        )}

        <div className="modal-actions">
          <button type="button" onClick={onClose}>Annulla</button>
          <button type="submit" disabled={saving}>{saving ? "Salvataggio..." : "Salva"}</button>
        </div>
      </form>
    </div>
  );
}
