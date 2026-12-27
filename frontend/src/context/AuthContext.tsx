import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken, setUnauthorizedListener } from "@/services/api";
import type { User } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  sessionExpiredMessage: string | null;
  clearSessionNotice: () => void;
  login: (email: string, password: string, rememberSession?: boolean) => Promise<User>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    phone?: string;
    student_code?: string;
  }) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState<string | null>(null);

  const clearSessionNotice = useCallback(() => setSessionExpiredMessage(null), []);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedListener((code) => {
      setUser(null);
      setSessionExpiredMessage(
        code === "TOKEN_EXPIRED"
          ? "Your session expired. Please sign in again."
          : "Your session is no longer valid. Please sign in again."
      );
    });
    void refreshUser();
    return () => setUnauthorizedListener(null);
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string, rememberSession = true) => {
    setSessionExpiredMessage(null);
    const res = await api.login({ email, password, remember_me: rememberSession });
    setStoredToken(res.access_token, rememberSession);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(
    async (payload: {
      full_name: string;
      email: string;
      password: string;
      phone?: string;
      student_code?: string;
    }) => {
      setSessionExpiredMessage(null);
      const res = await api.register(payload);
      setStoredToken(res.access_token, true);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await api.logout();
      }
    } catch {
      // Clear local session even if server token already expired
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        sessionExpiredMessage,
        clearSessionNotice,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
