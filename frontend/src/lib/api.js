import axios from "axios";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8000";

export const api = axios.create({ baseURL: `${BACKEND_URL}/api` });

const TOKEN_KEY = "trico_dashboard_token";
const ENV_KEY = "trico_dashboard_env";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function getEnvironment() {
  return localStorage.getItem(ENV_KEY) || "prod";
}

export function setEnvironment(env) {
  localStorage.setItem(ENV_KEY, env);
}

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  config.headers["X-Environment"] = getEnvironment();
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      setToken(null);
      window.location.href = "/login";
    }
    return Promise.reject(error);
  },
);
