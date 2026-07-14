import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import EnvironmentSwitcher from "./EnvironmentSwitcher";
import { useAuth } from "../lib/auth";
import { getEnvironment } from "../lib/api";

export default function Layout({ children }) {
  const { admin, logout } = useAuth();
  const navigate = useNavigate();
  const env = getEnvironment();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className={`app-shell ${env !== "prod" ? "non-prod" : ""}`}>
      <header className="topbar">
        <div className="brand">Trico Admin Console</div>
        <nav>
          <NavLink to="/users">Users</NavLink>
          <NavLink to="/admins">Admin</NavLink>
          <NavLink to="/stats">Stats</NavLink>
          <NavLink to="/settings">Settings</NavLink>
          <NavLink to="/scoreengine-metrics">ScoreEngine Metrics</NavLink>
        </nav>
        <div className="topbar-right">
          <EnvironmentSwitcher />
          {admin && <span className="admin-email">{admin.email}</span>}
          <button onClick={handleLogout}>Logout</button>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}
