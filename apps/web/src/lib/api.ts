/**
 * Axios API client.
 *
 * Features:
 *  - Base URL from NEXT_PUBLIC_API_URL
 *  - Attaches Authorization: Bearer on every request (from localStorage)
 *  - On 401: attempts a single token refresh, then retries original request
 *  - Queues concurrent requests during refresh (no duplicate refresh calls)
 *  - On refresh failure: clears tokens and redirects to /login
 */

import axios, {
  type AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ── Token storage keys ────────────────────────────────────────────────────────
export const TOKEN_KEY = "acc_token";
export const REFRESH_KEY = "ref_token";

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

// ── Refresh queue — prevents duplicate refresh calls ────────────────────────
let isRefreshing = false;
let refreshQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function flushQueue(token: string): void {
  refreshQueue.forEach((p) => p.resolve(token));
  refreshQueue = [];
}

function rejectQueue(err: unknown): void {
  refreshQueue.forEach((p) => p.reject(err));
  refreshQueue = [];
}

// ── Axios instance ────────────────────────────────────────────────────────────
const api: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: { "Content-Type": "application/json" },
  timeout: 30_000,
});

// Request interceptor — attach token
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken();
  if (token) {
    config.headers = config.headers ?? {};
    config.headers["Authorization"] = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor — handle 401 with refresh
api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as AxiosRequestConfig & { _retry?: boolean };

    if (error.response?.status !== 401 || original._retry) {
      return Promise.reject(error);
    }

    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      redirectToLogin();
      return Promise.reject(error);
    }

    if (isRefreshing) {
      // Queue this request until refresh completes
      return new Promise((resolve, reject) => {
        refreshQueue.push({
          resolve: (newToken) => {
            if (original.headers) {
              original.headers["Authorization"] = `Bearer ${newToken}`;
            }
            resolve(api(original));
          },
          reject,
        });
      });
    }

    original._retry = true;
    isRefreshing = true;

    try {
      const { data } = await axios.post(`${BASE_URL}/api/v1/auth/refresh`, {
        refresh_token: refreshToken,
      });

      const newAccessToken: string = data.access_token;
      const newRefreshToken: string = data.refresh_token;

      setTokens(newAccessToken, newRefreshToken);
      api.defaults.headers.common["Authorization"] = `Bearer ${newAccessToken}`;

      flushQueue(newAccessToken);
      isRefreshing = false;

      if (original.headers) {
        original.headers["Authorization"] = `Bearer ${newAccessToken}`;
      }
      return api(original);
    } catch (refreshError) {
      rejectQueue(refreshError);
      isRefreshing = false;
      clearTokens();
      redirectToLogin();
      return Promise.reject(refreshError);
    }
  }
);

function redirectToLogin(): void {
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}

export default api;

// ── Typed API helpers ─────────────────────────────────────────────────────────

import type { AuthResponse, LoginRequest, RegisterRequest, User } from "@/types/auth";

export const authApi = {
  register: (data: RegisterRequest) =>
    api.post<AuthResponse>("/api/v1/auth/register", data),

  login: (data: LoginRequest) =>
    api.post<AuthResponse>("/api/v1/auth/login", data),

  logout: (refreshToken?: string) =>
    api.post("/api/v1/auth/logout", { refresh_token: refreshToken }),

  me: () => api.get<User>("/api/v1/auth/me"),
};
