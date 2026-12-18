"use client";

import React, { useEffect, useState } from "react";
import { Save, ShieldAlert, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

export default function SettingsPage() {
  const { user, theme, toggleTheme, refreshUser, logout } = useAuth();
  const [fullName, setFullName] = useState("");
  const [eduLevel, setEduLevel] = useState("");
  const [institution, setInstitution] = useState("");
  const [course, setCourse] = useState("");
  const [expLevel, setExpLevel] = useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [dailyMins, setDailyMins] = useState(60);
  const [goals, setGoals] = useState("");

  const [sessions, setSessions] = useState<any[]>([]);
  const [subInfo, setSubInfo] = useState<any | null>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || "");
      setEduLevel(user.educational_level || "");
      setInstitution(user.institution || "");
      setCourse(user.course_or_degree || "");
      setExpLevel((user.preferred_explanation_level as any) || "intermediate");
      setDailyMins(user.daily_study_minutes || 60);
      setGoals(user.learning_goals || "");
    }
    apiFetch<{ sessions: any[] }>("/api/v1/auth/sessions").then((r) => setSessions(r.sessions || [])).catch(() => {});
    apiFetch("/api/v1/workspace/subscription").then(setSubInfo).catch(() => {});
  }, [user]);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/api/v1/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          educational_level: eduLevel,
          institution,
          course_or_degree: course,
          preferred_explanation_level: expLevel,
          daily_study_minutes: dailyMins,
          learning_goals: goals,
        }),
      });
      await refreshUser();
      setMsg("Profile & preferences saved permanently.");
    } catch (e2) {
      setErr((e2 as Error).message);
    }
  }

  async function revokeSession(id: string) {
    await apiFetch(`/api/v1/auth/sessions/${id}`, { method: "DELETE" });
    setSessions((prev) => prev.map((s) => (s.id === id ? { ...s, revoked_at: new Date().toISOString() } : s)));
  }

  async function deleteAccount() {
    await apiFetch("/api/v1/auth/account", { method: "DELETE" });
    await logout();
  }

  return (
    <AppShell>
      <div className="space-y-6 max-w-4xl">
        <div>
          <h1 className="text-2xl font-bold">Settings, Plan Limits & Sessions</h1>
          <p className="text-sm text-[var(--muted)]">Update your academic profile, theme, active sessions, or account settings.</p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}
        {msg && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}

        <form onSubmit={saveProfile} className="card-surface p-6 grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Full Name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Educational Level</label>
            <input value={eduLevel} onChange={(e) => setEduLevel(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Institution</label>
            <input value={institution} onChange={(e) => setInstitution(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Course / Degree</label>
            <input value={course} onChange={(e) => setCourse(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Explanation Level</label>
            <select value={expLevel} onChange={(e) => setExpLevel(e.target.value as any)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Daily Study Minutes</label>
            <input type="number" min={15} max={720} value={dailyMins} onChange={(e) => setDailyMins(Number(e.target.value))} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Learning Goals</label>
            <textarea rows={2} value={goals} onChange={(e) => setGoals(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <div className="sm:col-span-2 flex flex-wrap items-center justify-between gap-3">
            <button type="button" onClick={toggleTheme} className="px-4 py-2 rounded-xl btn-secondary text-xs font-semibold">
              Theme: {theme === "dark" ? "Dark Mode" : "Light Mode"} (Switch)
            </button>
            <button className="px-5 py-2.5 rounded-xl btn-primary text-sm font-semibold flex items-center gap-1.5">
              <Save className="w-4 h-4" /> Save Changes
            </button>
          </div>
        </form>

        {subInfo && (
          <div className="card-surface p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-bold">Subscription & Usage Limits</h2>
              <span className="uppercase text-xs px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-400 font-bold">{subInfo.plan_tier}</span>
            </div>
            <div className="grid sm:grid-cols-3 gap-4 text-xs">
              {Object.entries(subInfo.usage).map(([k, v]: [string, any]) => (
                <div key={k} className="p-3 rounded-xl bg-[var(--surface-2)]">
                  <div className="uppercase text-[var(--muted)]">{k.replace("_", " ")}</div>
                  <div className="text-lg font-bold mt-1">{v.used} / {v.limit}</div>
                </div>
              ))}
            </div>
            <p className="text-xs text-[var(--muted)]">{subInfo.payment_status}</p>
          </div>
        )}

        <div className="card-surface p-6 space-y-3">
          <h2 className="font-bold">Active Sessions</h2>
          <div className="space-y-2">
            {sessions.map((s) => (
              <div key={s.id} className="p-3 rounded-xl bg-[var(--surface-2)] flex items-center justify-between text-xs gap-2">
                <div className="min-w-0">
                  <div className="truncate font-semibold">{s.user_agent || "Browser Session"}</div>
                  <div className="text-[var(--muted)]">IP: {s.ip_address} • Last active: {String(s.last_used_at).slice(0, 16)}</div>
                </div>
                {s.revoked_at ? (
                  <span className="text-red-400">Revoked</span>
                ) : (
                  <button onClick={() => revokeSession(s.id)} className="px-3 py-1 rounded-lg btn-secondary">Revoke</button>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface p-6 border-red-500/30 space-y-3">
          <div className="font-bold text-red-400 flex items-center gap-2"><ShieldAlert className="w-4 h-4" /> Danger Zone</div>
          {!confirmDelete ? (
            <button onClick={() => setConfirmDelete(true)} className="px-4 py-2 rounded-xl bg-red-500/15 text-red-400 text-xs font-semibold flex items-center gap-1.5">
              <Trash2 className="w-4 h-4" /> Delete My Account
            </button>
          ) : (
            <div className="flex items-center gap-3">
              <button onClick={deleteAccount} className="px-4 py-2 rounded-xl bg-red-600 text-white text-xs font-semibold">
                Confirm Permanent Deletion
              </button>
              <button onClick={() => setConfirmDelete(false)} className="px-4 py-2 rounded-xl btn-secondary text-xs">
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
