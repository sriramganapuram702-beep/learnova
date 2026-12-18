"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Bot,
  CheckCircle2,
  ChevronDown,
  Code2,
  FileText,
  GraduationCap,
  Layers,
  Menu,
  ShieldCheck,
  Sparkles,
  Terminal,
  UploadCloud,
  X,
} from "lucide-react";

const DEMO_TABS = [
  {
    id: "tutor",
    label: "AI Personal Tutor",
    icon: Bot,
    title: "Document-Grounded RAG Explanations with Real Page Citations",
    desc: "Switch seamlessly between 'My Documents Only', 'General Knowledge', or 'Both'. Learnova cites exact uploaded pages and admits when material is missing.",
    snippet: `Student: Explain eigenvalues from my Linear Algebra notes.\n\nLearnova AI Tutor [Linear_Algebra_Ch4.pdf, p. 12]:\nAn eigenvalue λ satisfies Av = λv where v ≠ 0.\n• Step 1: Form det(A - λI) = 0 (characteristic polynomial)\n• Step 2: Solve for roots λ₁, λ₂\n• Step 3: Find null space (A - λI)v = 0 for eigenvectors.`,
  },
  {
    id: "docs",
    label: "Smart Documents",
    icon: FileText,
    title: "Upload PDFs, DOCX, PPTX, TXT & Handwritten Scans",
    desc: "Automatic text extraction, multimodal OCR for scanned notes, 768-dim pgvector semantic indexing, syllabus mapping, bookmarks, and annotations.",
    snippet: `Uploaded: Operating_Systems_Unit2.pdf (34 pages)\n✓ Magic-byte & safety validation passed\n✓ 34 pages segmented → 112 semantic chunks indexed in pgvector\n✓ Syllabus Coverage: 8/10 Unit-2 topics verified with evidence\n⚠ Missing material detected: Deadlock Banker's Algorithm`,
  },
  {
    id: "compiler",
    label: "4-Language Coding Lab",
    icon: Terminal,
    title: "Real Isolated Compilation & Execution (Python, C, C++, Java)",
    desc: "Write code in a Monaco IDE, pass custom multiline stdin, run hidden & custom test cases in isolated sandboxes, and get non-destructive AI diff hints.",
    snippet: `Language: C++ (GCC 14.1) | Problem: Kadane Maximum Subarray\nStdin: 9 \\n -2 1 -3 4 -1 2 1 -5 4\nStatus: Accepted (4/4 test cases passed) • Time: 14 ms • Mem: 3.1 MB\nStdout: 6`,
  },
  {
    id: "analytics",
    label: "Adaptive Analytics",
    icon: BarChart3,
    title: "Real Database Performance Tracking & Weak-Topic Detection",
    desc: "Learnova measures multi-attempt topic mastery, readiness confidence, quiz accuracy, coding streaks, and automatically schedules focused revision.",
    snippet: `Adaptive Readiness Report:\n• Regression Analysis: 88% accuracy (4 attempts) — Strong\n• Graph BFS/DFS: 74% accuracy (3 attempts) — Developing\n• Dynamic Programming: 38% accuracy (2 attempts) — Weak → Revision scheduled today`,
  },
];

const FAQS = [
  {
    q: "How does Learnova ensure AI answers don't hallucinate citations?",
    a: "When 'My Documents' mode is enabled, Learnova retrieves top semantic chunks from pgvector and instructs the model to cite only retrieved document titles and page numbers—or explicitly inform you when your uploaded files don't cover the question.",
  },
  {
    q: "Is code execution in the Coding Lab real or simulated?",
    a: "100% real. Programs in Python 3, C (GCC 14), C++ (GCC 14), and Java (JDK 17) are compiled and executed in isolated sandbox containers with strict CPU, memory, network, and timeout limits—never fabricated.",
  },
  {
    q: "Can teachers and institutions manage classes on Learnova?",
    a: "Yes. Teachers can create courses, enroll students, publish assessments, inspect written answers, override rubric scores, and spot commonly misunderstood topics across their class.",
  },
  {
    q: "Can I install Learnova on my phone or tablet?",
    a: "Yes! Learnova is a Progressive Web App (PWA). Tap 'Add to Home Screen' / 'Install App' in Chrome or Safari to use it like a native app with persistent sessions.",
  },
];

