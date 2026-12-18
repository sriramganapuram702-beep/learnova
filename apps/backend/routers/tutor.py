import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import decode_access_token, get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json, generate_text
from services.document_service import search_user_chunks
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/tutor", tags=["AI Personal Tutor"])


class ConversationCreate(BaseModel):
    title: str = Field(default="New Study Chat", min_length=1, max_length=255)
    subject_id: str | None = None
    mode: str = Field(default="both", pattern="^(documents|general|both)$")
    explanation_level: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced)$")


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    mode: str | None = Field(default=None, pattern="^(documents|general|both)$")
    explanation_level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")


class AskTutorRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    mode: str | None = Field(default=None, pattern="^(documents|general|both)$")
    explanation_level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")
    document_ids: list[str] | None = None


class ConvertMessageRequest(BaseModel):
    message_id: str
    target: str = Field(pattern="^(note|flashcards|quiz)$")


@router.get("/conversations")
def list_conversations(subject_id: str | None = None, user: dict[str, Any] = Depends(get_current_user)):
    filters = ["c.user_id = %s"]
    params: list[Any] = [user["id"]]
    if subject_id:
        filters.append("c.subject_id = %s")
        params.append(subject_id)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT c.*, s.name AS subject_name
                FROM conversations c
                LEFT JOIN subjects s ON s.id = c.subject_id
                WHERE {' AND '.join(filters)}
                ORDER BY c.updated_at DESC
                """,
                params,
            )
            rows = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
        if r["subject_id"]:
            r["subject_id"] = str(r["subject_id"])
    return {"conversations": rows}


@router.post("/conversations")
def create_conversation(payload: ConversationCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO conversations (user_id, subject_id, title, mode, explanation_level)
                VALUES (%s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], payload.subject_id or None, sanitize_text(payload.title), payload.mode, payload.explanation_level),
            )
            conv = cur.fetchone()
        conn.commit()
    conv["id"] = str(conv["id"])
    return {"conversation": conv}


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM conversations WHERE id = %s AND user_id = %s", (conversation_id, user["id"]))
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            cur.execute("SELECT * FROM chat_messages WHERE conversation_id = %s ORDER BY created_at ASC", (conversation_id,))
            messages = cur.fetchall()
    conv["id"] = str(conv["id"])
    for m in messages:
        m["id"] = str(m["id"])
    return {"conversation": conv, "messages": messages}


@router.patch("/conversations/{conversation_id}")
def update_conversation(conversation_id: str, payload: ConversationUpdate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE conversations
                SET title = COALESCE(%s, title),
                    mode = COALESCE(%s, mode),
                    explanation_level = COALESCE(%s, explanation_level),
                    updated_at = NOW()
                WHERE id = %s AND user_id = %s RETURNING *
                """,
                (sanitize_text(payload.title) if payload.title else None, payload.mode, payload.explanation_level, conversation_id, user["id"]),
            )
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
        conn.commit()
    conv["id"] = str(conv["id"])
    return {"conversation": conv}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM conversations WHERE id = %s AND user_id = %s RETURNING id", (conversation_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Conversation not found.")
        conn.commit()
    return {"message": "Conversation deleted."}


