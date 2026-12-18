from datetime import date, timedelta
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/planner", tags=["Study Planner"])


class GeneratePlanRequest(BaseModel):
    title: str = Field(default="Exam Preparation Plan", max_length=255)
    subject_id: str | None = None
    exam_date: str
    daily_hours: float = Field(default=2.5, ge=0.5, le=14.0)
    preferred_time: str = Field(default="evening")
    topics: list[str] = Field(default_factory=list)
    high_priority_topics: list[str] = Field(default_factory=list)


class TaskStatusRequest(BaseModel):
    status: str = Field(pattern="^(pending|completed|missed)$")


class StudySessionLogRequest(BaseModel):
    subject_id: str | None = None
    activity_type: str = Field(default="study", max_length=64)
    duration_minutes: int = Field(ge=1, le=600)
    session_date: str | None = None
    notes: str | None = ""


@router.get("")
def get_planner(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT p.*, s.name AS subject_name
                FROM study_plans p
                LEFT JOIN subjects s ON s.id = p.subject_id
                WHERE p.user_id = %s
                ORDER BY p.created_at DESC
                """,
                (user["id"],),
            )
            plans = cur.fetchall()
            cur.execute(
                """
                SELECT t.*, s.name AS subject_name, s.color AS subject_color
                FROM study_tasks t
                LEFT JOIN subjects s ON s.id = t.subject_id
                WHERE t.user_id = %s
                ORDER BY t.scheduled_date ASC, t.priority DESC
                """,
                (user["id"],),
            )
            tasks = cur.fetchall()
            cur.execute("SELECT * FROM revision_schedules WHERE user_id = %s ORDER BY due_date ASC", (user["id"],))
            revisions = cur.fetchall()
    for p in plans:
        p["id"] = str(p["id"])
    for t in tasks:
        t["id"] = str(t["id"])
    return {"plans": plans, "tasks": tasks, "revisions": revisions}


@router.post("/generate")
def generate_study_plan(payload: GeneratePlanRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    try:
        exam_d = date.fromisoformat(payload.exam_date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid exam_date (use YYYY-MM-DD).")

    today = date.today()
    days_left = max(1, min(30, (exam_d - today).days))
    topics_list = payload.topics

    if not topics_list and payload.subject_id:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT title FROM topics WHERE subject_id = %s", (payload.subject_id,))
                topics_list = [r["title"] for r in cur.fetchall()]

    if not topics_list:
        topics_list = ["Core Concepts", "Problem Solving", "Revision & Formulas", "Mock Test"]

    schedule_data = generate_json(
        prompt=(
            f"Create a realistic study timetable from {today.isoformat()} over {min(days_left, 14)} days leading toward exam on {exam_d.isoformat()}. "
            f"Daily available study hours: {payload.daily_hours}. Preferred time: {payload.preferred_time}. "
            f"Topics: {topics_list}. High priority / difficult topics (allocate extra sessions): {payload.high_priority_topics}.\n"
            "Return JSON: `{\"tasks\": [{\"day_offset\": int (0..13), \"title\": string, \"topic\": string, "
            "\"task_type\": \"study\"|\"revision\"|\"mock_test\"|\"coding\", \"priority\": \"high\"|\"medium\"|\"low\", \"duration_minutes\": int}]}`."
        ),
        user_id=user["id"],
        feature="study_planner",
    )["data"].get("tasks", [])

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO study_plans (user_id, subject_id, title, exam_date, daily_hours, preferred_time, weekly_goal_hours)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], payload.subject_id or None, sanitize_text(payload.title), exam_d, payload.daily_hours, payload.preferred_time, round(payload.daily_hours * 7, 1)),
            )
            plan = cur.fetchone()
            plan_id = str(plan["id"])
            created_tasks = []
            for item in schedule_data:
                offset = max(0, min(days_left, int(item.get("day_offset", 0))))
                sched_date = today + timedelta(days=offset)
                ttype = item.get("task_type", "study")
                if ttype not in {"study", "revision", "mock_test", "coding"}:
                    ttype = "study"
                prio = item.get("priority", "medium")
                if prio not in {"high", "medium", "low"}:
                    prio = "medium"
                cur.execute(
                    """
                    INSERT INTO study_tasks (plan_id, user_id, subject_id, title, topic, task_type, priority, scheduled_date, duration_minutes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *
                    """,
                    (plan_id, user["id"], payload.subject_id or None, sanitize_text(item.get("title", "Study Session")), sanitize_text(item.get("topic", "")), ttype, prio, sched_date, int(item.get("duration_minutes", 45))),
                )
                t = cur.fetchone()
                t["id"] = str(t["id"])
                created_tasks.append(t)
        conn.commit()
    plan["id"] = plan_id
    return {"plan": plan, "tasks": created_tasks}


@router.patch("/tasks/{task_id}")
def update_task_status(task_id: str, payload: TaskStatusRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE study_tasks
                SET status = %s, completed_at = CASE WHEN %s = 'completed' THEN NOW() ELSE NULL END
                WHERE id = %s AND user_id = %s RETURNING *
                """,
                (payload.status, payload.status, task_id, user["id"]),
            )
            task = cur.fetchone()
            if not task:
                raise HTTPException(status_code=404, detail="Task not found.")
        conn.commit()
    if payload.status == "completed":
        award_xp_and_check_achievements(user["id"], 15, "study_task")
    task["id"] = str(task["id"])
    return {"task": task}


@router.post("/reschedule-missed")
def smart_reschedule_missed(user: dict[str, Any] = Depends(get_current_user)):
    """Reschedule missed or overdue pending tasks without deleting completed progress."""
    today = date.today()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, priority, duration_minutes
                FROM study_tasks
                WHERE user_id = %s AND status IN ('missed', 'pending') AND scheduled_date < %s
                ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, scheduled_date ASC
                """,
                (user["id"], today),
            )
            overdue = cur.fetchall()
            rescheduled_count = 0
            for idx, row in enumerate(overdue):
                new_date = today + timedelta(days=(idx // 2))
                # Give extra time (+15 mins) to high-priority missed items
                extra = 15 if row["priority"] == "high" else 0
                cur.execute(
                    """
                    UPDATE study_tasks
                    SET scheduled_date = %s, status = 'pending', duration_minutes = LEAST(180, duration_minutes + %s)
                    WHERE id = %s
                    """,
                    (new_date, extra, row["id"]),
                )
                rescheduled_count += 1
        conn.commit()
    return {"rescheduled_count": rescheduled_count, "message": f"Rescheduled {rescheduled_count} tasks while preserving all completed progress."}


@router.post("/sessions")
def log_study_session(payload: StudySessionLogRequest, user: dict[str, Any] = Depends(get_current_user)):
    s_date = date.fromisoformat(payload.session_date) if payload.session_date else date.today()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO study_sessions (user_id, subject_id, activity_type, duration_minutes, session_date, notes)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], payload.subject_id or None, sanitize_text(payload.activity_type), payload.duration_minutes, s_date, sanitize_text(payload.notes or "")),
            )
            sess = cur.fetchone()
        conn.commit()
    award_xp_and_check_achievements(user["id"], min(40, payload.duration_minutes // 2), "study_session")
    return {"session": sess}
