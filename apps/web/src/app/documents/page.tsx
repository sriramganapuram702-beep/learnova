"use client";

import React, { useEffect, useState } from "react";
import { upload } from "@vercel/blob/client";
import {
  Bookmark,
  CheckCircle2,
  Download,
  FileText,
  Highlighter,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function DocumentsPage() {
  const [docs, setDocs] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);
  const [subjectId, setSubjectId] = useState("");
  const [folderName, setFolderName] = useState("General");
  const [docType, setDocType] = useState("notes");
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [err, setErr] = useState("");

  const [searchQ, setSearchQ] = useState("");
  const [semanticHits, setSemanticHits] = useState<any[] | null>(null);

  const [activeDoc, setActiveDoc] = useState<any | null>(null);
  const [noteText, setNoteText] = useState("");
  const [highlightText, setHighlightText] = useState("");
  const [activePage, setActivePage] = useState(1);
  const [showOriginalPreview, setShowOriginalPreview] = useState(false);

  async function loadAll() {
    const [dRes, sRes] = await Promise.all([
      apiFetch<{ documents: any[] }>("/api/v1/documents"),
      apiFetch<{ subjects: any[] }>("/api/v1/subjects"),
    ]);
    setDocs(dRes.documents || []);
    setSubjects(sRes.subjects || []);
  }

  useEffect(() => {
    loadAll().catch((e) => setErr((e as Error).message));
  }, []);

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setUploading(true);
    setErr("");
    setUploadStatus("");

    try {
      for (const file of Array.from(files)) {
        setUploadStatus(`Processing ${file.name} (extracting text, OCR, 768-dim pgvector embeddings)...`);
        if (file.size > 4 * 1024 * 1024) {
          // Direct Vercel Blob client upload for >4MB files
          const blob = await upload(`documents/${Date.now()}-${file.name}`, file, {
            access: "private",
            handleUploadUrl: "/api/blob/upload",
          });
          await apiFetch("/api/v1/documents/ingest-blob", {
            method: "POST",
            body: JSON.stringify({
              blob_url: blob.url,
              storage_key: blob.pathname,
              original_filename: file.name,
              mime_type: file.type || "application/octet-stream",
              file_size_bytes: file.size,
              subject_id: subjectId || null,
              folder_name: folderName,
              doc_type: docType,
            }),
          });
        } else {
          const fd = new FormData();
          fd.append("file", file);
          if (subjectId) fd.append("subject_id", subjectId);
          fd.append("folder_name", folderName);
          fd.append("doc_type", docType);
          const res = await apiFetch<any>("/api/v1/documents/upload", { method: "POST", body: fd });
          if (res.duplicate_warning) {
            setUploadStatus(`Uploaded (${res.duplicate_warning}).`);
          }
        }
      }
      setUploadStatus("All documents processed and indexed into pgvector!");
      await loadAll();
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function runSemanticSearch(e: React.FormEvent) {
    e.preventDefault();
    if (searchQ.trim().length < 2) return;
    const res = await apiFetch<{ results: any[] }>(`/api/v1/documents/search?q=${encodeURIComponent(searchQ)}`);
    setSemanticHits(res.results || []);
  }

  async function openDocument(id: string) {
    const res = await apiFetch(`/api/v1/documents/${id}`);
    setActiveDoc(res);
    setActivePage(1);
  }

  async function addBookmark() {
    if (!activeDoc) return;
    await apiFetch(`/api/v1/documents/${activeDoc.document.id}/bookmarks`, {
      method: "POST",
      body: JSON.stringify({ page_number: activePage, label: `Page ${activePage}` }),
    });
    await openDocument(activeDoc.document.id);
  }

  async function addAnnotation(e: React.FormEvent) {
    e.preventDefault();
    if (!activeDoc || !noteText.trim()) return;
    await apiFetch(`/api/v1/documents/${activeDoc.document.id}/annotations`, {
      method: "POST",
      body: JSON.stringify({ page_number: activePage, highlight_text: highlightText, note_text: noteText }),
    });
    setNoteText("");
    setHighlightText("");
    await openDocument(activeDoc.document.id);
  }

  async function deleteDoc(id: string) {
    if (!window.confirm("Delete this document and its indexed vectors?")) return;
    await apiFetch(`/api/v1/documents/${id}`, { method: "DELETE" });
    if (activeDoc?.document?.id === id) setActiveDoc(null);
    await loadAll();
  }

  async function retryDoc(id: string) {
    await apiFetch(`/api/v1/documents/${id}/retry`, { method: "POST" });
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Smart Document Manager & RAG Library</h1>
          <p className="text-sm text-[var(--muted)]">
            Upload PDF, DOCX, PPTX, TXT, PNG, or JPG study materials. Learnova extracts text/tables, runs OCR on scans, and indexes semantic vectors.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{err}</div>}
        {uploadStatus && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {uploadStatus}
          </div>
        )}

        {/* Upload & Semantic Search Bar */}
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="card-surface p-5 space-y-3">
            <div className="font-bold text-sm flex items-center gap-2">
              <UploadCloud className="w-4 h-4 text-indigo-400" /> Upload Study Materials
            </div>
            <div className="grid sm:grid-cols-3 gap-2">
              <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                <option value="">No subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
              <input value={folderName} onChange={(e) => setFolderName(e.target.value)} placeholder="Folder" className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs" />
              <select value={docType} onChange={(e) => setDocType(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                <option value="notes">Lecture Notes</option>
                <option value="syllabus">Syllabus</option>
                <option value="previous_paper">Previous Question Paper</option>
                <option value="textbook">Textbook</option>
                <option value="image">Handwritten / Scan</option>
              </select>
            </div>
            <label className="block p-4 rounded-xl border-2 border-dashed border-[var(--border)] hover:border-indigo-500 text-center cursor-pointer transition">
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.doc,.ppt,.pptx,.txt,.png,.jpg,.jpeg"
                onChange={handleFileUpload}
                disabled={uploading}
                className="hidden"
              />
              <div className="text-sm font-semibold text-indigo-400">
                {uploading ? "Uploading & Indexing..." : "Click to select PDF, DOCX, PPTX, TXT, PNG, or JPG"}
              </div>
              <div className="text-xs text-[var(--muted)] mt-1">Magic-byte validated • Duplicate detection • OCR enabled</div>
            </label>
          </div>

          <div className="card-surface p-5 space-y-3">
            <div className="font-bold text-sm flex items-center gap-2">
              <Search className="w-4 h-4 text-sky-400" /> Semantic Search Across All Documents (pgvector)
            </div>
            <form onSubmit={runSemanticSearch} className="flex gap-2">
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Ask a phrase or concept to find exact pages..."
                className="flex-1 px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              />
              <button className="px-4 py-2 rounded-xl btn-primary text-xs font-semibold">Search</button>
            </form>
            {semanticHits && (
              <div className="space-y-2 max-h-40 overflow-y-auto">
                {semanticHits.length === 0 ? (
                  <p className="text-xs text-[var(--muted)]">No matching passages found.</p>
                ) : (
                  semanticHits.map((h) => (
                    <div key={h.chunk_id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs">
                      <div className="font-semibold text-indigo-400">
                        {h.document_title} • Page {h.page_number} ({Math.round(h.similarity * 100)}% match)
                      </div>
                      <p className="text-[var(--muted)] mt-1 line-clamp-2">{h.content}</p>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>

        {/* Document List + Inspector */}
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 space-y-2">
            {docs.length === 0 ? (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">No documents uploaded yet.</div>
            ) : (
              docs.map((d) => (
                <div
                  key={d.id}
                  onClick={() => openDocument(d.id)}
                  className={`card-surface p-4 cursor-pointer flex items-center justify-between gap-2 ${
                    activeDoc?.document?.id === d.id ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 font-semibold text-sm">
                      <FileText className="w-4 h-4 text-indigo-400 shrink-0" />
                      <span className="truncate">{d.title}</span>
                    </div>
                    <div className="text-xs text-[var(--muted)] mt-1">
                      {d.folder_name} • {d.doc_type} • {d.page_count}p • {d.chunk_count} vectors •{" "}
                      <span className={d.processing_status === "completed" ? "text-emerald-400" : "text-amber-400"}>
                        {d.processing_status}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    {d.processing_status === "failed" && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          retryDoc(d.id);
                        }}
                        className="p-1.5 rounded-lg hover:bg-[var(--surface-2)] text-amber-400"
                        title="Retry processing"
                      >
                        <RefreshCw className="w-4 h-4" />
                      </button>
                    )}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteDoc(d.id);
                      }}
                      className="p-1.5 rounded-lg hover:bg-red-500/15 text-[var(--muted)] hover:text-red-400"
                      title="Delete document"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="lg:col-span-7">
            {!activeDoc ? (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
                Select a document to view extracted pages, add bookmarks, or write annotations.
              </div>
            ) : (
              <div className="card-surface p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-3">
                  <div>
                    <h2 className="font-bold text-lg">{activeDoc.document.title}</h2>
                    <p className="text-xs text-[var(--muted)]">{activeDoc.document.extracted_summary}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={addBookmark} className="px-3 py-1.5 rounded-xl btn-secondary text-xs flex items-center gap-1">
                      <Bookmark className="w-3.5 h-3.5 text-amber-400" /> Bookmark p.{activePage}
                    </button>
                    {activeDoc.document.storage_url && (
                      <button
                        type="button"
                        onClick={() => setShowOriginalPreview(!showOriginalPreview)}
                        className="px-3 py-1.5 rounded-xl btn-secondary text-xs"
                      >
                        {showOriginalPreview ? "Extracted Text" : "Original Preview"}
                      </button>
                    )}
                    <a
                      href={`/api/v1/documents/${activeDoc.document.id}/download`}
                      className="px-3 py-1.5 rounded-xl btn-secondary text-xs flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" /> Download
                    </a>
                  </div>
                </div>

                {showOriginalPreview && activeDoc.document.storage_url ? (
                  activeDoc.document.mime_type?.startsWith("image/") ? (
                    <img
                      src={`/api/v1/documents/${activeDoc.document.id}/download?inline=1`}
                      alt={activeDoc.document.title}
                      className="max-h-96 rounded-xl border border-[var(--border)] mx-auto"
                    />
                  ) : (
                    <iframe
                      src={`/api/v1/documents/${activeDoc.document.id}/download?inline=1`}
                      title={activeDoc.document.title}
                      className="w-full h-96 rounded-xl border border-[var(--border)] bg-white"
                    />
                  )
                ) : null}

                {/* Page selector */}
                <div className="flex flex-wrap gap-1.5">
                  {activeDoc.pages.map((p: any) => (
                    <button
                      key={p.page_number}
                      onClick={() => setActivePage(p.page_number)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${
                        activePage === p.page_number ? "bg-indigo-600 text-white" : "bg-[var(--surface-2)] text-[var(--muted)]"
                      }`}
                    >
                      p.{p.page_number} {p.ocr_used ? "(OCR)" : ""}
                    </button>
                  ))}
                </div>

                <div className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm whitespace-pre-wrap max-h-72 overflow-y-auto leading-relaxed">
                  {activeDoc.pages.find((p: any) => p.page_number === activePage)?.content || "(No text on this page)"}
                </div>

                <form onSubmit={addAnnotation} className="space-y-2 pt-2 border-t border-[var(--border)]">
                  <div className="text-xs font-semibold flex items-center gap-1.5">
                    <Highlighter className="w-3.5 h-3.5 text-amber-400" /> Highlight & Personal Annotation (Page {activePage})
                  </div>
                  <input
                    value={highlightText}
                    onChange={(e) => setHighlightText(e.target.value)}
                    placeholder="Optional highlighted quote..."
                    className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs"
                  />
                  <div className="flex gap-2">
                    <input
                      value={noteText}
                      onChange={(e) => setNoteText(e.target.value)}
                      placeholder="Write your personal note..."
                      className="flex-1 px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs"
                    />
                    <button className="px-4 py-2 rounded-xl btn-primary text-xs font-semibold">Save Note</button>
                  </div>
                </form>

                {activeDoc.annotations.length > 0 && (
                  <div className="space-y-2">
                    {activeDoc.annotations.map((a: any) => (
                      <div key={a.id} className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs">
                        <span className="font-bold">Page {a.page_number}:</span> {a.highlight_text ? `"${a.highlight_text}" — ` : ""}
                        {a.note_text}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
