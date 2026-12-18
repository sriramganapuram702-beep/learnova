import json
import random
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json
from services.document_service import search_user_chunks
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/assessments", tags=["Quizzes, Papers & Exams"])

SUPPORTED_QUESTION_TYPES = [
    "mcq",
    "true_false",
    "fill_blank",
    "one_word",
    "short_answer",
    "long_answer",
    "numerical",
    "programming",
    "output_prediction",
    "debugging",
    "conceptual",
]


class GenerateQuizRequest(BaseModel):
    title: str | None = None
    subject_id: str | None = None
    unit_name: str | None = ""
    chapter_name: str | None = ""
    topic: str = Field(min_length=2, max_length=255)
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")
    question_type: str = Field(default="mcq")
    num_questions: int = Field(default=5, ge=1, le=25)
    marks_per_question: float = Field(default=1.0, ge=0.5, le=20.0)
    time_limit_minutes: int = Field(default=15, ge=2, le=180)
    document_ids: list[str] | None = None


class QuizSubmitAnswer(BaseModel):
    question_id: str
    selected_answer: str = ""
    time_spent_seconds: int = 0


class QuizSubmitRequest(BaseModel):
    answers: list[QuizSubmitAnswer]
    time_taken_seconds: int = 0


class PaperAnalyzeRequest(BaseModel):
    subject_id: str | None = None
    title: str = Field(default="Previous Year Paper Analysis", max_length=255)
    exam_year: int | None = None
    document_ids: list[str] = Field(min_length=1)


class ExamCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    subject_id: str | None = None
    quiz_id: str | None = None
    topic: str | None = None
    num_questions: int = Field(default=10, ge=1, le=50)
    duration_minutes: int = Field(default=30, ge=5, le=240)
    negative_marking: float = Field(default=0.0, ge=0.0, le=5.0)
    randomize_questions: bool = True
    randomize_options: bool = True
    allow_resume: bool = True


class ExamSaveProgressRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    marked_for_review: list[str] = Field(default_factory=list)
    time_remaining_seconds: int = 0


class ExamSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)
    time_remaining_seconds: int = 0


def _update_topic_mastery(user_id: str, subject_id: str | None, topic: str, correct: int, total: int, avg_time: float) -> None:
    if not topic or total <= 0:
        return
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, attempts_count, correct_count, total_questions, avg_time_seconds
                FROM topic_mastery
                WHERE user_id = %s AND topic_name = %s AND (subject_id = %s OR (%s IS NULL AND subject_id IS NULL))
                """,
                (user_id, topic, subject_id, subject_id),
            )
            existing = cur.fetchone()
            if existing:
                att = int(existing["attempts_count"]) + 1
                cc = int(existing["correct_count"]) + correct
                tq = int(existing["total_questions"]) + total
                acc = round((cc / tq) * 100, 1)
                new_avg = round(((float(existing["avg_time_seconds"]) * (att - 1)) + avg_time) / att, 1)
                conf = min(1.0, round((att / 4.0) * (tq / 15.0), 2))
                status_val = "strong" if (acc >= 75 and att >= 2) else ("weak" if acc < 55 else "developing")
                cur.execute(
                    """
                    UPDATE topic_mastery
                    SET attempts_count = %s, correct_count = %s, total_questions = %s,
                        accuracy_pct = %s, avg_time_seconds = %s, readiness_confidence = %s,
                        status = %s, last_practiced_at = NOW()
                    WHERE id = %s
                    """,
                    (att, cc, tq, acc, new_avg, conf, status_val, existing["id"]),
                )
            else:
                acc = round((correct / total) * 100, 1)
                # Never infer full mastery from a single quiz alone
                conf = min(0.35, round(total / 20.0, 2))
                status_val = "weak" if acc < 55 else "developing"
                cur.execute(
                    """
                    INSERT INTO topic_mastery
                        (user_id, subject_id, topic_name, attempts_count, correct_count, total_questions, accuracy_pct, avg_time_seconds, readiness_confidence, status)
                    VALUES (%s, %s, %s, 1, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, subject_id, topic, correct, total, acc, round(avg_time, 1), conf, status_val),
                )
        conn.commit()


