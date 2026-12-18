"use client";

import React, { useEffect, useState } from "react";
import { Camera, Headphones, PenTool, Sparkles, Volume2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function LearningStudioPage() {
  const [tab, setTab] = useState<"doubt" | "whiteboard" | "audio">("doubt");

  // Doubt Solver
  const [ocrResult, setOcrResult] = useState<any | null>(null);
  const [editableText, setEditableText] = useState("");
  const [solution, setSolution] = useState("");
  const [saveAsNote, setSaveAsNote] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  // Whiteboard
  const [wbTopic, setWbTopic] = useState("");
  const [wbType, setWbType] = useState("flowchart");
  const [whiteboards, setWhiteboards] = useState<any[]>([]);
  const [activeWb, setActiveWb] = useState<any | null>(null);

  // Audio / Transcript
  const [transcript, setTranscript] = useState("");
  const [transcriptRes, setTranscriptRes] = useState<any | null>(null);

  useEffect(() => {
    apiFetch<{ whiteboards: any[] }>("/api/v1/studio/whiteboards")
      .then((r) => {
        setWhiteboards(r.whiteboards || []);
        if (r.whiteboards?.length) setActiveWb(r.whiteboards[0]);
      })
      .catch(() => {});
  }, []);

  async function handleImageUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setErr("");
    setSolution("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<any>("/api/v1/studio/doubt/extract-image", { method: "POST", body: fd });
      setOcrResult(res);
      setEditableText(res.extracted_text || "");
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function solveExtracted() {
    if (!editableText.trim()) return;
    setBusy(true);
    setErr("");
    try {
      const res = await apiFetch<any>("/api/v1/studio/doubt/solve", {
        method: "POST",
        body: JSON.stringify({ extracted_text: editableText, save_as_note: saveAsNote }),
      });
      setSolution(res.solution_markdown);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function generateWhiteboard(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const res = await apiFetch<{ whiteboard: any }>("/api/v1/studio/whiteboards/generate", {
        method: "POST",
        body: JSON.stringify({ topic: wbTopic, diagram_type: wbType }),
      });
      setActiveWb(res.whiteboard);
      setWhiteboards((prev) => [res.whiteboard, ...prev]);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function processTranscript(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const res = await apiFetch<{ result: any }>("/api/v1/studio/transcript/process", {
        method: "POST",
        body: JSON.stringify({ transcript_text: transcript }),
      });
      setTranscriptRes(res.result);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">My Learning Studio</h1>
            <p className="text-sm text-[var(--muted)]">
              Image & Handwriting Doubt Solver, Interactive AI Whiteboard, and Audio/Transcript Processor.
            </p>
          </div>
          <div className="flex gap-2 bg-[var(--surface)] p-1 rounded-xl border border-[var(--border)] text-xs font-semibold">
            <button onClick={() => setTab("doubt")} className={`px-3 py-2 rounded-lg flex items-center gap-1.5 ${tab === "doubt" ? "bg-indigo-600 text-white" : "text-[var(--muted)]"}`}>
              <Camera className="w-3.5 h-3.5" /> Image Doubt Solver
            </button>
            <button onClick={() => setTab("whiteboard")} className={`px-3 py-2 rounded-lg flex items-center gap-1.5 ${tab === "whiteboard" ? "bg-indigo-600 text-white" : "text-[var(--muted)]"}`}>
              <PenTool className="w-3.5 h-3.5" /> AI Whiteboard
            </button>
            <button onClick={() => setTab("audio")} className={`px-3 py-2 rounded-lg flex items-center gap-1.5 ${tab === "audio" ? "bg-indigo-600 text-white" : "text-[var(--muted)]"}`}>
              <Headphones className="w-3.5 h-3.5" /> Audio & Transcripts
            </button>
          </div>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        {tab === "doubt" && (
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card-surface p-5 space-y-4">
              <h2 className="font-bold">1. Upload Question / Handwriting / Equation Image</h2>
              <label className="block p-5 rounded-xl border-2 border-dashed border-[var(--border)] hover:border-indigo-500 text-center cursor-pointer">
                <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleImageUpload} className="hidden" />
                <div className="text-sm font-semibold text-indigo-400">{busy ? "Running Multimodal OCR..." : "Click to upload PNG or JPG image"}</div>
                <div className="text-xs text-[var(--muted)] mt-1">Unclear handwriting is flagged so you can review & correct before solving</div>
              </label>

              {ocrResult && (
                <div className="text-xs text-[var(--muted)]">
                  Detected: <strong>{ocrResult.content_type}</strong> • OCR Confidence: <strong>{ocrResult.confidence}</strong>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-[var(--muted)] mb-1">2. Review or Edit Extracted Problem</label>
                <textarea
                  rows={5}
                  value={editableText}
                  onChange={(e) => setEditableText(e.target.value)}
                  placeholder="OCR text appears here (or paste any math/code problem directly)..."
                  className="w-full p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
              </div>

              <div className="flex items-center justify-between">
                <label className="text-xs flex items-center gap-2">
                  <input type="checkbox" checked={saveAsNote} onChange={(e) => setSaveAsNote(e.target.checked)} />
                  Save solution to My Notes
                </label>
                <button disabled={busy} onClick={solveExtracted} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4" /> Solve Step-by-Step
                </button>
              </div>
            </div>

            <div className="card-surface p-5">
              <h2 className="font-bold mb-3">Step-by-Step Verified Solution</h2>
              <div className="p-4 rounded-xl bg-[var(--surface-2)] min-h-[280px] text-sm whitespace-pre-wrap leading-relaxed">
                {solution || "Upload an image or enter a problem on the left to view the step-by-step solution."}
              </div>
            </div>
          </div>
        )}

        {tab === "whiteboard" && (
          <div className="space-y-5">
            <form onSubmit={generateWhiteboard} className="card-surface p-5 flex flex-wrap gap-3">
              <input
                required
                value={wbTopic}
                onChange={(e) => setWbTopic(e.target.value)}
                placeholder="Topic to visualize (e.g., TCP 3-Way Handshake, Mitosis)"
                className="flex-1 min-w-[240px] px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              />
              <select value={wbType} onChange={(e) => setWbType(e.target.value)} className="px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
                <option value="flowchart">Flowchart</option>
                <option value="concept_map">Concept Map</option>
                <option value="sequence">Sequence Diagram</option>
                <option value="equation_steps">Equation Solving Steps</option>
              </select>
              <button disabled={busy} className="px-5 py-2.5 rounded-xl btn-primary text-sm font-semibold">
                {busy ? "Drawing..." : "Generate Visual Board"}
              </button>
            </form>

            {activeWb && (
              <div className="card-surface p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-bold text-lg">{activeWb.title}</h2>
                  <span className="text-xs px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-400">{activeWb.diagram_type}</span>
                </div>
                <pre className="p-4 rounded-xl bg-slate-950 text-slate-100 text-xs font-mono overflow-x-auto whitespace-pre-wrap">
                  {activeWb.mermaid_code}
                </pre>
                {activeWb.annotations_json?.[0]?.steps && (
                  <div className="grid sm:grid-cols-2 gap-4 text-xs">
                    <div className="p-3 rounded-xl bg-[var(--surface-2)]">
                      <div className="font-bold mb-1">Key Steps</div>
                      <ul className="list-disc pl-4 space-y-1">
                        {activeWb.annotations_json[0].steps.map((s: string, i: number) => <li key={i}>{s}</li>)}
                      </ul>
                    </div>
                    <div className="p-3 rounded-xl bg-[var(--surface-2)]">
                      <div className="font-bold mb-1">Equations / Formulas</div>
                      <ul className="list-disc pl-4 space-y-1">
                        {(activeWb.annotations_json[0].equations || []).map((eq: string, i: number) => <li key={i}>{eq}</li>)}
                      </ul>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {tab === "audio" && (
          <div className="grid lg:grid-cols-2 gap-6">
            <form onSubmit={processTranscript} className="card-surface p-5 space-y-4">
              <h2 className="font-bold">Lecture Audio / Video Transcript Processor</h2>
              <textarea
                rows={8}
                required
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                placeholder="Paste a lecture transcript or subtitle text to generate an audio summary + practice quiz..."
                className="w-full p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              />
              <button disabled={busy} className="w-full py-2.5 rounded-xl btn-primary text-sm font-semibold">
                {busy ? "Processing Transcript..." : "Summarize & Build Quiz"}
              </button>
            </form>
            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-bold">Audio Summary & Quiz</h2>
                {transcriptRes?.summary && (
                  <button
                    onClick={() => window.speechSynthesis?.speak(new SpeechSynthesisUtterance(transcriptRes.summary))}
                    className="px-3 py-1.5 rounded-xl btn-secondary text-xs flex items-center gap-1"
                  >
                    <Volume2 className="w-3.5 h-3.5" /> Play Audio
                  </button>
                )}
              </div>
              {transcriptRes ? (
                <div className="space-y-3 text-sm">
                  <p className="p-3 rounded-xl bg-[var(--surface-2)]">{transcriptRes.summary}</p>
                  <ul className="list-disc pl-5 text-xs space-y-1 text-[var(--muted)]">
                    {(transcriptRes.key_takeaways || []).map((k: string, i: number) => <li key={i}>{k}</li>)}
                  </ul>
                </div>
              ) : (
                <p className="text-xs text-[var(--muted)]">Paste a transcript on the left to listen to summaries and generate questions.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
