from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import check_rate_limit, get_client_ip, get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json, generate_text
from services.compiler_service import check_compiler_quota, execute_in_sandbox
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/coding", tags=["Coding Lab"])


class RunCodeRequest(BaseModel):
    language: str = Field(pattern="^(python|c|cpp|java)$")
    source_code: str = Field(min_length=1, max_length=65536)
    stdin: str = Field(default="", max_length=32768)
    problem_id: str | None = None


class CustomTestCase(BaseModel):
    input_data: str = ""
    expected_output: str = ""


class SubmitProblemRequest(BaseModel):
    language: str = Field(pattern="^(python|c|cpp|java)$")
    source_code: str = Field(min_length=1, max_length=65536)
    custom_tests: list[CustomTestCase] = Field(default_factory=list)
    solving_seconds: int = 0


class SaveProgramRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    language: str = Field(pattern="^(python|c|cpp|java)$")
    source_code: str = Field(min_length=1, max_length=65536)
    custom_stdin: str = ""
    problem_id: str | None = None


class CodingAssistantRequest(BaseModel):
    action: str = Field(pattern="^(explain|debug|optimise|find_errors|generate_tests|convert|complexity|hint)$")
    language: str = Field(pattern="^(python|c|cpp|java)$")
    source_code: str = Field(min_length=1, max_length=65536)
    target_language: str | None = Field(default=None, pattern="^(python|c|cpp|java)$")
    error_output: str | None = ""
    problem_statement: str | None = ""


@router.get("/languages")
def list_languages():
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT slug, name, file_extension, starter_template FROM coding_languages ORDER BY id")
            langs = cur.fetchall()
    return {"languages": langs}


