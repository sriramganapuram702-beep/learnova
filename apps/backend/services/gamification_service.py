from datetime import date, timedelta
from core.database import get_db


def award_xp_and_check_achievements(user_id: str, xp_delta: int, activity_type: str | None = None) -> list[str]:
    unlocked: list[str] = []
    today = date.today()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT xp_points, level, current_streak, longest_streak, last_active_date FROM users WHERE id = %s",
                (user_id,),
            )
            u = cur.fetchone()
            if not u:
                return []

            new_xp = int(u["xp_points"]) + max(0, xp_delta)
            new_level = max(1, (new_xp // 250) + 1)
            last_date = u["last_active_date"]
            streak = int(u["current_streak"])
            if last_date is None:
                streak = 1
            elif last_date == today:
                streak = max(1, streak)
            elif last_date == today - timedelta(days=1):
                streak += 1
            else:
                streak = 1
            longest = max(int(u["longest_streak"]), streak)

            cur.execute(
                """
                UPDATE users
                SET xp_points = %s, level = %s, current_streak = %s, longest_streak = %s, last_active_date = %s, updated_at = NOW()
                WHERE id = %s
                """,
                (new_xp, new_level, streak, longest, today, user_id),
            )

            # Evaluate milestone unlocks from actual database counts
            checks: list[str] = []
            if streak >= 7:
                checks.append("streak_7")

            cur.execute("SELECT COUNT(*) AS c FROM documents WHERE user_id = %s AND deleted_at IS NULL AND processing_status = 'completed'", (user_id,))
            doc_cnt = int(cur.fetchone()["c"])
            if doc_cnt >= 1:
                checks.append("first_document")
            if doc_cnt >= 5:
                checks.append("five_documents")

            cur.execute("SELECT COUNT(*) AS c FROM chat_messages m JOIN conversations c ON c.id = m.conversation_id WHERE c.user_id = %s AND m.role = 'user'", (user_id,))
            if int(cur.fetchone()["c"]) >= 1:
                checks.append("first_tutor_chat")

            cur.execute("SELECT COUNT(*) AS c, COALESCE(MAX(accuracy_pct), 0) AS mx FROM quiz_attempts WHERE user_id = %s", (user_id,))
            qa = cur.fetchone()
            if int(qa["c"]) >= 1:
                checks.append("first_quiz")
            if float(qa["mx"]) >= 90:
                checks.append("quiz_master_90")

            cur.execute("SELECT COUNT(*) AS c, COUNT(DISTINCT language_slug) AS langs FROM code_submissions WHERE user_id = %s", (user_id,))
            cs = cur.fetchone()
            if int(cs["c"]) >= 1:
                checks.append("first_code_run")
            if int(cs["langs"]) >= 2:
                checks.append("polyglot_coder")

            cur.execute("SELECT COUNT(DISTINCT problem_id) AS c FROM code_submissions WHERE user_id = %s AND problem_id IS NOT NULL AND status = 'Accepted'", (user_id,))
            if int(cur.fetchone()["c"]) >= 5:
                checks.append("code_solver_5")

            cur.execute("SELECT COUNT(*) AS c FROM flashcard_reviews WHERE user_id = %s", (user_id,))
            if int(cur.fetchone()["c"]) >= 10:
                checks.append("flashcard_streak_10")

            cur.execute("SELECT COUNT(*) AS c FROM exam_attempts WHERE user_id = %s AND status IN ('submitted', 'reviewed')", (user_id,))
            if int(cur.fetchone()["c"]) >= 1:
                checks.append("exam_finisher")

            for code in checks:
                cur.execute("SELECT id, title, xp_reward FROM achievements WHERE code = %s", (code,))
                ach = cur.fetchone()
                if not ach:
                    continue
                cur.execute(
                    """
                    INSERT INTO user_achievements (user_id, achievement_id)
                    VALUES (%s, %s)
                    ON CONFLICT (user_id, achievement_id) DO NOTHING
                    RETURNING id
                    """,
                    (user_id, ach["id"]),
                )
                inserted = cur.fetchone()
                if inserted:
                    unlocked.append(ach["title"])
                    cur.execute("UPDATE users SET xp_points = xp_points + %s WHERE id = %s", (ach["xp_reward"], user_id))
                    cur.execute(
                        """
                        INSERT INTO notifications (user_id, title, message, category, link_path)
                        VALUES (%s, %s, %s, 'achievement', '/achievements')
                        """,
                        (user_id, f"Badge Unlocked: {ach['title']}", f"You earned +{ach['xp_reward']} XP!"),
                    )

        conn.commit()
    return unlocked