def _run_tutor_turn(
    user: dict[str, Any],
    conversation_id: str,
    question: str,
    mode_override: str | None = None,
    level_override: str | None = None,
    document_ids: list[str] | None = None,
) -> dict[str, Any]:
    check_ai_quota(user["id"], user["plan_tier"])
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM conversations WHERE id = %s AND user_id = %s", (conversation_id, user["id"]))
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            cur.execute("SELECT role, content FROM chat_messages WHERE conversation_id = %s ORDER BY created_at DESC LIMIT 10", (conversation_id,))
            history_rows = list(reversed(cur.fetchall()))

    mode = mode_override or conv["mode"]
    level = level_override or conv["explanation_level"] or user.get("preferred_explanation_level") or "intermediate"
    subject_id = str(conv["subject_id"]) if conv["subject_id"] else None

    citations: list[dict[str, Any]] = []
    if mode in {"documents", "both"}:
        hits = search_user_chunks(user["id"], question, subject_id=subject_id, document_ids=document_ids, top_k=5)
        citations = [h for h in hits if h["similarity"] >= 0.35]

    if mode == "documents" and not citations:
        answer_text = (
            "I could not find relevant passages in your uploaded documents to answer this question. "
            "Please upload the relevant study material or switch the tutor mode to **Both (Documents + General Knowledge)**."
        )
        model_used = "rag-guard"
    else:
        context_block = ""
        if citations:
            context_block = "\n\nUPLOADED DOCUMENT PASSAGES:\n" + "\n".join(
                f"[Source {i+1}: {c['document_title']} (Page {c['page_number']}, relevance {c['similarity']})]\n{c['content']}"
                for i, c in enumerate(citations)
            )

        if mode == "documents":
            grounding_rule = (
                "CRITICAL: Answer ONLY using the provided UPLOADED DOCUMENT PASSAGES. "
                "Cite sources inline as [Document Title, p. X]. "
                "If the uploaded passages do not contain the answer, explicitly state that your uploaded documents do not cover it. Never fabricate citations."
            )
        elif mode == "both":
            grounding_rule = (
                "Use the UPLOADED DOCUMENT PASSAGES first when relevant and cite them inline as [Document Title, p. X]. "
                "Clearly separate 'From Your Documents' from 'General Academic Knowledge' whenever adding outside context. Never invent citations."
            )
        else:
            grounding_rule = "Answer using verified general academic knowledge without inventing document citations."

        system_prompt = (
            f"You are Learnova AI Personal Tutor. Target explanation level: {level}.\n"
            "Explain clearly in simple English, include step-by-step reasoning, real-world examples, "
            "symbol-by-symbol formula breakdowns for math, and line-by-line code explanations for programming.\n"
            f"{grounding_rule}"
        )
        full_prompt = f"Student Question: {question}{context_block}"
        res = generate_text(
            prompt=full_prompt,
            system_instruction=system_prompt,
            user_id=user["id"],
            feature="ai_tutor",
            history=history_rows,
            temperature=0.3,
        )
        answer_text = res["text"]
        model_used = res["model"]

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO chat_messages (conversation_id, role, content, source_mode) VALUES (%s, 'user', %s, %s) RETURNING id, created_at",
                (conversation_id, question, mode),
            )
            cur.execute(
                """
                INSERT INTO chat_messages (conversation_id, role, content, citations, source_mode, model_used)
                VALUES (%s, 'assistant', %s, %s::jsonb, %s, %s)
                RETURNING *
                """,
                (conversation_id, answer_text, json.dumps(citations), mode, model_used),
            )
            assistant_msg = cur.fetchone()
            cur.execute(
                """
                UPDATE conversations
                SET updated_at = NOW(),
                    title = CASE WHEN title = 'New Study Chat' THEN %s ELSE title END
                WHERE id = %s
                """,
                (question[:64], conversation_id),
            )
        conn.commit()
    award_xp_and_check_achievements(user["id"], 10, "tutor_chat")
    assistant_msg["id"] = str(assistant_msg["id"])
    return {"message": assistant_msg, "citations": citations}


@router.post("/conversations/{conversation_id}/ask")
def ask_tutor(conversation_id: str, payload: AskTutorRequest, user: dict[str, Any] = Depends(get_current_user)):
    return _run_tutor_turn(
        user=user,
        conversation_id=conversation_id,
        question=payload.question,
        mode_override=payload.mode,
        level_override=payload.explanation_level,
        document_ids=payload.document_ids,
    )


