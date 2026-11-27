from __future__ import annotations
import json
import inspect
from datetime import datetime
from typing import Any
from core.db import Repository
from base.models.sync_queue_model import SyncQueueModel
from core.orm import select
from sqlalchemy import update, delete
from core.utils.generate import gen_id_by_uuid4

class SyncQueueRepository(Repository):
    def __init__(self, module_or_app=None):
        if module_or_app is None:
            try:
                from core.application import Application
                module_or_app = Application.get_instance()
            except Exception:
                module_or_app = None

        if module_or_app is not None and hasattr(module_or_app, "app"):
            super().__init__(module_or_app)
        elif module_or_app is not None and hasattr(module_or_app, "db"):
            self.module = getattr(module_or_app, "module_manager", None) and module_or_app.module_manager.get_module("base")
            self.db = module_or_app.db
        elif module_or_app is not None and hasattr(module_or_app, "module_manager"):
            base_mod = module_or_app.module_manager.get_module("base")
            super().__init__(base_mod or module_or_app)
        else:
            super().__init__(module_or_app)

    async def enqueue(self, event_type: str, entity_type: str, entity_id: str, payload: dict | str, session=None) -> SyncQueueModel:
        payload_str = payload if isinstance(payload, str) else json.dumps(payload)
        item_id = gen_id_by_uuid4(prefix="sync_")

        data = {
            "id": item_id,
            "event_type": event_type,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "payload": payload_str,
            "status": "pending",
            "retry_count": 0,
            "created_at": datetime.now()
        }

        async def _add(sess):
            item = SyncQueueModel(**data)
            sess.add(item)
            await sess.commit()
            await sess.refresh(item)
            return item

        if session:
            return await _add(session)
        async with self.get_session() as sess:
            return await _add(sess)

    async def get_pending(self, limit: int = 50, session=None) -> list[SyncQueueModel]:
        async def _query(sess):
            stmt = (
                select(SyncQueueModel)
                .filter(SyncQueueModel.status.in_(["pending", "failed"]))
                .order_by(SyncQueueModel.created_at.asc())
                .limit(limit)
            )
            res = await sess.execute(stmt)
            scalars = res.scalars() if hasattr(res, "scalars") else None
            if inspect.isawaitable(scalars):
                scalars = await scalars
            return list(scalars.all()) if scalars else []

        if session:
            return await _query(session)
        async with self.get_session() as sess:
            return await _query(sess)

    async def count_pending(self, session=None) -> int:
        async def _count(sess):
            stmt = select(SyncQueueModel).filter(SyncQueueModel.status.in_(["pending", "failed"]))
            res = await sess.execute(stmt)
            scalars = res.scalars() if hasattr(res, "scalars") else None
            if inspect.isawaitable(scalars):
                scalars = await scalars
            return len(scalars.all()) if scalars else 0

        if session:
            return await _count(session)
        async with self.get_session() as sess:
            return await _count(sess)

    async def mark_syncing(self, item_ids: list[str], session=None):
        if not item_ids:
            return
        async def _update(sess):
            stmt = (
                update(SyncQueueModel)
                .where(SyncQueueModel.id.in_(item_ids))
                .values(status="syncing")
            )
            await sess.execute(stmt)
            await sess.commit()

        if session:
            await _update(session)
        else:
            async with self.get_session() as sess:
                await _update(sess)

    async def mark_synced(self, item_ids: list[str], session=None):
        if not item_ids:
            return
        now = datetime.now()
        async def _update(sess):
            stmt = (
                update(SyncQueueModel)
                .where(SyncQueueModel.id.in_(item_ids))
                .values(status="synced", synced_at=now)
            )
            await sess.execute(stmt)
            await sess.commit()

        if session:
            await _update(session)
        else:
            async with self.get_session() as sess:
                await _update(sess)

    async def mark_failed(self, item_id: str, error_message: str, session=None):
        async def _update(sess):
            # Incrémenter retry_count
            stmt = (
                update(SyncQueueModel)
                .where(SyncQueueModel.id == item_id)
                .values(
                    status="failed",
                    error_message=error_message,
                    retry_count=SyncQueueModel.retry_count + 1
                )
            )
            await sess.execute(stmt)
            await sess.commit()

        if session:
            await _update(session)
        else:
            async with self.get_session() as sess:
                await _update(sess)
