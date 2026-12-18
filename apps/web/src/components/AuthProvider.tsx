"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: "student" | "teacher" | "admin";
  is_email_verified: boolean;
  onboarding_completed: boolean;
  avatar_url?: string;
  plan_tier: "free" | "premium" | "admin";
  xp_points: number;
  level: number;
  current_streak: number;
  longest_streak: number;
  educational_level?: string;
  institution?: string;
  course_or_degree?: string;
  subjects_of_interest?: string[];
  learning_goals?: string;
  preferred_explanation_level?: "beginner" | "intermediate" | "advanced";
  daily_study_minutes?: number;
  preferred_study_time?: string;
  theme_preference?: "light" | "dark" | "system";
  timezone?: string;
}

interface AuthContextValue {
  user: UserProfile | null;
  limits: { docs_limit: number; ai_daily_limit: number; compiler_daily_limit: number } | null;
  loading: boolean;
  theme: "light" | "dark";
  refreshUser: () => Promise<void>;
  logout: () => Promise<void>;
  toggleTheme: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  limits: null,
  loading: true,
  theme: "dark",
  refreshUser: async () => {},
  logout: async () => {},
  toggleTheme: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [limits, setLimits] = useState<AuthContextValue["limits"]>(null);
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState<"light" | "dark">("dark");

  const applyTheme = useCallback((next: "light" | "dark") => {
    setTheme(next);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", next === "dark");
    }
    if (typeof localStorage !== "undefined") {
      localStorage.setItem("learnova-theme", next);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const data = await apiFetch<{ authenticated: boolean; user: UserProfile | null; limits: AuthContextValue["limits"] }>("/api/v1/auth/session");
      if (data.authenticated && data.user) {
        setUser(data.user);
        setLimits(data.limits);
        if (data.user.theme_preference === "light" || data.user.theme_preference === "dark") {
          applyTheme(data.user.theme_preference);
        }
      } else {
        setUser(null);
        setLimits(null);
      }
    } catch {
      setUser(null);
      setLimits(null);
    } finally {
      setLoading(false);
    }
  }, [applyTheme]);

  useEffect(() => {
    const saved = typeof localStorage !== "undefined" ? localStorage.getItem("learnova-theme") : null;
    if (saved === "light" || saved === "dark") {
      applyTheme(saved);
    }
    refreshUser();
  }, [applyTheme, refreshUser]);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
      setLimits(null);
      window.location.href = "/login";
    }
  }, []);

  const toggleTheme = useCallback(async () => {
    const next = theme === "dark" ? "light" : "dark";
    applyTheme(next);
    if (user) {
      apiFetch("/api/v1/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({ theme_preference: next }),
      }).catch(() => {});
    }
  }, [applyTheme, theme, user]);

  return (
    <AuthContext.Provider value={{ user, limits, loading, theme, refreshUser, logout, toggleTheme }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
