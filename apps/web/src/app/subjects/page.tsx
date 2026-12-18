"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, CheckCircle2, FileWarning, Plus, Sparkles, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function SubjectsPage() {
  const [subjects, setSubjects] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any | null>(null);

  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [examDate, setExamDate] = useState("");
  const [color, setColor] = useState("#6366f1");

  const [syllabusDocId, setSyllabusDocId] = useState("");
  const [rawSyllabus, setRawSyllabus] = useState("");
  const [mappingBusy, setMappingBusy] = useState(false);
  const [newTopicTitle, setNewTopicTitle] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadSubjects() {
    const res = await apiFetch<{ subjects: any[] }>("/api/v1/subjects");
    setSubjects(res.subjects || []);
    if (!selectedId && res.subjects?.length) {
      setSelectedId(res.subjects[0].id);
    }
  }

  useEffect(() => {
    loadSubjects().catch((e) => setErr((e as Error).message));
    apiFetch<{ documents: any[] }>("/api/v1/documents").then((r) => setDocs(r.documents || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    apiFetch(`/api/v1/subjects/${selectedId}`).then(setDetail).catch(() => setDetail(null));
  }, [selectedId]);

  async function createSubject(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      const res = await apiFetch<{ subject: any }>("/api/v1/subjects", {
        method: "POST",
        body: JSON.stringify({ name, code, exam_date: examDate || null, color }),
      });
      setName("");
      setCode("");
      setExamDate("");
      await loadSubjects();
      setSelectedId(res.subject.id);
    } catch (e2) {
      setErr((e2 as Error).message);
    }
  }

  async function deleteSubject(id: string) {
    if (!window.confirm("Delete this subject?")) return;
    await apiFetch(`/api/v1/subjects/${id}`, { method: "DELETE" });
    setSelectedId(null);
    await loadSubjects();
  }

  async function addTopic(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !newTopicTitle.trim()) return;
    await apiFetch(`/api/v1/subjects/${selectedId}/topics`, {
      method: "POST",
      body: JSON.stringify({ title: newTopicTitle }),
    });
    setNewTopicTitle("");
    const d = await apiFetch(`/api/v1/subjects/${selectedId}`);
    setDetail(d);
    await loadSubjects();
  }

  async function mapSyllabus(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId) return;
    setMappingBusy(true);
    setStatusMsg("");
    setErr("");
    try {
      const res = await apiFetch<any>(`/api/v1/subjects/${selectedId}/syllabus/map`, {
        method: "POST",
        body: JSON.stringify({
          syllabus_document_id: syllabusDocId || null,
          raw_syllabus_text: rawSyllabus || null,
        }),
      });
      setStatusMsg(`Mapped ${res.covered_topics}/${res.total_topics} topics (${res.coverage_pct}% verified coverage).`);
      const d = await apiFetch(`/api/v1/subjects/${selectedId}`);
      setDetail(d);
      await loadSubjects();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setMappingBusy(false);
    }
  }

  async function toggleTopicCoverage(topicId: string, currentCovered: boolean) {
    if (!selectedId) return;
    await apiFetch(`/api/v1/subjects/${selectedId}/syllabus/override`, {
      method: "POST",
      body: JSON.stringify({ topic_id: topicId, is_covered: !currentCovered }),
    });
    const d = await apiFetch(`/api/v1/subjects/${selectedId}`);
    setDetail(d);
    await loadSubjects();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">My Subjects & Intelligent Syllabus Mapping</h1>
          <p className="text-sm text-[var(--muted)]">
            Organize subjects, upload or paste syllabi, and automatically detect topics backed by real study material evidence.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{err}</div>}
        {statusMsg && <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm">{statusMsg}</div>}

        <div className="grid lg:grid-cols-12 gap-6">
          {/* Left: Create & List */}
          <div className="lg:col-span-4 space-y-4">
            <form onSubmit={createSubject} className="card-surface p-4 space-y-3">
              <div className="font-bold text-sm flex items-center gap-2"><Plus className="w-4 h-4 text-indigo-400" /> Add Subject</div>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Subject Name (e.g., Machine Learning)"
                className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="Code (CS401)"
                  className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
                <input
                  type="date"
                  value={examDate}
                  onChange={(e) => setExamDate(e.target.value)}
                  className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
              </div>
              <div className="flex items-center justify-between">
                <label className="text-xs text-[var(--muted)] flex items-center gap-2">
                  Color <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="w-7 h-7 rounded cursor-pointer" />
                </label>
                <button className="px-4 py-2 rounded-xl btn-primary text-xs font-semibold">Create</button>
              </div>
            </form>

            <div className="space-y-2">
              {subjects.map((s) => (
                <div
                  key={s.id}
                  onClick={() => setSelectedId(s.id)}
                  className={`card-surface p-4 cursor-pointer flex items-center justify-between ${
                    selectedId === s.id ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="w-3 h-3 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
                      <span className="font-semibold truncate">{s.name}</span>
                    </div>
                    <div className="text-xs text-[var(--muted)] mt-1">
                      {s.document_count} docs • {s.coverage_pct}% syllabus covered ({s.covered_topics}/{s.total_topics})
                    </div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteSubject(s.id);
                    }}
                    className="p-1.5 rounded-lg hover:bg-red-500/15 text-[var(--muted)] hover:text-red-400"
                    title="Delete subject"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Right: Subject Detail + Syllabus Mapping */}
          <div className="lg:col-span-8 space-y-5">
            {!detail ? (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
                <BookOpen className="w-8 h-8 mx-auto mb-2 opacity-60" />
                Select or create a subject to view syllabus topics and document evidence.
              </div>
            ) : (
              <>
                <div className="card-surface p-5">
                  <div className="flex items-center justify-between">
                    <div>
                      <h2 className="text-xl font-bold">{detail.subject.name}</h2>
                      <p className="text-xs text-[var(--muted)]">
                        {detail.subject.code || "No code"} {detail.subject.exam_date ? `• Exam: ${detail.subject.exam_date}` : ""}
                      </p>
                    </div>
                    <div className="text-right">
                      <div className="text-2xl font-extrabold text-indigo-400">{detail.coverage_pct}%</div>
                      <div className="text-xs text-[var(--muted)]">Verified Coverage</div>
                    </div>
                  </div>

                  <form onSubmit={mapSyllabus} className="mt-5 p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] space-y-3">
                    <div className="font-semibold text-sm flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-indigo-400" /> AI Syllabus Extraction & Evidence Mapping
                    </div>
                    <select
                      value={syllabusDocId}
                      onChange={(e) => setSyllabusDocId(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-sm"
                    >
                      <option value="">-- Optional: Select uploaded syllabus document --</option>
                      {docs.map((d) => (
                        <option key={d.id} value={d.id}>{d.title} ({d.original_filename})</option>
                      ))}
                    </select>
                    <textarea
                      rows={3}
                      value={rawSyllabus}
                      onChange={(e) => setRawSyllabus(e.target.value)}
                      placeholder="Or paste your syllabus units & topics here..."
                      className="w-full px-3 py-2 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-sm"
                    />
                    <button disabled={mappingBusy} className="px-4 py-2 rounded-xl btn-primary text-xs font-semibold">
                      {mappingBusy ? "Mapping Syllabus Against Study Docs..." : "Extract & Map Syllabus"}
                    </button>
                  </form>
                </div>

                <div className="card-surface p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="font-bold">Syllabus Topics ({detail.topics.length})</h3>
                    <form onSubmit={addTopic} className="flex gap-2">
                      <input
                        value={newTopicTitle}
                        onChange={(e) => setNewTopicTitle(e.target.value)}
                        placeholder="Add topic manually..."
                        className="px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs"
                      />
                      <button className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold">Add</button>
                    </form>
                  </div>

                  {detail.topics.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">No topics added yet. Run AI Syllabus Extraction or add topics manually.</p>
                  ) : (
                    <div className="space-y-2">
                      {detail.topics.map((t: any) => (
                        <div key={t.id} className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div>
                            <div className="flex items-center gap-2 font-semibold text-sm">
                              {t.is_covered ? (
                                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                              ) : (
                                <FileWarning className="w-4 h-4 text-amber-400 shrink-0" />
                              )}
                              {t.title}
                            </div>
                            <div className="text-xs text-[var(--muted)] mt-1">
                              {t.is_covered
                                ? `${t.evidence_count} supporting document passage(s) verified`
                                : "Missing study material — no supporting evidence found yet"}
                            </div>
                          </div>
                          <button
                            onClick={() => toggleTopicCoverage(t.id, t.is_covered)}
                            className="px-3 py-1.5 rounded-lg btn-secondary text-xs shrink-0"
                          >
                            {t.is_covered ? "Mark Missing" : "Verify Manually"}
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
