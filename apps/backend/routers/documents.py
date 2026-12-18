import hashlib
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text, write_audit_log
from services.document_service import process_document_pipeline, search_user_chunks, validate_upload
from services.gamification_service import award_xp_and_check_achievements
from services.storage_service import delete_blob, fetch_private_blob, upload_private_blob

router = APIRouter(prefix="/api/v1/documents", tags=["Smart Documents"])


class DocumentRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    folder_name: str | None = Field(default=None, max_length=255)


class BookmarkRequest(BaseModel):
    page_number: int = Field(ge=1)
    label: str | None = Field(default="", max_length=255)


class AnnotationRequest(BaseModel):
    page_number: int = Field(default=1, ge=1)
    highlight_text: str | None = ""
    note_text: str = Field(min_length=1, max_length=4000)
    color: str = Field(default="#fef08a", max_length=32)


class BlobIngestRequest(BaseModel):
    blob_url: str
    storage_key: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    subject_id: str | None = None
    folder_name: str = "General"
    doc_type: str = "notes"
    parent_document_id: str | None = None


@router.get("")
def list_documents(
    subject_id: str | None = None,
    folder: str | None = None,
    q: str | None = None,
    user: dict[str, Any] = Depends(get_current_user),
):
    filters = ["d.user_id = %s", "d.deleted_at IS NULL"]
    params: list[Any] = [user["id"]]
    if subject_id:
        filters.append("d.subject_id = %s")
        params.append(subject_id)
    if folder:
        filters.append("d.folder_name = %s")
        params.append(folder)
    if q:
        filters.append("(d.title ILIKE %s OR d.original_filename ILIKE %s OR d.extracted_summary ILIKE %s)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT d.*, s.name AS subject_name, s.color AS subject_color
                FROM documents d
                LEFT JOIN subjects s ON s.id = d.subject_id
                WHERE {' AND '.join(filters)}
                ORDER BY d.created_at DESC
                """,
                params,
            )
            docs = cur.fetchall()
    for d in docs:
        d["id"] = str(d["id"])
        if d["subject_id"]:
            d["subject_id"] = str(d["subject_id"])
        if d["is_duplicate_of"]:
            d["is_duplicate_of"] = str(d["is_duplicate_of"])
    return {"documents": docs}


def _check_doc_quota(user: dict[str, Any]) -> None:
    if user["plan_tier"] == "admin":
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT docs_limit FROM subscriptions WHERE user_id = %s", (user["id"],))
            sub = cur.fetchone()
            limit = int(sub["docs_limit"]) if sub else (500 if user["plan_tier"] == "premium" else 15)
            cur.execute("SELECT COUNT(*) AS c FROM documents WHERE user_id = %s AND deleted_at IS NULL", (user["id"],))
            cnt = int(cur.fetchone()["c"])
    if cnt >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Document limit ({limit}) reached for your {user['plan_tier']} plan.",
        )


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    subject_id: str | None = Form(default=None),
    folder_name: str = Form(default="General"),
    doc_type: str = Form(default="notes"),
    parent_document_id: str | None = Form(default=None),
    user: dict[str, Any] = Depends(get_current_user),
):
    _check_doc_quota(user)
    content = await file.read()
    filename = file.filename or "document.pdf"
    ext = validate_upload(filename, content)
    sha256 = hashlib.sha256(content).hexdigest()

    # Upload to private Vercel Blob if configured
    blob_res = upload_private_blob(
        pathname=f"users/{user['id']}/{filename}",
        content=content,
        content_type=file.content_type or "application/octet-stream",
    )

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title FROM documents WHERE user_id = %s AND file_sha256 = %s AND deleted_at IS NULL LIMIT 1",
                (user["id"], sha256),
            )
            dup = cur.fetchone()

            version = 1
            if parent_document_id:
                cur.execute("SELECT COALESCE(MAX(version), 1) AS mv FROM documents WHERE (id = %s OR parent_document_id = %s) AND user_id = %s", (parent_document_id, parent_document_id, user["id"]))
                version = int(cur.fetchone()["mv"]) + 1

            cur.execute(
                """
                INSERT INTO documents
                    (user_id, subject_id, folder_name, title, original_filename, mime_type, file_size_bytes, file_sha256,
                     storage_key, storage_url, doc_type, version, parent_document_id, is_duplicate_of, processing_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                RETURNING *
                """,
                (
                    user["id"],
                    subject_id or None,
                    sanitize_text(folder_name),
                    sanitize_text(filename.rsplit(".", 1)[0]),
                    sanitize_text(filename),
                    file.content_type or f"application/{ext}",
                    len(content),
                    sha256,
                    blob_res.get("pathname"),
                    blob_res.get("url"),
                    doc_type if doc_type in {"notes", "syllabus", "previous_paper", "textbook", "image", "other"} else "notes",
                    version,
                    parent_document_id or None,
                    dup["id"] if dup else None,
                ),
            )
            doc = cur.fetchone()
        conn.commit()

    doc_id = str(doc["id"])
    result = process_document_pipeline(doc_id, user["id"], filename, ext, content)
    unlocked = award_xp_and_check_achievements(user["id"], 30, "document_upload")
    write_audit_log(user["id"], "document.upload", "document", doc_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM documents WHERE id = %s", (doc_id,))
            updated_doc = cur.fetchone()
    updated_doc["id"] = str(updated_doc["id"])
    return {
        "document": updated_doc,
        "processing": result,
        "duplicate_warning": f"Matches existing file '{dup['title']}'" if dup else None,
        "unlocked_achievements": unlocked,
    }


@router.post("/ingest-blob")
def ingest_blob_document(payload: BlobIngestRequest, user: dict[str, Any] = Depends(get_current_user)):
    _check_doc_quota(user)
    content = fetch_private_blob(payload.blob_url)
    ext = validate_upload(payload.original_filename, content)
    sha256 = hashlib.sha256(content).hexdigest()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents
                    (user_id, subject_id, folder_name, title, original_filename, mime_type, file_size_bytes, file_sha256,
                     storage_key, storage_url, doc_type, parent_document_id, processing_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                RETURNING id
                """,
                (
                    user["id"],
                    payload.subject_id or None,
                    sanitize_text(payload.folder_name),
                    sanitize_text(payload.original_filename.rsplit(".", 1)[0]),
                    sanitize_text(payload.original_filename),
                    payload.mime_type,
                    len(content),
                    sha256,
                    payload.storage_key,
                    payload.blob_url,
                    payload.doc_type,
                    payload.parent_document_id or None,
                ),
            )
            doc_id = str(cur.fetchone()["id"])
        conn.commit()
    result = process_document_pipeline(doc_id, user["id"], payload.original_filename, ext, content)
    award_xp_and_check_achievements(user["id"], 30, "document_upload")
    return {"document_id": doc_id, "processing": result}


@router.get("/search")
def semantic_search_documents(
    q: str = Query(min_length=2),
    subject_id: str | None = None,
    document_id: str | None = None,
    top_k: int = Query(default=8, ge=1, le=20),
    user: dict[str, Any] = Depends(get_current_user),
):
    doc_ids = [document_id] if document_id else None
    hits = search_user_chunks(user["id"], q, subject_id=subject_id, document_ids=doc_ids, top_k=top_k)
    return {"query": q, "results": hits}


@router.get("/{document_id}")
def get_document_detail(document_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (document_id, user["id"]))
            doc = cur.fetchone()
            if not doc:
                raise HTTPException(status_code=404, detail="Document not found.")
            cur.execute("SELECT page_number, content, tables_json, ocr_used FROM document_pages WHERE document_id = %s ORDER BY page_number", (document_id,))
            pages = cur.fetchall()
            cur.execute("SELECT * FROM document_bookmarks WHERE document_id = %s AND user_id = %s ORDER BY page_number", (document_id, user["id"]))
            bookmarks = cur.fetchall()
            cur.execute("SELECT * FROM annotations WHERE document_id = %s AND user_id = %s ORDER BY created_at DESC", (document_id, user["id"]))
            annotations = cur.fetchall()
    doc["id"] = str(doc["id"])
    return {"document": doc, "pages": pages, "bookmarks": bookmarks, "annotations": annotations}


@router.get("/{document_id}/download")
def download_document(document_id: str, inline: bool = False, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT original_filename, mime_type, storage_url FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (document_id, user["id"]))
            doc = cur.fetchone()
            if not doc:
                raise HTTPException(status_code=404, detail="Document not found.")
            if not doc["storage_url"]:
                raise HTTPException(status_code=404, detail="Binary file not stored in blob storage.")
    data = fetch_private_blob(doc["storage_url"])
    disp = "inline" if inline else "attachment"
    return Response(
        content=data,
        media_type=doc["mime_type"],
        headers={"Content-Disposition": f'{disp}; filename="{doc["original_filename"]}"'},
    )


@router.patch("/{document_id}")
def rename_document(document_id: str, payload: DocumentRenameRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE documents
                SET title = %s, folder_name = COALESCE(%s, folder_name), updated_at = NOW()
                WHERE id = %s AND user_id = %s AND deleted_at IS NULL
                RETURNING id, title, folder_name
                """,
                (sanitize_text(payload.title), sanitize_text(payload.folder_name) if payload.folder_name else None, document_id, user["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Document not found.")
        conn.commit()
    return {"document": row}


@router.post("/{document_id}/retry")
def retry_document_processing(document_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT original_filename, storage_url FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (document_id, user["id"]))
            doc = cur.fetchone()
            if not doc:
                raise HTTPException(status_code=404, detail="Document not found.")
            if not doc["storage_url"]:
                raise HTTPException(status_code=400, detail="Original file is unavailable for reprocessing.")
    content = fetch_private_blob(doc["storage_url"])
    ext = doc["original_filename"].rsplit(".", 1)[-1].lower()
    res = process_document_pipeline(document_id, user["id"], doc["original_filename"], ext, content)
    return {"processing": res}


@router.post("/{document_id}/bookmarks")
def add_bookmark(document_id: str, payload: BookmarkRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (document_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Document not found.")
            cur.execute(
                """
                INSERT INTO document_bookmarks (document_id, user_id, page_number, label)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (document_id, user_id, page_number) DO UPDATE SET label = EXCLUDED.label
                RETURNING *
                """,
                (document_id, user["id"], payload.page_number, sanitize_text(payload.label or f"Page {payload.page_number}")),
            )
            bm = cur.fetchone()
        conn.commit()
    return {"bookmark": bm}


@router.post("/{document_id}/annotations")
def add_annotation(document_id: str, payload: AnnotationRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (document_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Document not found.")
            cur.execute(
                """
                INSERT INTO annotations (document_id, user_id, page_number, highlight_text, note_text, color)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (document_id, user["id"], payload.page_number, sanitize_text(payload.highlight_text or ""), sanitize_text(payload.note_text), payload.color),
            )
            ann = cur.fetchone()
        conn.commit()
    return {"annotation": ann}


@router.delete("/{document_id}")
def delete_document(document_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE documents SET deleted_at = NOW() WHERE id = %s AND user_id = %s AND deleted_at IS NULL RETURNING storage_url",
                (document_id, user["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Document not found.")
            cur.execute("DELETE FROM document_embeddings WHERE document_id = %s", (document_id,))
            cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
            cur.execute("DELETE FROM document_pages WHERE document_id = %s", (document_id,))
        conn.commit()
    delete_blob(row["storage_url"])
    write_audit_log(user["id"], "document.delete", "document", document_id)
    return {"message": "Document and its vector embeddings deleted."}
