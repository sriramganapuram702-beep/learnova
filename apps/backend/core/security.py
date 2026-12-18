import hashlib
import html
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from core.config import get_settings
from core.database import get_db

# Sliding-window in-memory + per-instance rate limiter
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def check_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    now = time.time()
    bucket = _RATE_BUCKETS[key]
    cutoff = now - window_seconds
    _RATE_BUCKETS[key] = [ts for ts in bucket if ts > cutoff]
    if len(_RATE_BUCKETS[key]) >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait before trying again.",
        )
    _RATE_BUCKETS[key].append(now)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def sanitize_text(value: str) -> str:
    return html.escape(value.strip(), quote=False)


def create_access_token(user_id: str, role: str, email: str) -> str:
    settings = get_settings()
    if not settings.JWT_SECRET:
        raise RuntimeError("JWT_SECRET is not configured.")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        if payload.get("type") != "access":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    common = {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        key="learnova_access",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **common,
    )
    response.set_cookie(
        key="learnova_refresh",
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        **common,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("learnova_access", path="/")
    response.delete_cookie("learnova_refresh", path="/")


def write_audit_log(
    user_id: str | None,
    action: str,
    resource_type: str | None = None,
    resource_id: str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    import json

    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit_logs (user_id, action, resource_type, resource_id, ip_address, details)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (user_id, action, resource_type, resource_id, ip_address, json.dumps(details or {})),
                )
            conn.commit()
    except Exception:
        pass


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _extract_bearer_or_cookie(request: Request) -> str | None:
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return request.cookies.get("learnova_access")


def get_current_user(request: Request, response: Response) -> dict[str, Any]:
    token = _extract_bearer_or_cookie(request)
    user_id: str | None = None

    if token:
        try:
            payload = decode_access_token(token)
            user_id = str(payload["sub"])
        except HTTPException:
            user_id = None

    # Automatic transparent refresh-token rotation when access cookie expired
    if user_id is None:
        refresh_raw = request.cookies.get("learnova_refresh")
        if not refresh_raw:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        refresh_h = hash_token(refresh_raw)
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT s.id AS session_id, s.user_id, u.role, u.email, u.is_active, u.deleted_at
                    FROM user_sessions s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.refresh_token_hash = %s
                      AND s.revoked_at IS NULL
                      AND s.expires_at > NOW()
                    """,
                    (refresh_h,),
                )
                row = cur.fetchone()
                if not row or not row["is_active"] or row["deleted_at"] is not None:
                    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked")
                new_refresh = secrets.token_urlsafe(48)
                cur.execute(
                    """
                    UPDATE user_sessions
                    SET refresh_token_hash = %s, last_used_at = NOW()
                    WHERE id = %s
                    """,
                    (hash_token(new_refresh), row["session_id"]),
                )
            conn.commit()
        user_id = str(row["user_id"])
        new_access = create_access_token(user_id, row["role"], row["email"])
        set_auth_cookies(response, new_access, new_refresh)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.email, u.full_name, u.role, u.is_email_verified, u.is_active,
                       u.onboarding_completed, u.avatar_url, u.plan_tier, u.xp_points, u.level,
                       u.current_streak, u.longest_streak, u.last_active_date, u.created_at,
                       p.educational_level, p.institution, p.course_or_degree,
                       p.subjects_of_interest, p.learning_goals, p.preferred_explanation_level,
                       p.daily_study_minutes, p.preferred_study_time, p.theme_preference, p.timezone
                FROM users u
                LEFT JOIN user_profiles p ON p.user_id = u.id
                WHERE u.id = %s AND u.deleted_at IS NULL
                """,
                (user_id,),
            )
            user = cur.fetchone()
    if not user or not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable")
    user["id"] = str(user["id"])
    return user


def require_role(*roles: str) -> Callable:
    def dependency(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return dependency
