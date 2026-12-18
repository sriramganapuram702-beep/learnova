from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from core.config import get_settings
from core.database import close_pool, get_db
from routers import adaptive, admin, assessments, auth, coding, community, documents, doubt_whiteboard, flashcards, notes, notifications, planner, subjects, teacher, tutor


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_pool()


app = FastAPI(
    title="Learnova API",
    description="Upload Anything. Learn Everything. Prepare Smarter. — Full-stack AI Learning, Teaching & Coding Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
allowed_origins = [settings.APP_URL, "http://localhost:3000", "http://127.0.0.1:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health")
def health_check():
    db_ok = False
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "learnova-backend",
        "database": "connected" if db_ok else "unavailable",
        "ai_configured": bool(settings.GEMINI_API_KEY or settings.OPENAI_API_KEY or settings.AI_GATEWAY_API_KEY),
        "compiler_provider": settings.COMPILER_PROVIDER,
        "blob_configured": bool(settings.BLOB_READ_WRITE_TOKEN),
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error. Please try again."})


app.include_router(auth.router)
app.include_router(subjects.router)
app.include_router(documents.router)
app.include_router(tutor.router)
app.include_router(notes.router)
app.include_router(assessments.router)
app.include_router(flashcards.router)
app.include_router(planner.router)
app.include_router(adaptive.router)
app.include_router(coding.router)
app.include_router(doubt_whiteboard.router)
app.include_router(community.router)
app.include_router(teacher.router)
app.include_router(admin.router)
app.include_router(notifications.router)