@router.get("/quizzes")
def list_quizzes(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT q.*, s.name AS subject_name,
                    (SELECT COUNT(*) FROM questions qs WHERE qs.quiz_id = q.id) AS question_count,
                    (SELECT MAX(qa.accuracy_pct) FROM quiz_attempts qa WHERE qa.quiz_id = q.id AND qa.user_id = %s) AS best_score
                FROM quizzes q
                LEFT JOIN subjects s ON s.id = q.subject_id
                WHERE q.user_id = %s
                ORDER BY q.created_at DESC
                """,
                (user["id"], user["id"]),
            )
            quizzes = cur.fetchall()
    for q in quizzes:
        q["id"] = str(q["id"])
    return {"quizzes": quizzes, "supported_types": SUPPORTED_QUESTION_TYPES}


@router.post("/quizzes/generate")
def generate_quiz(payload: GenerateQuizRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    qtype = payload.question_type if payload.question_type in SUPPORTED_QUESTION_TYPES else "mcq"

    hits = []
    if payload.subject_id or payload.document_ids:
        hits = search_user_chunks(user["id"], payload.topic, subject_id=payload.subject_id, document_ids=payload.document_ids, top_k=5)
    context = "\n".join(f"[{h['document_title']} p.{h['page_number']}]: {h['content']}" for h in hits)

    prompt = (
        f"Generate {payload.num_questions} unique '{qtype}' questions on topic '{payload.topic}' "
        f"(unit: {payload.unit_name or 'General'}, chapter: {payload.chapter_name or 'General'}, difficulty: {payload.difficulty}).\n"
        "Return strict JSON: `{\"questions\": [{\"prompt\": string, \"options\": [string] (4 items if mcq, ['True','False'] if true_false, else []), "
        "\"correct_answer\": string (exact text matching one option for mcq/true_false), \"explanation\": string, \"needs_review\": boolean}]}`.\n"
        "Verify every answer mathematically/factually before outputting. Set `needs_review: true` if any question is ambiguous.\n"
        + (f"\nSTUDY CONTEXT:\n{context}" if context else "")
    )

    generated = generate_json(
        prompt=prompt,
        system_instruction="You are Learnova's Question Author. Never knowingly produce an incorrect answer key.",
        user_id=user["id"],
        feature="question_generator",
        max_tokens=4096,
    )["data"].get("questions", [])

    # Deduplicate prompts
    seen_prompts: set[str] = set()
    clean_questions: list[dict[str, Any]] = []
    for item in generated:
        p_norm = (item.get("prompt") or "").strip()
        if p_norm and p_norm.lower() not in seen_prompts:
            seen_prompts.add(p_norm.lower())
            clean_questions.append(item)

    title = payload.title or f"{payload.topic} ({qtype.replace('_', ' ').title()})"
    total_marks = round(len(clean_questions) * payload.marks_per_question, 2)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO quizzes (user_id, subject_id, title, topic, difficulty, time_limit_minutes, total_marks)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], payload.subject_id or None, sanitize_text(title), sanitize_text(payload.topic), payload.difficulty, payload.time_limit_minutes, total_marks),
            )
            quiz = cur.fetchone()
            quiz_id = str(quiz["id"])

            saved_questions: list[dict[str, Any]] = []
            for idx, q in enumerate(clean_questions):
                opts = list(q.get("options") or [])
                correct_ans = str(q.get("correct_answer", "")).strip()
                if qtype == "mcq" and len(opts) >= 2:
                    random.shuffle(opts)
                elif qtype == "true_false" and not opts:
                    opts = ["True", "False"]

                cur.execute(
                    """
                    INSERT INTO questions (quiz_id, subject_id, topic, unit_name, question_type, difficulty, prompt, correct_answer, explanation, marks, needs_review, order_index)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
                    """,
                    (
                        quiz_id,
                        payload.subject_id or None,
                        sanitize_text(payload.topic),
                        sanitize_text(payload.unit_name or ""),
                        qtype,
                        payload.difficulty,
                        q["prompt"],
                        correct_ans,
                        q.get("explanation", ""),
                        payload.marks_per_question,
                        bool(q.get("needs_review", False)),
                        idx,
                    ),
                )
                q_row = cur.fetchone()
                q_id = str(q_row["id"])
                saved_opts = []
                for oi, opt_text in enumerate(opts):
                    is_corr = opt_text.strip().lower() == correct_ans.lower()
                    cur.execute(
                        "INSERT INTO question_options (question_id, option_key, option_text, is_correct) VALUES (%s, %s, %s, %s) RETURNING *",
                        (q_id, chr(65 + oi), opt_text, is_corr),
                    )
                    saved_opts.append(cur.fetchone())
                q_row["id"] = q_id
                q_row["options"] = saved_opts
                saved_questions.append(q_row)
        conn.commit()
    quiz["id"] = quiz_id
    return {"quiz": quiz, "questions": saved_questions}


@router.get("/quizzes/{quiz_id}")
def get_quiz(quiz_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM quizzes WHERE id = %s AND user_id = %s", (quiz_id, user["id"]))
            quiz = cur.fetchone()
            if not quiz:
                raise HTTPException(status_code=404, detail="Quiz not found.")
            cur.execute("SELECT * FROM questions WHERE quiz_id = %s ORDER BY order_index", (quiz_id,))
            qs = cur.fetchall()
            for q in qs:
                q["id"] = str(q["id"])
                cur.execute("SELECT id, option_key, option_text FROM question_options WHERE question_id = %s ORDER BY option_key", (q["id"],))
                q["options"] = cur.fetchall()
    quiz["id"] = str(quiz["id"])
    return {"quiz": quiz, "questions": qs}


@router.post("/quizzes/{quiz_id}/submit")
def submit_quiz(quiz_id: str, payload: QuizSubmitRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM quizzes WHERE id = %s AND user_id = %s", (quiz_id, user["id"]))
            quiz = cur.fetchone()
            if not quiz:
                raise HTTPException(status_code=404, detail="Quiz not found.")
            cur.execute("SELECT * FROM questions WHERE quiz_id = %s", (quiz_id,))
            qs = {str(q["id"]): q for q in cur.fetchall()}

            score = 0.0
            max_score = sum(float(q["marks"]) for q in qs.values())
            correct_cnt = 0
            ans_map = {a.question_id: a for a in payload.answers}

            cur.execute(
                "INSERT INTO quiz_attempts (quiz_id, user_id, max_score, time_taken_seconds, completed_at) VALUES (%s, %s, %s, %s, NOW()) RETURNING id",
                (quiz_id, user["id"], max_score, payload.time_taken_seconds),
            )
            attempt_id = str(cur.fetchone()["id"])

            results: list[dict[str, Any]] = []
            wrong_questions: list[dict[str, Any]] = []

            for qid, q in qs.items():
                ans = ans_map.get(qid)
                selected = (ans.selected_answer if ans else "").strip()
                is_corr = False
                if q["question_type"] in {"mcq", "true_false", "fill_blank", "one_word", "numerical", "output_prediction"}:
                    is_corr = selected.lower() == (q["correct_answer"] or "").strip().lower()
                    marks_awarded = float(q["marks"]) if is_corr else 0.0
                else:
                    # Subjective evaluation using keyword/AI rubric if non-empty
                    if selected:
                        eval_res = generate_json(
                            prompt=(
                                f"Evaluate student answer against model answer.\nQuestion: {q['prompt']}\n"
                                f"Model Answer: {q['correct_answer']}\nStudent Answer: {selected}\nMax marks: {q['marks']}\n"
                                "Return JSON: `{marks_awarded: number, is_correct: boolean, feedback: string}`."
                            ),
                            user_id=user["id"],
                            feature="subjective_eval",
                        )["data"]
                        marks_awarded = min(float(q["marks"]), max(0.0, float(eval_res.get("marks_awarded", 0))))
                        is_corr = bool(eval_res.get("is_correct", marks_awarded >= float(q["marks"]) * 0.6))
                        feedback = eval_res.get("feedback", "")
                    else:
                        marks_awarded = 0.0
                        feedback = "No answer submitted."
                if q["question_type"] in {"mcq", "true_false", "fill_blank", "one_word", "numerical", "output_prediction"}:
                    feedback = q["explanation"] or ""

                score += marks_awarded
                if is_corr:
                    correct_cnt += 1
                else:
                    wrong_questions.append(q)

                cur.execute(
                    """
                    INSERT INTO quiz_answers (attempt_id, question_id, selected_answer, is_correct, marks_awarded, time_spent_seconds, ai_feedback)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (attempt_id, qid, selected, is_corr, marks_awarded, ans.time_spent_seconds if ans else 0, feedback),
                )
                results.append(
                    {
                        "question_id": qid,
                        "prompt": q["prompt"],
                        "selected_answer": selected,
                        "correct_answer": q["correct_answer"],
                        "is_correct": is_corr,
                        "marks_awarded": marks_awarded,
                        "max_marks": float(q["marks"]),
                        "explanation": q["explanation"],
                        "feedback": feedback,
                    }
                )

            accuracy = round((score / max_score) * 100, 1) if max_score > 0 else 0.0
            cur.execute("UPDATE quiz_attempts SET score = %s, accuracy_pct = %s WHERE id = %s", (score, accuracy, attempt_id))

            # Auto-create revision flashcards from wrong answers
            if wrong_questions:
                cur.execute("SELECT id FROM flashcard_decks WHERE user_id = %s AND title = 'Auto-Mistakes Revision' LIMIT 1", (user["id"],))
                deck = cur.fetchone()
                if not deck:
                    cur.execute(
                        "INSERT INTO flashcard_decks (user_id, subject_id, title, description) VALUES (%s, %s, 'Auto-Mistakes Revision', 'Automatically generated from missed quiz questions') RETURNING id",
                        (user["id"], quiz["subject_id"]),
                    )
                    deck = cur.fetchone()
                for wq in wrong_questions[:5]:
                    cur.execute(
                        "INSERT INTO flashcards (deck_id, user_id, card_type, front_text, back_text, topic) VALUES (%s, %s, 'qa', %s, %s, %s)",
                        (deck["id"], user["id"], wq["prompt"], f"Answer: {wq['correct_answer']}\n\n{wq['explanation'] or ''}", wq["topic"]),
                    )
        conn.commit()

    avg_t = payload.time_taken_seconds / max(1, len(qs))
    _update_topic_mastery(user["id"], str(quiz["subject_id"]) if quiz["subject_id"] else None, quiz["topic"] or quiz["title"], correct_cnt, len(qs), avg_t)
    unlocked = award_xp_and_check_achievements(user["id"], 25 + (correct_cnt * 5), "quiz")
    return {
        "attempt_id": attempt_id,
        "score": score,
        "max_score": max_score,
        "accuracy_pct": accuracy,
        "correct_count": correct_cnt,
        "total_questions": len(qs),
        "results": results,
        "auto_flashcards_created": len(wrong_questions[:5]),
        "unlocked_achievements": unlocked,
    }


