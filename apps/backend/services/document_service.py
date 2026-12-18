import hashlib
import io
import json
import re
from typing import Any
from docx import Document as DocxDocument
from fastapi import HTTPException
from pptx import Presentation
from pypdf import PdfReader
from core.config import get_settings
from core.database import get_db
from services.ai_service import analyze_multimodal, embed_batch, embed_text, generate_json, generate_text

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "ppt", "pptx", "txt", "png", "jpg", "jpeg"}


def validate_upload(filename: str, content: bytes) -> str:
    settings = get_settings()
    if not filename or "." not in filename:
        raise HTTPException(status_code=400, detail="File must have a valid extension.")
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size ({settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB).",
        )

    # Magic-byte verification
    head = content[:16]
    if ext == "pdf" and not head.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF signature.")
    if ext == "png" and not head.startswith(b"\x89PNG"):
        raise HTTPException(status_code=400, detail="Invalid PNG signature.")
    if ext in {"jpg", "jpeg"} and not head.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=400, detail="Invalid JPEG signature.")
    if ext in {"docx", "pptx"} and not head.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail=f"Invalid .{ext} archive signature.")

    # Basic active-script / malware heuristic check
    if ext == "pdf" and (b"/JavaScript" in content[:50000] or b"/Launch" in content[:50000]):
        raise HTTPException(status_code=400, detail="PDF contains potentially unsafe active scripts (/JavaScript or /Launch).")
    if ext == "txt" and b"<script" in content.lower():
        raise HTTPException(status_code=400, detail="Text file contains disallowed script tags.")
    return ext


