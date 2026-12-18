import io
import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from core.database import get_db
from core.security import create_access_token, hash_password
from main import app


def _create_verified_user(role: str = "student") -> tuple[str, str, dict[str, str]]:
    uid = str(uuid.uuid4())
    email = f"test_{uid[:8]}@learnova.app"
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (id, email, password_hash, full_name, role, is_email_verified, onboarding_completed, plan_tier)
                VALUES (%s, %s, %s, %s, %s, TRUE, TRUE, 'free')
                """,
                (uid, email, hash_password("TestPass123!"), f"Test {role.title()}", role),
            )
            cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s)", (uid,))
            cur.execute("INSERT INTO subscriptions (user_id, plan_tier) VALUES (%s, 'free')", (uid,))
        conn.commit()
    token = create_access_token(uid, role, email)
    return uid, email, {"Authorization": f"Bearer {token}"}


def _cleanup_user(uid: str) -> None:
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s", (uid,))
        conn.commit()


def test_health_and_languages():
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["database"] == "connected"

        langs = client.get("/api/v1/coding/languages")
        assert langs.status_code == 200
        slugs = {l["slug"] for l in langs.json()["languages"]}
        assert {"python", "c", "cpp", "java"}.issubset(slugs)


def test_auth_login_invalid_and_rbac_isolation():
    uid, email, headers = _create_verified_user("student")
    uid2, _, headers2 = _create_verified_user("student")
    try:
        with TestClient(app) as client:
            # Valid login
            ok = client.post("/api/v1/auth/login", json={"email": email, "password": "TestPass123!"})
            assert ok.status_code == 200
            assert ok.json()["user"]["email"] == email

            # Invalid credentials
            bad = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword"})
            assert bad.status_code == 401

            # Unauthenticated check (fresh client without login cookies)
            with TestClient(app) as anon_client:
                sess = anon_client.get("/api/v1/auth/session")
                assert sess.status_code == 200
                assert sess.json()["authenticated"] is False
                unauth = anon_client.get("/api/v1/analytics/dashboard")
                assert unauth.status_code == 401

            # Admin endpoint forbidden to student
            adm = client.get("/api/v1/admin/overview", headers=headers)
            assert adm.status_code == 403

            # Teacher endpoint forbidden to student
            tch = client.get("/api/v1/teacher/overview", headers=headers)
            assert tch.status_code == 403

            # User data isolation: user 1 creates subject, user 2 cannot view it
            subj = client.post("/api/v1/subjects", json={"name": "Quantum Physics"}, headers=headers)
            assert subj.status_code == 200
            sid = subj.json()["subject"]["id"]
            iso = client.get(f"/api/v1/subjects/{sid}", headers=headers2)
            assert iso.status_code == 404
    finally:
        _cleanup_user(uid)
        _cleanup_user(uid2)


def test_document_upload_rag_tutor_and_delete():
    uid, _, headers = _create_verified_user("student")
    try:
        with TestClient(app) as client:
            # Reject invalid extension
            bad_file = client.post(
                "/api/v1/documents/upload",
                files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
                headers=headers,
            )
            assert bad_file.status_code == 400

            # Upload valid TXT study material
            study_text = (
                b"Binary Search works on sorted arrays in O(log n) time by repeatedly halving the search interval. "
                b"Dijkstra's algorithm finds shortest paths in graphs with non-negative edge weights using a min-heap."
            )
            up = client.post(
                "/api/v1/documents/upload",
                files={"file": ("algorithms_notes.txt", study_text, "text/plain")},
                data={"folder_name": "DSA", "doc_type": "notes"},
                headers=headers,
            )
            assert up.status_code == 200, up.text
            doc_id = up.json()["document"]["id"]
            assert up.json()["processing"]["status"] == "completed"

            # Semantic search finds it
            srch = client.get("/api/v1/documents/search?q=time complexity of binary search", headers=headers)
            assert srch.status_code == 200
            assert len(srch.json()["results"]) >= 1

            # Tutor grounded answer cites uploaded document
            conv = client.post("/api/v1/tutor/conversations", json={"title": "Algo Chat", "mode": "documents"}, headers=headers)
            cid = conv.json()["conversation"]["id"]
            ask = client.post(
                f"/api/v1/tutor/conversations/{cid}/ask",
                json={"question": "What is the time complexity of Binary Search according to my notes?", "mode": "documents"},
                headers=headers,
            )
            assert ask.status_code == 200
            assert len(ask.json()["citations"]) >= 1

            # Delete document
            dele = client.delete(f"/api/v1/documents/{doc_id}", headers=headers)
            assert dele.status_code == 200
    finally:
        _cleanup_user(uid)


def test_compiler_four_languages_and_errors():
    uid, _, headers = _create_verified_user("student")
    try:
        with TestClient(app) as client:
            # 1. Python valid with stdin
            py_ok = client.post(
                "/api/v1/coding/run",
                json={"language": "python", "source_code": "a, b = map(int, input().split())\nprint(a + b)", "stdin": "12 30"},
                headers=headers,
            )
            assert py_ok.status_code == 200
            assert py_ok.json()["is_success"] is True
            assert py_ok.json()["stdout"].strip() == "42"

            # 2. Python syntax/runtime error
            py_err = client.post(
                "/api/v1/coding/run",
                json={"language": "python", "source_code": "print(1 / 0)", "stdin": ""},
                headers=headers,
            )
            assert py_err.status_code == 200
            assert py_err.json()["is_success"] is False
            assert "ZeroDivisionError" in py_err.json()["stderr"]

            # 3. C valid + compile error
            c_ok = client.post(
                "/api/v1/coding/run",
                json={"language": "c", "source_code": '#include <stdio.h>\nint main(){int x; scanf("%d",&x); printf("%d", x*2); return 0;}', "stdin": "21"},
                headers=headers,
            )
            assert c_ok.status_code == 200
            assert c_ok.json()["is_success"] is True
            assert c_ok.json()["stdout"].strip() == "42"

            c_err = client.post(
                "/api/v1/coding/run",
                json={"language": "c", "source_code": "int main() { missing_semi }", "stdin": ""},
                headers=headers,
            )
            assert c_err.status_code == 200
            assert c_err.json()["is_success"] is False

            # 4. C++ valid
            cpp_ok = client.post(
                "/api/v1/coding/run",
                json={"language": "cpp", "source_code": "#include <iostream>\nusing namespace std;\nint main(){int a; cin>>a; cout<<a+5; return 0;}", "stdin": "10"},
                headers=headers,
            )
            assert cpp_ok.status_code == 200
            assert cpp_ok.json()["is_success"] is True
            assert cpp_ok.json()["stdout"].strip() == "15"

            # 5. Java valid
            java_ok = client.post(
                "/api/v1/coding/run",
                json={
                    "language": "java",
                    "source_code": "import java.util.*; public class Main { public static void main(String[] a){ Scanner s=new Scanner(System.in); System.out.println(s.nextInt()*3); }}",
                    "stdin": "9",
                },
                headers=headers,
            )
            assert java_ok.status_code == 200
            assert java_ok.json()["is_success"] is True
            assert java_ok.json()["stdout"].strip() == "27"

            # 6. Problem submission with multiple test cases
            probs = client.get("/api/v1/coding/problems", headers=headers).json()["problems"]
            swap_prob = next(p for p in probs if p["slug"] == "swap-and-sum-variables")
            sub = client.post(
                f"/api/v1/coding/problems/{swap_prob['id']}/submit",
                json={"language": "python", "source_code": "a,b=map(int,input().split())\nprint(b*2+a)"},
                headers=headers,
            )
            assert sub.status_code == 200
            assert sub.json()["status"] == "Accepted"
            assert sub.json()["passed_tests"] == sub.json()["total_tests"]
    finally:
        _cleanup_user(uid)


def test_flashcards_sm2_and_planner():
    uid, _, headers = _create_verified_user("student")
    try:
        with TestClient(app) as client:
            deck = client.post("/api/v1/flashcards/decks", json={"title": "Test Deck"}, headers=headers)
            assert deck.status_code == 200
            did = deck.json()["deck"]["id"]

            card = client.post(
                "/api/v1/flashcards/cards",
                json={"deck_id": did, "card_type": "formula", "front_text": "Newton 2nd Law", "back_text": "F = m * a"},
                headers=headers,
            )
            cid = card.json()["card"]["id"]

            rev = client.post(f"/api/v1/flashcards/cards/{cid}/review", json={"rating": "easy"}, headers=headers)
            assert rev.status_code == 200
            assert rev.json()["interval_days"] >= 1
    finally:
        _cleanup_user(uid)


def test_quiz_generate_and_submit_with_and_without_subject():
    uid, _, headers = _create_verified_user("student")
    try:
        with TestClient(app) as client:
            # 1. Quiz without subject_id (tests topic_mastery subject_id IS NULL path)
            gen1 = client.post(
                "/api/v1/assessments/quizzes/generate",
                json={
                    "topic": "Binary Search",
                    "difficulty": "easy",
                    "question_type": "mcq",
                    "num_questions": 2,
                },
                headers=headers,
            )
            assert gen1.status_code == 200, gen1.text
            q1 = gen1.json()["quiz"]
            qs1 = gen1.json()["questions"]
            sub1 = client.post(
                f"/api/v1/assessments/quizzes/{q1['id']}/submit",
                json={
                    "answers": [
                        {"question_id": q["id"], "selected_answer": q["options"][0]["option_key"] if q.get("options") else "A", "time_spent_seconds": 5}
                        for q in qs1
                    ],
                    "time_taken_seconds": 10,
                },
                headers=headers,
            )
            assert sub1.status_code == 200, sub1.text
            assert "accuracy_pct" in sub1.json()

            # 2. Quiz with a created subject_id
            subj = client.post(
                "/api/v1/subjects",
                json={"name": "Algorithms", "code": "CS201"},
                headers=headers,
            )
            assert subj.status_code == 200, subj.text
            sid = subj.json()["subject"]["id"]

            gen2 = client.post(
                "/api/v1/assessments/quizzes/generate",
                json={
                    "subject_id": sid,
                    "topic": "Merge Sort",
                    "difficulty": "medium",
                    "question_type": "mcq",
                    "num_questions": 2,
                },
                headers=headers,
            )
            assert gen2.status_code == 200, gen2.text
            q2 = gen2.json()["quiz"]
            qs2 = gen2.json()["questions"]
            sub2 = client.post(
                f"/api/v1/assessments/quizzes/{q2['id']}/submit",
                json={
                    "answers": [
                        {"question_id": q["id"], "selected_answer": q["options"][0]["option_key"] if q.get("options") else "A", "time_spent_seconds": 5}
                        for q in qs2
                    ],
                    "time_taken_seconds": 12,
                },
                headers=headers,
            )
            assert sub2.status_code == 200, sub2.text
            assert "accuracy_pct" in sub2.json()
    finally:
        _cleanup_user(uid)
