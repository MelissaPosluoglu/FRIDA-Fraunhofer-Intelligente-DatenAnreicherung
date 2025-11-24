# app/routes/media.py
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, Response
from app.database.minio import get_minio_client
import mimetypes

router = APIRouter()
BUCKET = "cars-images"

# keep this strict; only expose allowed prefixes
ALLOWED_PREFIXES = ("sessions/", "cars/", "webscraper-screenshots/")

# Allow root-level screenshot objects (flattened naming scheme: YYYYMMDD-HHMMSS-<uuid>.ext)
def _is_allowed_key(key: str) -> bool:
    if key.startswith(ALLOWED_PREFIXES):
        return True
    # simple pattern check for flattened screenshot keys at root
    # e.g. 20250925-090143-a92f8bfcb8fa444e8506cc66552099f3.png
    import re
    return bool(re.fullmatch(r"20\d{6}-\d{6}-[a-f0-9]{32}\.(png|jpg|jpeg|webp|gif)", key))

@router.get("/media/by-key")
def media_by_key(key: str = Query(..., description="MinIO object key")):
    # normalize and validate
    key = key.strip().lstrip("/")
    if not key or not _is_allowed_key(key):
        raise HTTPException(status_code=403, detail="Key not allowed")

    mc = get_minio_client()
    try:
        obj = mc.get_object(BUCKET, key)
    except Exception:
        raise HTTPException(status_code=404, detail="Object not found")

    mt = mimetypes.guess_type(key)[0] or "application/octet-stream"

    def stream():
        try:
            for chunk in obj.stream(32 * 1024):
                yield chunk
        finally:
            try:
                obj.close(); obj.release_conn()
            except Exception:
                pass

    headers = {"Cache-Control": "public, max-age=3600"}  # tweak if needed
    return StreamingResponse(stream(), media_type=mt, headers=headers)

@router.head("/media/by-key")
def media_by_key_head(key: str = Query(..., description="MinIO object key")):
    # normalize and validate
    key = key.strip().lstrip("/")
    if not key or not _is_allowed_key(key):
        raise HTTPException(status_code=403, detail="Key not allowed")

    mc = get_minio_client()
    try:
        stat = mc.stat_object(BUCKET, key)
    except Exception:
        raise HTTPException(status_code=404, detail="Object not found")

    mt = mimetypes.guess_type(key)[0] or "application/octet-stream"
    headers = {
        "Cache-Control": "public, max-age=3600",
        "Content-Type": mt,
        # Content-Length best-effort; MinIO stat size is in bytes
        "Content-Length": str(getattr(stat, 'size', '') or ''),
    }
    return Response(status_code=200, headers=headers)
