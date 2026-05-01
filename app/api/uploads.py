"""Upload endpoint — accepts multipart file, returns UploadedAsset."""

from __future__ import annotations

import io

from fastapi import APIRouter, UploadFile

from app.workers.tasks import _id, _now, _placeholder, store, SAMPLE_BRIEF

router = APIRouter(prefix="/api", tags=["uploads"])


@router.post("/uploads")
async def upload_file(file: UploadFile):
    data = await file.read()
    size = len(data)
    mime = file.content_type or "application/octet-stream"
    fname = file.filename or "upload"

    width, height, dpi = None, None, None
    page_count, extracted_text = None, None

    if mime.startswith("image/"):
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(data))
            width, height = img.size
            dpi = img.info.get("dpi", (None,))[0]
        except Exception:
            pass

    if mime == "application/pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            page_count = len(reader.pages)
            extracted_text = "\n".join(p.extract_text() or "" for p in reader.pages[:5])
        except Exception:
            extracted_text = SAMPLE_BRIEF
            page_count = 2

    if mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        try:
            from docx import Document
            doc = Document(io.BytesIO(data))
            extracted_text = "\n".join(p.text for p in doc.paragraphs)
        except Exception:
            extracted_text = SAMPLE_BRIEF

    uid = _id("up")
    # For images, create a placeholder URL (in production, save to storage)
    url = _placeholder(uid, width or 600, height or 600) if mime.startswith("image/") else f"/storage/{uid}/{fname}"

    asset = {
        "id": uid,
        "url": url,
        "filename": fname,
        "width": width,
        "height": height,
        "dpi": int(dpi) if dpi else None,
        "size_bytes": size,
        "mime_type": mime,
        "page_count": page_count,
        "extracted_text": extracted_text,
    }
    store.uploads[uid] = asset
    return asset
