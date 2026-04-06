import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_db, require_admin, require_topic_access
from app.models.db.resource import Resource
from app.repositories.resource_repository import ResourceRepository
from app.utils.envelope import ok

router = APIRouter(tags=["resources"])


@router.get("/topics/{topic_id}/resources")
async def list_resources(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = ResourceRepository(db)
    items = await repo.list_by_topic(topic_id)
    return ok(
        [
            {
                "id": str(r.id),
                "name": r.name,
                "status": r.status,
                "modality": r.modality,
            }
            for r in items
        ]
    )


@router.post("/topics/{topic_id}/resources")
async def upload_resource(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    user_id: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    name: str = Form(...),
):
    settings = get_settings()
    base = Path(settings.upload_base_dir)
    base.mkdir(parents=True, exist_ok=True)
    rid = uuid.uuid4()
    safe_name = Path(file.filename or "upload").name
    ext = safe_name.split(".")[-1] if "." in safe_name else "bin"
    rel = f"{topic_id}/{rid}/{rid}.{ext}"
    dest = base / rel
    dest.parent.mkdir(parents=True, exist_ok=True)

    max_mb = 50
    max_bytes = max_mb * 1024 * 1024
    total = 0
    async with aiofiles.open(dest, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                dest.unlink(missing_ok=True)
                from app.core.exceptions import ValidationAppError

                raise ValidationAppError("File too large")
            await out.write(chunk)

    import filetype as ft

    kind = ft.guess(str(dest))
    mime = kind.mime if kind else (file.content_type or "application/octet-stream")

    res = Resource(
        id=rid,
        topic_id=topic_id,
        name=name[:255],
        file_path=rel.replace("\\", "/"),
        file_type=mime,
        modality="document",
        status="processing",
        created_by=user_id,
    )
    repo = ResourceRepository(db)
    await repo.add(res)
    await db.commit()
    from importlib import import_module

    ingest_resource_task = import_module("app.workers.tasks").ingest_resource_task
    ingest_resource_task.delay(str(res.id))  # type: ignore[attr-defined]
    return ok({"id": str(res.id)})


@router.delete("/topics/{topic_id}/resources/{resource_id}")
async def delete_resource(
    topic_id: uuid.UUID,
    resource_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    __: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    repo = ResourceRepository(db)
    res = await repo.get(resource_id)
    if not res or res.topic_id != topic_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Resource not found")
    await repo.soft_delete(res)
    await db.commit()
    return ok({"deleted": True})


@router.get("/topics/{topic_id}/resources/{resource_id}/status")
async def resource_status(
    topic_id: uuid.UUID,
    resource_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = ResourceRepository(db)
    res = await repo.get(resource_id)
    if not res or res.topic_id != topic_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Resource not found")
    return ok({"id": str(res.id), "status": res.status})
