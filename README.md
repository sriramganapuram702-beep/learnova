# 🎓 Learnova — AI-Powered Learning, Teaching & Coding Platform

[![Live 24/7 App](https://img.shields.io/badge/LIVE%2024%2F7%20APP-LEARNOVA--GAMMA--LIVID.VERCEL.APP-10b981?style=for-the-badge&logo=vercel&logoColor=white)](https://learnova-gamma-livid.vercel.app)
[![Next.js](https://img.shields.io/badge/NEXT.JS-16-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TYPESCRIPT-5-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/TAILWIND-4-38BDF8?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![FastAPI](https://img.shields.io/badge/FASTAPI-PYTHON%203.13-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/NEON%20POSTGRES-PGVECTOR-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://neon.tech/)

> 🌐 **Live 24/7 Website:** https://learnova-gamma-livid.vercel.app  
> **Tagline:** *Upload Anything. Learn Everything. Prepare Smarter.*  
> Learnova is deployed 24/7 on Vercel's global platform with real-time Gmail SMTP email verification, Neon PostgreSQL + `pgvector` semantic RAG search, Private Vercel Blob document storage, and isolated 4-language code execution delivered across phone, tablet, and desktop!

---

## ✨ Features

- 🤖 **AI Personal Tutor (Document-Grounded RAG):**
  - Conversational AI tutor over REST & WebSockets with separate subject chats, conversation history, voice input, and audio playback controls.
  - Strict grounding toggle (**My Documents Only**, **General Knowledge**, or **Both**) with inline document title & page number citations—never fabricating sources.
  - One-click conversion of any AI response into saved study notes, SM-2 flashcards, or practice quizzes.

- 📄 **Smart Document Management & Syllabus Mapping:**
  - Upload **PDF, DOCX, DOC, PPT, PPTX, TXT, PNG, JPG, and JPEG** files with magic-byte validation, SHA-256 duplicate detection, versioning, and private Vercel Blob storage.
  - Automatic text/table extraction, multimodal Gemini Vision OCR for scanned PDFs and handwritten pages, 768-dim `pgvector` HNSW indexing, bookmarks, highlights, and annotations.
  - Intelligent syllabus extraction and evidence-backed coverage percentages—explicitly flagging uncovered topics.

- 💻 **Complete 4-Language Coding Lab & Sandbox Compiler:**
  - Real isolated compilation & execution in **Python 3 (3.13)**, **C (GCC 14.1)**, **C++ (GCC 14.1)**, and **Java (JDK 17)** via Judge0 sandbox containers—never simulated.
  - Monaco code editor with dark/light themes, custom multiline `stdin`, public + hidden + custom test cases, execution time & memory telemetry, and 26+ problems across 24 categories.
  - Non-destructive **AI Coding Assistant** (Explain, Debug, Optimise, Find Errors, Generate Tests, Convert Language, Complexity, Hints) with side-by-side suggested code approval.

- 📝 **AI Notes, Question Generator & Previous Paper Intelligence:**
  - Generate editable notes in **13 structured formats** (Short, Detailed, Exam-Oriented, Formula Sheets, Comparison Tables, Flowcharts, Concept Maps, Last-Minute Revision, etc.) with **PDF export**.
  - Generate quizzes across **11 question formats** with answer validation, review flagging, and automatic SM-2 flashcard creation from missed answers.
  - Analyze multi-year previous question papers for topic frequency charts, repeated themes, numerical vs. theory classification, and revision priority lists.

- ⏱️ **Mock Exam Simulator, SM-2 Flashcards & Smart Study Planner:**
  - Fullscreen timed Mock Examinations with configurable negative marking, question palette, mark-for-review, auto-save, resume, and AI rubric grading.
  - Spaced-repetition flashcards (**SM-2 algorithm**) with Easy/Medium/Difficult scheduling, bookmarks, and retention statistics.
  - AI Study Timetable generator with exam countdowns and progress-preserving smart rescheduling for missed tasks.

- 🧠 **Adaptive Learning Engine, Doubt Studio & Whiteboard:**
  - Multi-attempt topic mastery tracking, readiness confidence scores, Recharts performance trends, and downloadable analytics reports.
  - **Image & Handwriting Doubt Solver** (OCR review before step-by-step solving), **Interactive AI Whiteboard** (Mermaid flowcharts & concept maps), and **Audio/Transcript Quiz Studio**.

- 👨‍🏫 **Teacher Dashboard, Admin Control Center & Community:**
  - Role-based dashboards for **Students**, **Teachers** (courses, student enrollments, script reviews, rubric overrides, class weak-topic insights), and **Admins** (user/role/plan management, moderation reports, AI token/compiler/storage metrics, audit logs).
  - Subject-based study groups, discussion threads, shared notes, likes, bookmarks, and moderation reporting.

- 📱 **Progressive Web App (PWA) & Persistent Auth:**
  - Installable directly to Android/iOS Home Screens and desktop via Chrome/Safari (`manifest.webmanifest` + Service Worker).
  - `bcrypt` password hashing, Gmail SMTP OTP/link verification & password reset, and rotating HTTP-only refresh sessions kept signed in across reloads and app launches.

- 🌗 **Dark / Light Mode:**
  - Clean, accessible SaaS interface with persistent Light and Dark themes synced to your user profile.

---

## 🛠️ Tech Stack

- **Frontend:** Next.js 16 (App Router), React 19, TypeScript 5
- **Styling & UI:** Tailwind CSS 4, Lucide React
- **Code Editor:** Monaco Editor (`@monaco-editor/react`)
- **Charts:** Recharts
- **Backend API:** Python 3.13, FastAPI, Uvicorn (deployed via Vercel Services)
- **Database & Vector Search:** Neon PostgreSQL + `pgvector` (`vector(768)` HNSW cosine index)
- **AI & OCR:** Google Gemini (`gemini-3.5-flash-lite` & `gemini-embedding-001`, configurable provider)
- **File Storage:** Private Vercel Blob (`@vercel/blob` & Blob REST API v13)
- **Code Execution Sandbox:** Judge0 Isolated Sandbox (Python 3, C, C++, Java)
- **Email Delivery:** Gmail SMTP (`smtplib`) with Resend fallback
- **Hosting:** Vercel Global Platform (24/7 Uptime)

---

## 🚀 Live Access & Quick Start

### 🌐 Access Live (No Installation Needed)

Visit **https://learnova-gamma-livid.vercel.app** from any phone, tablet, or PC.

### 💻 Local Development

1. **Clone the repository:**
   ```bash
   git clone https://github.com/sriramganapuram702-beep/learnova.git
   cd learnova
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env.local
   # Fill in DATABASE_URL, GEMINI_API_KEY, SMTP_*, BLOB_READ_WRITE_TOKEN, AUTH_SECRET, JWT_SECRET
   ```

3. **Set up Backend (FastAPI + Database Migrations & Seed):**
   ```bash
   pip install -r apps/backend/requirements.txt
   python apps/backend/db/migrate.py
   python apps/backend/db/seed.py
   cd apps/backend && uvicorn main:app --reload --port 8000
   ```

4. **Set up Frontend (Next.js 16):**
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```

5. **Run Verification Tests & Production Build:**
   ```bash
   pytest apps/backend/tests/test_learnova.py -v
   cd apps/web && npx tsc --noEmit && npm run build
   ```
