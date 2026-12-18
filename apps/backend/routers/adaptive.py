from typing import Any
from fastapi import APIRouter, Depends
from core.database import get_db
from core.security import get_current_user

router = APIRouter(prefix="/api/v1/analytics", tags=["Dashboard & Adaptive Engine"])


@router.get("/dashboard")
def student_dashboard(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COALESCE(SUM(duration_minutes), 0) AS mins FROM study_sessions WHERE user_id = %s", (uid,))
            total_mins = int(cur.fetchone()["mins"])

            cur.execute("SELECT COUNT(*) AS c FROM subjects WHERE user_id = %s AND deleted_at IS NULL", (uid,))
            active_subjects = int(cur.fetchone()["c"])

            cur.execute("SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE is_covered) AS cov FROM topics t JOIN subjects s ON s.id = t.subject_id WHERE s.user_id = %s AND s.deleted_at IS NULL", (uid,))
            top_row = cur.fetchone()
            syllabus_completion = round((int(top_row["cov"]) / int(top_row["total"])) * 100, 1) if int(top_row["total"]) > 0 else 0.0

            cur.execute("SELECT COALESCE(AVG(accuracy_pct), 0) AS avg_acc, COUNT(*) AS cnt FROM quiz_attempts WHERE user_id = %s", (uid,))
            quiz_row = cur.fetchone()

            cur.execute(
                "SELECT id, title, topic, task_type, priority, scheduled_date, duration_minutes, status FROM study_tasks WHERE user_id = %s AND scheduled_date <= CURRENT_DATE + INTERVAL '1 day' ORDER BY scheduled_date ASC, priority DESC LIMIT 8",
                (uid,),
            )
            today_plan = cur.fetchall()

            cur.execute(
                "SELECT id, name, exam_date, color FROM subjects WHERE user_id = %s AND deleted_at IS NULL AND exam_date IS NOT NULL AND exam_date >= CURRENT_DATE ORDER BY exam_date ASC LIMIT 5",
                (uid,),
            )
            upcoming_exams = cur.fetchall()

            cur.execute(
                "SELECT topic_name, accuracy_pct, attempts_count, readiness_confidence, status FROM topic_mastery WHERE user_id = %s AND status = 'weak' ORDER BY accuracy_pct ASC LIMIT 5",
                (uid,),
            )
            weak_topics = cur.fetchall()

            cur.execute(
                "SELECT topic_name, accuracy_pct, attempts_count, readiness_confidence, status FROM topic_mastery WHERE user_id = %s ORDER BY readiness_confidence ASC, accuracy_pct ASC LIMIT 5",
                (uid,),
            )
            recommended_topics = cur.fetchall()

            cur.execute(
                "SELECT id, title, original_filename, processing_status, page_count, created_at FROM documents WHERE user_id = %s AND deleted_at IS NULL ORDER BY created_at DESC LIMIT 5",
                (uid,),
            )
            recent_docs = cur.fetchall()

            cur.execute(
                "SELECT COUNT(*) AS due FROM flashcards WHERE user_id = %s AND next_review_date <= CURRENT_DATE",
                (uid,),
            )
            due_flashcards = int(cur.fetchone()["due"])

            cur.execute(
                """
                SELECT a.title, a.description, a.icon, a.xp_reward, ua.unlocked_at
                FROM user_achievements ua
                JOIN achievements a ON a.id = ua.achievement_id
                WHERE ua.user_id = %s ORDER BY ua.unlocked_at DESC LIMIT 6
                """,
                (uid,),
            )
            achievements = cur.fetchall()

            # Real 14-day study + quiz performance series from DB
            cur.execute(
                """
                SELECT d::date AS day,
                    COALESCE((SELECT SUM(ss.duration_minutes) FROM study_sessions ss WHERE ss.user_id = %s AND ss.session_date = d::date), 0) AS study_minutes,
                    COALESCE((SELECT ROUND(AVG(qa.accuracy_pct)::numeric, 1) FROM quiz_attempts qa WHERE qa.user_id = %s AND qa.completed_at::date = d::date), 0) AS quiz_accuracy
                FROM generate_series(CURRENT_DATE - INTERVAL '13 days', CURRENT_DATE, INTERVAL '1 day') d
                ORDER BY day ASC
                """,
                (uid, uid),
            )
            weekly_series = cur.fetchall()

            cur.execute(
                """
                SELECT action, resource_type, created_at
                FROM audit_logs WHERE user_id = %s ORDER BY created_at DESC LIMIT 8
                """,
                (uid,),
            )
            recent_activity = cur.fetchall()

    return {
        "kpis": {
            "total_learning_hours": round(total_mins / 60.0, 1),
            "active_subjects": active_subjects,
            "syllabus_completion_pct": syllabus_completion,
            "quiz_accuracy_pct": round(float(quiz_row["avg_acc"] or 0), 1),
            "quizzes_completed": int(quiz_row["cnt"]),
            "current_streak": user["current_streak"],
            "xp_points": user["xp_points"],
            "level": user["level"],
            "due_flashcards": due_flashcards,
        },
        "today_plan": today_plan,
        "upcoming_exams": upcoming_exams,
        "weak_topics": weak_topics,
        "recommended_topics": recommended_topics,
        "recent_documents": recent_docs,
        "achievements": achievements,
        "weekly_series": [
            {"day": str(r["day"]), "study_minutes": int(r["study_minutes"]), "quiz_accuracy": float(r["quiz_accuracy"])}
            for r in weekly_series
        ],
        "recent_activity": recent_activity,
    }


@router.get("/adaptive")
def adaptive_engine(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT tm.*, s.name AS subject_name
                FROM topic_mastery tm
                LEFT JOIN subjects s ON s.id = tm.subject_id
                WHERE tm.user_id = %s
                ORDER BY tm.accuracy_pct ASC
                """,
                (uid,),
            )
            mastery = cur.fetchall()

            cur.execute(
                """
                SELECT t.title AS topic_name, s.name AS subject_name, t.subject_id
                FROM topics t
                JOIN subjects s ON s.id = t.subject_id
                WHERE s.user_id = %s AND s.deleted_at IS NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM topic_mastery tm WHERE tm.user_id = %s AND LOWER(tm.topic_name) = LOWER(t.title)
                  )
                LIMIT 10
                """,
                (uid, uid),
            )
            unattempted = cur.fetchall()

            cur.execute(
                """
                SELECT qa.id, q.title, qa.accuracy_pct, qa.score, qa.max_score, qa.completed_at
                FROM quiz_attempts qa
                JOIN quizzes q ON q.id = qa.quiz_id
                WHERE qa.user_id = %s ORDER BY qa.completed_at ASC LIMIT 30
                """,
                (uid,),
            )
            quiz_history = cur.fetchall()

            cur.execute(
                """
                SELECT s.name AS subject_name,
                       COUNT(DISTINCT d.id) AS docs_count,
                       COALESCE(SUM(ss.duration_minutes), 0) AS study_minutes,
                       COALESCE(AVG(tm.accuracy_pct), 0) AS avg_accuracy
                FROM subjects s
                LEFT JOIN documents d ON d.subject_id = s.id AND d.deleted_at IS NULL
                LEFT JOIN study_sessions ss ON ss.subject_id = s.id AND ss.user_id = %s
                LEFT JOIN topic_mastery tm ON tm.subject_id = s.id AND tm.user_id = %s
                WHERE s.user_id = %s AND s.deleted_at IS NULL
                GROUP BY s.id, s.name
                """,
                (uid, uid, uid),
            )
            subject_perf = cur.fetchall()

    strong = [m for m in mastery if m["status"] == "strong"]
    weak = [m for m in mastery if m["status"] == "weak"]
    developing = [m for m in mastery if m["status"] == "developing"]

    recommendations: list[dict[str, str]] = []
    for w in weak[:3]:
        recommendations.append(
            {
                "topic": w["topic_name"],
                "action": "Revision & Focused Quiz",
                "reason": f"Accuracy is {w['accuracy_pct']}% across {w['attempts_count']} attempt(s) (confidence {int(float(w['readiness_confidence']) * 100)}%).",
                "target_path": "/questions",
            }
        )
    for u in unattempted[:2]:
        recommendations.append(
            {
                "topic": u["topic_name"],
                "action": "Start Initial Practice",
                "reason": f"Unattempted syllabus topic in {u['subject_name']}.",
                "target_path": "/questions",
            }
        )

    return {
        "strong_topics": strong,
        "weak_topics": weak,
        "developing_topics": developing,
        "unattempted_topics": unattempted,
        "recommendations": recommendations,
        "quiz_history": [
            {"date": str(q["completed_at"])[:10], "title": q["title"], "accuracy": float(q["accuracy_pct"])}
            for q in quiz_history
        ],
        "subject_performance": [
            {
                "subject": sp["subject_name"],
                "docs_count": int(sp["docs_count"]),
                "study_hours": round(int(sp["study_minutes"]) / 60.0, 1),
                "avg_accuracy": round(float(sp["avg_accuracy"] or 0), 1),
            }
            for sp in subject_perf
        ],
    }


@router.get("/achievements")
def list_achievements(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.*, ua.unlocked_at
                FROM achievements a
                LEFT JOIN user_achievements ua ON ua.achievement_id = a.id AND ua.user_id = %s
                ORDER BY ua.unlocked_at DESC NULLS LAST, a.xp_reward ASC
                """,
                (user["id"],),
            )
            items = cur.fetchall()
            cur.execute(
                """
                SELECT full_name, xp_points, level, current_streak
                FROM users WHERE deleted_at IS NULL AND is_active = TRUE
                ORDER BY xp_points DESC LIMIT 10
                """
            )
            leaderboard = cur.fetchall()
    return {"achievements": items, "leaderboard": leaderboard}
