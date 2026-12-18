from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core.database import get_db
from core.security import require_role, write_audit_log

router = APIRouter(prefix="/api/v1/admin", tags=["Admin Dashboard"])


class AdminUserUpdate(BaseModel):
    role: str | None = None
    plan_tier: str | None = None
    is_active: bool | None = None


class ReportActionRequest(BaseModel):
    status: str
    hide_content: bool = False


@router.get("/overview")
def admin_overview(user: dict[str, Any] = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE is_active) AS active, COUNT(*) FILTER (WHERE role='student') AS students, COUNT(*) FILTER (WHERE role='teacher') AS teachers FROM users WHERE deleted_at IS NULL")
            users_summary = cur.fetchone()

            cur.execute("SELECT COUNT(*) AS total_docs, COALESCE(SUM(file_size_bytes), 0) AS total_bytes FROM documents WHERE deleted_at IS NULL")
            storage_summary = cur.fetchone()

            cur.execute("SELECT COUNT(*) AS total_calls, COALESCE(SUM(input_tokens), 0) AS in_tok, COALESCE(SUM(output_tokens), 0) AS out_tok, COUNT(*) FILTER (WHERE success = FALSE) AS failed_calls FROM ai_usage")
            ai_summary = cur.fetchone()

            cur.execute("SELECT COUNT(*) AS total_runs, COUNT(*) FILTER (WHERE status = 'Accepted') AS accepted FROM code_submissions")
            compiler_summary = cur.fetchone()

            cur.execute("SELECT id, email, full_name, role, plan_tier, is_active, is_email_verified, xp_points, created_at FROM users WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT 50")
            users_list = cur.fetchall()

            cur.execute("SELECT cr.*, u.email AS reporter_email FROM content_reports cr JOIN users u ON u.id = cr.reporter_id ORDER BY cr.created_at DESC LIMIT 30")
            reports = cur.fetchall()

            cur.execute("SELECT al.*, u.email AS user_email FROM audit_logs al LEFT JOIN users u ON u.id = al.user_id ORDER BY al.created_at DESC LIMIT 40")
            audit_logs = cur.fetchall()

            cur.execute("SELECT COUNT(*) AS cnt FROM ai_usage WHERE success = FALSE AND created_at >= NOW() - INTERVAL '24 hours'")
            recent_ai_errors = int(cur.fetchone()["cnt"])

    for u in users_list:
        u["id"] = str(u["id"])
    for r in reports:
        r["id"] = str(r["id"])
    return {
        "metrics": {
            "users": users_summary,
            "storage": storage_summary,
            "ai_usage": ai_summary,
            "compiler_usage": compiler_summary,
            "recent_ai_errors": recent_ai_errors,
        },
        "users": users_list,
        "reports": reports,
        "audit_logs": audit_logs,
        "system_health": {"database": "healthy", "api": "healthy"},
    }


@router.patch("/users/{target_user_id}")
def admin_update_user(target_user_id: str, payload: AdminUserUpdate, user: dict[str, Any] = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            if payload.role and payload.role in {"student", "teacher", "admin"}:
                cur.execute("UPDATE users SET role = %s WHERE id = %s", (payload.role, target_user_id))
            if payload.plan_tier and payload.plan_tier in {"free", "premium", "admin"}:
                cur.execute("UPDATE users SET plan_tier = %s WHERE id = %s", (payload.plan_tier, target_user_id))
                limits = {"free": (15, 50, 40), "premium": (500, 1000, 500), "admin": (99999, 99999, 99999)}[payload.plan_tier]
                cur.execute(
                    "UPDATE subscriptions SET plan_tier = %s, docs_limit = %s, ai_daily_limit = %s, compiler_daily_limit = %s WHERE user_id = %s",
                    (payload.plan_tier, limits[0], limits[1], limits[2], target_user_id),
                )
            if payload.is_active is not None:
                cur.execute("UPDATE users SET is_active = %s WHERE id = %s", (payload.is_active, target_user_id))
        conn.commit()
    write_audit_log(user["id"], "admin.update_user", "user", target_user_id)
    return {"updated": True}


@router.post("/reports/{report_id}")
def admin_resolve_report(report_id: str, payload: ReportActionRequest, user: dict[str, Any] = Depends(require_role("admin"))):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT target_type, target_id FROM content_reports WHERE id = %s", (report_id,))
            rep = cur.fetchone()
            if not rep:
                raise HTTPException(status_code=404, detail="Report not found.")
            cur.execute("UPDATE content_reports SET status = %s WHERE id = %s", (payload.status, report_id))
            if payload.hide_content and rep["target_type"] == "discussion":
                cur.execute("UPDATE discussions SET is_hidden = TRUE WHERE id = %s", (rep["target_id"],))
        conn.commit()
    return {"resolved": True}
