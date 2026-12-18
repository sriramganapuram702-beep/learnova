import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json
from services.document_service import search_user_chunks

router = APIRouter(prefix="/api/v1/subjects", tags=["Subjects & Syllabus"])


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default="", max_length=2000)
    color: str = Field(default="#6366f1", max_length=32)
    exam_date: str | None = None
    target_hours: float = Field(default=20.0, ge=1, le=500)


class UnitCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = ""


class ChapterCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = ""


class TopicCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    unit_id: str | None = None
    chapter_id: str | None = None
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")


class SyllabusMapRequest(BaseModel):
    syllabus_document_id: str | None = None
    raw_syllabus_text: str | None = None


class MappingOverrideRequest(BaseModel):
    topic_id: str
    document_id: str | None = None
    is_covered: bool
    page_number: int | None = None
    matched_excerpt: str | None = None


@router.get("")
def list_subjects(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.*,
                    (SELECT COUNT(*) FROM documents d WHERE d.subject_id = s.id AND d.deleted_at IS NULL) AS document_count,
                    (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS total_topics,
                    (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id AND t.is_covered = TRUE) AS covered_topics
                FROM subjects s
                WHERE s.user_id = %s AND s.deleted_at IS NULL
                ORDER BY s.created_at DESC
                """,
                (user["id"],),
            )
            rows = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
        total = int(r["total_topics"] or 0)
        cov = int(r["covered_topics"] or 0)
        r["coverage_pct"] = round((cov / total) * 100, 1) if total > 0 else 0.0
    return {"subjects": rows}


@router.post("")
def create_subject(payload: SubjectCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO subjects (user_id, name, code, description, color, exam_date, target_hours)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    user["id"],
                    sanitize_text(payload.name),
                    sanitize_text(payload.code) if payload.code else None,
                    sanitize_text(payload.description or ""),
                    payload.color,
                    payload.exam_date or None,
                    payload.target_hours,
                ),
            )
            subj = cur.fetchone()
        conn.commit()
    subj["id"] = str(subj["id"])
    return {"subject": subj}


@router.get("/{subject_id}")
def get_subject_detail(subject_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM subjects WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (subject_id, user["id"]))
            subj = cur.fetchone()
            if not subj:
                raise HTTPException(status_code=404, detail="Subject not found.")
            cur.execute("SELECT * FROM units WHERE subject_id = %s ORDER BY order_index, created_at", (subject_id,))
            units = cur.fetchall()
            cur.execute(
                """
                SELECT t.*, COALESCE(json_agg(
                    json_build_object('id', m.id, 'document_id', m.document_id, 'page_number', m.page_number,
                                      'relevance_score', m.relevance_score, 'matched_excerpt', m.matched_excerpt,
                                      'is_manual_override', m.is_manual_override)
                ) FILTER (WHERE m.id IS NOT NULL), '[]') AS mappings
                FROM topics t
                LEFT JOIN syllabus_mappings m ON m.topic_id = t.id
                WHERE t.subject_id = %s
                GROUP BY t.id
                ORDER BY t.created_at
                """,
                (subject_id,),
            )
            topics = cur.fetchall()
    subj["id"] = str(subj["id"])
    for u in units:
        u["id"] = str(u["id"])
    for t in topics:
        t["id"] = str(t["id"])
    total = len(topics)
    covered = sum(1 for t in topics if t["is_covered"])
    return {
        "subject": subj,
        "units": units,
        "topics": topics,
        "coverage_pct": round((covered / total) * 100, 1) if total > 0 else 0.0,
        "missing_topics": [t for t in topics if not t["is_covered"]],
    }


@router.delete("/{subject_id}")
def delete_subject(subject_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE subjects SET deleted_at = NOW() WHERE id = %s AND user_id = %s RETURNING id", (subject_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")
        conn.commit()
    return {"message": "Subject deleted."}


@router.post("/{subject_id}/units")
def add_unit(subject_id: str, payload: UnitCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM subjects WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (subject_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")
            cur.execute(
                "INSERT INTO units (subject_id, title, description) VALUES (%s, %s, %s) RETURNING *",
                (subject_id, sanitize_text(payload.title), sanitize_text(payload.description or "")),
            )
            unit = cur.fetchone()
        conn.commit()
    unit["id"] = str(unit["id"])
    return {"unit": unit}


@router.post("/{subject_id}/topics")
def add_topic(subject_id: str, payload: TopicCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM subjects WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (subject_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")
            cur.execute(
                """
                INSERT INTO topics (subject_id, unit_id, chapter_id, title, priority)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (subject_id, payload.unit_id, payload.chapter_id, sanitize_text(payload.title), payload.priority),
            )
            topic = cur.fetchone()
        conn.commit()
    topic["id"] = str(topic["id"])
    return {"topic": topic}


@router.post("/{subject_id}/syllabus/map")
def intelligent_syllabus_mapping(subject_id: str, payload: SyllabusMapRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM subjects WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (subject_id, user["id"]))
            subj = cur.fetchone()
            if not subj:
                raise HTTPException(status_code=404, detail="Subject not found.")

            syllabus_text = (payload.raw_syllabus_text or "").strip()
            if payload.syllabus_document_id:
                cur.execute(
                    """
                    SELECT p.content FROM document_pages p
                    JOIN documents d ON d.id = p.document_id
                    WHERE d.id = %s AND d.user_id = %s AND d.deleted_at IS NULL
                    ORDER BY p.page_number
                    """,
                    (payload.syllabus_document_id, user["id"]),
                )
                pages = cur.fetchall()
                if not pages:
                    raise HTTPException(status_code=404, detail="Syllabus document not found or empty.")
                syllabus_text = "\n".join(p["content"] for p in pages)

    if not syllabus_text:
        raise HTTPException(status_code=400, detail="Provide either a syllabus document ID or syllabus text.")

    extracted = generate_json(
        prompt=(
            f"Extract the syllabus structure for subject '{subj['name']}'. "
            "Return JSON with key `units`: a list of objects `{title, topics: [string]}`.\n\n"
            f"SYLLABUS:\n{syllabus_text[:18000]}"
        ),
        system_instruction="You are an academic curriculum parser. Only extract units and topics present in the syllabus.",
        user_id=user["id"],
        feature="syllabus_extract",
    )["data"]

    units_data = extracted.get("units", [])
    mapped_results: list[dict[str, Any]] = []

    with get_db() as conn:
        with conn.cursor() as cur:
            for idx, u_item in enumerate(units_data):
                u_title = sanitize_text(str(u_item.get("title", f"Unit {idx + 1}"))[:250])
                cur.execute("SELECT id FROM units WHERE subject_id = %s AND title = %s", (subject_id, u_title))
                u_row = cur.fetchone()
                if not u_row:
                    cur.execute(
                        "INSERT INTO units (subject_id, title, order_index) VALUES (%s, %s, %s) RETURNING id",
                        (subject_id, u_title, idx),
                    )
                    u_row = cur.fetchone()
                unit_id = u_row["id"]

                for t_name in u_item.get("topics", []):
                    t_title = sanitize_text(str(t_name)[:250])
                    if not t_title:
                        continue
                    cur.execute("SELECT id FROM topics WHERE subject_id = %s AND title = %s", (subject_id, t_title))
                    t_row = cur.fetchone()
                    if not t_row:
                        cur.execute(
                            "INSERT INTO topics (subject_id, unit_id, title) VALUES (%s, %s, %s) RETURNING id",
                            (subject_id, unit_id, t_title),
                        )
                        t_row = cur.fetchone()
                    topic_id = str(t_row["id"])

                    # Semantic search for REAL supporting evidence in user's non-syllabus study docs
                    hits = search_user_chunks(user["id"], f"{u_title} {t_title}", subject_id=subject_id, top_k=3)
                    # Filter out the syllabus document itself when checking study material coverage!
                    evidence = [
                        h for h in hits
                        if h["document_id"] != payload.syllabus_document_id and h["similarity"] >= 0.42
                    ]
                    is_covered = len(evidence) > 0
                    cur.execute("DELETE FROM syllabus_mappings WHERE topic_id = %s AND is_manual_override = FALSE", (topic_id,))
                    for ev in evidence:
                        cur.execute(
                            """
                            INSERT INTO syllabus_mappings (subject_id, topic_id, document_id, page_number, relevance_score, matched_excerpt, is_manual_override)
                            VALUES (%s, %s, %s, %s, %s, %s, FALSE)
                            """,
                            (subject_id, topic_id, ev["document_id"], ev["page_number"], ev["similarity"], ev["content"][:400]),
                        )
                    cur.execute(
                        "UPDATE topics SET is_covered = %s, evidence_count = %s WHERE id = %s",
                        (is_covered, len(evidence), topic_id),
                    )
                    mapped_results.append(
                        {
                            "topic_id": topic_id,
                            "unit": u_title,
                            "topic": t_title,
                            "is_covered": is_covered,
                            "evidence_count": len(evidence),
                            "evidence": evidence,
                        }
                    )
        conn.commit()

    total = len(mapped_results)
    covered = sum(1 for r in mapped_results if r["is_covered"])
    return {
        "total_topics": total,
        "covered_topics": covered,
        "coverage_pct": round((covered / total) * 100, 1) if total > 0 else 0.0,
        "mappings": mapped_results,
    }


@router.post("/{subject_id}/syllabus/override")
def override_syllabus_mapping(subject_id: str, payload: MappingOverrideRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM subjects WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (subject_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")
            cur.execute(
                "UPDATE topics SET is_covered = %s, evidence_count = CASE WHEN %s THEN GREATEST(evidence_count, 1) ELSE 0 END WHERE id = %s AND subject_id = %s",
                (payload.is_covered, payload.is_covered, payload.topic_id, subject_id),
            )
            if payload.document_id and payload.is_covered:
                cur.execute(
                    """
                    INSERT INTO syllabus_mappings (subject_id, topic_id, document_id, page_number, relevance_score, matched_excerpt, is_manual_override)
                    VALUES (%s, %s, %s, %s, 1.0, %s, TRUE)
                    """,
                    (subject_id, payload.topic_id, payload.document_id, payload.page_number or 1, payload.matched_excerpt or "Manually verified by student."),
                )
        conn.commit()
    return {"message": "Syllabus mapping updated."}
