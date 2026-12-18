from datetime import date, timedelta
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core.database import get_db
from core.security import get_current_user, sanitize_text
from services.ai_service import check_ai_quota, generate_json
from services.gamification_service import award_xp_and_check_achievements

router = APIRouter(prefix="/api/v1/flashcards", tags=["Smart Flashcards"])


class DeckCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    subject_id: str | None = None
    description: str | None = ""


class CardCreate(BaseModel):
    deck_id: str
    card_type: str = Field(default="qa", pattern="^(qa|formula|definition|code)$")
    front_text: str = Field(min_length=1, max_length=2000)
    back_text: str = Field(min_length=1, max_length=4000)
    topic: str | None = ""


class GenerateDeckRequest(BaseModel):
    subject_id: str | None = None
    topic: str = Field(min_length=2, max_length=255)
    count: int = Field(default=8, ge=3, le=20)
    card_type: str = Field(default="qa", pattern="^(qa|formula|definition|code)$")


class ReviewCardRequest(BaseModel):
    rating: str = Field(pattern="^(easy|medium|difficult)$")


@router.get("/decks")
def list_decks(user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.*, s.name AS subject_name,
                    (SELECT COUNT(*) FROM flashcards f WHERE f.deck_id = d.id) AS total_cards,
                    (SELECT COUNT(*) FROM flashcards f WHERE f.deck_id = d.id AND f.next_review_date <= CURRENT_DATE) AS due_cards
                FROM flashcard_decks d
                LEFT JOIN subjects s ON s.id = d.subject_id
                WHERE d.user_id = %s
                ORDER BY d.created_at DESC
                """,
                (user["id"],),
            )
            decks = cur.fetchall()
            cur.execute("SELECT COUNT(*) AS total_reviews FROM flashcard_reviews WHERE user_id = %s", (user["id"],))
            total_reviews = int(cur.fetchone()["total_reviews"])
            cur.execute("SELECT COUNT(*) AS easy_reviews FROM flashcard_reviews WHERE user_id = %s AND rating = 'easy'", (user["id"],))
            easy_reviews = int(cur.fetchone()["easy_reviews"])
    for d in decks:
        d["id"] = str(d["id"])
    retention = round((easy_reviews / total_reviews) * 100, 1) if total_reviews > 0 else 0.0
    return {"decks": decks, "stats": {"total_reviews": total_reviews, "retention_pct": retention}}


@router.post("/decks")
def create_deck(payload: DeckCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO flashcard_decks (user_id, subject_id, title, description) VALUES (%s, %s, %s, %s) RETURNING *",
                (user["id"], payload.subject_id or None, sanitize_text(payload.title), sanitize_text(payload.description or "")),
            )
            deck = cur.fetchone()
        conn.commit()
    deck["id"] = str(deck["id"])
    return {"deck": deck}


@router.post("/decks/generate")
def generate_ai_deck(payload: GenerateDeckRequest, user: dict[str, Any] = Depends(get_current_user)):
    check_ai_quota(user["id"], user["plan_tier"])
    cards = generate_json(
        prompt=(
            f"Create {payload.count} spaced-repetition flashcards on '{payload.topic}' of type '{payload.card_type}'. "
            "Return JSON: `{\"cards\": [{\"front\": string, \"back\": string, \"topic\": string}]}`."
        ),
        user_id=user["id"],
        feature="flashcard_gen",
    )["data"].get("cards", [])

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO flashcard_decks (user_id, subject_id, title, description) VALUES (%s, %s, %s, %s) RETURNING *",
                (user["id"], payload.subject_id or None, sanitize_text(f"{payload.topic} Deck"), f"AI-generated {payload.card_type} cards"),
            )
            deck = cur.fetchone()
            deck_id = str(deck["id"])
            for c in cards:
                cur.execute(
                    "INSERT INTO flashcards (deck_id, user_id, card_type, front_text, back_text, topic) VALUES (%s, %s, %s, %s, %s, %s)",
                    (deck_id, user["id"], payload.card_type, c.get("front", ""), c.get("back", ""), sanitize_text(c.get("topic", payload.topic))),
                )
        conn.commit()
    deck["id"] = deck_id
    return {"deck": deck, "created_count": len(cards)}


@router.get("/decks/{deck_id}/cards")
def list_deck_cards(deck_id: str, due_only: bool = False, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            sql = "SELECT * FROM flashcards WHERE deck_id = %s AND user_id = %s"
            if due_only:
                sql += " AND next_review_date <= CURRENT_DATE"
            sql += " ORDER BY next_review_date ASC, created_at ASC"
            cur.execute(sql, (deck_id, user["id"]))
            cards = cur.fetchall()
    for c in cards:
        c["id"] = str(c["id"])
    return {"cards": cards}


@router.post("/cards")
def add_card(payload: CardCreate, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM flashcard_decks WHERE id = %s AND user_id = %s", (payload.deck_id, user["id"]))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Deck not found.")
            cur.execute(
                "INSERT INTO flashcards (deck_id, user_id, card_type, front_text, back_text, topic) VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
                (payload.deck_id, user["id"], payload.card_type, payload.front_text, payload.back_text, sanitize_text(payload.topic or "")),
            )
            card = cur.fetchone()
        conn.commit()
    card["id"] = str(card["id"])
    return {"card": card}


@router.post("/cards/{card_id}/bookmark")
def toggle_bookmark(card_id: str, user: dict[str, Any] = Depends(get_current_user)):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE flashcards SET is_bookmarked = NOT is_bookmarked WHERE id = %s AND user_id = %s RETURNING id, is_bookmarked",
                (card_id, user["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Card not found.")
        conn.commit()
    return {"card": row}


@router.post("/cards/{card_id}/review")
def review_card_sm2(card_id: str, payload: ReviewCardRequest, user: dict[str, Any] = Depends(get_current_user)):
    """SM-2 Spaced Repetition Scheduling."""
    quality_map = {"difficult": 2, "medium": 4, "easy": 5}
    q = quality_map[payload.rating]

    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM flashcards WHERE id = %s AND user_id = %s", (card_id, user["id"]))
            card = cur.fetchone()
            if not card:
                raise HTTPException(status_code=404, detail="Flashcard not found.")

            ef = float(card["easiness_factor"])
            reps = int(card["repetitions"])
            interval = int(card["interval_days"])

            if q < 3:
                reps = 0
                interval = 1
            else:
                if reps == 0:
                    interval = 1
                elif reps == 1:
                    interval = 6
                else:
                    interval = round(interval * ef)
                reps += 1

            ef = max(1.3, ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
            next_date = date.today() + timedelta(days=interval)

            cur.execute(
                """
                UPDATE flashcards
                SET easiness_factor = %s, repetitions = %s, interval_days = %s,
                    next_review_date = %s, last_difficulty = %s
                WHERE id = %s
                """,
                (round(ef, 2), reps, interval, next_date, payload.rating, card_id),
            )
            cur.execute(
                "INSERT INTO flashcard_reviews (flashcard_id, user_id, rating, quality_score) VALUES (%s, %s, %s, %s)",
                (card_id, user["id"], payload.rating, q),
            )
        conn.commit()

    unlocked = award_xp_and_check_achievements(user["id"], 5, "flashcard")
    return {
        "card_id": card_id,
        "next_review_date": str(next_date),
        "interval_days": interval,
        "easiness_factor": round(ef, 2),
        "unlocked_achievements": unlocked,
    }
