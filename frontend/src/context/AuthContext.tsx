import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, getStoredToken, setStoredToken } from "../api/client";

export interface AuthUser {
  id: number;
  person_type: "natural" | "legal";
  first_name: string;
  last_name: string;
  full_name: string;
  national_id_masked: string;
  phone_masked: string;
  email: string;
  activity_sector: string;
  role: "admin" | "specialist" | "advisor" | "user";
  organization_id: number | null;
  organization_name: string | null;
  subscription_status: "pending" | "approved" | "rejected";
  subscription_id: number | null;
  subscription_reviewed_at: string | null;
  subscription_note: string | null;
  totp_enabled: boolean;
  unread_notifications: number;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  channel: string;
  category: string;
  title_fa: string;
  title_en: string;
  body_fa: string;
  body_en: string;
  link_url: string | null;
  is_read: boolean;
  created_at: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  notifications: NotificationItem[];
  loading: boolean;
  refreshMe: () => Promise<void>;
  setSession: (accessToken: string, user: AuthUser, refreshToken?: string) => void;
  logout: () => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshMe = useCallback(async () => {
    try {
      const data = await apiFetch<{ user: AuthUser; notifications: NotificationItem[] }>("/api/me");
      setUser(data.user);
      setNotifications(data.notifications || []);
    } catch {
      setUser(null);
      setNotifications([]);
      setStoredToken(null, null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (getStoredToken()) {
      refreshMe();
    } else {
      apiFetch<{ access_token: string; refresh_token?: string; user: AuthUser }>(
        "/api/auth/refresh",
        { method: "POST" },
        false
      )
        .then((res) => {
          setStoredToken(res.access_token, res.refresh_token);
          setUser(res.user);
          return apiFetch<{ user: AuthUser; notifications: NotificationItem[] }>("/api/me")
            .then((meData) => {
              setUser(meData.user);
              setNotifications(meData.notifications || []);
            })
            .catch(() => {});
        })
        .catch(() => {})
        .finally(() => {
          setLoading(false);
        });
    }
  }, [refreshMe]);

  const setSession = (accessToken: string, nextUser: AuthUser, refreshToken?: string) => {
    setStoredToken(accessToken, refreshToken);
    setUser(nextUser);
    setLoading(false);
    apiFetch<{ user: AuthUser; notifications: NotificationItem[] }>("/api/me")
      .then((data) => {
        setUser(data.user);
        setNotifications(data.notifications || []);
      })
      .catch(() => {
        // Preserve newly authenticated user state even if notification fetch encounters transient error
      });
  };

  const logout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" }, false);
    } catch {
      // ignore
    }
    setStoredToken(null, null);
    setUser(null);
    setNotifications([]);
  };

  const markAllNotificationsRead = async () => {
    await apiFetch("/api/notifications/read-all", { method: "POST" });
    await refreshMe();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        notifications,
        loading,
        refreshMe,
        setSession,
        logout,
        markAllNotificationsRead,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