@router.get("/problems")
def list_problems(
    category: str | None = None,
    difficulty: str | None = None,
    q: str | None = None,
    user: dict[str, Any] = Depends(get_current_user),
):
    filters = ["1=1"]
    params: list[Any] = []
    if category and category != "All":
        filters.append("p.category = %s")
        params.append(category)
    if difficulty and difficulty != "All":
        filters.append("p.difficulty = %s")
        params.append(difficulty)
    if q:
        filters.append("(p.title ILIKE %s OR p.category ILIKE %s OR p.statement ILIKE %s)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT p.*,
                    EXISTS(SELECT 1 FROM code_submissions cs WHERE cs.problem_id = p.id AND cs.user_id = %s AND cs.status = 'Accepted') AS solved
                FROM coding_problems p
                WHERE {' AND '.join(filters)}
                ORDER BY CASE p.difficulty WHEN 'Beginner' THEN 1 WHEN 'Easy' THEN 2 WHEN 'Medium' THEN 3 WHEN 'Hard' THEN 4 ELSE 5 END, p.title
                """,
                [user["id"], *params],
            )
            problems = cur.fetchall()
            cur.execute("SELECT DISTINCT category FROM coding_problems ORDER BY category")
            categories = [r["category"] for r in cur.fetchall()]
    for p in problems:
        p["id"] = str(p["id"])
    return {"problems": problems, "categories": categories}


@router.get("/problems/{problem_id}")
def get_problem(problem_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM coding_problems WHERE id = %s", (problem_id,))
            prob = cur.fetchone()
            if not prob:
                raise HTTPException(status_code=404, detail="Problem not found.")
            cur.execute(
                "SELECT id, input_data, expected_output, order_index FROM coding_test_cases WHERE problem_id = %s AND is_hidden = FALSE ORDER BY order_index",
                (problem_id,),
            )
            public_tests = cur.fetchall()
    prob["id"] = str(prob["id"])
    for t in public_tests:
        t["id"] = str(t["id"])
    return {"problem": prob, "public_tests": public_tests}


@router.post("/run")
def run_code(payload: RunCodeRequest, request: Request, user: dict[str, Any] = Depends(get_current_user)):
    check_rate_limit(f"compile:{user['id']}", 20, 60)
    check_compiler_quota(user["id"], user["plan_tier"])

    res = execute_in_sandbox(payload.language, payload.source_code, payload.stdin)

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO code_submissions
                    (user_id, problem_id, language_slug, source_code, stdin_data, stdout_data, stderr_data, compile_output, status, execution_time_ms, memory_kb)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    user["id"],
                    payload.problem_id or None,
                    payload.language,
                    payload.source_code,
                    payload.stdin,
                    res["stdout"],
                    res["stderr"],
                    res["compile_output"],
                    res["status"],
                    res["execution_time_ms"],
                    res["memory_kb"],
                ),
            )
            sub_id = str(cur.fetchone()["id"])
        conn.commit()
    award_xp_and_check_achievements(user["id"], 5, "code_run")
    return {"submission_id": sub_id, **res}


def _normalize_output(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


@router.post("/problems/{problem_id}/submit")
def submit_problem(problem_id: str, payload: SubmitProblemRequest, request: Request, user: dict[str, Any] = Depends(get_current_user)):
    check_rate_limit(f"submit_code:{user['id']}", 15, 60)
    check_compiler_quota(user["id"], user["plan_tier"])

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title FROM coding_problems WHERE id = %s", (problem_id,))
            prob = cur.fetchone()
            if not prob:
                raise HTTPException(status_code=404, detail="Problem not found.")
            cur.execute("SELECT * FROM coding_test_cases WHERE problem_id = %s ORDER BY order_index", (problem_id,))
            db_tests = cur.fetchall()

    all_tests = [
        {"input_data": t["input_data"], "expected_output": t["expected_output"], "is_hidden": bool(t["is_hidden"])}
        for t in db_tests
    ] + [
        {"input_data": ct.input_data, "expected_output": ct.expected_output, "is_hidden": False}
        for ct in payload.custom_tests
    ]

    if not all_tests:
        raise HTTPException(status_code=400, detail="No test cases available.")

    case_results: list[dict[str, Any]] = []
    passed = 0
    total_time = 0.0
    max_mem = 0
    overall_status = "Accepted"
    last_stdout = ""
    last_stderr = ""
    last_compile = ""

    for idx, tc in enumerate(all_tests):
        res = execute_in_sandbox(payload.language, payload.source_code, tc["input_data"])
        last_stdout = res["stdout"]
        last_stderr = res["stderr"]
        last_compile = res["compile_output"]
        if res["execution_time_ms"]:
            total_time += res["execution_time_ms"]
        if res["memory_kb"]:
            max_mem = max(max_mem, res["memory_kb"])

        actual_norm = _normalize_output(res["stdout"])
        expected_norm = _normalize_output(tc["expected_output"])
        case_passed = res["is_success"] and (actual_norm == expected_norm)
        if case_passed:
            passed += 1
        elif overall_status == "Accepted":
            overall_status = res["status"] if not res["is_success"] else "Wrong Answer"

        case_results.append(
            {
                "test_number": idx + 1,
                "is_hidden": tc["is_hidden"],
                "passed": case_passed,
                "status": res["status"] if not res["is_success"] else ("Passed" if case_passed else "Wrong Answer"),
                "input": "(Hidden)" if tc["is_hidden"] else tc["input_data"],
                "expected_output": "(Hidden)" if tc["is_hidden"] else tc["expected_output"],
                "actual_output": "(Hidden)" if tc["is_hidden"] else res["stdout"],
                "stderr": res["stderr"],
                "compile_output": res["compile_output"],
                "execution_time_ms": res["execution_time_ms"],
                "memory_kb": res["memory_kb"],
            }
        )
        # Stop early on compilation error
        if res["status_id"] == 6:
            overall_status = "Compilation Error"
            break

    avg_time = round(total_time / max(1, len(case_results)), 2)
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO code_submissions
                    (user_id, problem_id, language_slug, source_code, stdout_data, stderr_data, compile_output, status, execution_time_ms, memory_kb, passed_tests, total_tests, solving_seconds)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    user["id"],
                    problem_id,
                    payload.language,
                    payload.source_code,
                    last_stdout,
                    last_stderr,
                    last_compile,
                    overall_status,
                    avg_time,
                    max_mem or None,
                    passed,
                    len(all_tests),
                    payload.solving_seconds,
                ),
            )
            sub_id = str(cur.fetchone()["id"])
        conn.commit()

    unlocked = award_xp_and_check_achievements(user["id"], 35 if overall_status == "Accepted" else 5, "code_submit")
    return {
        "submission_id": sub_id,
        "status": overall_status,
        "passed_tests": passed,
        "total_tests": len(all_tests),
        "avg_execution_time_ms": avg_time,
        "max_memory_kb": max_mem or None,
        "results": case_results,
        "unlocked_achievements": unlocked,
    }


@router.get("/saved")
def list_saved_programs(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM saved_programs WHERE user_id = %s ORDER BY updated_at DESC", (user["id"],))
            rows = cur.fetchall()
            cur.execute(
                """
                SELECT cs.*, cp.title AS problem_title
                FROM code_submissions cs
                LEFT JOIN coding_problems cp ON cp.id = cs.problem_id
                WHERE cs.user_id = %s
                ORDER BY cs.created_at DESC LIMIT 30
                """,
                (user["id"],),
            )
            subs = cur.fetchall()
    for r in rows:
        r["id"] = str(r["id"])
    for s in subs:
        s["id"] = str(s["id"])
    return {"saved_programs": rows, "recent_submissions": subs}


@router.post("/saved")
def save_program(payload: SaveProgramRequest, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO saved_programs (user_id, problem_id, title, language_slug, source_code, custom_stdin)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
                """,
                (user["id"], payload.problem_id or None, sanitize_text(payload.title), payload.language, payload.source_code, payload.custom_stdin),
            )
            prog = cur.fetchone()
        conn.commit()
    prog["id"] = str(prog["id"])
    return {"program": prog}


