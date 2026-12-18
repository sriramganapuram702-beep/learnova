import io
import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_text
from services.document_service import search_user_chunks
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/notes", tags=["AI Notes Generator"])

NOTE_FORMATS = {
    "short_notes": "Concise bullet-point revision notes capturing core ideas.",
    "detailed_notes": "Comprehensive, structured lecture-style study notes with examples.",
    "chapter_wise": "Chapter-by-chapter structured breakdown with subheadings.",
    "unit_wise": "Unit-wise organized summary covering every major objective.",
    "exam_oriented": "High-yield exam-focused notes highlighting expected definitions, derivations, and pitfalls.",
    "definitions": "Glossary of key terms and formal academic definitions.",
    "formula_sheets": "Organized formula sheet explaining every formula and each symbol.",
    "advantages_disadvantages": "Structured Advantages vs. Disadvantages / Pros & Cons breakdown.",
    "comparison_tables": "Markdown comparison tables contrasting key concepts, algorithms, or methods.",
    "flowcharts": "Step-by-step process notes paired with Mermaid flowchart syntax.",
    "concept_maps": "Hierarchical concept map with Mermaid mindmap/graph syntax and connections.",
    "last_minute_revision": "Ultra-condensed last-minute cheat sheet for rapid recall.",
    "summary_sheet": "One-page executive summary sheet.",
}


class GenerateNoteRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=500)
    subject_id: str | None = None
    unit_name: str | None = ""
    chapter_name: str | None = ""
    note_format: str = Field(default="detailed_notes")
    difficulty: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced)$")
    length_mode: str = Field(default="medium", pattern="^(short|medium|long)$")
    language: str = Field(default="English", max_length=64)
    document_ids: list[str] | None = None


class UpdateNoteRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content_markdown: str | None = None


@router.get("")
def list_notes(subject_id: str | None = None, user: dict[str, Any] = Depends(get_current_user)):
    filters = ["n.user_id = %s", "n.deleted_at IS NULL"]
    params: list[Any] = [user["id"]]
    if subject_id:
        filters.append("n.subject_id = %s")
        params.append(subject_id)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT n.*, s.name AS subject_name
                FROM generated_notes n
                LEFT JOIN subjects s ON s.id = n.subject_id
                WHERE {' AND '.join(filters)}
                ORDER BY n.updated_at DESC
                """,
                params,
            )
            notes = cur.fetchall()
    for n in notes:
        n["id"] = str(n["id"])
        if n["subject_id"]:
            n["subject_id"] = str(n["subject_id"])
    return {"notes": notes, "formats": list(NOTE_FORMATS.keys())}


@router.post("/generate")
def generate_note(payload: GenerateNoteRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    fmt = payload.note_format if payload.note_format in NOTE_FORMATS else "detailed_notes"
    format_desc = NOTE_FORMATS[fmt]

    hits = []
    if payload.subject_id or payload.document_ids:
        hits = search_user_chunks(user["id"], payload.topic, subject_id=payload.subject_id, document_ids=payload.document_ids, top_k=6)

    context = ""
    source_ids = list({h["document_id"] for h in hits})
    if hits:
        context = "\n\nREFERENCE STUDY MATERIAL:\n" + "\n".join(
            f"[{h['document_title']} p.{h['page_number']}]: {h['content']}" for h in hits
        )

    prompt = (
        f"Generate study notes in '{payload.language}' for topic: {payload.topic}\n"
        f"Unit: {payload.unit_name or 'N/A'} | Chapter: {payload.chapter_name or 'N/A'}\n"
        f"Format: {fmt} ({format_desc})\n"
        f"Explanation difficulty: {payload.difficulty} | Target length: {payload.length_mode}\n"
        "Use clean Markdown headings, bullet lists, tables where applicable, and clear LaTeX/formulas.\n"
        "If reference study material is provided, anchor the notes in it and cite [Doc, p. X]."
        f"{context}"
    )

    res = generate_text(
        prompt=prompt,
        system_instruction="You are Learnova's AI Academic Notes Author. Produce accurate, clean, high-utility study notes.",
        user_id=user["id"],
        feature="notes_generator",
        max_tokens=4096,
    )

    title = f"{payload.topic[:100]} ({fmt.replace('_', ' ').title()})"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO generated_notes
                    (user_id, subject_id, unit_name, chapter_name, title, note_format, difficulty, length_mode, language, content_markdown, source_document_ids)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                RETURNING *
                """,
                (
                    user["id"],
                    payload.subject_id or None,
                    sanitize_text(payload.unit_name or ""),
                    sanitize_text(payload.chapter_name or ""),
                    sanitize_text(title),
                    fmt,
                    payload.difficulty,
                    payload.length_mode,
                    sanitize_text(payload.language),
                    res["text"],
                    json.dumps(source_ids),
                ),
            )
            note = cur.fetchone()
        conn.commit()
    award_xp_and_check_achievements(user["id"], 15, "notes")
    note["id"] = str(note["id"])
    return {"note": note}


@router.patch("/{note_id}")
def update_note(note_id: str, payload: UpdateNoteRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE generated_notes
                SET title = COALESCE(%s, title),
                    content_markdown = COALESCE(%s, content_markdown),
                    updated_at = NOW()
                WHERE id = %s AND user_id = %s AND deleted_at IS NULL
                RETURNING *
                """,
                (sanitize_text(payload.title) if payload.title else None, payload.content_markdown, note_id, user["id"]),
            )
            note = cur.fetchone()
            if not note:
                raise HTTPException(status_code=404, detail="Note not found.")
        conn.commit()
    note["id"] = str(note["id"])
    return {"note": note}


@router.get("/{note_id}/export-pdf")
def export_note_pdf(note_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT title, content_markdown FROM generated_notes WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (note_id, user["id"]))
            note = cur.fetchone()
            if not note:
                raise HTTPException(status_code=404, detail="Note not found.")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, title=note["title"])
    styles = getSampleStyleSheet()
    story = [Paragraph(note["title"], styles["Title"]), Spacer(1, 12)]
    for line in (note["content_markdown"] or "").splitlines():
        clean = line.strip().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if not clean:
            story.append(Spacer(1, 6))
        elif clean.startswith("# "):
            story.append(Paragraph(clean[2:], styles["Heading1"]))
        elif clean.startswith("## "):
            story.append(Paragraph(clean[3:], styles["Heading2"]))
        elif clean.startswith("### "):
            story.append(Paragraph(clean[4:], styles["Heading3"]))
        else:
            story.append(Paragraph(clean, styles["BodyText"]))
    doc.build(story)
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="learnova-note-{note_id[:8]}.pdf"'},
    )


@router.delete("/{note_id}")
def delete_note(note_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE generated_notes SET deleted_at = NOW() WHERE id = %s AND user_id = %s RETURNING id", (note_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Note not found.")
        conn.commit()
    return {"message": "Note deleted."}
