import base64
import json
import re
import time
from typing import Any
import httpx
from fastapi import HTTPException, status
from core.config import get_settings
from core.database import get_db


class AIServiceError(HTTPException):
    def __init__(self, detail: str, status_code: int = status.HTTP_503_SERVICE_UNAVAILABLE) -> None:
        super().__init__(status_code=status_code, detail=detail)


def _log_usage(
    user_id: str | None,
    feature: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    success: bool,
    error_message: str | None = None,
) -> None:
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO ai_usage (user_id, feature, model, input_tokens, output_tokens, latency_ms, success, error_message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, feature, model, input_tokens, output_tokens, latency_ms, success, error_message),
                )
            conn.commit()
    except Exception:
        pass


def check_ai_quota(user_id: str, plan_tier: str) -> None:
    if plan_tier == "admin":
        return
    limit = 1000 if plan_tier == "premium" else 50
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT ai_daily_limit FROM subscriptions WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            if row and row["ai_daily_limit"]:
                limit = int(row["ai_daily_limit"])
            cur.execute(
                """
                SELECT COUNT(*) AS cnt FROM ai_usage
                WHERE user_id = %s AND created_at >= CURRENT_DATE AND success = TRUE
                """,
                (user_id,),
            )
            used = int(cur.fetchone()["cnt"])
    if used >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Daily AI usage limit ({limit}) reached for your {plan_tier} plan.",
        )


def _gemini_endpoint(model: str, action: str) -> str:
    clean = model.replace("models/", "")
    return f"https://generativelanguage.googleapis.com/v1beta/models/{clean}:{action}"


def generate_text(
    prompt: str,
    system_instruction: str = "",
    user_id: str | None = None,
    feature: str = "chat",
    temperature: float = 0.35,
    max_tokens: int = 4096,
    history: list[dict[str, str]] | None = None,
    json_mode: bool = False,
) -> dict[str, Any]:
    settings = get_settings()
    model = settings.AI_CHAT_MODEL
    start = time.time()

    if settings.AI_PROVIDER == "gemini" or (settings.GEMINI_API_KEY and not settings.OPENAI_API_KEY):
        if not settings.GEMINI_API_KEY:
            raise AIServiceError("GEMINI_API_KEY is not configured. Add it in environment settings.")

        contents: list[dict[str, Any]] = []
        if history:
            for item in history[-12:]:
                role = "model" if item.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": item.get("content", "")}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_instruction:
            body["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"

        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    _gemini_endpoint(model, "generateContent"),
                    params={"key": settings.GEMINI_API_KEY},
                    json=body,
                )
            latency_ms = int((time.time() - start) * 1000)
            if resp.status_code >= 400:
                _log_usage(user_id, feature, model, 0, 0, latency_ms, False, resp.text[:300])
                raise AIServiceError(f"AI provider error ({resp.status_code}): {resp.text[:250]}")
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise AIServiceError("AI returned no response candidates.")
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            usage = data.get("usageMetadata", {})
            in_tok = int(usage.get("promptTokenCount", 0))
            out_tok = int(usage.get("candidatesTokenCount", 0))
            _log_usage(user_id, feature, model, in_tok, out_tok, latency_ms, True)
            return {
                "text": text,
                "model": model,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "latency_ms": latency_ms,
            }
        except AIServiceError:
            raise
        except Exception as exc:
            latency_ms = int((time.time() - start) * 1000)
            _log_usage(user_id, feature, model, 0, 0, latency_ms, False, str(exc)[:300])
            raise AIServiceError(f"AI service request failed: {exc}")

    # OpenAI-compatible or Vercel AI Gateway fallback
    api_key = settings.OPENAI_API_KEY or settings.AI_GATEWAY_API_KEY
    base_url = "https://ai-gateway.vercel.sh/v1" if settings.AI_GATEWAY_API_KEY else "https://api.openai.com/v1"
    if not api_key:
        raise AIServiceError("No AI provider key is configured.")

    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    if history:
        for item in history[-12:]:
            messages.append({"role": item.get("role", "user"), "content": item.get("content", "")})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
            )
        latency_ms = int((time.time() - start) * 1000)
        if resp.status_code >= 400:
            _log_usage(user_id, feature, model, 0, 0, latency_ms, False, resp.text[:300])
            raise AIServiceError(f"AI gateway error ({resp.status_code}): {resp.text[:250]}")
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        usage = data.get("usage", {})
        in_tok = int(usage.get("prompt_tokens", 0))
        out_tok = int(usage.get("completion_tokens", 0))
        _log_usage(user_id, feature, model, in_tok, out_tok, latency_ms, True)
        return {"text": text, "model": model, "input_tokens": in_tok, "output_tokens": out_tok, "latency_ms": latency_ms}
    except AIServiceError:
        raise
    except Exception as exc:
        latency_ms = int((time.time() - start) * 1000)
        _log_usage(user_id, feature, model, 0, 0, latency_ms, False, str(exc)[:300])
        raise AIServiceError(f"AI service failed: {exc}")


