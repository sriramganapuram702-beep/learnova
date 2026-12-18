"use client";

import React, { useEffect, useState } from "react";
import { Calendar, CheckCircle2, Clock, RefreshCw, Sparkles } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, localDateYMD } from "@/lib/api";

export default function PlannerPage() {
  const [plans, setPlans] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);

  const [title, setTitle] = useState("Final Exam Prep Plan");
  const [subjectId, setSubjectId] = useState("");
  const [examDate, setExamDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 14);
    return localDateYMD(d);
  });
  const [dailyHours, setDailyHours] = useState(2.5);
  const [topicsText, setTopicsText] = useState("");
  const [busy, setBusy] = useState(false);

  const [sessionMins, setSessionMins] = useState(45);
  const [sessionActivity, setSessionActivity] = useState("Deep Study");
  const [msg, setMsg] = useState("");

  async function loadAll() {
    const [pRes, sRes] = await Promise.all([
      apiFetch<{ plans: any[]; tasks: any[] }>("/api/v1/planner"),
      apiFetch<{ subjects: any[] }>("/api/v1/subjects"),
    ]);
    setPlans(pRes.plans || []);
    setTasks(pRes.tasks || []);
    setSubjects(sRes.subjects || []);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function generatePlan(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg("");
    try {
      await apiFetch("/api/v1/planner/generate", {
        method: "POST",
        body: JSON.stringify({
          title,
          subject_id: subjectId || null,
          exam_date: examDate,
          daily_hours: dailyHours,
          topics: topicsText.split(",").map((t) => t.trim()).filter(Boolean),
        }),
      });
      setMsg("Personalized timetable generated!");
      await loadAll();
    } finally {
      setBusy(false);
    }
  }

  async function toggleTask(task: any) {
    const next = task.status === "completed" ? "pending" : "completed";
    await apiFetch(`/api/v1/planner/tasks/${task.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: next }),
    });
    await loadAll();
  }

  async function rescheduleMissed() {
    const res = await apiFetch<{ message: string }>("/api/v1/planner/reschedule-missed", { method: "POST" });
    setMsg(res.message);
    await loadAll();
  }

  async function logSession(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/api/v1/planner/sessions", {
      method: "POST",
      body: JSON.stringify({
        subject_id: subjectId || null,
        activity_type: sessionActivity,
        duration_minutes: sessionMins,
        session_date: localDateYMD(),
      }),
    });
    setMsg(`Logged ${sessionMins} minutes of study for ${localDateYMD()}!`);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Personal Study Planner</h1>
            <p className="text-sm text-[var(--muted)]">
              AI-scheduled daily & weekly timetables with exam countdowns and progress-preserving smart rescheduling.
            </p>
          </div>
          <button onClick={rescheduleMissed} className="px-4 py-2 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1.5">
            <RefreshCw className="w-3.5 h-3.5 text-indigo-400" /> Smart Reschedule Missed Tasks
          </button>
        </div>

        {msg && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}

        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={generatePlan} className="lg:col-span-7 card-surface p-5 grid sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2 font-bold text-sm flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-400" /> Generate AI Timetable
            </div>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Plan Title" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
              <option value="">All Subjects</option>
              {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <input type="date" required value={examDate} onChange={(e) => setExamDate(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <input type="number" step="0.5" min={0.5} max={14} value={dailyHours} onChange={(e) => setDailyHours(Number(e.target.value))} placeholder="Hours/day" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <input value={topicsText} onChange={(e) => setTopicsText(e.target.value)} placeholder="Topics (comma-separated, optional)" className="sm:col-span-2 px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <button disabled={busy} className="sm:col-span-2 py-2.5 rounded-xl btn-primary text-sm font-semibold">
              {busy ? "Generating Timetable..." : "Generate Study Plan"}
            </button>
          </form>

          <form onSubmit={logSession} className="lg:col-span-5 card-surface p-5 space-y-3">
            <div className="font-bold text-sm flex items-center gap-2">
              <Clock className="w-4 h-4 text-sky-400" /> Log Study Session ({localDateYMD()})
            </div>
            <input value={sessionActivity} onChange={(e) => setSessionActivity(e.target.value)} placeholder="Activity (e.g., Reading, Problem Solving)" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <input type="number" min={5} max={480} value={sessionMins} onChange={(e) => setSessionMins(Number(e.target.value))} className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <button className="w-full py-2.5 rounded-xl btn-secondary text-sm font-semibold">Record Study Minutes</button>
          </form>
        </div>

        {/* Exam Countdowns */}
        {plans.length > 0 && (
          <div className="grid sm:grid-cols-3 gap-4">
            {plans.slice(0, 3).map((p) => {
              const days = p.exam_date ? Math.max(0, Math.ceil((new Date(p.exam_date).getTime() - Date.now()) / 86400000)) : null;
              return (
                <div key={p.id} className="card-surface p-4 flex items-center justify-between">
                  <div>
                    <div className="font-semibold text-sm">{p.title}</div>
                    <div className="text-xs text-[var(--muted)]">{p.daily_hours}h/day • Exam {p.exam_date}</div>
                  </div>
                  {days !== null && <span className="text-lg font-extrabold text-indigo-400">{days}d</span>}
                </div>
              );
            })}
          </div>
        )}

        {/* Scheduled Tasks */}
        <div className="card-surface p-5 space-y-3">
          <h2 className="font-bold flex items-center gap-2"><Calendar className="w-4 h-4 text-indigo-400" /> Scheduled Study Tasks ({tasks.length})</h2>
          {tasks.length === 0 ? (
            <p className="text-xs text-[var(--muted)]">No tasks scheduled yet. Generate a timetable above.</p>
          ) : (
            <div className="space-y-2">
              {tasks.map((t) => (
                <div key={t.id} className="p-3 rounded-xl bg-[var(--surface-2)] flex items-center justify-between gap-3">
                  <button onClick={() => toggleTask(t)} className="flex items-center gap-3 text-left flex-1">
                    <CheckCircle2 className={`w-5 h-5 shrink-0 ${t.status === "completed" ? "text-emerald-400" : "text-[var(--muted)]"}`} />
                    <div>
                      <div className={`text-sm font-semibold ${t.status === "completed" ? "line-through text-[var(--muted)]" : ""}`}>
                        {t.title}
                      </div>
                      <div className="text-xs text-[var(--muted)]">
                        {t.scheduled_date} • {t.duration_minutes} min • {t.task_type} • priority: {t.priority}
                      </div>
                    </div>
                  </button>
                  <span className="text-xs px-2.5 py-1 rounded-full bg-[var(--surface)] capitalize">{t.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
