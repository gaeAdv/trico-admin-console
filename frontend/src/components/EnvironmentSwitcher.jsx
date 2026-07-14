import React, { useState } from "react";
import { getEnvironment, setEnvironment } from "../lib/api";

const ENVIRONMENTS = ["prod", "test"];

export default function EnvironmentSwitcher() {
  const [env, setEnv] = useState(getEnvironment());

  function handleChange(e) {
    const next = e.target.value;
    setEnvironment(next);
    setEnv(next);
    window.location.reload();
  }

  return (
    <div className={`env-switcher env-${env}`}>
      <span className="env-badge">{env === "prod" ? "PROD" : "TEST"}</span>
      <select value={env} onChange={handleChange}>
        {ENVIRONMENTS.map((e) => (
          <option key={e} value={e}>
            {e.toUpperCase()}
          </option>
        ))}
      </select>
    </div>
  );
}
