import base64
from typing import Any
import httpx
from fastapi import HTTPException, status
from core.config import get_settings
from core.database import get_db

MAX_SOURCE_BYTES = 64 * 1024  # 64 KB source cap
MAX_STDIN_BYTES = 32 * 1024   # 32 KB stdin cap

LANGUAGE_ID_MAP = {
    "python": 109,  # Python 3.13.2
    "c": 103,       # C (GCC 14.1.0)
    "cpp": 105,     # C++ (GCC 14.1.0)
    "java": 91,     # Java (JDK 17.0.6)
}


def check_compiler_quota(user_id: str, plan_tier: str) -> None:
    if plan_tier == "admin":
        return
    limit = 500 if plan_tier == "premium" else 40
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT compiler_daily_limit FROM subscriptions WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            if row and row["compiler_daily_limit"]:
                limit = int(row["compiler_daily_limit"])
            cur.execute(
                "SELECT COUNT(*) AS c FROM code_submissions WHERE user_id = %s AND created_at >= CURRENT_DATE",
                (user_id,),
            )
            used = int(cur.fetchone()["c"])
    if used >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Daily compiler execution limit ({limit}) reached for your {plan_tier} plan.",
        )


def execute_in_sandbox(language_slug: str, source_code: str, stdin_data: str = "") -> dict[str, Any]:
    """Execute user-submitted code in an isolated Judge0 sandbox container (never on app server)."""
    slug = language_slug.lower().strip()
    if slug not in LANGUAGE_ID_MAP:
        raise HTTPException(status_code=400, detail=f"Unsupported language '{language_slug}'. Supported: python, c, cpp, java.")
    if not source_code.strip():
        raise HTTPException(status_code=400, detail="Source code cannot be empty.")
    if len(source_code.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise HTTPException(status_code=413, detail="Source code exceeds 64 KB size limit.")
    if len(stdin_data.encode("utf-8")) > MAX_STDIN_BYTES:
        raise HTTPException(status_code=413, detail="Standard input exceeds 32 KB size limit.")

    settings = get_settings()
    if not settings.JUDGE0_API_URL:
        raise HTTPException(
            status_code=503,
            detail="Code execution sandbox provider is not configured.",
        )

    headers = {"Content-Type": "application/json", "User-Agent": "Learnova-Compiler/1.0"}
    if settings.JUDGE0_API_KEY:
        if "rapidapi" in settings.JUDGE0_API_URL:
            headers["X-RapidAPI-Key"] = settings.JUDGE0_API_KEY
        else:
            headers["X-Auth-Token"] = settings.JUDGE0_API_KEY

    payload = {
        "language_id": LANGUAGE_ID_MAP[slug],
        "source_code": base64.b64encode(source_code.encode("utf-8")).decode("ascii"),
        "stdin": base64.b64encode(stdin_data.encode("utf-8")).decode("ascii"),
        "cpu_time_limit": 5.0,
        "wall_time_limit": 10.0,
        "memory_limit": 256000,
        "enable_network": False,
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{settings.JUDGE0_API_URL}/submissions/",
                params={"base64_encoded": "true", "wait": "true"},
                headers=headers,
                json=payload,
            )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Compiler sandbox service is currently unreachable: {exc}",
        )

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=503,
            detail=f"Compiler sandbox returned error ({resp.status_code}): {resp.text[:250]}",
        )

    data = resp.json()

    def _b64(field: str) -> str:
        val = data.get(field)
        if not val:
            return ""
        return base64.b64decode(val).decode("utf-8", errors="replace")

    status_obj = data.get("status") or {}
    status_desc = status_obj.get("description") or "Unknown"
    status_id = int(status_obj.get("id") or 0)

    stdout = _b64("stdout")[:65536]
    stderr = _b64("stderr")[:32768]
    compile_out = _b64("compile_output")[:32768]
    time_sec = float(data["time"]) if data.get("time") is not None else None
    memory_kb = int(data["memory"]) if data.get("memory") is not None else None

    return {
        "status_id": status_id,
        "status": status_desc,
        "stdout": stdout,
        "stderr": stderr,
        "compile_output": compile_out,
        "execution_time_ms": round(time_sec * 1000, 2) if time_sec is not None else None,
        "memory_kb": memory_kb,
        "is_success": status_id == 3,
    }
