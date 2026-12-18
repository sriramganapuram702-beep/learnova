import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text

router = APIRouter(prefix="/api/v1/community", tags=["Learning Community"])


class GroupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    subject_area: str = Field(min_length=2, max_length=128)
    description: str | None = ""


class DiscussionCreate(BaseModel):
    group_id: str | None = None
    subject_tag: str = Field(default="General", max_length=128)
    post_type: str = Field(default="doubt", pattern="^(doubt|notes|flashcards|challenge|discussion)$")
    title: str = Field(min_length=3, max_length=255)
    content: str = Field(min_length=3, max_length=8000)
    shared_payload: dict[str, Any] = Field(default_factory=dict)


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class ReportCreate(BaseModel):
    target_type: str = Field(pattern="^(discussion|comment|user)$")
    target_id: str
    reason: str = Field(min_length=4, max_length=1000)


@router.get("/groups")
def list_groups(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT g.*, u.full_name AS creator_name,
                    (SELECT COUNT(*) FROM group_members gm WHERE gm.group_id = g.id) AS member_count,
                    EXISTS(SELECT 1 FROM group_members gm WHERE gm.group_id = g.id AND gm.user_id = %s) AS is_member
                FROM study_groups g
                JOIN users u ON u.id = g.creator_id
                WHERE g.is_private = FALSE OR EXISTS(SELECT 1 FROM group_members gm WHERE gm.group_id = g.id AND gm.user_id = %s)
                ORDER BY g.created_at DESC
                """,
                (user["id"], user["id"]),
            )
            groups = cur.fetchall()
    for g in groups:
        g["id"] = str(g["id"])
    return {"groups": groups}


@router.post("/groups")
def create_group(payload: GroupCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO study_groups (creator_id, name, subject_area, description) VALUES (%s, %s, %s, %s) RETURNING *",
                (user["id"], sanitize_text(payload.name), sanitize_text(payload.subject_area), sanitize_text(payload.description or "")),
            )
            grp = cur.fetchone()
            cur.execute("INSERT INTO group_members (group_id, user_id, role) VALUES (%s, %s, 'admin')", (grp["id"], user["id"]))
        conn.commit()
    grp["id"] = str(grp["id"])
    return {"group": grp}


@router.post("/groups/{group_id}/join")
def join_group(group_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO group_members (group_id, user_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (group_id, user["id"]))
        conn.commit()
    return {"joined": True}


@router.get("/discussions")
def list_discussions(
    subject_tag: str | None = None,
    post_type: str | None = None,
    group_id: str | None = None,
    user: dict[str, Any] = Depends(get_current_user),
):
    filters = ["d.deleted_at IS NULL", "d.is_hidden = FALSE"]
    params: list[Any] = [user["id"], user["id"]]
    if subject_tag and subject_tag != "All":
        filters.append("d.subject_tag = %s")
        params.append(subject_tag)
    if post_type and post_type != "All":
        filters.append("d.post_type = %s")
        params.append(post_type)
    if group_id:
        filters.append("d.group_id = %s")
        params.append(group_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT d.id, d.group_id, d.subject_tag, d.post_type, d.title, d.content, d.shared_payload,
                       d.likes_count, d.created_at, u.full_name AS author_name, u.role AS author_role,
                       (SELECT COUNT(*) FROM comments c WHERE c.discussion_id = d.id) AS comments_count,
                       EXISTS(SELECT 1 FROM discussion_likes dl WHERE dl.discussion_id = d.id AND dl.user_id = %s) AS liked_by_me,
                       EXISTS(SELECT 1 FROM discussion_bookmarks db WHERE db.discussion_id = d.id AND db.user_id = %s) AS bookmarked_by_me
                FROM discussions d
                JOIN users u ON u.id = d.user_id
                WHERE {' AND '.join(filters)}
                ORDER BY d.created_at DESC LIMIT 50
                """,
                params,
            )
            posts = cur.fetchall()
    for p in posts:
        p["id"] = str(p["id"])
    return {"discussions": posts}


@router.post("/discussions")
def create_discussion(payload: DiscussionCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO discussions (user_id, group_id, subject_tag, post_type, title, content, shared_payload)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb) RETURNING *
                """,
                (
                    user["id"],
                    payload.group_id or None,
                    sanitize_text(payload.subject_tag),
                    payload.post_type,
                    sanitize_text(payload.title),
                    sanitize_text(payload.content),
                    json.dumps(payload.shared_payload),
                ),
            )
            post = cur.fetchone()
        conn.commit()
    post["id"] = str(post["id"])
    return {"discussion": post}


@router.get("/discussions/{discussion_id}/comments")
def list_comments(discussion_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.id, c.content, c.created_at, u.full_name AS author_name, u.role AS author_role
                FROM comments c
                JOIN users u ON u.id = c.user_id
                WHERE c.discussion_id = %s ORDER BY c.created_at ASC
                """,
                (discussion_id,),
            )
            rows = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
    return {"comments": rows}


@router.post("/discussions/{discussion_id}/comments")
def add_comment(discussion_id: str, payload: CommentCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO comments (discussion_id, user_id, content) VALUES (%s, %s, %s) RETURNING *",
                (discussion_id, user["id"], sanitize_text(payload.content)),
            )
            c = cur.fetchone()
        conn.commit()
    c["id"] = str(c["id"])
    return {"comment": c}


@router.post("/discussions/{discussion_id}/like")
def toggle_like(discussion_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM discussion_likes WHERE discussion_id = %s AND user_id = %s", (discussion_id, user["id"]))
            exists = cur.fetchone()
            if exists:
                cur.execute("DELETE FROM discussion_likes WHERE discussion_id = %s AND user_id = %s", (discussion_id, user["id"]))
                cur.execute("UPDATE discussions SET likes_count = GREATEST(0, likes_count - 1) WHERE id = %s", (discussion_id,))
                liked = False
            else:
                cur.execute("INSERT INTO discussion_likes (discussion_id, user_id) VALUES (%s, %s)", (discussion_id, user["id"]))
                cur.execute("UPDATE discussions SET likes_count = likes_count + 1 WHERE id = %s", (discussion_id,))
                liked = True
        conn.commit()
    return {"liked": liked}


@router.post("/discussions/{discussion_id}/bookmark")
def toggle_discussion_bookmark(discussion_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM discussion_bookmarks WHERE discussion_id = %s AND user_id = %s", (discussion_id, user["id"]))
            if cur.fetchone():
                cur.execute("DELETE FROM discussion_bookmarks WHERE discussion_id = %s AND user_id = %s", (discussion_id, user["id"]))
                bm = False
            else:
                cur.execute("INSERT INTO discussion_bookmarks (discussion_id, user_id) VALUES (%s, %s)", (discussion_id, user["id"]))
                bm = True
        conn.commit()
    return {"bookmarked": bm}


@router.post("/report")
def report_content(payload: ReportCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO content_reports (reporter_id, target_type, target_id, reason) VALUES (%s, %s, %s, %s) RETURNING id",
                (user["id"], payload.target_type, payload.target_id, sanitize_text(payload.reason)),
            )
            rep = cur.fetchone()
        conn.commit()
    return {"report_id": str(rep["id"]), "message": "Report submitted for moderator review."}