@router.delete("/saved/{program_id}")
def delete_saved_program(program_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM saved_programs WHERE id = %s AND user_id = %s", (program_id, user["id"]))
        conn.commit()
    return {"message": "Saved program deleted."}


@router.get("/stats")
def get_coding_stats(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_runs FROM code_submissions WHERE user_id = %s", (user["id"],))
            total_runs = int(cur.fetchone()["total_runs"])
            cur.execute("SELECT COUNT(DISTINCT problem_id) AS attempted FROM code_submissions WHERE user_id = %s AND problem_id IS NOT NULL", (user["id"],))
            attempted = int(cur.fetchone()["attempted"])
            cur.execute("SELECT COUNT(DISTINCT problem_id) AS solved FROM code_submissions WHERE user_id = %s AND problem_id IS NOT NULL AND status = 'Accepted'", (user["id"],))
            solved = int(cur.fetchone()["solved"])
            cur.execute("SELECT COALESCE(AVG(NULLIF(solving_seconds, 0)), 0) AS avg_sec FROM code_submissions WHERE user_id = %s AND status = 'Accepted'", (user["id"],))
            avg_sec = round(float(cur.fetchone()["avg_sec"] or 0), 1)
            cur.execute(
                """
                SELECT language_slug, COUNT(*) AS runs,
                       SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS accepted
                FROM code_submissions WHERE user_id = %s GROUP BY language_slug
                """,
                (user["id"],),
            )
            by_lang = cur.fetchall()
            cur.execute(
                """
                SELECT cp.difficulty, COUNT(DISTINCT cs.problem_id) AS solved
                FROM code_submissions cs
                JOIN coding_problems cp ON cp.id = cs.problem_id
                WHERE cs.user_id = %s AND cs.status = 'Accepted'
                GROUP BY cp.difficulty
                """,
                (user["id"],),
            )
            by_diff = cur.fetchall()
    accuracy = round((solved / attempted) * 100, 1) if attempted > 0 else 0.0
    return {
        "total_runs": total_runs,
        "problems_attempted": attempted,
        "problems_solved": solved,
        "accuracy_pct": accuracy,
        "avg_solving_seconds": avg_sec,
        "by_language": by_lang,
        "by_difficulty": by_diff,
    }


@router.post("/assistant")
def ai_coding_assistant(payload: CodingAssistantRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])

    action_prompts = {
        "explain": "Explain this code clearly line-by-line and summarize what it accomplishes.",
        "debug": f"Identify bugs and explain how to fix them. Error output (if any): {payload.error_output or 'None'}. Also return clean corrected code.",
        "optimise": "Suggest algorithmic and readability optimizations without changing expected behavior, and provide an improved version.",
        "find_errors": f"Inspect for syntax errors, edge-case crashes, off-by-one bugs, and memory/timeout risks. Error output: {payload.error_output or 'None'}.",
        "generate_tests": "Generate 5 useful edge-case test inputs and expected outputs for this program.",
        "convert": f"Convert this {payload.language} code cleanly to {payload.target_language or 'python'}, preserving logic and I/O format.",
        "complexity": "Analyze exact Time Complexity and Space Complexity with step-by-step justification.",
        "hint": "Give progressive hints and different approaches WITHOUT giving away the complete final solution.",
    }

    prompt = (
        f"Language: {payload.language}\n"
        f"Task: {action_prompts[payload.action]}\n"
        + (f"Problem Context:\n{payload.problem_statement}\n" if payload.problem_statement else "")
        + f"\nCODE:\n```{payload.language}\n{payload.source_code}\n```\n\n"
        "Return strict JSON: `{\"explanation\": string, \"suggested_code\": string (empty if hint/explain/complexity), "
        "\"suggested_language\": string, \"time_complexity\": string, \"space_complexity\": string, "
        "\"test_cases\": [{\"input\": string, \"expected_output\": string, \"reason\": string}]}`."
    )

    res = generate_json(
        prompt=prompt,
        system_instruction="You are Learnova's Senior Coding Mentor. Never silently replace user code; provide clear explanation and optional suggested_code.",
        user_id=user["id"],
        feature=f"coding_ai_{payload.action}",
    )["data"]
    return {"assistant": res}
