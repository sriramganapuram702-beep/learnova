import json
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import analyze_multimodal, check_ai_quota, generate_json, generate_text

router = APIRouter(prefix="/api/v1/studio", tags=["Doubt Solver, Whiteboard & Audio"])


class SolveTextDoubtRequest(BaseModel):
    extracted_text: str = Field(min_length=2, max_length=8000)
    subject_id: str | None = None
    explanation_level: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced)$")
    save_as_note: bool = False


class GenerateWhiteboardRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=500)
    diagram_type: str = Field(default="flowchart", pattern="^(flowchart|concept_map|sequence|equation_steps|timeline)$")
    subject_id: str | None = None


class SaveWhiteboardRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    diagram_type: str = "flowchart"
    mermaid_code: str
    annotations_json: list[dict[str, Any]] = Field(default_factory=list)
    subject_id: str | None = None


class TranscriptProcessRequest(BaseModel):
    title: str = Field(default="Audio/Video Study Transcript", max_length=255)
    transcript_text: str = Field(min_length=20, max_length=30000)
    subject_id: str | None = None
    generate_quiz: bool = True


@router.post("/doubt/extract-image")
async def extract_doubt_image(
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
):
    check_ai_quota(user["id"], user["plan_tier"])
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB limit.")
    mime = file.content_type or "image/png"
    if mime not in {"image/png", "image/jpeg", "image/jpg", "image/webp"}:
        raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, or WEBP images are supported.")

    res = generate_json_or_ocr(content, mime, user["id"])
    return res


def generate_json_or_ocr(content: bytes, mime: str, user_id: str) -> dict[str, Any]:
    ocr = analyze_multimodal(
        prompt=(
            "Carefully extract text, equations, code, or diagram labels from this student-uploaded image. "
            "If handwriting or symbols are uncertain, mark them with `[unclear: best guess]`. "
            "Return strict JSON: `{\"extracted_text\": string, \"content_type\": \"equation\"|\"handwriting\"|\"diagram\"|\"code\"|\"textbook\", "
            "\"confidence\": \"high\"|\"medium\"|\"low\", \"uncertain_parts\": [string]}`."
        ),
        file_bytes=content,
        mime_type=mime,
        user_id=user_id,
        feature="doubt_ocr",
        json_mode=True,
    )
    try:
        parsed = json.loads(ocr["text"])
    except Exception:
        parsed = {"extracted_text": ocr["text"], "content_type": "textbook", "confidence": "medium", "uncertain_parts": []}
    return parsed


@router.post("/doubt/solve")
def solve_doubt(payload: SolveTextDoubtRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    res = generate_text(
        prompt=(
            f"Solve and explain this problem/question step-by-step at a '{payload.explanation_level}' level.\n"
            "Show all intermediate calculations, explain every formula symbol, and state final verified answer clearly.\n\n"
            f"PROBLEM:\n{payload.extracted_text}"
        ),
        system_instruction="You are Learnova's Doubt Solver. Verify every arithmetic and algebraic step carefully.",
        user_id=user["id"],
        feature="doubt_solve",
    )
    note_id = None
    if payload.save_as_note:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO generated_notes (user_id, subject_id, title, note_format, content_markdown)
                    VALUES (%s, %s, %s, 'detailed_notes', %s) RETURNING id
                    """,
                    (user["id"], payload.subject_id or None, f"Doubt Solution: {payload.extracted_text[:60]}", res["text"]),
                )
                note_id = str(cur.fetchone()["id"])
            conn.commit()
    return {"solution_markdown": res["text"], "model": res["model"], "saved_note_id": note_id}


@router.get("/whiteboards")
def list_whiteboards(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM whiteboards WHERE user_id = %s ORDER BY updated_at DESC", (user["id"],))
            rows = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
    return {"whiteboards": rows}


@router.post("/whiteboards/generate")
def generate_whiteboard(payload: GenerateWhiteboardRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    data = generate_json(
        prompt=(
            f"Create an educational {payload.diagram_type} visualization for '{payload.topic}'.\n"
            "Return strict JSON: `{\"title\": string, \"mermaid_code\": string (valid Mermaid.js flowchart TD / sequenceDiagram / mindmap syntax without markdown fences), "
            "\"key_steps\": [string], \"equations\": [string]}`.\n"
            "Always quote Mermaid node labels containing spaces or parentheses like `A[\"Step (1)\"]`."
        ),
        user_id=user["id"],
        feature="whiteboard_gen",
    )["data"]

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO whiteboards (user_id, subject_id, title, diagram_type, mermaid_code, annotations_json)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb) RETURNING *
                """,
                (
                    user["id"],
                    payload.subject_id or None,
                    sanitize_text(data.get("title", payload.topic)),
                    payload.diagram_type,
                    data.get("mermaid_code", "flowchart TD\n  A[\"Topic\"] --> B[\"Concept\"]"),
                    json.dumps([{"steps": data.get("key_steps", []), "equations": data.get("equations", [])}]),
                ),
            )
            wb = cur.fetchone()
        conn.commit()
    wb["id"] = str(wb["id"])
    return {"whiteboard": wb, "details": data}


@router.post("/whiteboards/save")
def save_whiteboard(payload: SaveWhiteboardRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO whiteboards (user_id, subject_id, title, diagram_type, mermaid_code, annotations_json)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb) RETURNING *
                """,
                (user["id"], payload.subject_id or None, sanitize_text(payload.title), payload.diagram_type, payload.mermaid_code, json.dumps(payload.annotations_json)),
            )
            wb = cur.fetchone()
        conn.commit()
    wb["id"] = str(wb["id"])
    return {"whiteboard": wb}


@router.post("/transcript/process")
def process_transcript(payload: TranscriptProcessRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    data = generate_json(
        prompt=(
            f"Process this educational audio/video transcript titled '{payload.title}'.\n"
            "Return JSON: `{\"summary\": string, \"key_takeaways\": [string], "
            "\"quiz_questions\": [{\"prompt\": string, \"options\": [4 strings], \"correct_answer\": string, \"explanation\": string}]}`.\n\n"
            f"TRANSCRIPT:\n{payload.transcript_text[:20000]}"
        ),
        user_id=user["id"],
        feature="transcript_process",
    )["data"]
    return {"result": data}
