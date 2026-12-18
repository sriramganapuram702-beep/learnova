# Learnova

**Upload Anything. Learn Everything. Prepare Smarter.**

Learnova is a full-stack AI-powered learning, teaching, examination preparation, and coding practice platform built with **Next.js 16 (React + TypeScript + Tailwind CSS)**, **Python FastAPI**, **Neon PostgreSQL + `pgvector`**, **Vercel Blob**, **Google Gemini (configurable AI provider)**, and **Judge0 isolated code execution**.

## Architecture

- **`apps/web`** — Next.js 16 App Router frontend, Tailwind CSS UI, Recharts analytics, Monaco IDE, PWA (`manifest.webmanifest` + Service Worker), and Vercel Blob client upload token endpoint.
- **`apps/backend`** — Python 3.13 FastAPI REST + WebSocket API (`main:app`) organized into `core/`, `db/`, `services/`, and `routers/`.
- **`vercel.json`** — Vercel Services configuration deploying both `frontend` and `backend` atomically behind one URL (`/api/v1/*` → FastAPI, `/*` → Next.js).

## Key Features

- **Authentication & RBAC**: Student, Teacher, and Admin roles; `bcrypt` password hashing; HTTP-only JWT + refresh-token rotation; real SMTP email verification & password resets; session revocation; account deletion.
- **Smart Document Management & RAG**: Magic-byte validated uploads (`.pdf`, `.docx`, `.doc`, `.ppt`, `.pptx`, `.txt`, `.png`, `.jpg`, `.jpeg`) stored in private Vercel Blob, text/table extraction + Gemini Vision OCR, 768-dim `pgvector` HNSW semantic search, bookmarks, annotations, versioning, duplicate detection, and evidence-backed syllabus mapping.
- **AI Personal Tutor**: Multi-chat history, WebSocket + REST endpoints, strict grounding toggles (*My Documents*, *General Knowledge*, *Both*), source citations with page numbers, voice input/audio playback, and 1-click conversion to Notes, Flashcards, or Quizzes.
- **Notes, Questions, Paper Intelligence & Mock Exams**: 13 note formats with PDF export; 11 question formats with answer validation & review flags; multi-year previous paper trend analysis; timed full-screen Mock Exam Simulator with negative marking, auto-save, resume, and rubric grading.
- **Coding Lab (Python 3, C, C++, Java)**: Monaco IDE, custom multiline `stdin`, isolated Judge0 sandbox compilation & execution, custom + hidden test suites, 26+ problems across 24 categories, and non-destructive AI diff Coding Assistant.
- **SM-2 Flashcards, Study Planner, Adaptive Engine & Studio**: Spaced-repetition scheduling, smart missed-task rescheduling, multi-attempt mastery confidence, Image Doubt OCR Solver, Interactive AI Whiteboard, Audio Transcript Processor, Community, Teacher & Admin Dashboards.

## Environment Variables

Copy `.env.example` to `.env.local` and configure:
- `DATABASE_URL` / `DATABASE_URL_UNPOOLED` (PostgreSQL with `pgvector`)
- `AUTH_SECRET`, `JWT_SECRET`
- `GEMINI_API_KEY` (or `OPENAI_API_KEY` / `AI_GATEWAY_API_KEY`)
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` (or `RESEND_API_KEY`)
- `BLOB_READ_WRITE_TOKEN`
- `JUDGE0_API_URL`, `JUDGE0_API_KEY` (optional for CE)

## Local Development

```bash
# 1. Backend
pip install -r apps/backend/requirements.txt
python apps/backend/db/migrate.py
python apps/backend/db/seed.py
cd apps/backend && uvicorn main:app --reload --port 8000

# 2. Frontend
cd apps/web
npm install
npm run dev
```

## Testing

```bash
pytest apps/backend/tests/test_learnova.py -v
cd apps/web && npx tsc --noEmit && npm run build
```

## Deployment (Vercel Production)

```bash
vercel link
vercel env pull .env.local --yes
vercel --prod
```
