"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth";
import type { User } from "@/types/auth";

/**
 * Primary auth hook.
 *
 * Usage:
 *   const { user, isAuthenticated, login, logout } = useAuth();
 *
 * Handles store bootstrapping on first render.
 */
export function useAuth() {
  const store = useAuthStore();
  const router = useRouter();

  useEffect(() => {
    if (store.isLoading) {
      store.bootstrap();
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const logoutAndRedirect = async () => {
    await store.logout();
    router.push("/login");
  };

  return {
    user: store.user,
    isAuthenticated: !!store.user && !!store.accessToken,
    isLoading: store.isLoading,
    login: store.login,
    logout: logoutAndRedirect,
    setUser: store.setUser,
  };
}

/**
 * Hook for pages that require authentication.
 * Redirects to /login if unauthenticated after bootstrap completes.
 *
 * Usage (in a page component):
 *   const { user } = useRequireAuth();
 *   if (!user) return null; // redirecting
 */
export function useRequireAuth(): { user: User | null; isLoading: boolean } {
  const { user, isLoading, isAuthenticated } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  return { user, isLoading };
}