@router.get("/papers")
def list_paper_analyses(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM paper_analyses WHERE user_id = %s ORDER BY created_at DESC", (user["id"],))
            rows = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
    return {"analyses": rows}


@router.post("/papers/analyze")
def analyze_previous_papers(payload: PaperAnalyzeRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    texts: list[str] = []
    with get_db() as conn:
        with conn.cursor() as cur:
            for doc_id in payload.document_ids:
                cur.execute("SELECT title FROM documents WHERE id = %s AND user_id = %s AND deleted_at IS NULL", (doc_id, user["id"]))
                d = cur.fetchone()
                if not d:
                    continue
                cur.execute("SELECT page_number, content FROM document_pages WHERE document_id = %s ORDER BY page_number", (doc_id,))
                pages = cur.fetchall()
                doc_text = "\n".join(f"[p.{p['page_number']}] {p['content']}" for p in pages)
                texts.append(f"=== PAPER: {d['title']} ===\n{doc_text[:10000]}")

    if not texts:
        raise HTTPException(status_code=404, detail="No valid paper documents found.")

    parsed = generate_json(
        prompt=(
            "Analyze these previous examination question papers. Extract every question, identify marks, unit, topic, "
            "type ('numerical' or 'theoretical'), year if shown, detect repeated/similar questions across papers, "
            "compute topic frequency counts, and output a revision priority list.\n"
            "Return strict JSON: `{\"extracted_questions\": [{\"question\": string, \"marks\": number, \"unit\": string, \"topic\": string, \"kind\": \"numerical\"|\"theoretical\", \"year\": string}], "
            "\"topic_frequency\": [{\"topic\": string, \"count\": number, \"total_marks\": number}], "
            "\"repeated_questions\": [{\"theme\": string, \"occurrences\": number, \"examples\": [string]}], "
            "\"revision_priority\": [{\"topic\": string, \"priority\": \"high\"|\"medium\"|\"low\", \"reason\": string}]}`.\n"
            "Do NOT claim historical frequency guarantees future exam questions.\n\n"
            + "\n\n".join(texts)[:24000]
        ),
        user_id=user["id"],
        feature="paper_intelligence",
    )["data"]

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO paper_analyses (user_id, subject_id, title, exam_year, document_ids, extracted_questions, topic_frequency, repeated_questions, revision_priority)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb)
                RETURNING *
                """,
                (
                    user["id"],
                    payload.subject_id or None,
                    sanitize_text(payload.title),
                    payload.exam_year,
                    json.dumps(payload.document_ids),
                    json.dumps(parsed.get("extracted_questions", [])),
                    json.dumps(parsed.get("topic_frequency", [])),
                    json.dumps(parsed.get("repeated_questions", [])),
                    json.dumps(parsed.get("revision_priority", [])),
                ),
            )
            analysis = cur.fetchone()
        conn.commit()
    analysis["id"] = str(analysis["id"])
    return {"analysis": analysis}


@router.get("/exams")
def list_exams(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.*, s.name AS subject_name,
                    (SELECT COUNT(*) FROM exam_questions eq WHERE eq.exam_id = e.id) AS question_count
                FROM examinations e
                LEFT JOIN subjects s ON s.id = e.subject_id
                WHERE e.creator_id = %s OR e.course_id IN (SELECT course_id FROM course_enrollments WHERE student_id = %s)
                ORDER BY e.created_at DESC
                """,
                (user["id"], user["id"]),
            )
            exams = cur.fetchall()
            cur.execute(
                """
                SELECT ea.*, e.title AS exam_title
                FROM exam_attempts ea
                JOIN examinations e ON e.id = ea.exam_id
                WHERE ea.user_id = %s
                ORDER BY ea.started_at DESC LIMIT 20
                """,
                (user["id"],),
            )
            attempts = cur.fetchall()
    for e in exams:
        e["id"] = str(e["id"])
    for a in attempts:
        a["id"] = str(a["id"])
        a["exam_id"] = str(a["exam_id"])
    return {"exams": exams, "attempts": attempts}