def generate_json(
    prompt: str,
    system_instruction: str = "",
    user_id: str | None = None,
    feature: str = "structured_json",
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> dict[str, Any]:
    res = generate_text(
        prompt=prompt,
        system_instruction=system_instruction,
        user_id=user_id,
        feature=feature,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=True,
    )
    raw = res["text"]
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
        if not match:
            raise AIServiceError("AI returned malformed structured output. Please retry.")
        try:
            parsed = json.loads(match.group(1))
        except json.JSONDecodeError:
            raise AIServiceError("AI returned unparseable JSON output. Please retry.")
    return {"data": parsed, "model": res["model"], "latency_ms": res["latency_ms"]}


def analyze_multimodal(
    prompt: str,
    file_bytes: bytes,
    mime_type: str,
    system_instruction: str = "",
    user_id: str | None = None,
    feature: str = "ocr_vision",
    json_mode: bool = False,
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise AIServiceError("GEMINI_API_KEY is required for image/OCR vision analysis.")
    model = settings.AI_CHAT_MODEL
    start = time.time()
    b64 = base64.b64encode(file_bytes).decode("ascii")
    body: dict[str, Any] = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inlineData": {"mimeType": mime_type, "data": b64}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096},
    }
    if system_instruction:
        body["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                _gemini_endpoint(model, "generateContent"),
                params={"key": settings.GEMINI_API_KEY},
                json=body,
            )
        latency_ms = int((time.time() - start) * 1000)
        if resp.status_code >= 400:
            _log_usage(user_id, feature, model, 0, 0, latency_ms, False, resp.text[:300])
            raise AIServiceError(f"Vision OCR error ({resp.status_code}): {resp.text[:250]}")
        data = resp.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        usage = data.get("usageMetadata", {})
        _log_usage(
            user_id,
            feature,
            model,
            int(usage.get("promptTokenCount", 0)),
            int(usage.get("candidatesTokenCount", 0)),
            latency_ms,
            True,
        )
        return {"text": text, "model": model, "latency_ms": latency_ms}
    except AIServiceError:
        raise
    except Exception as exc:
        raise AIServiceError(f"Vision analysis failed: {exc}")


def embed_text(text: str) -> list[float]:
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise AIServiceError("GEMINI_API_KEY is required to generate embeddings.")
    model = settings.AI_EMBEDDING_MODEL
    dim = settings.AI_EMBEDDING_DIM
    body = {
        "model": f"models/{model.replace('models/', '')}",
        "content": {"parts": [{"text": text[:8000]}]},
        "outputDimensionality": dim,
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            _gemini_endpoint(model, "embedContent"),
            params={"key": settings.GEMINI_API_KEY},
            json=body,
        )
    if resp.status_code >= 400:
        raise AIServiceError(f"Embedding generation failed ({resp.status_code}): {resp.text[:200]}")
    values = resp.json().get("embedding", {}).get("values")
    if not values:
        raise AIServiceError("Embedding response missing vector values.")
    return [float(x) for x in values]


def embed_batch(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise AIServiceError("GEMINI_API_KEY is required to generate embeddings.")
    model = settings.AI_EMBEDDING_MODEL.replace("models/", "")
    dim = settings.AI_EMBEDDING_DIM
    results: list[list[float]] = []

    # Batch up to 50 texts per call
    for i in range(0, len(texts), 50):
        batch = texts[i : i + 50]
        requests_payload = [
            {
                "model": f"models/{model}",
                "content": {"parts": [{"text": t[:8000]}]},
                "outputDimensionality": dim,
            }
            for t in batch
        ]
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                _gemini_endpoint(model, "batchEmbedContents"),
                params={"key": settings.GEMINI_API_KEY},
                json={"requests": requests_payload},
            )
        if resp.status_code >= 400:
            # Fallback to single embeds if batch endpoint rejects
            for t in batch:
                results.append(embed_text(t))
        else:
            embs = resp.json().get("embeddings", [])
            for e in embs:
                results.append([float(x) for x in e.get("values", [])])
    return results
