import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";
import AdminForm from "../components/AdminForm";
import { useAuth } from "../lib/auth";

export default function Admins() {
  const { admin: currentAdmin } = useAuth();
  const [admins, setAdmins] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formMode, setFormMode] = useState(null); // null | "create" | adminId da modificare

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/admins");
      setAdmins(data.admins);
    } catch (err) {
      setError(err.response?.data?.detail || "Errore nel caricamento admin");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function deleteAdmin(adminId) {
    if (!window.confirm("Eliminare definitivamente questo admin?")) return;
    try {
      await api.delete(`/admins/${adminId}`);
      refresh();
    } catch (err) {
      setError(err.response?.data?.detail || "Errore nell'eliminazione");
    }
  }

  const filtered = admins.filter((a) =>
    `${a.email} ${a.name || ""}`.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <Layout>
      <h2>Admin</h2>
      <div className="actions">
        <input
          className="search-input"
          placeholder="Cerca email, nome..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button onClick={() => setFormMode("create")}>+ Nuovo admin</button>
      </div>
      {error && <div className="error">{error}</div>}
      {loading ? (
        <p>Caricamento...</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Email</th>
              <th>Nome</th>
              <th>Stato</th>
              <th>Ultimo accesso</th>
              <th>Azioni</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((a) => (
              <tr key={a.id}>
                <td>{a.email}</td>
                <td>{a.name}</td>
                <td>{a.is_active ? "Attivo" : "Disattivato"}</td>
                <td>{a.last_login_at || "—"}</td>
                <td className="actions">
                  <button onClick={() => setFormMode(a.id)}>Modifica</button>
                  <button
                    className="danger"
                    disabled={a.id === currentAdmin?.id}
                    onClick={() => deleteAdmin(a.id)}
                  >
                    Elimina
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {formMode && (
        <AdminForm
          adminId={formMode === "create" ? null : formMode}
          onClose={() => setFormMode(null)}
          onSaved={() => {
            setFormMode(null);
            refresh();
          }}
        />
      )}
    </Layout>
  );
}
