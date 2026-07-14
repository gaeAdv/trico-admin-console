import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [admin, setAdmin] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const raw = localStorage.getItem("trico_dashboard_admin");
    if (raw && getToken()) {
      try {
        setAdmin(JSON.parse(raw));
      } catch {
        // ignore corrupt local storage
      }
    }
    setLoading(false);
  }, []);

  async function login(email, password) {
    const { data } = await api.post("/auth/login", { email, password });
    setToken(data.token);
    localStorage.setItem("trico_dashboard_admin", JSON.stringify(data.admin));
    setAdmin(data.admin);
  }

  function logout() {
    setToken(null);
    localStorage.removeItem("trico_dashboard_admin");
    setAdmin(null);
  }

  return (
    <AuthContext.Provider value={{ admin, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
