import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from core.config import get_settings
from core.database import get_db
from core.security import (
    check_rate_limit,
    clear_auth_cookies,
    create_access_token,
    get_client_ip,
    get_current_user,
    hash_password,
    hash_token,
    sanitize_text,
    set_auth_cookies,
    verify_password,
    write_audit_log,
)
from services.email_service import send_password_reset_email, send_verification_email

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    role: str = Field(default="student", pattern="^(student|teacher)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(BaseModel):
    email: EmailStr | None = None
    otp_code: str | None = None
    token: str | None = None


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr | None = None
    otp_code: str | None = None
    token: str | None = None
    new_password: str = Field(min_length=8, max_length=128)


class OnboardingProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    educational_level: str = Field(min_length=2, max_length=100)
    institution: str | None = Field(default="", max_length=255)
    course_or_degree: str | None = Field(default="", max_length=255)
    subjects_of_interest: list[str] = Field(default_factory=list)
    learning_goals: str | None = Field(default="", max_length=2000)
    preferred_explanation_level: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced)$")
    daily_study_minutes: int = Field(default=60, ge=15, le=720)
    preferred_study_time: str = Field(default="evening", max_length=64)
    theme_preference: str = Field(default="dark", pattern="^(light|dark|system)$")
    timezone: str = Field(default="UTC", max_length=64)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    educational_level: str | None = None
    institution: str | None = None
    course_or_degree: str | None = None
    subjects_of_interest: list[str] | None = None
    learning_goals: str | None = None
    preferred_explanation_level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")
    daily_study_minutes: int | None = Field(default=None, ge=15, le=720)
    preferred_study_time: str | None = None
    theme_preference: str | None = Field(default=None, pattern="^(light|dark|system)$")
    timezone: str | None = None


def _issue_session(user_id: str, role: str, email: str, request: Request, response: Response) -> str:
    settings = get_settings()
    access = create_access_token(user_id, role, email)
    refresh_raw = secrets.token_urlsafe(48)
    expires = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO user_sessions (user_id, refresh_token_hash, user_agent, ip_address, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    hash_token(refresh_raw),
                    (request.headers.get("user-agent") or "")[:300],
                    get_client_ip(request),
                    expires,
                ),
            )
        conn.commit()
    set_auth_cookies(response, access, refresh_raw)
    return access


