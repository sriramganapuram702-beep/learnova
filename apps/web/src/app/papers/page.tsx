"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, FileSearch, Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function PapersPage() {
  const [docs, setDocs] = useState<any[]>([]);
  const [analyses, setAnalyses] = useState<any[]>([]);
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [title, setTitle] = useState("Multi-Year Paper Intelligence");
  const [active, setActive] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function loadAll() {
    const [dRes, aRes] = await Promise.all([
      apiFetch<{ documents: any[] }>("/api/v1/documents"),
      apiFetch<{ analyses: any[] }>("/api/v1/assessments/papers"),
    ]);
    setDocs(dRes.documents || []);
    setAnalyses(aRes.analyses || []);
    if (!active && aRes.analyses?.length) {
      setActive(aRes.analyses[0]);
    }
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  function toggleDoc(id: string) {
    setSelectedDocs((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function runAnalysis(e: React.FormEvent) {
    e.preventDefault();
    if (selectedDocs.length === 0) {
      setErr("Select at least one uploaded question paper document first.");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      const res = await apiFetch<{ analysis: any }>("/api/v1/assessments/papers/analyze", {
        method: "POST",
        body: JSON.stringify({ title, document_ids: selectedDocs }),
      });
      await loadAll();
      setActive(res.analysis);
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
          <h1 className="text-2xl font-bold">Previous Question Paper Intelligence</h1>
          <p className="text-sm text-[var(--muted)]">
            Extract questions, classify numerical vs. theoretical emphasis, detect repeated questions, and prioritize revision topics.
          </p>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        <form onSubmit={runAnalysis} className="card-surface p-5 space-y-4">
          <div className="flex flex-wrap gap-3 items-center">
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Analysis Title"
              className="flex-1 min-w-[220px] px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
            <button disabled={busy} className="px-5 py-2.5 rounded-xl btn-primary text-sm font-semibold flex items-center gap-1.5">
              <Sparkles className="w-4 h-4" /> {busy ? "Analyzing Papers..." : "Analyze Selected Papers"}
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {docs.length === 0 ? (
              <span className="text-xs text-[var(--muted)]">Upload previous question papers in My Documents first.</span>
            ) : (
              docs.map((d) => (
                <button
                  type="button"
                  key={d.id}
                  onClick={() => toggleDoc(d.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs border transition ${
                    selectedDocs.includes(d.id)
                      ? "border-indigo-500 bg-indigo-600/20 text-indigo-300 font-semibold"
                      : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--muted)]"
                  }`}
                >
                  {d.title}
                </button>
              ))
            )}
          </div>
        </form>

        {active && (
          <div className="space-y-6">
            <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-300 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" /> {active.disclaimer}
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <div className="card-surface p-5">
                <h2 className="font-bold mb-4">Historical Topic Frequency</h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={active.topic_frequency || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                      <XAxis dataKey="topic" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Questions" fill="#6366f1" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card-surface p-5 space-y-3">
                <h2 className="font-bold">Revision Priority List</h2>
                {(active.revision_priority || []).map((rp: any, i: number) => (
                  <div key={i} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs flex items-start justify-between gap-2">
                    <div>
                      <div className="font-semibold text-sm">{rp.topic}</div>
                      <div className="text-[var(--muted)] mt-0.5">{rp.reason}</div>
                    </div>
                    <span className="uppercase px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 font-semibold">{rp.priority}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <div className="card-surface p-5 space-y-2">
                <h2 className="font-bold">Repeated & Similar Questions</h2>
                {(active.repeated_questions || []).length === 0 ? (
                  <p className="text-xs text-[var(--muted)]">No repeated themes detected across the selected papers.</p>
                ) : (
                  (active.repeated_questions || []).map((rq: any, i: number) => (
                    <div key={i} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs">
                      <div className="font-semibold">{rq.theme} ({rq.occurrences}x)</div>
                      <ul className="list-disc pl-4 mt-1 text-[var(--muted)]">
                        {(rq.examples || []).map((ex: string, j: number) => <li key={j}>{ex}</li>)}
                      </ul>
                    </div>
                  ))
                )}
              </div>

              <div className="card-surface p-5 space-y-2">
                <h2 className="font-bold">Extracted Questions ({(active.extracted_questions || []).length})</h2>
                <div className="max-h-72 overflow-y-auto space-y-2">
                  {(active.extracted_questions || []).map((eq: any, i: number) => (
                    <div key={i} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs">
                      <div className="font-semibold">{eq.question}</div>
                      <div className="text-[var(--muted)] mt-1">
                        {eq.unit} • {eq.topic} • {eq.kind} • {eq.marks} marks
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {!active && analyses.length === 0 && (
          <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
            <FileSearch className="w-8 h-8 mx-auto mb-2 opacity-60" />
            Select uploaded question papers above to run historical pattern analysis.
          </div>
        )}
      </div>
    </AppShell>
  );
}
