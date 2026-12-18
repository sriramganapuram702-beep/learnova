"use client";

import React, { useEffect, useState } from "react";
import { Flag, Maximize2, Play, Sparkles, Timer } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function ExamsPage() {
  const [exams, setExams] = useState<any[]>([]);
  const [attempts, setAttempts] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [topic, setTopic] = useState("");
  const [duration, setDuration] = useState(30);
  const [negMark, setNegMark] = useState(0.25);
  const [numQ, setNumQ] = useState(8);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  // Active exam runner state
  const [runner, setRunner] = useState<any | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [flagged, setFlagged] = useState<string[]>([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [examResult, setExamResult] = useState<any | null>(null);

  async function loadAll() {
    const res = await apiFetch<{ exams: any[]; attempts: any[] }>("/api/v1/assessments/exams");
    setExams(res.exams || []);
    setAttempts(res.attempts || []);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  useEffect(() => {
    if (!runner || examResult) return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleSubmitExam();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [runner, examResult]);

  // Auto-save every 10s
  useEffect(() => {
    if (!runner || examResult) return;
    const saver = setInterval(() => {
      apiFetch(`/api/v1/assessments/exams/attempts/${runner.attempt.id}/save`, {
        method: "POST",
        body: JSON.stringify({
          answers,
          marked_for_review: flagged,
          time_remaining_seconds: secondsLeft,
        }),
      }).catch(() => {});
    }, 10000);
    return () => clearInterval(saver);
  }, [runner, examResult, answers, flagged, secondsLeft]);

  async function createExam(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await apiFetch("/api/v1/assessments/exams", {
        method: "POST",
        body: JSON.stringify({
          title,
          topic: topic || title,
          num_questions: numQ,
          duration_minutes: duration,
          negative_marking: negMark,
        }),
      });
      setTitle("");
      setTopic("");
      await loadAll();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function startExam(examId: string) {
    const res = await apiFetch<any>(`/api/v1/assessments/exams/${examId}/start`, { method: "POST" });
    setRunner(res);
    setAnswers(res.saved_answers || {});
    setFlagged(res.attempt.marked_for_review || []);
    setSecondsLeft(res.attempt.time_remaining_seconds || res.exam.duration_minutes * 60);
    setCurrentIdx(0);
    setExamResult(null);
  }

  async function handleSubmitExam() {
    if (!runner) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/v1/assessments/exams/attempts/${runner.attempt.id}/submit`, {
        method: "POST",
        body: JSON.stringify({ answers, time_remaining_seconds: secondsLeft }),
      });
      setExamResult(res);
      await loadAll();
    } finally {
      setBusy(false);
    }
  }

  const fmtTime = (sec: number) => `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;

  if (runner && !examResult) {
    const q = runner.questions[currentIdx];
    return (
      <div className="min-h-screen bg-[var(--bg)] text-[var(--fg)] p-4 sm:p-6 flex flex-col gap-5">
        <div className="card-surface p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-bold text-lg">{runner.exam.title}</div>
            <div className="text-xs text-[var(--muted)]">Negative marking: -{runner.exam.negative_marking} • Auto-save active</div>
          </div>
          <div className="flex items-center gap-3">
            <div className="px-4 py-2 rounded-xl bg-red-500/15 text-red-400 font-mono font-bold flex items-center gap-2">
              <Timer className="w-4 h-4" /> {fmtTime(secondsLeft)}
            </div>
            <button onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})} className="p-2 rounded-xl btn-secondary" title="Fullscreen">
              <Maximize2 className="w-4 h-4" />
            </button>
            <button disabled={busy} onClick={handleSubmitExam} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold">
              Submit Exam
            </button>
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-6 flex-1">
          <div className="lg:col-span-9 card-surface p-6 flex flex-col justify-between gap-5">
            {q && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-indigo-400">Question {currentIdx + 1} of {runner.questions.length} ({q.marks} marks)</span>
                  <button
                    onClick={() =>
                      setFlagged((prev) => (prev.includes(q.id) ? prev.filter((x) => x !== q.id) : [...prev, q.id]))
                    }
                    className={`px-3 py-1 rounded-lg text-xs flex items-center gap-1 ${
                      flagged.includes(q.id) ? "bg-amber-500/20 text-amber-400" : "btn-secondary"
                    }`}
                  >
                    <Flag className="w-3.5 h-3.5" /> {flagged.includes(q.id) ? "Marked for Review" : "Mark for Review"}
                  </button>
                </div>
                <div className="text-base font-medium leading-relaxed">{q.prompt}</div>
                {q.options?.length > 0 ? (
                  <div className="space-y-2">
                    {q.options.map((o: any) => (
                      <button
                        key={o.id}
                        onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: o.option_text }))}
                        className={`w-full p-3 rounded-xl border text-left text-sm ${
                          answers[q.id] === o.option_text ? "border-indigo-500 bg-indigo-600/20 font-semibold" : "border-[var(--border)] bg-[var(--surface-2)]"
                        }`}
                      >
                        {o.option_text}
                      </button>
                    ))}
                  </div>
                ) : (
                  <textarea
                    rows={5}
                    value={answers[q.id] || ""}
                    onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    placeholder="Write your detailed response..."
                    className="w-full p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                  />
                )}
              </div>
            )}
            <div className="flex justify-between pt-4 border-t border-[var(--border)]">
              <button disabled={currentIdx === 0} onClick={() => setCurrentIdx((i) => i - 1)} className="px-4 py-2 rounded-xl btn-secondary text-sm disabled:opacity-50">
                Previous
              </button>
              <button disabled={currentIdx >= runner.questions.length - 1} onClick={() => setCurrentIdx((i) => i + 1)} className="px-4 py-2 rounded-xl btn-primary text-sm disabled:opacity-50">
                Next
              </button>
            </div>
          </div>

          <div className="lg:col-span-3 card-surface p-4 space-y-3">
            <div className="font-bold text-sm">Question Navigator</div>
            <div className="grid grid-cols-5 gap-2">
              {runner.questions.map((qq: any, idx: number) => {
                const answered = Boolean(answers[qq.id]);
                const isFlagged = flagged.includes(qq.id);
                return (
                  <button
                    key={qq.id}
                    onClick={() => setCurrentIdx(idx)}
                    className={`h-9 rounded-lg text-xs font-bold border ${
                      idx === currentIdx
                        ? "border-indigo-400 bg-indigo-600 text-white"
                        : isFlagged
                        ? "border-amber-500 bg-amber-500/20 text-amber-300"
                        : answered
                        ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                        : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--muted)]"
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Mock Examination Simulator</h1>
          <p className="text-sm text-[var(--muted)]">
            Realistic timed exams with negative marking, question navigation, auto-save, resume, and rubric evaluation.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        {examResult && (
          <div className="card-surface p-6 space-y-4 border-emerald-500/40">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold">Exam Submitted: {examResult.accuracy_pct}%</h2>
                <p className="text-sm text-[var(--muted)]">Score: {examResult.score}/{examResult.max_score} ({examResult.correct_count}/{examResult.total_questions} correct)</p>
              </div>
              <button onClick={() => { setRunner(null); setExamResult(null); }} className="px-4 py-2 rounded-xl btn-secondary text-xs">
                Close Result
              </button>
            </div>
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {examResult.breakdown.map((b: any, i: number) => (
                <div key={i} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs">
                  <div className="font-semibold">Q{i + 1}. {b.prompt}</div>
                  <div className="mt-1 text-[var(--muted)]">
                    Your Answer: <strong>{b.student_answer || "(Blank)"}</strong> • Model: <strong className="text-emerald-400">{b.model_answer}</strong> • Marks: {b.marks_awarded}/{b.max_marks}
                  </div>
                  {b.feedback && <div className="mt-1">{b.feedback}</div>}
                </div>
              ))}
            </div>
          </div>
        )}

        <form onSubmit={createExam} className="card-surface p-5 grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Exam Title" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Topic / Syllabus scope" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <input type="number" min={2} max={50} value={numQ} onChange={(e) => setNumQ(Number(e.target.value))} placeholder="Questions" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <div className="grid grid-cols-2 gap-2">
            <input type="number" min={5} max={240} value={duration} onChange={(e) => setDuration(Number(e.target.value))} title="Minutes" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <input type="number" step="0.25" min={0} max={5} value={negMark} onChange={(e) => setNegMark(Number(e.target.value))} title="Negative marking" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          </div>
          <button disabled={busy} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold flex items-center justify-center gap-1.5">
            <Sparkles className="w-4 h-4" /> {busy ? "Building..." : "Create Mock Exam"}
          </button>
        </form>

        <div className="grid md:grid-cols-2 gap-5">
          <div className="card-surface p-5 space-y-3">
            <h2 className="font-bold">Available Mock Exams</h2>
            {exams.map((ex) => (
              <div key={ex.id} className="p-3.5 rounded-xl bg-[var(--surface-2)] flex items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-sm">{ex.title}</div>
                  <div className="text-xs text-[var(--muted)]">{ex.question_count} Qs • {ex.duration_minutes}m • -{ex.negative_marking} neg</div>
                </div>
                <button onClick={() => startExam(ex.id)} className="px-3.5 py-2 rounded-xl btn-primary text-xs font-semibold flex items-center gap-1">
                  <Play className="w-3.5 h-3.5" /> Start / Resume
                </button>
              </div>
            ))}
          </div>

          <div className="card-surface p-5 space-y-3">
            <h2 className="font-bold">Past Exam Attempts</h2>
            {attempts.map((a) => (
              <div key={a.id} className="p-3.5 rounded-xl bg-[var(--surface-2)] flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-sm">{a.exam_title}</div>
                  <div className="text-[var(--muted)]">Status: {a.status} {a.teacher_feedback ? `• Feedback: ${a.teacher_feedback}` : ""}</div>
                </div>
                <span className="font-bold text-indigo-400">{a.accuracy_pct}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
