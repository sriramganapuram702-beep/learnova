"use client";

import React, { useEffect, useState } from "react";
import {
  Bot,
  Copy,
  HelpCircle,
  Layers,
  Mic,
  NotebookPen,
  Plus,
  Send,
  Trash2,
  Volume2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { MarkdownView } from "@/components/MarkdownView";
import { apiFetch } from "@/lib/api";

export default function TutorPage() {
  const [conversations, setConversations] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<"documents" | "general" | "both">("both");
  const [level, setLevel] = useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [subjectId, setSubjectId] = useState("");
  const [sending, setSending] = useState(false);
  const [toast, setToast] = useState("");
  const [err, setErr] = useState("");
  const [speechRate, setSpeechRate] = useState(1.0);

  async function loadConversations() {
    const res = await apiFetch<{ conversations: any[] }>("/api/v1/tutor/conversations");
    setConversations(res.conversations || []);
    if (!activeId && res.conversations?.length) {
      setActiveId(res.conversations[0].id);
    }
  }

  useEffect(() => {
    loadConversations().catch((e) => setErr((e as Error).message));
    apiFetch<{ subjects: any[] }>("/api/v1/subjects").then((r) => setSubjects(r.subjects || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    apiFetch<{ conversation: any; messages: any[] }>(`/api/v1/tutor/conversations/${activeId}`)
      .then((res) => {
        setMessages(res.messages || []);
        setMode(res.conversation.mode || "both");
        setLevel(res.conversation.explanation_level || "intermediate");
      })
      .catch(() => {});
  }, [activeId]);

  async function createNewChat() {
    const res = await apiFetch<{ conversation: any }>("/api/v1/tutor/conversations", {
      method: "POST",
      body: JSON.stringify({
        title: "New Study Chat",
        subject_id: subjectId || null,
        mode,
        explanation_level: level,
      }),
    });
    await loadConversations();
    setActiveId(res.conversation.id);
  }

  async function deleteChat(id: string) {
    await apiFetch(`/api/v1/tutor/conversations/${id}`, { method: "DELETE" });
    if (activeId === id) setActiveId(null);
    await loadConversations();
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setErr("");
    setSending(true);
    try {
      let convId = activeId;
      if (!convId) {
        const created = await apiFetch<{ conversation: any }>("/api/v1/tutor/conversations", {
          method: "POST",
          body: JSON.stringify({ title: question.slice(0, 50), subject_id: subjectId || null, mode, explanation_level: level }),
        });
        convId = created.conversation.id;
        setActiveId(convId);
        await loadConversations();
      }
      const userPrompt = question;
      setQuestion("");
      setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: "user", content: userPrompt }]);

      const res = await apiFetch<{ message: any }>(`/api/v1/tutor/conversations/${convId}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: userPrompt, mode, explanation_level: level }),
      });
      setMessages((prev) => [...prev, res.message]);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setSending(false);
    }
  }

  async function convertMessage(messageId: string, target: "note" | "flashcards" | "quiz") {
    try {
      const res = await apiFetch<any>("/api/v1/tutor/convert", {
        method: "POST",
        body: JSON.stringify({ message_id: messageId, target }),
      });
      setToast(`Saved as ${target}!`);
      setTimeout(() => setToast(""), 3000);
      return res;
    } catch (e2) {
      setErr((e2 as Error).message);
    }
  }

  function startVoiceInput() {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setErr("Voice input is not supported in this browser.");
      return;
    }
    const recognition = new SR();
    recognition.lang = "en-US";
    recognition.onresult = (ev: any) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || "";
      setQuestion((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    recognition.start();
  }

  function speakText(text: string) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.rate = speechRate;
    window.speechSynthesis.speak(utt);
  }

  return (
    <AppShell>
      <div className="grid lg:grid-cols-12 gap-5 h-[calc(100vh-8rem)]">
        {/* Conversations Sidebar */}
        <div className="lg:col-span-3 card-surface p-4 flex flex-col gap-3 overflow-hidden">
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-sm">Study Chats</h2>
            <button onClick={createNewChat} className="px-2.5 py-1.5 rounded-xl btn-primary text-xs flex items-center gap-1">
              <Plus className="w-3.5 h-3.5" /> New
            </button>
          </div>
          <select
            value={subjectId}
            onChange={(e) => setSubjectId(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs"
          >
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <div className="flex-1 overflow-y-auto space-y-1.5">
            {conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => setActiveId(c.id)}
                className={`p-2.5 rounded-xl cursor-pointer flex items-center justify-between gap-2 text-xs ${
                  activeId === c.id ? "bg-indigo-600 text-white" : "bg-[var(--surface-2)] hover:bg-[var(--surface-2)]/80"
                }`}
              >
                <span className="truncate font-medium">{c.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteChat(c.id);
                  }}
                  className="opacity-70 hover:opacity-100"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Chat Area */}
        <div className="lg:col-span-9 card-surface flex flex-col overflow-hidden">
          <div className="p-3 sm:p-4 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 font-bold">
              <Bot className="w-5 h-5 text-indigo-400" /> AI Personal Tutor
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <div className="flex rounded-xl bg-[var(--surface-2)] p-1 border border-[var(--border)]">
                {(
                  [
                    ["documents", "My Documents"],
                    ["general", "General Knowledge"],
                    ["both", "Both"],
                  ] as const
                ).map(([val, lbl]) => (
                  <button
                    key={val}
                    onClick={() => setMode(val)}
                    className={`px-2.5 py-1 rounded-lg font-medium ${
                      mode === val ? "bg-indigo-600 text-white" : "text-[var(--muted)]"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
              <select
                value={level}
                onChange={(e) => setLevel(e.target.value as any)}
                className="px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
              <select
                value={speechRate}
                onChange={(e) => setSpeechRate(Number(e.target.value))}
                className="px-2 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)]"
                title="Audio speed"
              >
                <option value={0.85}>0.85x Audio</option>
                <option value={1.0}>1.0x Audio</option>
                <option value={1.25}>1.25x Audio</option>
                <option value={1.5}>1.5x Audio</option>
              </select>
            </div>
          </div>

          {err && <div className="mx-4 mt-3 p-2.5 rounded-xl bg-red-500/10 text-red-400 text-xs">{err}</div>}
          {toast && <div className="mx-4 mt-3 p-2.5 rounded-xl bg-emerald-500/10 text-emerald-400 text-xs">{toast}</div>}

          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="text-center py-12 text-sm text-[var(--muted)]">
                Ask any academic question, paste a math formula, or ask about your uploaded PDFs.
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
                  <div
                    className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      m.role === "user"
                        ? "bg-indigo-600 text-white whitespace-pre-wrap"
                        : "bg-[var(--surface-2)] border border-[var(--border)]"
                    }`}
                  >
                    {m.role === "user" ? m.content : <MarkdownView content={m.content} />}
                    {m.citations && m.citations.length > 0 && (
                      <div className="mt-3 pt-2 border-t border-[var(--border)] flex flex-wrap gap-1.5">
                        {m.citations.map((cit: any, idx: number) => (
                          <span key={idx} className="text-[11px] px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300">
                            📄 {cit.document_title} (p.{cit.page_number})
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  {m.role === "assistant" && (
                    <div className="flex flex-wrap gap-2 mt-1.5 text-xs text-[var(--muted)]">
                      <button onClick={() => navigator.clipboard.writeText(m.content)} className="hover:text-[var(--fg)] flex items-center gap-1">
                        <Copy className="w-3 h-3" /> Copy
                      </button>
                      <button onClick={() => speakText(m.content)} className="hover:text-[var(--fg)] flex items-center gap-1">
                        <Volume2 className="w-3 h-3" /> Listen
                      </button>
                      <button onClick={() => convertMessage(m.id, "note")} className="hover:text-indigo-400 flex items-center gap-1">
                        <NotebookPen className="w-3 h-3" /> Save Note
                      </button>
                      <button onClick={() => convertMessage(m.id, "flashcards")} className="hover:text-indigo-400 flex items-center gap-1">
                        <Layers className="w-3 h-3" /> Flashcards
                      </button>
                      <button onClick={() => convertMessage(m.id, "quiz")} className="hover:text-indigo-400 flex items-center gap-1">
                        <HelpCircle className="w-3 h-3" /> Quiz
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleAsk} className="p-3 sm:p-4 border-t border-[var(--border)] flex items-center gap-2">
            <button type="button" onClick={startVoiceInput} className="p-2.5 rounded-xl btn-secondary" title="Voice input">
              <Mic className="w-4 h-4" />
            </button>
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={`Ask in '${mode}' mode at ${level} level...`}
              className="flex-1 px-4 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm focus:outline-none focus:border-indigo-500"
            />
            <button disabled={sending} className="px-4 py-2.5 rounded-xl btn-primary text-sm font-semibold flex items-center gap-1.5">
              <Send className="w-4 h-4" /> {sending ? "Thinking..." : "Send"}
            </button>
          </form>
        </div>
      </div>
    </AppShell>
  );
}
