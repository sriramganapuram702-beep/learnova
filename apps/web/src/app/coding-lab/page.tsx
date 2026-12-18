"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import Editor from "@monaco-editor/react";
import {
  Check,
  CheckCircle2,
  Code2,
  Cpu,
  Maximize2,
  Play,
  Plus,
  RotateCcw,
  Save,
  Search,
  Send,
  Sparkles,
  Terminal,
  Wand2,
  X,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch, loadLocalDraft, saveLocalDraft } from "@/lib/api";

const MONACO_LANG: Record<string, string> = {
  python: "python",
  c: "c",
  cpp: "cpp",
  java: "java",
};

function CodingLabInner() {
  const { user, theme } = useAuth();
  const search = useSearchParams();
  const [languages, setLanguages] = useState<any[]>([]);
  const [problems, setProblems] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [savedPrograms, setSavedPrograms] = useState<any[]>([]);
  const [submissions, setSubmissions] = useState<any[]>([]);
  const [stats, setStats] = useState<any | null>(null);

  const [selectedLang, setSelectedLang] = useState("python");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [difficultyFilter, setDifficultyFilter] = useState("All");
  const [activeProblem, setActiveProblem] = useState<any | null>(null);
  const [publicTests, setPublicTests] = useState<any[]>([]);

  const [code, setCode] = useState("");
  const [tabs, setTabs] = useState<{ id: string; name: string; language: string; code: string }[]>([
    { id: "tab-1", name: "main", language: "python", code: "" },
  ]);
  const [activeTabId, setActiveTabId] = useState("tab-1");
  const editorRef = useRef<any>(null);
  const [stdin, setStdin] = useState("");
  const [customTests, setCustomTests] = useState<{ input_data: string; expected_output: string }[]>([]);
  const [leftTab, setLeftTab] = useState<"problems" | "saved" | "history">("problems");
  const [bottomTab, setBottomTab] = useState<"output" | "tests">("output");

  const [runResult, setRunResult] = useState<any | null>(null);
  const [submitResult, setSubmitResult] = useState<any | null>(null);
  const [running, setRunning] = useState(false);
  const [saveTitle, setSaveTitle] = useState("");
  const [err, setErr] = useState("");
  const [fullscreen, setFullscreen] = useState(false);
  const [startSolveTs, setStartSolveTs] = useState(Date.now());

  // AI Coding Assistant
  const [aiBusy, setAiBusy] = useState(false);
  const [aiOutput, setAiOutput] = useState<any | null>(null);
  const [convertTarget, setConvertTarget] = useState("cpp");

  async function loadInitial() {
    const [lRes, pRes, svRes, stRes] = await Promise.all([
      apiFetch<{ languages: any[] }>("/api/v1/coding/languages"),
      apiFetch<{ problems: any[]; categories: string[] }>("/api/v1/coding/problems"),
      apiFetch<{ saved_programs: any[]; recent_submissions: any[] }>("/api/v1/coding/saved"),
      apiFetch("/api/v1/coding/stats"),
    ]);
    setLanguages(lRes.languages || []);
    setProblems(pRes.problems || []);
    setCategories(pRes.categories || []);
    setSavedPrograms(svRes.saved_programs || []);
    setSubmissions(svRes.recent_submissions || []);
    setStats(stRes);

    const paramId = search.get("problem");
    const initialProb = paramId ? pRes.problems?.find((p) => p.id === paramId) : pRes.problems?.[0];
    if (initialProb) {
      selectProblem(initialProb.id, lRes.languages || []);
    } else if (lRes.languages?.length) {
      setCode(lRes.languages[0].starter_template);
    }
  }

  useEffect(() => {
    loadInitial().catch((e) => setErr((e as Error).message));
  }, []);

  async function selectProblem(problemId: string, langsList = languages) {
    const res = await apiFetch<{ problem: any; public_tests: any[] }>(`/api/v1/coding/problems/${problemId}`);
    setActiveProblem(res.problem);
    setPublicTests(res.public_tests || []);
    setStdin(res.problem.sample_input || "");
    setStartSolveTs(Date.now());
    setSubmitResult(null);

    const draft = user ? loadLocalDraft<string>(user.id, `code:${problemId}:${selectedLang}`) : null;
    if (draft) {
      setCode(draft);
    } else {
      const starter = res.problem.starter_code?.[selectedLang] || langsList.find((l) => l.slug === selectedLang)?.starter_template || "";
      setCode(starter);
    }
  }

  function handleLanguageChange(nextLang: string) {
    setSelectedLang(nextLang);
    const draft = user && activeProblem ? loadLocalDraft<string>(user.id, `code:${activeProblem.id}:${nextLang}`) : null;
    if (draft) {
      setCode(draft);
    } else if (activeProblem?.starter_code?.[nextLang]) {
      setCode(activeProblem.starter_code[nextLang]);
    } else {
      const tmpl = languages.find((l) => l.slug === nextLang)?.starter_template || "";
      setCode(tmpl);
    }
  }

  function handleCodeChange(val: string | undefined) {
    const next = val ?? "";
    setCode(next);
    if (user && activeProblem) {
      saveLocalDraft(user.id, `code:${activeProblem.id}:${selectedLang}`, next);
    }
  }

  function handleReset() {
    const starter =
      activeProblem?.starter_code?.[selectedLang] ||
      languages.find((l) => l.slug === selectedLang)?.starter_template ||
      "";
    setCode(starter);
  }

  async function handleRunCode() {
    setRunning(true);
    setErr("");
    setBottomTab("output");
    try {
      const res = await apiFetch("/api/v1/coding/run", {
        method: "POST",
        body: JSON.stringify({
          language: selectedLang,
          source_code: code,
          stdin,
          problem_id: activeProblem?.id || null,
        }),
      });
      setRunResult(res);
      const [svRes, stRes] = await Promise.all([
        apiFetch<{ saved_programs: any[]; recent_submissions: any[] }>("/api/v1/coding/saved"),
        apiFetch("/api/v1/coding/stats"),
      ]);
      setSubmissions(svRes.recent_submissions || []);
      setStats(stRes);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setRunning(false);
    }
  }

  async function handleSubmitProblem() {
    if (!activeProblem) return;
    setRunning(true);
    setErr("");
    setBottomTab("tests");
    try {
      const solvingSec = Math.round((Date.now() - startSolveTs) / 1000);
      const res = await apiFetch(`/api/v1/coding/problems/${activeProblem.id}/submit`, {
        method: "POST",
        body: JSON.stringify({
          language: selectedLang,
          source_code: code,
          custom_tests: customTests,
          solving_seconds: solvingSec,
        }),
      });
      setSubmitResult(res);
      const [pRes, svRes, stRes] = await Promise.all([
        apiFetch<{ problems: any[] }>("/api/v1/coding/problems"),
        apiFetch<{ saved_programs: any[]; recent_submissions: any[] }>("/api/v1/coding/saved"),
        apiFetch("/api/v1/coding/stats"),
      ]);
      setProblems(pRes.problems || []);
      setSubmissions(svRes.recent_submissions || []);
      setStats(stRes);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setRunning(false);
    }
  }

  async function handleSaveProgram() {
    const title = saveTitle.trim() || activeProblem?.title || `Program (${selectedLang})`;
    await apiFetch("/api/v1/coding/saved", {
      method: "POST",
      body: JSON.stringify({
        title,
        language: selectedLang,
        source_code: code,
        custom_stdin: stdin,
        problem_id: activeProblem?.id || null,
      }),
    });
    setSaveTitle("");
    const svRes = await apiFetch<{ saved_programs: any[] }>("/api/v1/coding/saved");
    setSavedPrograms(svRes.saved_programs || []);
  }

  async function askCodingAI(action: string) {
    setAiBusy(true);
    setErr("");
    try {
      const errText = [runResult?.compile_output, runResult?.stderr].filter(Boolean).join("\n");
      const res = await apiFetch<{ assistant: any }>("/api/v1/coding/assistant", {
        method: "POST",
        body: JSON.stringify({
          action,
          language: selectedLang,
          source_code: code,
          target_language: action === "convert" ? convertTarget : null,
          error_output: errText,
          problem_statement: activeProblem?.statement || "",
        }),
      });
      setAiOutput({ action, ...res.assistant });
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setAiBusy(false);
    }
  }

  const filteredProblems = problems.filter((p) => {
    const catOk = categoryFilter === "All" || p.category === categoryFilter;
    const diffOk = difficultyFilter === "All" || p.difficulty === difficultyFilter;
    return catOk && diffOk;
  });

  return (
    <AppShell>
      <div className={`space-y-4 ${fullscreen ? "fixed inset-0 z-50 bg-[var(--bg)] p-4 overflow-y-auto" : ""}`}>
        {/* Top Header + Stats + Actions */}
        <div className="card-surface p-3 sm:p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-indigo-600/20 text-indigo-400 flex items-center justify-center">
              <Code2 className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-lg">Learnova Coding Lab & Sandbox Compiler</h1>
              {stats && (
                <p className="text-xs text-[var(--muted)]">
                  Solved: <strong>{stats.problems_solved}</strong> • Runs: <strong>{stats.total_runs}</strong> • Accuracy: <strong>{stats.accuracy_pct}%</strong>
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedLang}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs font-semibold"
            >
              {languages.map((l) => (
                <option key={l.slug} value={l.slug}>{l.name}</option>
              ))}
            </select>
            <button disabled={running} onClick={handleRunCode} className="px-3.5 py-2 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1.5">
              <Play className="w-3.5 h-3.5 text-emerald-400" /> {running ? "Executing..." : "Run Code"}
            </button>
            {activeProblem && (
              <button disabled={running} onClick={handleSubmitProblem} className="px-3.5 py-2 rounded-xl btn-primary text-xs font-semibold flex items-center gap-1.5">
                <Send className="w-3.5 h-3.5" /> Submit Tests
              </button>
            )}
            <button onClick={handleReset} className="p-2 rounded-xl btn-secondary" title="Reset starter code">
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => {
                if (editorRef.current?.getAction("editor.action.formatDocument")) {
                  editorRef.current.getAction("editor.action.formatDocument").run();
                } else {
                  setCode((prev) => prev.split("\n").map((l) => l.replace(/\s+$/, "")).join("\n"));
                }
              }}
              className="p-2 rounded-xl btn-secondary"
              title="Format Code"
            >
              <Wand2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => editorRef.current?.getAction("editor.action.startFindReplaceAction")?.run()}
              className="p-2 rounded-xl btn-secondary"
              title="Find & Replace"
            >
              <Search className="w-4 h-4" />
            </button>
            <button onClick={handleSaveProgram} className="p-2 rounded-xl btn-secondary" title="Save program">
              <Save className="w-4 h-4" />
            </button>
            <button onClick={() => setFullscreen(!fullscreen)} className="p-2 rounded-xl btn-secondary" title="Fullscreen">
              <Maximize2 className="w-4 h-4" />
            </button>
          </div>
        </div>

        {err && <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{err}</div>}

        <div className="grid lg:grid-cols-12 gap-4">
          {/* LEFT PANEL: Problems / Saved / History */}
          <div className="lg:col-span-4 card-surface p-4 flex flex-col gap-3 max-h-[780px] overflow-hidden">
            <div className="flex gap-1.5 bg-[var(--surface-2)] p-1 rounded-xl text-xs">
              {(["problems", "saved", "history"] as const).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setLeftTab(tab)}
                  className={`flex-1 py-1.5 rounded-lg font-semibold capitalize ${
                    leftTab === tab ? "bg-indigo-600 text-white" : "text-[var(--muted)]"
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>

            {leftTab === "problems" && (
              <>
                <div className="grid grid-cols-2 gap-2">
                  <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                    <option value="All">All Categories</option>
                    {categories.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <select value={difficultyFilter} onChange={(e) => setDifficultyFilter(e.target.value)} className="px-2.5 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                    <option value="All">All Difficulties</option>
                    {["Beginner", "Easy", "Medium", "Hard", "Advanced"].map((d) => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>

                <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                  {filteredProblems.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => selectProblem(p.id)}
                      className={`p-3 rounded-xl border cursor-pointer text-xs transition ${
                        activeProblem?.id === p.id ? "border-indigo-500 bg-indigo-500/10" : "border-[var(--border)] bg-[var(--surface-2)]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 font-semibold">
                        <span className="truncate">{p.title}</span>
                        {p.solved && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />}
                      </div>
                      <div className="text-[11px] text-[var(--muted)] mt-1">{p.category} • {p.difficulty}</div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {leftTab === "saved" && (
              <div className="flex-1 overflow-y-auto space-y-2">
                {savedPrograms.map((sp) => (
                  <div
                    key={sp.id}
                    onClick={() => {
                      setSelectedLang(sp.language_slug);
                      setCode(sp.source_code);
                      setStdin(sp.custom_stdin || "");
                    }}
                    className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] cursor-pointer text-xs"
                  >
                    <div className="font-semibold">{sp.title}</div>
                    <div className="text-[var(--muted)] mt-0.5 uppercase">{sp.language_slug}</div>
                  </div>
                ))}
              </div>
            )}

            {leftTab === "history" && (
              <div className="flex-1 overflow-y-auto space-y-2">
                {submissions.map((sub) => (
                  <div key={sub.id} className="p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                    <div className="flex justify-between font-semibold">
                      <span>{sub.problem_title || "Scratchpad Run"}</span>
                      <span className={sub.status === "Accepted" ? "text-emerald-400" : "text-amber-400"}>{sub.status}</span>
                    </div>
                    <div className="text-[var(--muted)] mt-0.5">
                      {sub.language_slug} • {sub.execution_time_ms ?? "-"} ms
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* RIGHT AREA: Problem Statement + Monaco Editor + Bottom Panel + AI Assistant */}
          <div className="lg:col-span-8 space-y-4">
            {activeProblem && (
              <div className="card-surface p-4 text-xs sm:text-sm space-y-2 max-h-56 overflow-y-auto">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-bold text-base">{activeProblem.title}</h2>
                  <span className="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 text-xs font-semibold">
                    {activeProblem.category} • {activeProblem.difficulty}
                  </span>
                </div>
                <p className="text-[var(--muted)]">{activeProblem.statement}</p>
                <div className="grid sm:grid-cols-2 gap-3 pt-1 text-xs">
                  <div className="p-2.5 rounded-xl bg-[var(--surface-2)]">
                    <div className="font-semibold">Sample Input</div>
                    <pre className="font-mono mt-1 whitespace-pre-wrap">{activeProblem.sample_input}</pre>
                  </div>
                  <div className="p-2.5 rounded-xl bg-[var(--surface-2)]">
                    <div className="font-semibold">Sample Output</div>
                    <pre className="font-mono mt-1 whitespace-pre-wrap">{activeProblem.sample_output}</pre>
                  </div>
                </div>
                <div className="text-[11px] text-[var(--muted)]">
                  Constraints: {activeProblem.constraints} • Expected: {activeProblem.expected_complexity}
                </div>
              </div>
            )}

            {/* Monaco Editor with Multiple Tabs */}
            <div className="card-surface overflow-hidden">
              <div className="flex items-center gap-1 px-2 py-1.5 bg-[var(--surface-2)] border-b border-[var(--border)] overflow-x-auto text-xs">
                {tabs.map((t) => (
                  <div
                    key={t.id}
                    onClick={() => {
                      setTabs((prev) => prev.map((x) => (x.id === activeTabId ? { ...x, code, language: selectedLang } : x)));
                      setActiveTabId(t.id);
                      setCode(t.code);
                      setSelectedLang(t.language);
                    }}
                    className={`flex items-center gap-1.5 px-3 py-1 rounded-lg cursor-pointer ${
                      activeTabId === t.id ? "bg-indigo-600 text-white font-semibold" : "text-[var(--muted)] hover:text-[var(--fg)]"
                    }`}
                  >
                    <span>{t.name}.{t.language === "cpp" ? "cpp" : t.language === "python" ? "py" : t.language}</span>
                    {tabs.length > 1 && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          const nextTabs = tabs.filter((x) => x.id !== t.id);
                          setTabs(nextTabs);
                          if (activeTabId === t.id && nextTabs[0]) {
                            setActiveTabId(nextTabs[0].id);
                            setCode(nextTabs[0].code);
                            setSelectedLang(nextTabs[0].language);
                          }
                        }}
                        className="opacity-75 hover:opacity-100"
                        aria-label="Close tab"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => {
                    const savedTabs = tabs.map((x) => (x.id === activeTabId ? { ...x, code, language: selectedLang } : x));
                    const newId = `tab-${Date.now()}`;
                    const tmpl = languages.find((l) => l.slug === selectedLang)?.starter_template || "";
                    setTabs([...savedTabs, { id: newId, name: `scratch${savedTabs.length + 1}`, language: selectedLang, code: tmpl }]);
                    setActiveTabId(newId);
                    setCode(tmpl);
                  }}
                  className="px-2 py-1 rounded-lg hover:bg-[var(--surface)] text-[var(--muted)] flex items-center gap-1"
                  title="New tab"
                >
                  <Plus className="w-3.5 h-3.5" /> Tab
                </button>
              </div>
              <Editor
                height="340px"
                language={MONACO_LANG[selectedLang] || "python"}
                theme={theme === "dark" ? "vs-dark" : "light"}
                value={code}
                onChange={handleCodeChange}
                onMount={(editor) => {
                  editorRef.current = editor;
                }}
                options={{
                  minimap: { enabled: false },
                  fontSize: 14,
                  automaticLayout: true,
                  tabSize: 4,
                  wordWrap: "on",
                }}
              />
            </div>

            {/* AI Coding Assistant Toolbar */}
            <div className="card-surface p-3 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold text-indigo-400 flex items-center gap-1 mr-1">
                  <Sparkles className="w-3.5 h-3.5" /> AI Tutor:
                </span>
                {[
                  ["explain", "Explain Code"],
                  ["debug", "Debug Code"],
                  ["optimise", "Optimise Code"],
                  ["find_errors", "Find Errors"],
                  ["generate_tests", "Generate Tests"],
                  ["complexity", "Complexity"],
                  ["hint", "Hint"],
                ].map(([act, lbl]) => (
                  <button
                    key={act}
                    disabled={aiBusy}
                    onClick={() => askCodingAI(act)}
                    className="px-2.5 py-1.5 rounded-lg btn-secondary text-xs font-medium"
                  >
                    {lbl}
                  </button>
                ))}
                <div className="flex items-center gap-1">
                  <select value={convertTarget} onChange={(e) => setConvertTarget(e.target.value)} className="px-2 py-1 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] text-xs">
                    <option value="python">→ Python</option>
                    <option value="c">→ C</option>
                    <option value="cpp">→ C++</option>
                    <option value="java">→ Java</option>
                  </select>
                  <button disabled={aiBusy} onClick={() => askCodingAI("convert")} className="px-2.5 py-1.5 rounded-lg btn-secondary text-xs font-medium">
                    Convert
                  </button>
                </div>
              </div>

              {aiOutput && (
                <div className="p-3.5 rounded-xl bg-[var(--surface-2)] border border-indigo-500/30 text-xs space-y-2">
                  <div className="font-bold text-indigo-400 uppercase">AI {aiOutput.action.replace("_", " ")}</div>
                  <p className="whitespace-pre-wrap leading-relaxed">{aiOutput.explanation}</p>
                  {(aiOutput.time_complexity || aiOutput.space_complexity) && (
                    <div className="text-[var(--muted)]">
                      Time: <strong>{aiOutput.time_complexity}</strong> • Space: <strong>{aiOutput.space_complexity}</strong>
                    </div>
                  )}
                  {aiOutput.suggested_code && (
                    <div className="space-y-2 pt-2">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">Suggested Code (Review before accepting)</span>
                        <button
                          onClick={() => {
                            if (aiOutput.suggested_language && MONACO_LANG[aiOutput.suggested_language]) {
                              setSelectedLang(aiOutput.suggested_language);
                            }
                            setCode(aiOutput.suggested_code);
                          }}
                          className="px-3 py-1 rounded-lg btn-primary text-xs font-semibold flex items-center gap-1"
                        >
                          <Check className="w-3.5 h-3.5" /> Accept Suggested Code
                        </button>
                      </div>
                      <pre className="p-3 rounded-xl bg-slate-950 text-slate-100 font-mono overflow-x-auto">{aiOutput.suggested_code}</pre>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Bottom Panel: Stdin / Output / Test Cases */}
            <div className="card-surface p-4 space-y-3">
              <div className="flex items-center justify-between border-b border-[var(--border)] pb-2">
                <div className="flex gap-2 text-xs font-semibold">
                  <button onClick={() => setBottomTab("output")} className={`px-3 py-1.5 rounded-lg ${bottomTab === "output" ? "bg-indigo-600 text-white" : "btn-secondary"}`}>
                    <Terminal className="w-3.5 h-3.5 inline mr-1" /> Input & Output
                  </button>
                  <button onClick={() => setBottomTab("tests")} className={`px-3 py-1.5 rounded-lg ${bottomTab === "tests" ? "bg-indigo-600 text-white" : "btn-secondary"}`}>
                    <Cpu className="w-3.5 h-3.5 inline mr-1" /> Test Cases
                  </button>
                </div>
                {runResult && bottomTab === "output" && (
                  <div className="text-xs flex items-center gap-3">
                    <span className={runResult.is_success ? "text-emerald-400 font-semibold" : "text-red-400 font-semibold"}>
                      {runResult.status}
                    </span>
                    <span className="text-[var(--muted)]">{runResult.execution_time_ms ?? "-"} ms</span>
                    <span className="text-[var(--muted)]">{runResult.memory_kb ? `${Math.round(runResult.memory_kb / 1024)} MB` : ""}</span>
                  </div>
                )}
              </div>

              {bottomTab === "output" ? (
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Standard Input (stdin)</label>
                    <textarea
                      rows={5}
                      value={stdin}
                      onChange={(e) => setStdin(e.target.value)}
                      placeholder="Enter custom multiline stdin..."
                      className="w-full p-3 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] font-mono text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-[var(--muted)] mb-1">Execution Output / Errors</label>
                    <pre className="p-3 rounded-xl bg-slate-950 text-slate-100 border border-slate-800 font-mono text-xs h-[126px] overflow-auto whitespace-pre-wrap">
                      {runResult
                        ? [
                            runResult.compile_output ? `[Compile Error]\n${runResult.compile_output}` : "",
                            runResult.stderr ? `[Runtime Error]\n${runResult.stderr}` : "",
                            runResult.stdout || (runResult.is_success ? "(Program finished with empty stdout)" : ""),
                          ]
                            .filter(Boolean)
                            .join("\n\n")
                        : "Click 'Run Code' to execute in the isolated sandbox."}
                    </pre>
                  </div>
                </div>
              ) : (
                <div className="space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">Public & Custom Test Cases</span>
                    <button
                      onClick={() => setCustomTests((prev) => [...prev, { input_data: "", expected_output: "" }])}
                      className="px-2.5 py-1 rounded-lg btn-secondary flex items-center gap-1"
                    >
                      <Plus className="w-3.5 h-3.5" /> Add Custom Test
                    </button>
                  </div>
                  {customTests.map((ct, idx) => (
                    <div key={idx} className="grid grid-cols-2 gap-2">
                      <textarea
                        rows={2}
                        value={ct.input_data}
                        onChange={(e) => setCustomTests((p) => p.map((x, i) => (i === idx ? { ...x, input_data: e.target.value } : x)))}
                        placeholder="Custom stdin"
                        className="p-2 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] font-mono"
                      />
                      <textarea
                        rows={2}
                        value={ct.expected_output}
                        onChange={(e) => setCustomTests((p) => p.map((x, i) => (i === idx ? { ...x, expected_output: e.target.value } : x)))}
                        placeholder="Expected stdout"
                        className="p-2 rounded-lg bg-[var(--surface-2)] border border-[var(--border)] font-mono"
                      />
                    </div>
                  ))}
                  {submitResult && (
                    <div className="space-y-2 pt-2">
                      <div className="font-bold text-sm">
                        Result: <span className={submitResult.status === "Accepted" ? "text-emerald-400" : "text-red-400"}>{submitResult.status}</span>{" "}
                        ({submitResult.passed_tests}/{submitResult.total_tests} passed)
                      </div>
                      {submitResult.results.map((r: any) => (
                        <div key={r.test_number} className={`p-2.5 rounded-xl border ${r.passed ? "border-emerald-500/30 bg-emerald-500/5" : "border-red-500/30 bg-red-500/5"}`}>
                          <div className="flex items-center justify-between font-semibold">
                            <span className="flex items-center gap-1.5">
                              {r.passed ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> : <XCircle className="w-3.5 h-3.5 text-red-400" />}
                              Test #{r.test_number} {r.is_hidden ? "(Hidden)" : ""} — {r.status}
                            </span>
                            <span>{r.execution_time_ms ?? "-"} ms</span>
                          </div>
                          {!r.passed && !r.is_hidden && (
                            <div className="mt-1 text-[var(--muted)] font-mono">
                              Expected: {r.expected_output} | Got: {r.actual_output || r.compile_output || r.stderr}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default function CodingLabPage() {
  return (
    <Suspense fallback={<div className="min-h-screen flex items-center justify-center">Loading Coding Lab...</div>}>
      <CodingLabInner />
    </Suspense>
  );
}