@router.post("/register")
def register(payload: RegisterRequest, request: Request):
    check_rate_limit(f"register:{get_client_ip(request)}", 10, 300)
    email = payload.email.lower().strip()
    full_name = sanitize_text(payload.full_name)
    pwd_hash = hash_password(payload.password)

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    raw_token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email = %s AND deleted_at IS NULL", (email,))
            if cur.fetchone():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

            cur.execute(
                """
                INSERT INTO users (email, password_hash, full_name, role, is_email_verified, plan_tier)
                VALUES (%s, %s, %s, %s, FALSE, 'free')
                RETURNING id
                """,
                (email, pwd_hash, full_name, payload.role),
            )
            user_id = str(cur.fetchone()["id"])

            cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s)", (user_id,))
            cur.execute("INSERT INTO subscriptions (user_id, plan_tier, docs_limit, ai_daily_limit, compiler_daily_limit) VALUES (%s, 'free', 15, 50, 40)", (user_id,))
            cur.execute(
                """
                INSERT INTO email_verifications (user_id, email, otp_hash, token_hash, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, email, hash_token(otp_code), hash_token(raw_token), expires),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, category, link_path)
                VALUES (%s, 'Welcome to Learnova!', 'Complete your onboarding profile to personalize your AI Tutor and Study Planner.', 'system', '/onboarding')
                """,
                (user_id,),
            )
        conn.commit()

    settings = get_settings()
    base_url = str(request.base_url).rstrip("/") if request.headers.get("host") else settings.APP_URL
    if settings.APP_URL and "localhost" not in settings.APP_URL:
        base_url = settings.APP_URL
    verify_url = f"{base_url}/verify-email?token={raw_token}&email={email}"

    email_sent = False
    email_error = None
    try:
        send_verification_email(email, full_name, otp_code, verify_url)
        email_sent = True
    except Exception as exc:
        email_error = str(exc)

    write_audit_log(user_id, "user.register", "user", user_id, get_client_ip(request), {"role": payload.role, "email_sent": email_sent})
    return {
        "message": "Registration successful. Please check your inbox for the verification code.",
        "user_id": user_id,
        "email": email,
        "email_sent": email_sent,
        "email_error": email_error,
    }


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, request: Request, response: Response):
    check_rate_limit(f"verify:{get_client_ip(request)}", 15, 300)
    if not payload.token and not (payload.email and payload.otp_code):
        raise HTTPException(status_code=400, detail="Provide either verification token or email + OTP code.")

    with get_db() as conn:
        with conn.cursor() as cur:
            if payload.token:
                cur.execute(
                    """
                    SELECT ev.id, ev.user_id, ev.expires_at, ev.verified_at, u.role, u.email, u.full_name
                    FROM email_verifications ev
                    JOIN users u ON u.id = ev.user_id
                    WHERE ev.token_hash = %s
                    ORDER BY ev.created_at DESC LIMIT 1
                    """,
                    (hash_token(payload.token),),
                )
            else:
                cur.execute(
                    """
                    SELECT ev.id, ev.user_id, ev.expires_at, ev.verified_at, u.role, u.email, u.full_name
                    FROM email_verifications ev
                    JOIN users u ON u.id = ev.user_id
                    WHERE ev.email = %s AND ev.otp_hash = %s
                    ORDER BY ev.created_at DESC LIMIT 1
                    """,
                    (payload.email.lower().strip(), hash_token(payload.otp_code.strip())),
                )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=400, detail="Invalid verification code or token.")
            if row["verified_at"] is not None:
                raise HTTPException(status_code=400, detail="Email is already verified. You can sign in.")
            if row["expires_at"] < datetime.now(timezone.utc):
                raise HTTPException(status_code=400, detail="Verification code expired. Please request a new one.")

            user_id = str(row["user_id"])
            cur.execute("UPDATE email_verifications SET verified_at = NOW() WHERE id = %s", (row["id"],))
            cur.execute("UPDATE users SET is_email_verified = TRUE, updated_at = NOW() WHERE id = %s", (user_id,))
        conn.commit()

    access = _issue_session(user_id, row["role"], row["email"], request, response)
    write_audit_log(user_id, "user.verify_email", "user", user_id, get_client_ip(request))
    return {"verified": True, "access_token": access, "message": "Email verified successfully."}


@router.post("/resend-verification")
def resend_verification(payload: ResendVerificationRequest, request: Request):
    check_rate_limit(f"resend:{get_client_ip(request)}", 5, 300)
    email = payload.email.lower().strip()
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    raw_token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, full_name, is_email_verified FROM users WHERE email = %s AND deleted_at IS NULL", (email,))
            u = cur.fetchone()
            if not u:
                return {"message": "If an account exists for that email, a verification code has been sent."}
            if u["is_email_verified"]:
                return {"message": "Email is already verified."}
            cur.execute(
                """
                INSERT INTO email_verifications (user_id, email, otp_hash, token_hash, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (u["id"], email, hash_token(otp_code), hash_token(raw_token), expires),
            )
        conn.commit()

    settings = get_settings()
    verify_url = f"{settings.APP_URL}/verify-email?token={raw_token}&email={email}"
    send_verification_email(email, u["full_name"], otp_code, verify_url)
    return {"message": "A new verification code has been sent to your email."}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response):
    check_rate_limit(f"login:{get_client_ip(request)}", 20, 300)
    email = payload.email.lower().strip()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, email, password_hash, full_name, role, is_email_verified, is_active, onboarding_completed
                FROM users WHERE email = %s AND deleted_at IS NULL
                """,
                (email,),
            )
            user = cur.fetchone()
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been suspended.")
    if not user["is_email_verified"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified yet. Please verify your email using the OTP code sent to your inbox.",
        )

    user_id = str(user["id"])
    access = _issue_session(user_id, user["role"], user["email"], request, response)
    write_audit_log(user_id, "user.login", "user", user_id, get_client_ip(request))
    return {
        "access_token": access,
        "user": {
            "id": user_id,
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "onboarding_completed": user["onboarding_completed"],
        },
    }