@router.post("/exams")
def create_mock_exam(payload: ExamCreateRequest, user: dict[str, Any] = Depends(get_current_user)):
    question_ids: list[str] = []
    if payload.quiz_id:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, marks FROM questions WHERE quiz_id = %s", (payload.quiz_id,))
                rows = cur.fetchall()
                question_ids = [str(r["id"]) for r in rows]
                total_marks = sum(float(r["marks"]) for r in rows)
    else:
        topic = payload.topic or payload.title
        check_ai_quota(user["id"], user["plan_tier"])
        generated = generate_json(
            prompt=(
                f"Generate {payload.num_questions} balanced exam questions (mix of MCQ and short conceptual/numerical) on '{topic}'. "
                "Return JSON: `{\"questions\": [{\"question_type\": \"mcq\"|\"short_answer\", \"prompt\": string, \"options\": [4 strings if mcq else []], "
                "\"correct_answer\": string, \"explanation\": string, \"marks\": number}]}`."
            ),
            user_id=user["id"],
            feature="mock_exam_gen",
        )["data"].get("questions", [])
        total_marks = 0.0
        with get_db() as conn:
            with conn.cursor() as cur:
                for idx, q in enumerate(generated):
                    m = float(q.get("marks", 2))
                    total_marks += m
                    cur.execute(
                        """
                        INSERT INTO questions (subject_id, topic, question_type, prompt, correct_answer, explanation, marks, order_index)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                        """,
                        (payload.subject_id or None, sanitize_text(topic), q.get("question_type", "mcq"), q["prompt"], q.get("correct_answer", ""), q.get("explanation", ""), m, idx),
                    )
                    qid = str(cur.fetchone()["id"])
                    question_ids.append(qid)
                    for oi, opt_t in enumerate(q.get("options", [])):
                        cur.execute(
                            "INSERT INTO question_options (question_id, option_key, option_text, is_correct) VALUES (%s, %s, %s, %s)",
                            (qid, chr(65 + oi), opt_t, opt_t.strip().lower() == str(q.get("correct_answer", "")).strip().lower()),
                        )
            conn.commit()

    if not question_ids:
        raise HTTPException(status_code=400, detail="No questions available to create examination.")

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO examinations (creator_id, subject_id, title, duration_minutes, total_marks, negative_marking, randomize_questions, randomize_options, allow_resume)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (
                    user["id"],
                    payload.subject_id or None,
                    sanitize_text(payload.title),
                    payload.duration_minutes,
                    total_marks,
                    payload.negative_marking,
                    payload.randomize_questions,
                    payload.randomize_options,
                    payload.allow_resume,
                ),
            )
            exam = cur.fetchone()
            exam_id = str(exam["id"])
            for idx, qid in enumerate(question_ids):
                cur.execute("INSERT INTO exam_questions (exam_id, question_id, order_index) VALUES (%s, %s, %s)", (exam_id, qid, idx))
        conn.commit()
    exam["id"] = exam_id
    return {"exam": exam}


