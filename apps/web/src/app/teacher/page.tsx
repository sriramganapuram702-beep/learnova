"use client";

import React, { useEffect, useState } from "react";
import { GraduationCap, Plus, UserPlus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function TeacherPage() {
  const [overview, setOverview] = useState<any | null>(null);
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [desc, setDesc] = useState("");
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [studentEmail, setStudentEmail] = useState("");
  const [students, setStudents] = useState<any[]>([]);
  const [examTitle, setExamTitle] = useState("");
  const [examTopic, setExamTopic] = useState("");
  const [publishingExam, setPublishingExam] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadOverview() {
    const res = await apiFetch("/api/v1/teacher/overview");
    setOverview(res);
    if (!selectedCourseId && res.courses?.length) {
      setSelectedCourseId(res.courses[0].id);
    }
  }

  useEffect(() => {
    loadOverview().catch((e) => setErr((e as Error).message));
  }, []);

  useEffect(() => {
    if (!selectedCourseId) return;
    apiFetch<{ students: any[] }>(`/api/v1/teacher/courses/${selectedCourseId}/students`)
      .then((r) => setStudents(r.students || []))
      .catch(() => {});
  }, [selectedCourseId]);

  async function createCourse(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    await apiFetch("/api/v1/teacher/courses", {
      method: "POST",
      body: JSON.stringify({ title, code, description: desc }),
    });
    setTitle("");
    setCode("");
    setDesc("");
    setMsg("Course created!");
    await loadOverview();
  }

  async function enrollStudent(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCourseId) return;
    setErr("");
    try {
      const res = await apiFetch<{ student_name: string }>(`/api/v1/teacher/courses/${selectedCourseId}/enroll`, {
        method: "POST",
        body: JSON.stringify({ student_email: studentEmail }),
      });
      setStudentEmail("");
      setMsg(`Enrolled ${res.student_name}!`);
      const r = await apiFetch<{ students: any[] }>(`/api/v1/teacher/courses/${selectedCourseId}/students`);
      setStudents(r.students || []);
      await loadOverview();
    } catch (e2) {
      setErr((e2 as Error).message);
    }
  }

  async function reviewAttempt(attemptId: string) {
    const fb = prompt("Enter teacher review feedback:");
    if (!fb) return;
    await apiFetch(`/api/v1/teacher/submissions/${attemptId}/review`, {
      method: "POST",
      body: JSON.stringify({ teacher_feedback: fb }),
    });
    setMsg("Submission feedback sent.");
    await loadOverview();
  }

  async function publishCourseExam(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCourseId) return;
    setPublishingExam(true);
    setErr("");
    try {
      const res = await apiFetch<{ question_count: number }>(`/api/v1/teacher/courses/${selectedCourseId}/exams`, {
        method: "POST",
        body: JSON.stringify({ title: examTitle, topic: examTopic, num_questions: 6, duration_minutes: 20 }),
      });
      setExamTitle("");
      setExamTopic("");
      setMsg(`Published course assessment (${res.question_count} questions) to enrolled students!`);
      await loadOverview();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setPublishingExam(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2"><GraduationCap className="w-6 h-6 text-indigo-400" /> Teacher Dashboard</h1>
          <p className="text-sm text-[var(--muted)]">Manage courses, enroll authorized students, review exam scripts, and monitor class weak topics.</p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}
        {msg && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}

        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={createCourse} className="lg:col-span-5 card-surface p-5 space-y-3">
            <div className="font-bold text-sm flex items-center gap-1.5"><Plus className="w-4 h-4 text-indigo-400" /> Create Course</div>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Course Title" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="Course Code" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <textarea rows={2} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Description" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
            <button className="w-full py-2.5 rounded-xl btn-primary text-sm font-semibold">Create Course</button>
          </form>

          <div className="lg:col-span-7 card-surface p-5 space-y-4">
            <div className="font-bold text-sm">Courses & Student Enrollment</div>
            <div className="flex flex-wrap gap-2">
              {(overview?.courses || []).map((c: any) => (
                <button
                  key={c.id}
                  onClick={() => setSelectedCourseId(c.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold ${
                    selectedCourseId === c.id ? "bg-indigo-600 text-white" : "btn-secondary"
                  }`}
                >
                  {c.title} ({c.student_count})
                </button>
              ))}
            </div>
            {selectedCourseId && (
              <>
                <form onSubmit={enrollStudent} className="flex gap-2">
                  <input required type="email" value={studentEmail} onChange={(e) => setStudentEmail(e.target.value)} placeholder="Student registered email..." className="flex-1 px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
                  <button className="px-4 py-2 rounded-xl btn-primary text-xs font-semibold flex items-center gap-1">
                    <UserPlus className="w-3.5 h-3.5" /> Enroll
                  </button>
                </form>
                <div className="space-y-1.5 max-h-40 overflow-y-auto">
                  {students.map((s) => (
                    <div key={s.id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs flex justify-between">
                      <span><strong>{s.full_name}</strong> ({s.email})</span>
                      <span>Avg Quiz: {s.avg_quiz_accuracy}%</span>
                    </div>
                  ))}
                </div>
                <form onSubmit={publishCourseExam} className="pt-3 border-t border-[var(--border)] grid sm:grid-cols-3 gap-2">
                  <input required value={examTitle} onChange={(e) => setExamTitle(e.target.value)} placeholder="Assessment Title" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs" />
                  <input required value={examTopic} onChange={(e) => setExamTopic(e.target.value)} placeholder="Topic" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs" />
                  <button disabled={publishingExam} className="px-3 py-2 rounded-xl btn-primary text-xs font-semibold">
                    {publishingExam ? "Publishing..." : "Publish Course Exam"}
                  </button>
                </form>
              </>
            )}
          </div>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <div className="card-surface p-5 space-y-3">
            <h2 className="font-bold">Student Exam Submissions</h2>
            {(overview?.submissions || []).map((sub: any) => (
              <div key={sub.attempt_id} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs flex items-center justify-between gap-2">
                <div>
                  <div className="font-semibold">{sub.student_name} — {sub.exam_title}</div>
                  <div className="text-[var(--muted)]">{sub.accuracy_pct}% ({sub.score}/{sub.max_score}) • {sub.status}</div>
                </div>
                <button onClick={() => reviewAttempt(sub.attempt_id)} className="px-3 py-1.5 rounded-lg btn-secondary">
                  Review
                </button>
              </div>
            ))}
          </div>

          <div className="card-surface p-5 space-y-3">
            <h2 className="font-bold">Commonly Misunderstood Class Topics</h2>
            {(overview?.misunderstood_topics || []).map((t: any, i: number) => (
              <div key={i} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs flex justify-between">
                <span>{t.topic_name} ({t.student_samples} samples)</span>
                <span className="font-bold text-amber-400">{t.class_accuracy}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
