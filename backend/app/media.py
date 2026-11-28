from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app.access import require_store_role
from app.auth import Session, current_session
from app.database import get_engine

router = APIRouter(tags=["store images"])
MAX_BYTES = 5 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def image_type(content: bytes) -> str:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    return ""


def save_image(store_id: UUID, session: Session, declared_type: str, content: bytes) -> UUID:
    if image_type(content) != declared_type:
        raise HTTPException(415, "文件内容不是有效的 JPEG、PNG 或 WebP 图片。")
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        return connection.scalar(text("""
            INSERT INTO store_images (store_id, mime_type, content) VALUES (:store, :type, :content)
            RETURNING id
        """), {"store": store_id, "type": declared_type, "content": content})


@router.post("/api/manage/stores/{store_id}/images", status_code=201)
async def upload_image(store_id: UUID, request: Request, session: Session = Depends(current_session)) -> dict:
    declared_type = request.headers.get("content-type", "")
    if declared_type not in IMAGE_TYPES:
        raise HTTPException(415, "请选择 JPEG、PNG 或 WebP 图片。")
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "图片不能超过 5 MB。")
        content.extend(chunk)
    image_id = await run_in_threadpool(save_image, store_id, session, declared_type, bytes(content))
    return {"url": f"/api/media/{image_id}"}


@router.get("/api/media/{image_id}")
def image(image_id: UUID) -> Response:
    with get_engine().connect() as connection:
        row = connection.execute(text("SELECT mime_type, content FROM store_images WHERE id = :id"),
                                 {"id": image_id}).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "图片不存在。")
    return Response(content=row["content"], media_type=row["mime_type"], headers={
        "Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
    })
