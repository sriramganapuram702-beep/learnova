"use client";

import React, { useEffect, useState } from "react";
import { Download, Eye, NotebookPen, Pencil, Save, Sparkles, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { MarkdownView } from "@/components/MarkdownView";
import { apiFetch } from "@/lib/api";

const FORMAT_LABELS: Record<string, string> = {
  short_notes: "Short Notes",
  detailed_notes: "Detailed Notes",
  chapter_wise: "Chapter-wise Notes",
  unit_wise: "Unit-wise Notes",
  exam_oriented: "Exam-Oriented Notes",
  definitions: "Important Definitions",
  formula_sheets: "Formula Sheet",
  advantages_disadvantages: "Advantages & Disadvantages",
  comparison_tables: "Comparison Tables",
  flowcharts: "Flowcharts",
  concept_maps: "Concept Maps",
  last_minute_revision: "Last-Minute Revision",
  summary_sheet: "Summary Sheet",
};

export default function NotesPage() {
  const [notes, setNotes] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);
  const [activeNote, setActiveNote] = useState<any | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [previewMode, setPreviewMode] = useState(true);

  const [topic, setTopic] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [unitName, setUnitName] = useState("");
  const [chapterName, setChapterName] = useState("");
  const [noteFormat, setNoteFormat] = useState("detailed_notes");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [lengthMode, setLengthMode] = useState("medium");
  const [language, setLanguage] = useState("English");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function loadAll() {
    const [nRes, sRes] = await Promise.all([
      apiFetch<{ notes: any[] }>("/api/v1/notes"),
      apiFetch<{ subjects: any[] }>("/api/v1/subjects"),
    ]);
    setNotes(nRes.notes || []);
    setSubjects(sRes.subjects || []);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function generateNote(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiFetch<{ note: any }>("/api/v1/notes/generate", {
        method: "POST",
        body: JSON.stringify({
          topic,
          subject_id: subjectId || null,
          unit_name: unitName,
          chapter_name: chapterName,
          note_format: noteFormat,
          difficulty,
          length_mode: lengthMode,
          language,
        }),
      });
      await loadAll();
      selectNote(res.note);
      setMsg("Notes generated and saved!");
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function selectNote(n: any) {
    setActiveNote(n);
    setEditTitle(n.title);
    setEditContent(n.content_markdown);
  }

  async function saveEdits() {
    if (!activeNote) return;
    const res = await apiFetch<{ note: any }>(`/api/v1/notes/${activeNote.id}`, {
      method: "PATCH",
      body: JSON.stringify({ title: editTitle, content_markdown: editContent }),
    });
    setActiveNote(res.note);
    setMsg("Saved changes!");
    await loadAll();
  }

  async function deleteNote(id: string) {
    if (!window.confirm("Delete this note permanently?")) return;
    await apiFetch(`/api/v1/notes/${id}`, { method: "DELETE" });
    if (activeNote?.id === id) setActiveNote(null);
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">AI Notes Generator</h1>
          <p className="text-sm text-[var(--muted)]">
            Generate structured notes in 13 formats grounded in your uploaded documents, edit them live, and export to PDF.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}
        {msg && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}

        <form onSubmit={generateNote} className="card-surface p-5 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input
            required
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic (e.g., Dijkstra's Algorithm)"
            className="sm:col-span-2 px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
          />
          <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <select value={noteFormat} onChange={(e) => setNoteFormat(e.target.value)} className="px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
            {Object.entries(FORMAT_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <input value={unitName} onChange={(e) => setUnitName(e.target.value)} placeholder="Unit (optional)" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <input value={chapterName} onChange={(e) => setChapterName(e.target.value)} placeholder="Chapter (optional)" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
          <div className="grid grid-cols-3 gap-2">
            <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="px-2 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
            <select value={lengthMode} onChange={(e) => setLengthMode(e.target.value)} className="px-2 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
              <option value="short">Short</option>
              <option value="medium">Medium</option>
              <option value="long">Long</option>
            </select>
            <input value={language} onChange={(e) => setLanguage(e.target.value)} placeholder="Language" className="px-2 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs" />
          </div>
          <button disabled={busy} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold flex items-center justify-center gap-1.5">
            <Sparkles className="w-4 h-4" /> {busy ? "Generating..." : "Generate Notes"}
          </button>
        </form>

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-2">
            {notes.length === 0 ? (
              <div className="card-surface p-6 text-center text-sm text-[var(--muted)]">No saved notes yet.</div>
            ) : (
              notes.map((n) => (
                <div
                  key={n.id}
                  onClick={() => selectNote(n)}
                  className={`card-surface p-3.5 cursor-pointer flex items-center justify-between gap-2 ${
                    activeNote?.id === n.id ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""
                  }`}
                >
                  <div className="min-w-0">
                    <div className="font-semibold text-sm truncate">{n.title}</div>
                    <div className="text-xs text-[var(--muted)]">{n.note_format.replace("_", " ")} • {n.difficulty}</div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteNote(n.id);
                    }}
                    className="p-1.5 rounded-lg hover:bg-red-500/15 text-[var(--muted)] hover:text-red-400"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="lg:col-span-8">
            {!activeNote ? (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
                <NotebookPen className="w-8 h-8 mx-auto mb-2 opacity-60" />
                Select or generate notes to edit and export to PDF.
              </div>
            ) : (
              <div className="card-surface p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <input
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    className="flex-1 font-bold text-lg bg-transparent border-b border-[var(--border)] pb-1 focus:outline-none focus:border-indigo-500"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setPreviewMode(!previewMode)}
                      className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1"
                    >
                      {previewMode ? <><Pencil className="w-3.5 h-3.5" /> Edit</> : <><Eye className="w-3.5 h-3.5" /> Preview</>}
                    </button>
                    <button onClick={saveEdits} className="px-3 py-1.5 rounded-xl btn-primary text-xs font-semibold flex items-center gap-1">
                      <Save className="w-3.5 h-3.5" /> Save
                    </button>
                    <a
                      href={`/api/v1/notes/${activeNote.id}/export-pdf`}
                      className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" /> Export PDF
                    </a>
                  </div>
                </div>
                {previewMode ? (
                  <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] max-h-[480px] overflow-y-auto">
                    <MarkdownView content={editContent} />
                  </div>
                ) : (
                  <textarea
                    rows={18}
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    className="w-full p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm font-mono leading-relaxed focus:outline-none focus:border-indigo-500"
                  />
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
