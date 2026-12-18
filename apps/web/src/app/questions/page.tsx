"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, Play, Sparkles, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

const QUESTION_TYPES = [
  ["mcq", "Multiple Choice (MCQ)"],
  ["true_false", "True / False"],
  ["fill_blank", "Fill in the Blanks"],
  ["one_word", "One-Word Answer"],
  ["short_answer", "Short Answer"],
  ["long_answer", "Long Answer"],
  ["numerical", "Numerical Problem"],
  ["programming", "Programming Question"],
  ["output_prediction", "Output Prediction"],
  ["debugging", "Debugging Question"],
  ["conceptual", "Conceptual Question"],
];

export default function QuestionsPage() {
  const [quizzes, setQuizzes] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);
  const [topic, setTopic] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [qType, setQType] = useState("mcq");
  const [difficulty, setDifficulty] = useState("medium");
  const [numQ, setNumQ] = useState(5);
  const [marks, setMarks] = useState(1);
  const [timeLimit, setTimeLimit] = useState(15);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const [activeQuiz, setActiveQuiz] = useState<any | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [startTime, setStartTime] = useState<number>(Date.now());
  const [result, setResult] = useState<any | null>(null);

  async function loadAll() {
    const [qRes, sRes] = await Promise.all([
      apiFetch<{ quizzes: any[] }>("/api/v1/assessments/quizzes"),
      apiFetch<{ subjects: any[] }>("/api/v1/subjects"),
    ]);
    setQuizzes(qRes.quizzes || []);
    setSubjects(sRes.subjects || []);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function generateQuiz(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    setResult(null);
    try {
      const res = await apiFetch<{ quiz: any; questions: any[] }>("/api/v1/assessments/quizzes/generate", {
        method: "POST",
        body: JSON.stringify({
          topic,
          subject_id: subjectId || null,
          question_type: qType,
          difficulty,
          num_questions: numQ,
          marks_per_question: marks,
          time_limit_minutes: timeLimit,
        }),
      });
      await loadAll();
      setActiveQuiz(res);
      setAnswers({});
      setStartTime(Date.now());
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function openQuiz(id: string) {
    const res = await apiFetch<{ quiz: any; questions: any[] }>(`/api/v1/assessments/quizzes/${id}`);
    setActiveQuiz(res);
    setAnswers({});
    setResult(null);
    setStartTime(Date.now());
  }

  async function submitQuiz() {
    if (!activeQuiz) return;
    setBusy(true);
    try {
      const elapsed = Math.round((Date.now() - startTime) / 1000);
      const res = await apiFetch("/api/v1/assessments/quizzes/" + activeQuiz.quiz.id + "/submit", {
        method: "POST",
        body: JSON.stringify({
          time_taken_seconds: elapsed,
          answers: activeQuiz.questions.map((q: any) => ({
            question_id: q.id,
            selected_answer: answers[q.id] || "",
          })),
        }),
      });
      setResult(res);
      await loadAll();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">AI Question Generator & Interactive Quizzes</h1>
          <p className="text-sm text-[var(--muted)]">
            Generate validated questions in 11 formats. Missed questions automatically turn into SM-2 revision flashcards.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        <form onSubmit={generateQuiz} className="card-surface p-5 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input
            required
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic (e.g., Binary Trees, Thermodynamics)"
            className="sm:col-span-2 px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
          />
          <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <select value={qType} onChange={(e) => setQType(e.target.value)} className="px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
            {QUESTION_TYPES.map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <input type="number" min={1} max={25} value={numQ} onChange={(e) => setNumQ(Number(e.target.value))} placeholder="Count" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <input type="number" min={1} max={20} value={marks} onChange={(e) => setMarks(Number(e.target.value))} placeholder="Marks/Q" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <button disabled={busy} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold flex items-center justify-center gap-1.5">
            <Sparkles className="w-4 h-4" /> {busy ? "Generating..." : "Generate Quiz"}
          </button>
        </form>

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-2">
            {quizzes.map((q) => (
              <div
                key={q.id}
                onClick={() => openQuiz(q.id)}
                className={`card-surface p-3.5 cursor-pointer flex items-center justify-between ${
                  activeQuiz?.quiz?.id === q.id ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""
                }`}
              >
                <div className="min-w-0">
                  <div className="font-semibold text-sm truncate">{q.title}</div>
                  <div className="text-xs text-[var(--muted)]">
                    {q.question_count} Qs • {q.difficulty} {q.best_score != null ? `• Best ${q.best_score}%` : ""}
                  </div>
                </div>
                <Play className="w-4 h-4 text-indigo-400 shrink-0" />
              </div>
            ))}
          </div>

          <div className="lg:col-span-8">
            {!activeQuiz ? (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
                <HelpCircle className="w-8 h-8 mx-auto mb-2 opacity-60" />
                Generate or select a quiz to start practicing.
              </div>
            ) : result ? (
              <div className="card-surface p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-4">
                  <div>
                    <h2 className="text-xl font-bold">Quiz Results: {result.accuracy_pct}%</h2>
                    <p className="text-xs text-[var(--muted)]">
                      Score: {result.score}/{result.max_score} ({result.correct_count}/{result.total_questions} correct)
                      {result.auto_flashcards_created > 0 ? ` • ${result.auto_flashcards_created} revision flashcards added!` : ""}
                    </p>
                  </div>
                  <button onClick={() => openQuiz(activeQuiz.quiz.id)} className="px-4 py-2 rounded-xl btn-secondary text-xs font-semibold">
                    Retake Quiz
                  </button>
                </div>
                <div className="space-y-3">
                  {result.results.map((r: any, idx: number) => (
                    <div key={r.question_id} className={`p-4 rounded-xl border ${r.is_correct ? "border-emerald-500/30 bg-emerald-500/5" : "border-red-500/30 bg-red-500/5"}`}>
                      <div className="flex items-start gap-2 font-semibold text-sm">
                        {r.is_correct ? <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" /> : <XCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />}
                        <span>Q{idx + 1}. {r.prompt}</span>
                      </div>
                      <div className="mt-2 text-xs space-y-1 text-[var(--muted)]">
                        <div>Your answer: <strong className="text-[var(--fg)]">{r.selected_answer || "(Skipped)"}</strong></div>
                        <div>Correct answer: <strong className="text-emerald-400">{r.correct_answer}</strong></div>
                        {r.feedback && <div className="pt-1 text-[var(--fg)]">{r.feedback}</div>}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className="card-surface p-5 space-y-5">
                <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
                  <h2 className="font-bold text-lg">{activeQuiz.quiz.title}</h2>
                  <span className="text-xs text-[var(--muted)]">{activeQuiz.questions.length} Questions • {activeQuiz.quiz.total_marks} Marks</span>
                </div>
                <div className="space-y-4">
                  {activeQuiz.questions.map((q: any, idx: number) => (
                    <div key={q.id} className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="font-semibold text-sm">Q{idx + 1}. {q.prompt}</div>
                        {q.needs_review && (
                          <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-400 flex items-center gap-1 shrink-0">
                            <AlertTriangle className="w-3 h-3" /> Flagged for review
                          </span>
                        )}
                      </div>
                      {q.options && q.options.length > 0 ? (
                        <div className="grid sm:grid-cols-2 gap-2">
                          {q.options.map((o: any) => {
                            const selected = answers[q.id] === o.option_text;
                            return (
                              <button
                                key={o.id}
                                type="button"
                                onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: o.option_text }))}
                                className={`p-2.5 rounded-xl border text-left text-xs transition ${
                                  selected ? "border-indigo-500 bg-indigo-600/20 text-[var(--fg)] font-semibold" : "border-[var(--border)] bg-[var(--surface)] text-[var(--muted)]"
                                }`}
                              >
                                <span className="font-bold mr-1.5">{o.option_key}.</span> {o.option_text}
                              </button>
                            );
                          })}
                        </div>
                      ) : (
                        <textarea
                          rows={2}
                          value={answers[q.id] || ""}
                          onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                          placeholder="Type your answer..."
                          className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-sm"
                        />
                      )}
                    </div>
                  ))}
                </div>
                <button disabled={busy} onClick={submitQuiz} className="w-full py-3 rounded-xl btn-primary font-semibold text-sm">
                  {busy ? "Evaluating Answers..." : "Submit Quiz"}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
