import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import Layout from "../components/Layout";
import UserForm from "../components/UserForm";

export default function Users() {
  const [users, setUsers] = useState([]);
  const [brandNames, setBrandNames] = useState({});
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formMode, setFormMode] = useState(null); // null | "create" | userId da modificare

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/users");
      setUsers(data.users);
    } catch (err) {
      setError(err.response?.data?.detail || "Errore nel caricamento utenti");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    (async () => {
      try {
        const { data } = await api.get("/brands");
        setBrandNames(Object.fromEntries((data.brands || []).map((b) => [b.id, b.name])));
      } catch {
        // Non bloccante: senza nomi mostriamo il codice brand as-is.
      }
    })();
  }, []);

  async function setPlan(userId, plan) {
    await api.post("/users/set-plan", { user_id: userId, plan });
    refresh();
  }

  async function addAnalyses(userId) {
    await api.post("/users/add-analyses", { user_id: userId, count: 10 });
    refresh();
  }

  async function deleteUser(userId) {
    if (!window.confirm("Eliminare definitivamente questo utente e tutti i dati collegati?")) return;
    await api.delete(`/users/${userId}`);
    refresh();
  }

  const filtered = users.filter((u) =>
    `${u.email} ${u.salon_name || ""} ${u.name || ""}`.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <Layout>
      <h2>Utenti</h2>
      <div className="actions">
        <input
          className="search-input"
          placeholder="Cerca email, salone, nome..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button onClick={() => setFormMode("create")}>+ Nuovo utente</button>
      </div>
      {error && <div className="error">{error}</div>}
      {loading ? (
        <p>Caricamento...</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Email</th>
              <th>Salone</th>
              <th>Brand</th>
              <th>Piano</th>
              <th>Stato</th>
              <th>Analisi usate</th>
              <th>Azioni</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((u) => (
              <tr key={u.id}>
                <td>{u.email}</td>
                <td>{u.salon_name}</td>
                <td>{brandNames[u.brand_id] || u.brand_id || "—"}</td>
                <td>{u.plan}</td>
                <td>{u.subscription_status}</td>
                <td>{u.analyses_used_total ?? u.analyses_used_current_period}</td>
                <td className="actions">
                  <button onClick={() => setFormMode(u.id)}>Modifica</button>
                  <button onClick={() => setPlan(u.id, "pro")}>→ Pro</button>
                  <button onClick={() => setPlan(u.id, "basic")}>→ Basic</button>
                  <button onClick={() => setPlan(u.id, "free")}>→ Free</button>
                  <button onClick={() => addAnalyses(u.id)}>+10 analisi</button>
                  <button className="danger" onClick={() => deleteUser(u.id)}>
                    Elimina
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {formMode && (
        <UserForm
          userId={formMode === "create" ? null : formMode}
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