@router.post("/logout")
def logout(request: Request, response: Response):
    refresh_raw = request.cookies.get("learnova_refresh")
    if refresh_raw:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE user_sessions SET revoked_at = NOW() WHERE refresh_token_hash = %s",
                    (hash_token(refresh_raw),),
                )
            conn.commit()
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request):
    check_rate_limit(f"forgot:{get_client_ip(request)}", 8, 300)
    email = payload.email.lower().strip()
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    raw_token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=20)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, full_name FROM users WHERE email = %s AND deleted_at IS NULL", (email,))
            u = cur.fetchone()
            if not u:
                return {"message": "If an account exists, a password reset code has been sent."}
            cur.execute(
                """
                INSERT INTO password_resets (user_id, otp_hash, token_hash, expires_at)
                VALUES (%s, %s, %s, %s)
                """,
                (u["id"], hash_token(otp_code), hash_token(raw_token), expires),
            )
        conn.commit()

    settings = get_settings()
    reset_url = f"{settings.APP_URL}/reset-password?token={raw_token}&email={email}"
    send_password_reset_email(email, u["full_name"], otp_code, reset_url)
    return {"message": "Password reset instructions have been sent to your email."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request):
    check_rate_limit(f"reset:{get_client_ip(request)}", 10, 300)
    if not payload.token and not (payload.email and payload.otp_code):
        raise HTTPException(status_code=400, detail="Provide reset token or email + OTP code.")

    with get_db() as conn:
        with conn.cursor() as cur:
            if payload.token:
                cur.execute(
                    "SELECT id, user_id, expires_at, used_at FROM password_resets WHERE token_hash = %s ORDER BY created_at DESC LIMIT 1",
                    (hash_token(payload.token),),
                )
            else:
                cur.execute(
                    """
                    SELECT pr.id, pr.user_id, pr.expires_at, pr.used_at
                    FROM password_resets pr
                    JOIN users u ON u.id = pr.user_id
                    WHERE u.email = %s AND pr.otp_hash = %s
                    ORDER BY pr.created_at DESC LIMIT 1
                    """,
                    (payload.email.lower().strip(), hash_token(payload.otp_code.strip())),
                )
            row = cur.fetchone()
            if not row or row["used_at"] is not None or row["expires_at"] < datetime.now(timezone.utc):
                raise HTTPException(status_code=400, detail="Invalid or expired password reset code.")

            cur.execute("UPDATE users SET password_hash = %s, updated_at = NOW() WHERE id = %s", (hash_password(payload.new_password), row["user_id"]))
            cur.execute("UPDATE password_resets SET used_at = NOW() WHERE id = %s", (row["id"],))
            cur.execute("UPDATE user_sessions SET revoked_at = NOW() WHERE user_id = %s", (row["user_id"],))
        conn.commit()
    write_audit_log(str(row["user_id"]), "user.reset_password", "user", str(row["user_id"]), get_client_ip(request))
    return {"message": "Password reset successfully. Please sign in with your new password."}


@router.get("/session")
def get_session_status(request: Request, response: Response):
    if not request.cookies.get("learnova_access") and not request.cookies.get("learnova_refresh") and not request.headers.get("authorization"):
        return {"authenticated": False, "user": None, "limits": None}
    try:
        user = get_current_user(request, response)
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT docs_limit, ai_daily_limit, compiler_daily_limit FROM subscriptions WHERE user_id = %s", (user["id"],))
                sub = cur.fetchone() or {"docs_limit": 15, "ai_daily_limit": 50, "compiler_daily_limit": 40}
        return {"authenticated": True, "user": user, "limits": sub}
    except HTTPException:
        return {"authenticated": False, "user": None, "limits": None}


