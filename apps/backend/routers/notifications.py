from typing import Any
from fastapi import APIRouter, Depends, Query
from core.database import get_db
from core.security import get_current_user

router = APIRouter(prefix="/api/v1/workspace", tags=["Notifications, Search & Plans"])


@router.get("/notifications")
def list_notifications(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 30", (user["id"],))
            items = cur.fetchall()
            cur.execute("SELECT COUNT(*) AS unread FROM notifications WHERE user_id = %s AND is_read = FALSE", (user["id"],))
            unread = int(cur.fetchone()["unread"])
    for i in items:
        i["id"] = str(i["id"])
    return {"notifications": items, "unread_count": unread}


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE notifications SET is_read = TRUE WHERE id = %s AND user_id = %s", (notif_id, user["id"]))
        conn.commit()
    return {"read": True}


@router.post("/notifications/read-all")
def mark_all_read(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE notifications SET is_read = TRUE WHERE user_id = %s", (user["id"],))
        conn.commit()
    return {"read_all": True}


@router.get("/search")
def global_search(q: str = Query(min_length=2, max_length=100), user: dict[str, Any] = Depends(get_current_user)):
    like = f"%{q.strip()}%"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, color FROM subjects WHERE user_id = %s AND deleted_at IS NULL AND name ILIKE %s LIMIT 5", (user["id"], like))
            subjects = cur.fetchall()
            cur.execute("SELECT id, title, original_filename FROM documents WHERE user_id = %s AND deleted_at IS NULL AND (title ILIKE %s OR original_filename ILIKE %s) LIMIT 5", (user["id"], like, like))
            documents = cur.fetchall()
            cur.execute("SELECT id, title, note_format FROM generated_notes WHERE user_id = %s AND deleted_at IS NULL AND (title ILIKE %s OR content_markdown ILIKE %s) LIMIT 5", (user["id"], like, like))
            notes = cur.fetchall()
            cur.execute("SELECT id, title, category, difficulty FROM coding_problems WHERE title ILIKE %s OR category ILIKE %s LIMIT 5", (like, like))
            problems = cur.fetchall()
            cur.execute("SELECT id, title, subject_tag FROM discussions WHERE deleted_at IS NULL AND is_hidden = FALSE AND title ILIKE %s LIMIT 5", (like,))
            discussions = cur.fetchall()
    return {
        "query": q,
        "subjects": [{"id": str(x["id"]), **x} for x in subjects],
        "documents": [{"id": str(x["id"]), **x} for x in documents],
        "notes": [{"id": str(x["id"]), **x} for x in notes],
        "coding_problems": [{"id": str(x["id"]), **x} for x in problems],
        "discussions": [{"id": str(x["id"]), **x} for x in discussions],
    }


@router.get("/subscription")
def subscription_status(user: dict[str, Any] = Depends(get_current_user)):
    uid = user["id"]
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM subscriptions WHERE user_id = %s", (uid,))
            sub = cur.fetchone() or {"plan_tier": user["plan_tier"], "docs_limit": 15, "ai_daily_limit": 50, "compiler_daily_limit": 40}
            cur.execute("SELECT COUNT(*) AS c FROM documents WHERE user_id = %s AND deleted_at IS NULL", (uid,))
            docs_used = int(cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM ai_usage WHERE user_id = %s AND created_at >= CURRENT_DATE AND success = TRUE", (uid,))
            ai_used = int(cur.fetchone()["c"])
            cur.execute("SELECT COUNT(*) AS c FROM code_submissions WHERE user_id = %s AND created_at >= CURRENT_DATE", (uid,))
            compiler_used = int(cur.fetchone()["c"])
    return {
        "plan_tier": sub["plan_tier"],
        "usage": {
            "documents": {"used": docs_used, "limit": sub["docs_limit"]},
            "ai_daily": {"used": ai_used, "limit": sub["ai_daily_limit"]},
            "compiler_daily": {"used": compiler_used, "limit": sub["compiler_daily_limit"]},
        },
        "payment_status": "Configurable payment provider (Stripe) not yet connected; plan upgrades are managed cleanly without fake charges.",
    }