@router.post("/convert")
def convert_tutor_response(payload: ConvertMessageRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT m.content, c.subject_id, c.title
                FROM chat_messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.id = %s AND c.user_id = %s
                """,
                (payload.message_id, user["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Message not found.")

    content = row["content"]
    subject_id = str(row["subject_id"]) if row["subject_id"] else None

    if payload.target == "note":
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO generated_notes (user_id, subject_id, title, note_format, content_markdown)
                    VALUES (%s, %s, %s, 'summary_sheet', %s) RETURNING id, title
                    """,
                    (user["id"], subject_id, f"Tutor Note: {row['title'][:80]}", content),
                )
                note = cur.fetchone()
            conn.commit()
        return {"target": "note", "note_id": str(note["id"]), "title": note["title"]}

    if payload.target == "flashcards":
        cards = generate_json(
            prompt=f"Convert this explanation into 5 concise study flashcards. Return JSON `{{cards: [{{front, back, card_type}}]}}` where card_type is one of qa, formula, definition, code.\n\n{content[:6000]}",
            user_id=user["id"],
            feature="tutor_to_flashcards",
        )["data"].get("cards", [])
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO flashcard_decks (user_id, subject_id, title) VALUES (%s, %s, %s) RETURNING id",
                    (user["id"], subject_id, f"Tutor Deck: {row['title'][:60]}"),
                )
                deck_id = str(cur.fetchone()["id"])
                for c in cards[:10]:
                    cur.execute(
                        "INSERT INTO flashcards (deck_id, user_id, card_type, front_text, back_text) VALUES (%s, %s, %s, %s, %s)",
                        (deck_id, user["id"], c.get("card_type", "qa") if c.get("card_type") in {"qa", "formula", "definition", "code"} else "qa", c.get("front", ""), c.get("back", "")),
                    )
            conn.commit()
        return {"target": "flashcards", "deck_id": deck_id, "count": len(cards)}

    # Quiz conversion
    qs = generate_json(
        prompt=f"Create 4 MCQs from this explanation. Return JSON `{{questions: [{{prompt, options: [4 strings], correct_index: 0-3, explanation}}]}}`.\n\n{content[:6000]}",
        user_id=user["id"],
        feature="tutor_to_quiz",
    )["data"].get("questions", [])
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO quizzes (user_id, subject_id, title, total_marks) VALUES (%s, %s, %s, %s) RETURNING id",
                (user["id"], subject_id, f"Tutor Quiz: {row['title'][:60]}", len(qs)),
            )
            quiz_id = str(cur.fetchone()["id"])
            for idx, q in enumerate(qs):
                opts = q.get("options", [])
                cidx = int(q.get("correct_index", 0))
                correct = opts[cidx] if 0 <= cidx < len(opts) else ""
                cur.execute(
                    """
                    INSERT INTO questions (quiz_id, subject_id, question_type, prompt, correct_answer, explanation, marks, order_index)
                    VALUES (%s, %s, 'mcq', %s, %s, %s, 1, %s) RETURNING id
                    """,
                    (quiz_id, subject_id, q.get("prompt", ""), correct, q.get("explanation", ""), idx),
                )
                qid = cur.fetchone()["id"]
                for oi, opt_text in enumerate(opts[:4]):
                    cur.execute(
                        "INSERT INTO question_options (question_id, option_key, option_text, is_correct) VALUES (%s, %s, %s, %s)",
                        (qid, chr(65 + oi), opt_text, oi == cidx),
                    )
        conn.commit()
    return {"target": "quiz", "quiz_id": quiz_id, "count": len(qs)}


@router.websocket("/ws/{conversation_id}")
async def tutor_websocket(websocket: WebSocket, conversation_id: str):
    await websocket.accept()
    token = websocket.cookies.get("learnova_access") or websocket.query_params.get("token")
    if not token:
        await websocket.send_json({"error": "Authentication required"})
        await websocket.close(code=4401)
        return
    try:
        payload = decode_access_token(token)
        user_id = str(payload["sub"])
    except Exception:
        await websocket.send_json({"error": "Invalid session"})
        await websocket.close(code=4401)
        return

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, role, email, plan_tier FROM users WHERE id = %s AND deleted_at IS NULL", (user_id,))
            user = cur.fetchone()
    if not user:
        await websocket.close(code=4401)
        return
    user["id"] = str(user["id"])

    try:
        while True:
            raw = await websocket.receive_json()
            question = str(raw.get("question", "")).strip()
            if not question:
                continue
            result = _run_tutor_turn(
                user=user,
                conversation_id=conversation_id,
                question=question,
                mode_override=raw.get("mode"),
                level_override=raw.get("explanation_level"),
            )
            await websocket.send_json({"type": "answer", "message": result["message"], "citations": result["citations"]})
    except WebSocketDisconnect:
        pass