export default function LandingPage() {
  const [activeDemo, setActiveDemo] = useState("tutor");
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [legalModal, setLegalModal] = useState<"privacy" | "terms" | "contact" | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!legalModal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLegalModal(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [legalModal]);

  const demo = DEMO_TABS.find((t) => t.id === activeDemo) || DEMO_TABS[0];

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--fg)]">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--surface)]/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="md:hidden p-2 rounded-xl hover:bg-[var(--surface-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white font-bold flex items-center justify-center shrink-0">L</div>
            <div>
              <span className="font-bold text-lg tracking-tight">Learnova</span>
              <span className="hidden sm:inline ml-2 text-xs px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 font-medium">
                All-in-One AI Learning OS
              </span>
            </div>
          </div>
          <nav className="hidden md:flex items-center gap-6 text-sm text-[var(--muted)]">
            <a href="#features" className="hover:text-[var(--fg)]">Features</a>
            <a href="#demo" className="hover:text-[var(--fg)]">Live Demo</a>
            <a href="#languages" className="hover:text-[var(--fg)]">Coding Lab</a>
            <a href="#pricing" className="hover:text-[var(--fg)]">Pricing</a>
            <a href="#faq" className="hover:text-[var(--fg)]">FAQ</a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link href="/login" className="px-3.5 sm:px-4 py-2 rounded-xl text-sm font-medium btn-secondary">
              Login
            </Link>
            <Link href="/register" className="px-3.5 sm:px-4 py-2 rounded-xl text-sm font-semibold btn-primary flex items-center gap-1.5">
              Get Started <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
        {mobileMenuOpen && (
          <nav className="md:hidden border-t border-[var(--border)] bg-[var(--surface)] px-4 py-3 flex flex-col gap-2 text-sm">
            {[
              ["#features", "Features"],
              ["#demo", "Live Demo"],
              ["#languages", "Coding Lab"],
              ["#pricing", "Pricing"],
              ["#faq", "FAQ"],
            ].map(([href, label]) => (
              <a
                key={href}
                href={href}
                onClick={() => setMobileMenuOpen(false)}
                className="px-3 py-2 rounded-xl hover:bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--fg)]"
              >
                {label}
              </a>
            ))}
          </nav>
        )}
      </header>

      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16 pb-20 text-center">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/10 text-indigo-400 text-xs font-semibold mb-6">
          <Sparkles className="w-3.5 h-3.5" /> Your Complete Digital University Tutor, Exam Engine & Coding Lab
        </div>
        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight max-w-4xl mx-auto leading-tight">
          Upload Anything. Learn Everything.{" "}
          <span className="text-indigo-400">Prepare Smarter.</span>
        </h1>
        <p className="mt-6 text-lg text-[var(--muted)] max-w-2xl mx-auto leading-relaxed">
          Replace scattered study apps with one intelligent platform. Upload lecture PDFs, ask a cited AI tutor,
          generate notes & mock exams, analyze past papers, master spaced-repetition flashcards, and compile Python, C, C++, and Java live.
        </p>
        <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
          <Link href="/register" className="px-7 py-3.5 rounded-xl font-semibold text-base btn-primary flex items-center gap-2">
            Start Learning Free <ArrowRight className="w-4 h-4" />
          </Link>
          <Link href="/login" className="px-7 py-3.5 rounded-xl font-semibold text-base btn-secondary">
            Sign In to Workspace
          </Link>
        </div>
      </section>

      {/* Interactive Product Demo */}
      <section id="demo" className="max-w-6xl mx-auto px-4 sm:px-6 pb-20">
        <div className="card-surface p-4 sm:p-6">
          <div className="grid grid-cols-2 sm:flex sm:flex-wrap gap-2 pb-4 border-b border-[var(--border)]">
            {DEMO_TABS.map((tab) => {
              const Icon = tab.icon;
              const active = tab.id === activeDemo;
              return (
                <button
                  type="button"
                  key={tab.id}
                  onClick={() => setActiveDemo(tab.id)}
                  className={`flex items-center justify-center sm:justify-start gap-2 px-3 sm:px-4 py-2.5 rounded-xl text-xs sm:text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                    active ? "bg-indigo-600 text-white" : "bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--fg)]"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" /> <span className="truncate">{tab.label}</span>
                </button>
              );
            })}
          </div>
          <div className="grid md:grid-cols-2 gap-6 pt-6 items-center">
            <div>
              <h3 className="text-2xl font-bold">{demo.title}</h3>
              <p className="mt-3 text-[var(--muted)] leading-relaxed">{demo.desc}</p>
              <Link href="/register" className="inline-flex items-center gap-1.5 mt-5 text-sm font-semibold text-indigo-400 hover:underline">
                Try {demo.label} in your workspace <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
            <pre className="p-4 rounded-xl bg-slate-950 text-slate-100 border border-slate-800 text-xs sm:text-sm font-mono whitespace-pre-wrap leading-relaxed overflow-x-auto">
              {demo.snippet}
            </pre>
          </div>
        </div>
      </section>

      {/* Features Overview */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 pb-20">
        <div className="text-center mb-12">
          <h2 className="text-3xl font-bold">Everything You Need to Master Any Subject</h2>
          <p className="mt-2 text-[var(--muted)]">Built for school learners, university students, exam aspirants, programmers, and educators.</p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {[
            { icon: UploadCloud, title: "Smart RAG Documents & Syllabus Map", desc: "PDF, DOCX, PPTX, TXT & image OCR indexed with pgvector. Map notes to syllabus units with verified evidence." },
            { icon: Bot, title: "AI Tutor with Strict Citations", desc: "Toggle Document-Only, General Knowledge, or Both. Save replies straight into notes, flashcards, or quizzes." },
            { icon: BookOpen, title: "13-Format AI Notes & PDF Export", desc: "Short notes, formula sheets, comparison tables, flowcharts, exam cheat sheets—editable and exportable." },
            { icon: Layers, title: "SM-2 Flashcards & Mock Exams", desc: "Timed full-screen exam simulator with negative marking, auto-save, descriptive rubric grading & SM-2 spaced repetition." },
            { icon: Code2, title: "Real 4-Language Coding Lab", desc: "Monaco editor, custom stdin, hidden test cases, AI diff assistant & isolated sandbox compiler for Python, C, C++, Java." },
            { icon: GraduationCap, title: "Teacher & Admin Dashboards", desc: "Course management, student enrollments, submission rubric reviews, moderation, and platform telemetry." },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="card-surface card-interactive p-6">
                <div className="w-10 h-10 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-lg">{f.title}</h3>
                <p className="mt-2 text-sm text-[var(--muted)] leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works & Supported Languages */}
      <section id="languages" className="max-w-7xl mx-auto px-4 sm:px-6 pb-20 grid lg:grid-cols-2 gap-8">
        <div className="card-surface p-6 sm:p-8">
          <h3 className="text-2xl font-bold mb-6">How Learnova Works</h3>
          <div className="space-y-5">
            {[
              ["1. Upload Study Material or Code", "Drop lecture PDFs, syllabus files, previous year papers, or handwritten question photos."],
              ["2. Learn, Visualize & Practice", "Chat with the cited AI Tutor, generate structured notes, solve quizzes, or run code in 4 languages."],
              ["3. Measure & Improve Weaknesses", "Adaptive analytics tracks multi-quiz readiness confidence and reschedules revision automatically."],
            ].map(([title, body]) => (
              <div key={title} className="flex gap-3">
                <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold">{title}</div>
                  <p className="text-sm text-[var(--muted)] mt-0.5">{body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="card-surface p-6 sm:p-8">
          <h3 className="text-2xl font-bold mb-2">Supported Coding Languages</h3>
          <p className="text-sm text-[var(--muted)] mb-6">Compiled & executed inside isolated sandbox containers with custom stdin and test suites.</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              ["Python 3 (3.13)", "CPython runtime, tracebacks & DSA"],
              ["C (GCC 14.1)", "ISO C compilation & pointer debugging"],
              ["C++ (GCC 14.1)", "STL algorithms & competitive speed"],
              ["Java (JDK 17)", "Class compilation & OOP execution"],
            ].map(([lang, sub]) => (
              <div key={lang} className="p-4 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] flex flex-col justify-between">
                <div className="font-bold text-indigo-400">{lang}</div>
                <div className="text-xs text-[var(--muted)] mt-1">{sub}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Sample Testimonials */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-20">
        <div className="text-center mb-8">
          <h2 className="text-2xl font-bold">How Learners Use Learnova</h2>
          <p className="text-xs text-[var(--muted)] mt-1">Sample illustrative scenarios (until verified learner reviews are collected)</p>
        </div>
        <div className="grid md:grid-cols-3 gap-5">
          {[
            ["Sample Student — B.Tech CS", "Uploaded 6 OS & DBMS lecture decks, mapped the semester syllabus, and caught 3 uncovered exam topics two weeks early."],
            ["Sample Aspirant — Competitive Exams", "Uploaded 4 years of question papers to spot high-frequency numerical chapters and practiced timed mock tests with negative marking."],
            ["Sample Educator — Faculty", "Created a Data Structures course, enrolled 40 learners, reviewed descriptive exam scripts, and saw class weak spots immediately."],
          ].map(([who, quote]) => (
            <div key={who} className="card-surface p-6 text-sm">
              <p className="text-[var(--muted)] leading-relaxed">&ldquo;{quote}&rdquo;</p>
              <div className="mt-4 font-semibold text-indigo-400">{who}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="max-w-6xl mx-auto px-4 sm:px-6 pb-20">
        <div className="text-center mb-10">
          <h2 className="text-3xl font-bold">Transparent Freemium Plans</h2>
          <p className="text-sm text-[var(--muted)] mt-2">Clear usage limits tracked directly in your workspace. No simulated billing.</p>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              name: "Free Plan",
              price: "$0",
              features: ["Up to 15 indexed documents", "50 AI tutor/note calls per day", "40 compiler executions per day", "Quizzes, SM-2 Flashcards & Study Planner"],
            },
            {
              name: "Premium Plan",
              price: "Configurable",
              highlight: true,
              features: ["Up to 500 indexed documents", "1,000 AI calls per day", "500 compiler runs per day", "Full Paper Intelligence, Audio & Mock Exams"],
            },
            {
              name: "Institution / Admin",
              price: "Admin-Provisioned",
              features: ["Teacher courses & student enrollments", "Rubric overrides & class analytics", "Platform moderation & audit logs", "Custom limits & system health monitoring"],
            },
          ].map((p) => (
            <div
              key={p.name}
              className={`card-surface p-6 flex flex-col ${p.highlight ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""}`}
            >
              <div className="text-lg font-bold">{p.name}</div>
              <div className="text-3xl font-extrabold mt-2">{p.price}</div>
              <ul className="mt-5 space-y-2.5 text-sm text-[var(--muted)] flex-1">
                {p.features.map((feat) => (
                  <li key={feat} className="flex items-start gap-2">
                    <CheckCircle2 className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" /> {feat}
                  </li>
                ))}
              </ul>
              <Link href="/register" className={`mt-6 text-center py-2.5 rounded-xl text-sm font-semibold ${p.highlight ? "btn-primary" : "btn-secondary"}`}>
                Get Started
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="max-w-4xl mx-auto px-4 sm:px-6 pb-20">
        <h2 className="text-3xl font-bold text-center mb-8">Frequently Asked Questions</h2>
        <div className="space-y-3">
          {FAQS.map((item, idx) => (
            <div key={item.q} className="card-surface overflow-hidden">
              <button
                type="button"
                aria-expanded={openFaq === idx}
                onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                className="w-full px-5 py-4 flex items-center justify-between text-left font-semibold text-sm sm:text-base focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-indigo-500 rounded-2xl"
              >
                <span>{item.q}</span>
                <ChevronDown className={`w-4 h-4 shrink-0 ml-2 transition-transform ${openFaq === idx ? "rotate-180" : ""}`} />
              </button>
              {openFaq === idx && (
                <div className="px-5 pb-4 text-sm text-[var(--muted)] leading-relaxed">{item.a}</div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--border)] bg-[var(--surface)] py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-sm text-[var(--muted)]">
          <div className="flex items-start sm:items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5 sm:mt-0" />
            <span>© {new Date().getFullYear()} Learnova — Upload Anything. Learn Everything. Prepare Smarter.</span>
          </div>
          <div className="flex items-center gap-5">
            <button type="button" onClick={() => setLegalModal("privacy")} className="hover:text-[var(--fg)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded">Privacy Policy</button>
            <button type="button" onClick={() => setLegalModal("terms")} className="hover:text-[var(--fg)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded">Terms of Service</button>
            <button type="button" onClick={() => setLegalModal("contact")} className="hover:text-[var(--fg)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded">Contact</button>
          </div>
        </div>
      </footer>

      {legalModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="legal-modal-title"
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          onClick={() => setLegalModal(null)}
        >
          <div className="card-surface max-w-lg w-full p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between gap-3">
              <h3 id="legal-modal-title" className="text-xl font-bold capitalize">
                {legalModal === "privacy" ? "Privacy Policy" : legalModal === "terms" ? "Terms of Service" : "Contact Learnova"}
              </h3>
              <button
                type="button"
                onClick={() => setLegalModal(null)}
                aria-label="Close modal"
                className="p-1.5 rounded-lg hover:bg-[var(--surface-2)] text-[var(--muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="mt-3 text-sm text-[var(--muted)] leading-relaxed">
              {legalModal === "privacy" &&
                "Learnova strictly isolates each learner's uploaded study documents, private annotations, conversations, and assessment history. Uploaded files are stored privately and never shared publicly in the community."}
              {legalModal === "terms" &&
                "Learnova provides AI-assisted tutoring, document indexing, exam preparation, and sandboxed code execution for educational purposes. Users remain responsible for verifying academic submissions."}
              {legalModal === "contact" &&
                "Reach platform support at sriramganapuram702@gmail.com or open a moderation/support request from inside your Settings panel."}
            </p>
            <button type="button" onClick={() => setLegalModal(null)} className="mt-5 px-4 py-2 rounded-xl btn-primary text-sm font-semibold">
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