def extract_pages(filename: str, ext: str, content: bytes, user_id: str | None = None) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []

    if ext == "txt":
        text = content.decode("utf-8", errors="replace").strip()
        # Split long text files into ~3000 char virtual pages
        step = 3000
        for idx in range(0, max(1, len(text)), step):
            chunk = text[idx : idx + step].strip()
            if chunk:
                pages.append({"page_number": (idx // step) + 1, "content": chunk, "tables": [], "ocr_used": False})
        return pages or [{"page_number": 1, "content": "(Empty text document)", "tables": [], "ocr_used": False}]

    if ext == "pdf":
        reader = PdfReader(io.BytesIO(content))
        scanned_needed = True
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            if len(txt) >= 35:
                scanned_needed = False
            pages.append({"page_number": idx + 1, "content": txt, "tables": [], "ocr_used": False})
        # If PDF appears scanned (little/no selectable text), run Gemini multimodal OCR on the PDF
        if scanned_needed and len(content) <= 10 * 1024 * 1024:
            try:
                ocr = analyze_multimodal(
                    prompt=(
                        "Extract ALL text, equations (in LaTeX/clear text), and tables from this scanned PDF page-by-page. "
                        "Format with '--- PAGE N ---' headers."
                    ),
                    file_bytes=content,
                    mime_type="application/pdf",
                    user_id=user_id,
                    feature="pdf_ocr",
                )
                ocr_text = ocr["text"]
                split_pages = re.split(r"---\s*PAGE\s+(\d+)\s*---", ocr_text)
                if len(split_pages) >= 3:
                    pages = []
                    for i in range(1, len(split_pages), 2):
                        pnum = int(split_pages[i])
                        pbody = split_pages[i + 1].strip() if i + 1 < len(split_pages) else ""
                        pages.append({"page_number": pnum, "content": pbody, "tables": [], "ocr_used": True})
                elif ocr_text.strip():
                    pages = [{"page_number": 1, "content": ocr_text.strip(), "tables": [], "ocr_used": True}]
            except Exception:
                pass
        return pages or [{"page_number": 1, "content": "", "tables": [], "ocr_used": False}]

    if ext == "docx":
        doc = DocxDocument(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        tables_data: list[list[list[str]]] = []
        for t in doc.tables:
            rows = [[cell.text.strip() for cell in row.cells] for row in t.rows]
            tables_data.append(rows)
            paragraphs.append("\n".join(" | ".join(r) for r in rows))
        full = "\n\n".join(paragraphs)
        step = 3000
        for idx in range(0, max(1, len(full)), step):
            pages.append(
                {
                    "page_number": (idx // step) + 1,
                    "content": full[idx : idx + step],
                    "tables": tables_data if idx == 0 else [],
                    "ocr_used": False,
                }
            )
        return pages

    if ext == "pptx":
        prs = Presentation(io.BytesIO(content))
        for idx, slide in enumerate(prs.slides):
            texts: list[str] = []
            tables_data: list[list[list[str]]] = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    t = shape.text_frame.text.strip()
                    if t:
                        texts.append(t)
                if shape.has_table:
                    rows = [[c.text.strip() for c in r.cells] for r in shape.table.rows]
                    tables_data.append(rows)
                    texts.append("\n".join(" | ".join(r) for r in rows))
            pages.append(
                {
                    "page_number": idx + 1,
                    "content": "\n".join(texts).strip() or f"(Slide {idx + 1})",
                    "tables": tables_data,
                    "ocr_used": False,
                }
            )
        return pages or [{"page_number": 1, "content": "(Empty presentation)", "tables": [], "ocr_used": False}]

    if ext in {"png", "jpg", "jpeg"}:
        mime = "image/png" if ext == "png" else "image/jpeg"
        ocr = analyze_multimodal(
            prompt=(
                "Perform accurate OCR on this study image/handwritten page/diagram. "
                "Transcribe all printed and handwritten text, transcribe mathematical formulas clearly, "
                "and briefly describe any diagrams or charts. If any word is unclear, mark it with [unclear]."
            ),
            file_bytes=content,
            mime_type=mime,
            user_id=user_id,
            feature="image_ocr",
        )
        return [{"page_number": 1, "content": ocr["text"], "tables": [], "ocr_used": True}]

    # Legacy .doc or .ppt best-effort printable text fallback
    decoded = re.findall(rb"[ -~\r\n\t]{6,}", content)
    text = "\n".join(chunk.decode("ascii", errors="ignore") for chunk in decoded)[:30000]
    return [{"page_number": 1, "content": text or "Legacy binary format extracted.", "tables": [], "ocr_used": False}]


def semantic_chunk_pages(pages: list[dict[str, Any]], chunk_size: int = 900, overlap: int = 150) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    idx = 0
    for page in pages:
        pnum = int(page["page_number"])
        text = re.sub(r"\s+", " ", (page.get("content") or "").strip())
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            if end < len(text):
                space = text.rfind(" ", start + chunk_size // 2, end)
                if space > start:
                    end = space
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    {
                        "page_number": pnum,
                        "chunk_index": idx,
                        "content": piece,
                        "token_estimate": max(1, len(piece) // 4),
                    }
                )
                idx += 1
            if end >= len(text):
                break
            start = max(start + 1, end - overlap)
    return chunks


def process_document_pipeline(document_id: str, user_id: str, filename: str, ext: str, content: bytes) -> dict[str, Any]:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE documents SET processing_status = 'processing', processing_progress = 15, processing_error = NULL WHERE id = %s",
                (document_id,),
            )
        conn.commit()

    try:
        pages = extract_pages(filename, ext, content, user_id=user_id)
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE documents SET processing_progress = 45, page_count = %s WHERE id = %s",
                    (len(pages), document_id),
                )
                cur.execute("DELETE FROM document_pages WHERE document_id = %s", (document_id,))
                cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
                for p in pages:
                    cur.execute(
                        """
                        INSERT INTO document_pages (document_id, page_number, content, tables_json, ocr_used)
                        VALUES (%s, %s, %s, %s::jsonb, %s)
                        """,
                        (document_id, p["page_number"], p["content"], json.dumps(p.get("tables", [])), bool(p.get("ocr_used"))),
                    )
            conn.commit()

        chunks = semantic_chunk_pages(pages)
        embeddings: list[list[float]] = []
        if chunks:
            embeddings = embed_batch([c["content"] for c in chunks])

        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT subject_id FROM documents WHERE id = %s", (document_id,))
                doc_row = cur.fetchone()
                subject_id = doc_row["subject_id"] if doc_row else None

                for c, emb in zip(chunks, embeddings):
                    cur.execute(
                        """
                        INSERT INTO document_chunks (document_id, user_id, subject_id, page_number, chunk_index, content, token_estimate)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        (document_id, user_id, subject_id, c["page_number"], c["chunk_index"], c["content"], c["token_estimate"]),
                    )
                    chunk_id = cur.fetchone()["id"]
                    vec_str = "[" + ",".join(f"{v:.6f}" for v in emb) + "]"
                    cur.execute(
                        """
                        INSERT INTO document_embeddings (chunk_id, document_id, user_id, subject_id, embedding)
                        VALUES (%s, %s, %s, %s, %s::vector)
                        """,
                        (chunk_id, document_id, user_id, subject_id, vec_str),
                    )

                preview_text = "\n".join(p["content"][:700] for p in pages[:3])[:2500]
                summary_text = ""
                if preview_text.strip():
                    try:
                        summary_res = generate_text(
                            prompt=f"Summarize the key topics and scope of this study material in 2-3 concise sentences:\n\n{preview_text}",
                            user_id=user_id,
                            feature="document_summary",
                            max_tokens=220,
                        )
                        summary_text = summary_res["text"]
                    except Exception:
                        summary_text = preview_text[:280]

                cur.execute(
                    """
                    UPDATE documents
                    SET processing_status = 'completed',
                        processing_progress = 100,
                        chunk_count = %s,
                        extracted_summary = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    (len(chunks), summary_text, document_id),
                )
            conn.commit()

        return {"status": "completed", "page_count": len(pages), "chunk_count": len(chunks)}
    except Exception as exc:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE documents
                    SET processing_status = 'failed', processing_error = %s, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (str(exc)[:500], document_id),
                )
            conn.commit()
        raise


def search_user_chunks(
    user_id: str,
    query: str,
    subject_id: str | None = None,
    document_ids: list[str] | None = None,
    top_k: int = 6,
) -> list[dict[str, Any]]:
    query_vec = embed_text(query)
    vec_str = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"

    filters = ["e.user_id = %s", "d.deleted_at IS NULL", "d.processing_status = 'completed'"]
    params: list[Any] = [vec_str, user_id]

    if subject_id:
        filters.append("d.subject_id = %s")
        params.append(subject_id)
    if document_ids:
        filters.append("d.id = ANY(%s::uuid[])")
        params.append(document_ids)

    params.append(vec_str)
    params.append(top_k)

    sql = f"""
        SELECT c.id AS chunk_id, c.document_id, d.title AS document_title, d.original_filename,
               c.page_number, c.content,
               1 - (e.embedding <=> %s::vector) AS similarity
        FROM document_embeddings e
        JOIN document_chunks c ON c.id = e.chunk_id
        JOIN documents d ON d.id = e.document_id
        WHERE {' AND '.join(filters)}
        ORDER BY e.embedding <=> %s::vector
        LIMIT %s
    """
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    return [
        {
            "chunk_id": str(r["chunk_id"]),
            "document_id": str(r["document_id"]),
            "document_title": r["document_title"],
            "filename": r["original_filename"],
            "page_number": int(r["page_number"]),
            "content": r["content"],
            "similarity": round(float(r["similarity"]), 4),
        }
        for r in rows
    ]
