import asyncio
import uuid

from app.db.session import AsyncSessionLocal
from app.services.ingestion_service import ingest_resource_file
from app.workers.celery_app import celery_app


@celery_app.task(name="ingest_resource")
def ingest_resource_task(resource_id: str) -> None:
    async def run() -> None:
        async with AsyncSessionLocal() as session:
            await ingest_resource_file(session, uuid.UUID(resource_id))

    asyncio.run(run())
