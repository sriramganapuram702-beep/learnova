"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";

export default function OnboardingPage() {
  const { user, loading, refreshUser } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [eduLevel, setEduLevel] = useState("Undergraduate / College");
  const [institution, setInstitution] = useState("");
  const [course, setCourse] = useState("");
  const [subjectsText, setSubjectsText] = useState("Data Structures, Operating Systems, Linear Algebra");
  const [goals, setGoals] = useState("");
  const [expLevel, setExpLevel] = useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [dailyMins, setDailyMins] = useState(90);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
    if (user) {
      setFullName(user.full_name || "");
      if (user.onboarding_completed) {
        router.replace(user.role === "teacher" ? "/teacher" : user.role === "admin" ? "/admin" : "/dashboard");
      }
    }
  }, [user, loading, router]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setErr("");
    try {
      const subjects = subjectsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      await apiFetch("/api/v1/auth/onboarding", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          educational_level: eduLevel,
          institution,
          course_or_degree: course,
          subjects_of_interest: subjects,
          learning_goals: goals,
          preferred_explanation_level: expLevel,
          daily_study_minutes: dailyMins,
          timezone: tz,
        }),
      });
      await refreshUser();
      router.push(user?.role === "teacher" ? "/teacher" : user?.role === "admin" ? "/admin" : "/dashboard");
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg)]">
      <div className="card-surface w-full max-w-2xl p-6 sm:p-8">
        <div className="flex items-center gap-2 text-indigo-400 text-sm font-semibold mb-2">
          <Sparkles className="w-4 h-4" /> Personalize Your Learnova Workspace
        </div>
        <h1 className="text-2xl font-bold">Tell us about your learning goals</h1>
        <p className="text-sm text-[var(--muted)] mt-1">You can update any of these anytime in Settings.</p>

        {err && <div className="mt-4 p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        <form onSubmit={handleSubmit} className="mt-6 grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Full Name</label>
            <input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Educational Level</label>
            <select
              value={eduLevel}
              onChange={(e) => setEduLevel(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            >
              <option>High School</option>
              <option>Undergraduate / College</option>
              <option>Postgraduate / Master&apos;s</option>
              <option>Competitive Exam Aspirant</option>
              <option>Working Professional</option>
              <option>Self-Learner</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Institution (Optional)</label>
            <input
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              placeholder="University or School"
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Course / Degree (Optional)</label>
            <input
              value={course}
              onChange={(e) => setCourse(e.target.value)}
              placeholder="B.Tech CSE / NEET / MBA"
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">
              Subjects of Interest (comma-separated — auto-creates your initial subjects)
            </label>
            <input
              value={subjectsText}
              onChange={(e) => setSubjectsText(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Preferred Explanation Level</label>
            <select
              value={expLevel}
              onChange={(e) => setExpLevel(e.target.value as any)}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            >
              <option value="beginner">Beginner (Simple & intuitive)</option>
              <option value="intermediate">Intermediate (Balanced depth)</option>
              <option value="advanced">Advanced (Rigorous & concise)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Daily Study Time (minutes)</label>
            <input
              type="number"
              min={15}
              max={720}
              value={dailyMins}
              onChange={(e) => setDailyMins(Number(e.target.value))}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Learning Goals</label>
            <textarea
              rows={2}
              value={goals}
              onChange={(e) => setGoals(e.target.value)}
              placeholder="e.g., Master DSA in C++, score 90%+ in semester finals..."
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <button disabled={saving} className="w-full py-3 rounded-xl btn-primary font-semibold text-sm">
              {saving ? "Setting up your workspace..." : "Save & Launch Learnova"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
