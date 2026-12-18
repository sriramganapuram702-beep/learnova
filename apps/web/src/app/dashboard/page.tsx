"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Award,
  BookOpen,
  Bot,
  Clock,
  Code2,
  FileText,
  Flame,
  HelpCircle,
  NotebookPen,
  Target,
  Timer,
  UploadCloud,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiFetch("/api/v1/analytics/dashboard")
      .then(setData)
      .catch((e) => setErr((e as Error).message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold">Welcome back, {user?.full_name}</h1>
            <p className="text-sm text-[var(--muted)] mt-1">
              Every metric below is calculated live from your actual study sessions, documents, quizzes, and coding runs.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              { label: "Upload Doc", href: "/documents", icon: UploadCloud },
              { label: "Ask AI Tutor", href: "/tutor", icon: Bot },
              { label: "Notes", href: "/notes", icon: NotebookPen },
              { label: "Quiz", href: "/questions", icon: HelpCircle },
              { label: "Mock Exam", href: "/exams", icon: Timer },
              { label: "Coding Lab", href: "/coding-lab", icon: Code2 },
            ].map((qa) => {
              const Icon = qa.icon;
              return (
                <Link key={qa.href} href={qa.href} className="px-3 py-2 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1.5">
                  <Icon className="w-3.5 h-3.5 text-indigo-400" /> {qa.label}
                </Link>
              );
            })}
          </div>
        </div>

        {err && <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{err}</div>}

        {loading || !data ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-28 rounded-2xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
            ))}
          </div>
        ) : (
          <>
            {/* KPI Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
              {[
                { label: "Learning Hours", value: `${data.kpis.total_learning_hours}h`, icon: Clock, color: "text-sky-400" },
                { label: "Active Subjects", value: data.kpis.active_subjects, icon: BookOpen, color: "text-indigo-400" },
                { label: "Syllabus Coverage", value: `${data.kpis.syllabus_completion_pct}%`, icon: Target, color: "text-emerald-400" },
                { label: "Quiz Accuracy", value: `${data.kpis.quiz_accuracy_pct}%`, icon: Award, color: "text-amber-400" },
                { label: "Daily Streak", value: `${data.kpis.current_streak} days`, icon: Flame, color: "text-orange-400" },
              ].map((k) => {
                const Icon = k.icon;
                return (
                  <div key={k.label} className="card-surface p-4">
                    <div className="flex items-center justify-between text-xs text-[var(--muted)]">
                      <span>{k.label}</span>
                      <Icon className={`w-4 h-4 ${k.color}`} />
                    </div>
                    <div className="text-2xl font-bold mt-2">{k.value}</div>
                  </div>
                );
              })}
            </div>

            {/* Charts */}
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="card-surface p-5">
                <h2 className="font-bold text-base mb-4">14-Day Study Minutes</h2>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.weekly_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                      <XAxis dataKey="day" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="study_minutes" name="Minutes" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card-surface p-5">
                <h2 className="font-bold text-base mb-4">Quiz Accuracy Trend (%)</h2>
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.weekly_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                      <XAxis dataKey="day" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="quiz_accuracy" name="Accuracy %" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Operational Panels */}
            <div className="grid lg:grid-cols-3 gap-6">
              <div className="card-surface p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-bold">Today&apos;s Learning Plan</h2>
                  <Link href="/planner" className="text-xs text-indigo-400 hover:underline">Open Planner</Link>
                </div>
                {data.today_plan.length === 0 ? (
                  <p className="text-xs text-[var(--muted)] py-4">No scheduled tasks yet. Generate a smart timetable in Study Planner.</p>
                ) : (
                  <div className="space-y-2">
                    {data.today_plan.map((t: any) => (
                      <div key={t.id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs flex items-center justify-between">
                        <div>
                          <div className="font-semibold">{t.title}</div>
                          <div className="text-[var(--muted)]">{t.scheduled_date} • {t.duration_minutes}m</div>
                        </div>
                        <span className="px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 capitalize">{t.status}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="card-surface p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-bold">Weak & Recommended Topics</h2>
                  <Link href="/analytics" className="text-xs text-indigo-400 hover:underline">Adaptive View</Link>
                </div>
                {data.weak_topics.length === 0 && data.recommended_topics.length === 0 ? (
                  <p className="text-xs text-[var(--muted)] py-4">Take quizzes to build your topic mastery profile.</p>
                ) : (
                  <div className="space-y-2">
                    {(data.weak_topics.length ? data.weak_topics : data.recommended_topics).map((wt: any) => (
                      <div key={wt.topic_name} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs flex items-center justify-between">
                        <div>
                          <div className="font-semibold">{wt.topic_name}</div>
                          <div className="text-[var(--muted)]">{wt.attempts_count} attempt(s)</div>
                        </div>
                        <span className={`font-bold ${wt.accuracy_pct < 55 ? "text-red-400" : "text-amber-400"}`}>
                          {wt.accuracy_pct}%
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                <div className="mt-4 pt-3 border-t border-[var(--border)] flex items-center justify-between text-xs">
                  <span className="text-[var(--muted)]">Due Flashcards Today</span>
                  <Link href="/flashcards" className="font-bold text-indigo-400 hover:underline">
                    {data.kpis.due_flashcards} cards →
                  </Link>
                </div>
              </div>

              <div className="card-surface p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-bold">Recent Documents & Exams</h2>
                  <Link href="/documents" className="text-xs text-indigo-400 hover:underline">All Docs</Link>
                </div>
                {data.recent_documents.length === 0 ? (
                  <p className="text-xs text-[var(--muted)] py-4">Upload PDFs, DOCX, PPTX, or images to start RAG learning.</p>
                ) : (
                  <div className="space-y-2">
                    {data.recent_documents.map((d: any) => (
                      <div key={d.id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <FileText className="w-4 h-4 text-indigo-400 shrink-0" />
                          <span className="truncate font-medium">{d.title}</span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 shrink-0">
                          {d.processing_status}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                {data.upcoming_exams.length > 0 && (
                  <div className="mt-4 pt-3 border-t border-[var(--border)] space-y-1.5">
                    <div className="text-xs font-semibold text-[var(--muted)]">Upcoming Exams</div>
                    {data.upcoming_exams.map((ex: any) => (
                      <div key={ex.id} className="text-xs flex justify-between">
                        <span>{ex.name}</span>
                        <span className="text-amber-400 font-medium">{ex.exam_date}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
