from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from core.database import get_db
from core.security import require_role, sanitize_text

router = APIRouter(prefix="/api/v1/teacher", tags=["Teacher Dashboard"])


class CourseCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    code: str | None = ""
    description: str | None = ""
    level: str = "intermediate"


class EnrollStudentRequest(BaseModel):
    student_email: EmailStr


class ReviewSubmissionRequest(BaseModel):
    teacher_feedback: str = Field(min_length=1, max_length=3000)
    override_score: float | None = None


@router.get("/overview")
def teacher_overview(user: dict[str, Any] = Depends(require_role("teacher", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.*,
                    (SELECT COUNT(*) FROM course_enrollments ce WHERE ce.course_id = c.id) AS student_count,
                    (SELECT COUNT(*) FROM examinations e WHERE e.course_id = c.id) AS exam_count
                FROM courses c
                WHERE c.teacher_id = %s AND c.deleted_at IS NULL
                ORDER BY c.created_at DESC
                """,
                (user["id"],),
            )
            courses = cur.fetchall()

            cur.execute(
                """
                SELECT ea.id AS attempt_id, ea.score, ea.max_score, ea.accuracy_pct, ea.status, ea.submitted_at,
                       e.title AS exam_title, u.full_name AS student_name, u.email AS student_email
                FROM exam_attempts ea
                JOIN examinations e ON e.id = ea.exam_id
                JOIN users u ON u.id = ea.user_id
                WHERE e.creator_id = %s AND ea.status IN ('submitted', 'reviewed')
                ORDER BY ea.submitted_at DESC LIMIT 30
                """,
                (user["id"],),
            )
            submissions = cur.fetchall()

            # Commonly misunderstood topics among teacher's enrolled students
            cur.execute(
                """
                SELECT tm.topic_name, ROUND(AVG(tm.accuracy_pct)::numeric, 1) AS class_accuracy, COUNT(*) AS student_samples
                FROM topic_mastery tm
                JOIN course_enrollments ce ON ce.student_id = tm.user_id
                JOIN courses c ON c.id = ce.course_id
                WHERE c.teacher_id = %s
                GROUP BY tm.topic_name
                ORDER BY class_accuracy ASC LIMIT 10
                """,
                (user["id"],),
            )
            weak_topics = cur.fetchall()
    for c in courses:
        c["id"] = str(c["id"])
    for s in submissions:
        s["attempt_id"] = str(s["attempt_id"])
    return {"courses": courses, "submissions": submissions, "misunderstood_topics": weak_topics}


@router.post("/courses")
def create_course(payload: CourseCreate, user: dict[str, Any] = Depends(require_role("teacher", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO courses (teacher_id, title, code, description, level) VALUES (%s, %s, %s, %s, %s) RETURNING *",
                (user["id"], sanitize_text(payload.title), sanitize_text(payload.code or ""), sanitize_text(payload.description or ""), payload.level),
            )
            course = cur.fetchone()
        conn.commit()
    course["id"] = str(course["id"])
    return {"course": course}


@router.post("/courses/{course_id}/enroll")
def enroll_student(course_id: str, payload: EnrollStudentRequest, user: dict[str, Any] = Depends(require_role("teacher", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title FROM courses WHERE id = %s AND teacher_id = %s AND deleted_at IS NULL", (course_id, user["id"]))
            course = cur.fetchone()
            if not course:
                raise HTTPException(status_code=404, detail="Course not found or unauthorized.")
            cur.execute("SELECT id, full_name FROM users WHERE email = %s AND deleted_at IS NULL", (payload.student_email.lower().strip(),))
            student = cur.fetchone()
            if not student:
                raise HTTPException(status_code=404, detail="No registered user found with that email.")
            cur.execute(
                "INSERT INTO course_enrollments (course_id, student_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (course_id, student["id"]),
            )
            cur.execute(
                "INSERT INTO notifications (user_id, title, message, category, link_path) VALUES (%s, %s, %s, 'course', '/subjects')",
                (student["id"], f"Enrolled in {course['title']}", "Your teacher added you to a course on Learnova."),
            )
        conn.commit()
    return {"enrolled": True, "student_name": student["full_name"]}


@router.get("/courses/{course_id}/students")
def list_course_students(course_id: str, user: dict[str, Any] = Depends(require_role("teacher", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM courses WHERE id = %s AND teacher_id = %s", (course_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Course not found.")
            cur.execute(
                """
                SELECT u.id, u.full_name, u.email, u.xp_points, u.level, ce.enrolled_at,
                       COALESCE((SELECT ROUND(AVG(qa.accuracy_pct)::numeric, 1) FROM quiz_attempts qa WHERE qa.user_id = u.id), 0) AS avg_quiz_accuracy
                FROM course_enrollments ce
                JOIN users u ON u.id = ce.student_id
                WHERE ce.course_id = %s ORDER BY u.full_name
                """,
                (course_id,),
            )
            students = cur.fetchall()
    for s in students:
        s["id"] = str(s["id"])
    return {"students": students}


@router.post("/submissions/{attempt_id}/review")
def review_exam_submission(attempt_id: str, payload: ReviewSubmissionRequest, user: dict[str, Any] = Depends(require_role("teacher", "admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ea.id, ea.max_score, ea.user_id, e.creator_id
                FROM exam_attempts ea
                JOIN examinations e ON e.id = ea.exam_id
                WHERE ea.id = %s
                """,
                (attempt_id,),
            )
            row = cur.fetchone()
            if not row or (str(row["creator_id"]) != user["id"] and user["role"] != "admin"):
                raise HTTPException(status_code=404, detail="Submission not found or unauthorized.")
            if payload.override_score is not None:
                acc = round((payload.override_score / float(row["max_score"])) * 100, 1) if float(row["max_score"]) > 0 else 0.0
                cur.execute(
                    "UPDATE exam_attempts SET score = %s, accuracy_pct = %s, teacher_feedback = %s, status = 'reviewed' WHERE id = %s",
                    (payload.override_score, acc, sanitize_text(payload.teacher_feedback), attempt_id),
                )
            else:
                cur.execute(
                    "UPDATE exam_attempts SET teacher_feedback = %s, status = 'reviewed' WHERE id = %s",
                    (sanitize_text(payload.teacher_feedback), attempt_id),
                )
            cur.execute(
                "INSERT INTO notifications (user_id, title, message, category, link_path) VALUES (%s, 'Exam Reviewed', %s, 'exam', '/exams')",
                (row["user_id"], f"Your teacher reviewed your submission: {payload.teacher_feedback[:120]}"),
            )
        conn.commit()
    return {"reviewed": True}