@router.get("/me")
def get_me(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT docs_limit, ai_daily_limit, compiler_daily_limit FROM subscriptions WHERE user_id = %s", (user["id"],))
            sub = cur.fetchone() or {"docs_limit": 15, "ai_daily_limit": 50, "compiler_daily_limit": 40}
    return {"user": user, "limits": sub}


@router.post("/onboarding")
def complete_onboarding(payload: OnboardingProfileRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            if payload.full_name:
                cur.execute("UPDATE users SET full_name = %s WHERE id = %s", (sanitize_text(payload.full_name), user["id"]))
            cur.execute(
                """
                UPDATE user_profiles SET
                    educational_level = %s,
                    institution = %s,
                    course_or_degree = %s,
                    subjects_of_interest = %s::jsonb,
                    learning_goals = %s,
                    preferred_explanation_level = %s,
                    daily_study_minutes = %s,
                    preferred_study_time = %s,
                    theme_preference = %s,
                    timezone = %s,
                    updated_at = NOW()
                WHERE user_id = %s
                """,
                (
                    sanitize_text(payload.educational_level),
                    sanitize_text(payload.institution or ""),
                    sanitize_text(payload.course_or_degree or ""),
                    json.dumps(payload.subjects_of_interest),
                    sanitize_text(payload.learning_goals or ""),
                    payload.preferred_explanation_level,
                    payload.daily_study_minutes,
                    sanitize_text(payload.preferred_study_time),
                    payload.theme_preference,
                    payload.timezone,
                    user["id"],
                ),
            )
            cur.execute("UPDATE users SET onboarding_completed = TRUE, updated_at = NOW() WHERE id = %s", (user["id"],))
            # Auto-create initial subjects if user doesn't have any yet
            cur.execute("SELECT COUNT(*) AS c FROM subjects WHERE user_id = %s AND deleted_at IS NULL", (user["id"],))
            if int(cur.fetchone()["c"]) == 0 and payload.subjects_of_interest:
                colors = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ec4899", "#8b5cf6"]
                for idx, subj_name in enumerate(payload.subjects_of_interest[:6]):
                    if subj_name.strip():
                        cur.execute(
                            "INSERT INTO subjects (user_id, name, color) VALUES (%s, %s, %s)",
                            (user["id"], sanitize_text(subj_name), colors[idx % len(colors)]),
                        )
        conn.commit()
    return {"message": "Onboarding saved.", "onboarding_completed": True}


@router.patch("/profile")
def update_profile(payload: UpdateProfileRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            if payload.full_name is not None:
                cur.execute("UPDATE users SET full_name = %s, updated_at = NOW() WHERE id = %s", (sanitize_text(payload.full_name), user["id"]))
            if payload.avatar_url is not None:
                cur.execute("UPDATE users SET avatar_url = %s, updated_at = NOW() WHERE id = %s", (payload.avatar_url.strip(), user["id"]))

            updates: list[str] = []
            params: list[Any] = []
            field_map = {
                "educational_level": payload.educational_level,
                "institution": payload.institution,
                "course_or_degree": payload.course_or_degree,
                "learning_goals": payload.learning_goals,
                "preferred_explanation_level": payload.preferred_explanation_level,
                "daily_study_minutes": payload.daily_study_minutes,
                "preferred_study_time": payload.preferred_study_time,
                "theme_preference": payload.theme_preference,
                "timezone": payload.timezone,
            }
            for col, val in field_map.items():
                if val is not None:
                    updates.append(f"{col} = %s")
                    params.append(sanitize_text(val) if isinstance(val, str) else val)
            if payload.subjects_of_interest is not None:
                updates.append("subjects_of_interest = %s::jsonb")
                params.append(json.dumps(payload.subjects_of_interest))
            if updates:
                updates.append("updated_at = NOW()")
                params.append(user["id"])
                cur.execute(f"UPDATE user_profiles SET {', '.join(updates)} WHERE user_id = %s", params)
        conn.commit()
    return {"message": "Profile updated permanently."}


@router.get("/sessions")
def list_sessions(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_agent, ip_address, expires_at, revoked_at, created_at, last_used_at
                FROM user_sessions WHERE user_id = %s ORDER BY last_used_at DESC LIMIT 20
                """,
                (user["id"],),
            )
            sessions = cur.fetchall()
    return {"sessions": sessions}


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user_sessions SET revoked_at = NOW() WHERE id = %s AND user_id = %s",
                (session_id, user["id"]),
            )
        conn.commit()
    return {"message": "Session revoked."}


@router.delete("/account")
def delete_account(response: Response, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET deleted_at = NOW(), is_active = FALSE WHERE id = %s", (user["id"],))
            cur.execute("UPDATE user_sessions SET revoked_at = NOW() WHERE user_id = %s", (user["id"],))
        conn.commit()
    clear_auth_cookies(response)
    write_audit_log(user["id"], "user.delete_account", "user", user["id"])
    return {"message": "Account scheduled for deletion and all sessions revoked."}
