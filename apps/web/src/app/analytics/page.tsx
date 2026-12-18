"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, Sparkles, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function AnalyticsPage() {
  const [data, setData] = useState<any | null>(null);

  useEffect(() => {
    apiFetch("/api/v1/analytics/adaptive").then(setData).catch(() => {});
  }, []);

  function downloadReport() {
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `learnova-analytics-report-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Adaptive Learning Engine & Analytics</h1>
            <p className="text-sm text-[var(--muted)]">
              Multi-attempt topic mastery, readiness confidence, subject accuracy, and personalized next-best activities.
            </p>
          </div>
          <button onClick={downloadReport} className="px-4 py-2 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1.5">
            <Download className="w-4 h-4 text-indigo-400" /> Download Report
          </button>
        </div>

        {!data ? (
          <div className="h-40 rounded-2xl bg-[var(--surface)] border border-[var(--border)] animate-pulse" />
        ) : (
          <>
            {/* Next Best Recommendations */}
            <div className="card-surface p-5 space-y-3">
              <h2 className="font-bold flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-indigo-400" /> Next Best Learning Activities
              </h2>
              {data.recommendations.length === 0 ? (
                <p className="text-xs text-[var(--muted)]">Complete quizzes or mock exams to unlock personalized recommendations.</p>
              ) : (
                <div className="grid md:grid-cols-2 gap-3">
                  {data.recommendations.map((rec: any, i: number) => (
                    <div key={i} className="p-3.5 rounded-xl bg-[var(--surface-2)] flex items-center justify-between gap-3">
                      <div>
                        <div className="font-semibold text-sm">{rec.topic} — {rec.action}</div>
                        <div className="text-xs text-[var(--muted)] mt-0.5">{rec.reason}</div>
                      </div>
                      <Link href={rec.target_path} className="px-3 py-1.5 rounded-lg btn-primary text-xs font-semibold shrink-0">
                        Start
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Charts */}
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="card-surface p-5">
                <h2 className="font-bold mb-4 flex items-center gap-2"><TrendingUp className="w-4 h-4 text-emerald-400" /> Quiz Accuracy Over Time</h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.quiz_history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="accuracy" name="Accuracy %" stroke="#6366f1" strokeWidth={2.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card-surface p-5">
                <h2 className="font-bold mb-4">Subject-Wise Average Accuracy</h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.subject_performance}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                      <XAxis dataKey="subject" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="avg_accuracy" name="Accuracy %" fill="#10b981" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Mastery Buckets */}
            <div className="grid md:grid-cols-3 gap-5">
              {[
                { title: "Strong Topics", items: data.strong_topics, badge: "text-emerald-400" },
                { title: "Developing Topics", items: data.developing_topics, badge: "text-amber-400" },
                { title: "Weak Topics", items: data.weak_topics, badge: "text-red-400" },
              ].map((grp) => (
                <div key={grp.title} className="card-surface p-5 space-y-2">
                  <h3 className="font-bold text-sm">{grp.title} ({grp.items.length})</h3>
                  {grp.items.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">None recorded yet.</p>
                  ) : (
                    grp.items.map((t: any) => (
                      <div key={t.id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs flex justify-between">
                        <div>
                          <div className="font-semibold">{t.topic_name}</div>
                          <div className="text-[var(--muted)]">{t.attempts_count} attempts • conf {Math.round(t.readiness_confidence * 100)}%</div>
                        </div>
                        <span className={`font-bold ${grp.badge}`}>{t.accuracy_pct}%</span>
                      </div>
                    ))
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