@router.post("/exams/{exam_id}/start")
def start_or_resume_exam(exam_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM examinations WHERE id = %s", (exam_id,))
            exam = cur.fetchone()
            if not exam:
                raise HTTPException(status_code=404, detail="Examination not found.")

            cur.execute("SELECT * FROM exam_attempts WHERE exam_id = %s AND user_id = %s AND status = 'in_progress' ORDER BY started_at DESC LIMIT 1", (exam_id, user["id"]))
            attempt = cur.fetchone()
            if not attempt or not exam["allow_resume"]:
                cur.execute(
                    """
                    INSERT INTO exam_attempts (exam_id, user_id, max_score, time_remaining_seconds)
                    VALUES (%s, %s, %s, %s) RETURNING *
                    """,
                    (exam_id, user["id"], exam["total_marks"], int(exam["duration_minutes"]) * 60),
                )
                attempt = cur.fetchone()

            cur.execute(
                """
                SELECT q.* FROM exam_questions eq
                JOIN questions q ON q.id = eq.question_id
                WHERE eq.exam_id = %s ORDER BY eq.order_index
                """,
                (exam_id,),
            )
            qs = cur.fetchall()
            if exam["randomize_questions"]:
                random.shuffle(qs)
            for q in qs:
                q["id"] = str(q["id"])
                cur.execute("SELECT id, option_key, option_text FROM question_options WHERE question_id = %s ORDER BY option_key", (q["id"],))
                opts = cur.fetchall()
                if exam["randomize_options"]:
                    random.shuffle(opts)
                q["options"] = opts

            cur.execute("SELECT question_id, answer_text FROM exam_answers WHERE attempt_id = %s", (attempt["id"],))
            saved_answers = {str(r["question_id"]): r["answer_text"] for r in cur.fetchall()}
        conn.commit()
    exam["id"] = str(exam["id"])
    attempt["id"] = str(attempt["id"])
    return {"exam": exam, "attempt": attempt, "questions": qs, "saved_answers": saved_answers}


@router.post("/exams/attempts/{attempt_id}/save")
def save_exam_progress(attempt_id: str, payload: ExamSaveProgressRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM exam_attempts WHERE id = %s AND user_id = %s AND status = 'in_progress'", (attempt_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Active exam attempt not found.")
            cur.execute(
                "UPDATE exam_attempts SET time_remaining_seconds = %s, marked_for_review = %s::jsonb WHERE id = %s",
                (max(0, payload.time_remaining_seconds), json.dumps(payload.marked_for_review), attempt_id),
            )
            for qid, ans in payload.answers.items():
                cur.execute(
                    """
                    INSERT INTO exam_answers (attempt_id, question_id, answer_text)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (attempt_id, question_id) DO UPDATE SET answer_text = EXCLUDED.answer_text
                    """,
                    (attempt_id, qid, ans),
                )
        conn.commit()
    return {"saved": True}


@router.post("/exams/attempts/{attempt_id}/submit")
def submit_exam(attempt_id: str, payload: ExamSubmitRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ea.*, e.negative_marking, e.subject_id, e.title
                FROM exam_attempts ea
                JOIN examinations e ON e.id = ea.exam_id
                WHERE ea.id = %s AND ea.user_id = %s
                """,
                (attempt_id, user["id"]),
            )
            attempt = cur.fetchone()
            if not attempt:
                raise HTTPException(status_code=404, detail="Exam attempt not found.")
            cur.execute(
                """
                SELECT q.* FROM exam_questions eq
                JOIN questions q ON q.id = eq.question_id
                WHERE eq.exam_id = %s
                """,
                (attempt["exam_id"],),
            )
            qs = cur.fetchall()
            neg = float(attempt["negative_marking"] or 0)
            total_score = 0.0
            max_score = sum(float(q["marks"]) for q in qs)
            correct_cnt = 0
            breakdown: list[dict[str, Any]] = []

            for q in qs:
                qid = str(q["id"])
                ans = (payload.answers.get(qid) or "").strip()
                m = float(q["marks"])
                is_corr = False
                marks_awarded = 0.0
                feedback = q["explanation"] or ""

                if q["question_type"] in {"mcq", "true_false", "fill_blank", "one_word", "numerical"}:
                    if ans:
                        is_corr = ans.lower() == (q["correct_answer"] or "").strip().lower()
                        marks_awarded = m if is_corr else (-neg)
                elif ans:
                    ev = generate_json(
                        prompt=f"Grade exam answer using transparent rubric.\nQ: {q['prompt']}\nModel Answer: {q['correct_answer']}\nStudent Answer: {ans}\nMax marks: {m}\nReturn JSON `{{marks_awarded: number, is_correct: boolean, feedback: string}}`.",
                        user_id=user["id"],
                        feature="exam_rubric_eval",
                    )["data"]
                    marks_awarded = min(m, max(0.0, float(ev.get("marks_awarded", 0))))
                    is_corr = bool(ev.get("is_correct", marks_awarded >= m * 0.6))
                    feedback = ev.get("feedback", "")

                if is_corr:
                    correct_cnt += 1
                total_score += marks_awarded

                cur.execute(
                    """
                    INSERT INTO exam_answers (attempt_id, question_id, answer_text, is_correct, marks_awarded, ai_feedback)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (attempt_id, question_id) DO UPDATE SET
                        answer_text = EXCLUDED.answer_text,
                        is_correct = EXCLUDED.is_correct,
                        marks_awarded = EXCLUDED.marks_awarded,
                        ai_feedback = EXCLUDED.ai_feedback
                    """,
                    (attempt_id, qid, ans, is_corr, marks_awarded, feedback),
                )
                breakdown.append(
                    {
                        "question_id": qid,
                        "topic": q["topic"] or "General",
                        "prompt": q["prompt"],
                        "student_answer": ans,
                        "model_answer": q["correct_answer"],
                        "is_correct": is_corr,
                        "marks_awarded": marks_awarded,
                        "max_marks": m,
                        "feedback": feedback,
                    }
                )

            accuracy = round((max(0.0, total_score) / max_score) * 100, 1) if max_score > 0 else 0.0
            cur.execute(
                """
                UPDATE exam_attempts
                SET status = 'submitted', score = %s, max_score = %s, accuracy_pct = %s,
                    time_remaining_seconds = %s, submitted_at = NOW()
                WHERE id = %s
                """,
                (total_score, max_score, accuracy, payload.time_remaining_seconds, attempt_id),
            )
        conn.commit()
    _update_topic_mastery(user["id"], str(attempt["subject_id"]) if attempt["subject_id"] else None, attempt["title"], correct_cnt, len(qs), 30.0)
    unlocked = award_xp_and_check_achievements(user["id"], 60, "exam")
    return {
        "attempt_id": attempt_id,
        "score": round(total_score, 2),
        "max_score": max_score,
        "accuracy_pct": accuracy,
        "correct_count": correct_cnt,
        "total_questions": len(qs),
        "breakdown": breakdown,
        "unlocked_achievements": unlocked,
    }
