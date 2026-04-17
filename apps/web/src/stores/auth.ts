"use client";

/**
 * Zustand auth store.
 *
 * State:
 *   user         — current User object or null
 *   accessToken  — JWT access token or null
 *   refreshToken — opaque refresh token or null
 *   isLoading    — true while bootstrapping from localStorage
 *
 * Actions:
 *   login()      — set tokens + user, persist to localStorage
 *   logout()     — clear state + localStorage, call API logout
 *   setUser()    — update user without touching tokens
 *   bootstrap()  — hydrate from localStorage on app mount
 */

import { create } from "zustand";
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
  authApi,
} from "@/lib/api";
import type { User } from "@/types/auth";

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isLoading: boolean;

  login: (user: User, accessToken: string, refreshToken: string) => void;
  logout: () => Promise<void>;
  setUser: (user: User) => void;
  bootstrap: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  accessToken: null,
  refreshToken: null,
  isLoading: true,

  login(user, accessToken, refreshToken) {
    setTokens(accessToken, refreshToken);
    set({ user, accessToken, refreshToken, isLoading: false });
  },

  async logout() {
    const { refreshToken } = get();
    try {
      await authApi.logout(refreshToken ?? undefined);
    } catch {
      // Ignore logout API errors — always clear local state
    }
    clearTokens();
    set({ user: null, accessToken: null, refreshToken: null });
  },

  setUser(user) {
    set({ user });
  },

  async bootstrap() {
    const access = getAccessToken();
    const refresh = getRefreshToken();

    if (!access) {
      set({ isLoading: false });
      return;
    }

    try {
      const { data: user } = await authApi.me();
      set({ user, accessToken: access, refreshToken: refresh, isLoading: false });
    } catch {
      // Token invalid or expired — clear
      clearTokens();
      set({ user: null, accessToken: null, refreshToken: null, isLoading: false });
    }
  },
}));
