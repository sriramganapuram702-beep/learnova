from typing import Any
from urllib.parse import quote
import httpx
from core.config import get_settings


def _extract_store_id(token: str) -> str:
    # Token format: vercel_blob_rw_<storeId>_<secret>
    parts = token.split("_")
    return parts[3] if len(parts) >= 5 else ""


def upload_private_blob(pathname: str, content: bytes, content_type: str) -> dict[str, Any]:
    """Upload a file to private Vercel Blob storage via REST API v13."""
    settings = get_settings()
    if not settings.BLOB_READ_WRITE_TOKEN:
        return {"stored": False, "url": None, "pathname": pathname}

    clean_path = pathname.lstrip("/")
    store_id = _extract_store_id(settings.BLOB_READ_WRITE_TOKEN)
    headers = {
        "Authorization": f"Bearer {settings.BLOB_READ_WRITE_TOKEN}",
        "x-api-version": "13",
        "x-vercel-blob-store-id": store_id,
        "x-content-type": content_type,
        "x-vercel-blob-access": "private",
        "x-add-random-suffix": "1",
    }
    url = f"https://vercel.com/api/blob/?pathname={quote(clean_path, safe='/')}"
    with httpx.Client(timeout=60.0) as client:
        resp = client.put(url, headers=headers, content=content)
    if resp.status_code >= 400:
        raise RuntimeError(f"Blob upload failed ({resp.status_code}): {resp.text[:250]}")
    data = resp.json()
    return {
        "stored": True,
        "url": data.get("url"),
        "downloadUrl": data.get("downloadUrl"),
        "pathname": data.get("pathname", clean_path),
    }


def fetch_private_blob(blob_url: str) -> bytes:
    settings = get_settings()
    if not settings.BLOB_READ_WRITE_TOKEN:
        raise RuntimeError("BLOB_READ_WRITE_TOKEN is not configured.")
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        resp = client.get(
            blob_url,
            headers={"Authorization": f"Bearer {settings.BLOB_READ_WRITE_TOKEN}"},
        )
    if resp.status_code >= 400:
        raise RuntimeError(f"Blob fetch failed ({resp.status_code})")
    return resp.content


def delete_blob(blob_url: str | None) -> None:
    if not blob_url:
        return
    settings = get_settings()
    if not settings.BLOB_READ_WRITE_TOKEN:
        return
    store_id = _extract_store_id(settings.BLOB_READ_WRITE_TOKEN)
    try:
        with httpx.Client(timeout=15.0) as client:
            client.post(
                "https://vercel.com/api/blob/delete",
                headers={
                    "Authorization": f"Bearer {settings.BLOB_READ_WRITE_TOKEN}",
                    "x-api-version": "13",
                    "x-vercel-blob-store-id": store_id,
                    "Content-Type": "application/json",
                },
                json={"urls": [blob_url]},
            )
    except Exception:
        pass
