import React, { useEffect, useState } from "react";
import { api } from "../lib/api";

const EMPTY_FORM = {
  email: "",
  password: "",
  new_password: "",
  name: "",
  is_active: true,
};

function toPayload(form, { isCreate }) {
  if (isCreate) {
    return { email: form.email, password: form.password, name: form.name };
  }
  const payload = {};
  if (form.email) payload.email = form.email;
  if (form.name) payload.name = form.name;
  if (form.new_password) payload.new_password = form.new_password;
  payload.is_active = form.is_active;
  return payload;
}

export default function AdminForm({ adminId, onClose, onSaved }) {
  const isCreate = !adminId;
  const [form, setForm] = useState(EMPTY_FORM);
  const [loading, setLoading] = useState(!isCreate);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isCreate) return;
    (async () => {
      try {
        const { data } = await api.get(`/admins/${adminId}`);
        setForm({
          ...EMPTY_FORM,
          ...data,
          password: "",
          new_password: "",
        });
      } catch (err) {
        setError(err.response?.data?.detail || "Errore nel caricamento admin");
      } finally {
        setLoading(false);
      }
    })();
  }, [adminId, isCreate]);

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = toPayload(form, { isCreate });
      if (isCreate) {
        await api.post("/admins", payload);
      } else {
        await api.patch(`/admins/${adminId}`, payload);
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
      <form className="modal-card admin-form" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <h2>{isCreate ? "Nuovo admin" : "Modifica admin"}</h2>
        {error && <div className="error">{error}</div>}

        <fieldset>
          <legend>Account</legend>
          <div className="form-row">
            <label>
              Email
              <input type="email" value={form.email} onChange={(e) => set("email", e.target.value)} required={isCreate} />
            </label>
            <label>
              Nome
              <input value={form.name} onChange={(e) => set("name", e.target.value)} required={isCreate} />
            </label>
          </div>
          <div className="form-row">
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
            {!isCreate && (
              <label className="checkbox-label">
                <input type="checkbox" checked={!!form.is_active} onChange={(e) => set("is_active", e.target.checked)} />
                Attivo
              </label>
            )}
          </div>
        </fieldset>

        <div className="modal-actions">
          <button type="button" onClick={onClose}>Annulla</button>
          <button type="submit" disabled={saving}>{saving ? "Salvataggio..." : "Salva"}</button>
        </div>
      </form>
    </div>
  );
}
