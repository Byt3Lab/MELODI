from __future__ import annotations
import inspect
from datetime import datetime
from typing import Any
from core.db import Repository
from base.models.local_server_model import LocalServerModel
from core.orm import select
from sqlalchemy import update, delete

class LocalServerRepository(Repository):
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

    async def get_by_id(self, server_id: str, session=None) -> LocalServerModel | None:
        async def _query(sess):
            stmt = select(LocalServerModel).filter_by(id=server_id)
            res = await sess.execute(stmt)
            obj = res.scalar() if hasattr(res, "scalar") else None
            if inspect.isawaitable(obj):
                obj = await obj
            return obj

        if session:
            return await _query(session)
        async with self.get_session() as sess:
            return await _query(sess)

    async def get_by_api_key(self, api_key: str, session=None) -> LocalServerModel | None:
        async def _query(sess):
            stmt = select(LocalServerModel).filter_by(api_key=api_key)
            res = await sess.execute(stmt)
            obj = res.scalar() if hasattr(res, "scalar") else None
            if inspect.isawaitable(obj):
                obj = await obj
            return obj

        if session:
            return await _query(session)
        async with self.get_session() as sess:
            return await _query(sess)

    async def get_by_code(self, code: str, session=None) -> LocalServerModel | None:
        async def _query(sess):
            stmt = select(LocalServerModel).filter_by(code=code)
            res = await sess.execute(stmt)
            obj = res.scalar() if hasattr(res, "scalar") else None
            if inspect.isawaitable(obj):
                obj = await obj
            return obj

        if session:
            return await _query(session)
        async with self.get_session() as sess:
            return await _query(sess)

    async def list_all(self, status: str | None = None, session=None) -> list[LocalServerModel]:
        async def _query(sess):
            stmt = select(LocalServerModel)
            if status:
                stmt = stmt.filter_by(status=status)
            stmt = stmt.order_by(LocalServerModel.created_at.desc())
            res = await sess.execute(stmt)
            scalars = res.scalars() if hasattr(res, "scalars") else None
            if inspect.isawaitable(scalars):
                scalars = await scalars
            return list(scalars.all()) if scalars else []

        if session:
            return await _query(session)
        async with self.get_session() as sess:
            return await _query(sess)

    async def create(self, data: dict[str, Any], session=None) -> LocalServerModel:
        async def _create(sess):
            server = LocalServerModel(**data)
            sess.add(server)
            await sess.commit()
            await sess.refresh(server)
            return server

        if session:
            return await _create(session)
        async with self.get_session() as sess:
            return await _create(sess)

    async def update(self, server_id: str, data: dict[str, Any], session=None) -> LocalServerModel | None:
        data["updated_at"] = datetime.now()
        async def _update(sess):
            stmt = update(LocalServerModel).where(LocalServerModel.id == server_id).values(**data)
            await sess.execute(stmt)
            await sess.commit()
            return await self.get_by_id(server_id, session=sess)

        if session:
            return await _update(session)
        async with self.get_session() as sess:
            return await _update(sess)

    async def update_last_seen(self, server_id: str, ip_address: str | None = None, is_sync: bool = False, session=None):
        now = datetime.now()
        vals: dict[str, Any] = {"last_heartbeat_at": now, "updated_at": now}
        if ip_address:
            vals["ip_address"] = ip_address
        if is_sync:
            vals["last_sync_at"] = now

        async def _update(sess):
            stmt = update(LocalServerModel).where(LocalServerModel.id == server_id).values(**vals)
            await sess.execute(stmt)
            await sess.commit()

        if session:
            await _update(session)
        else:
            async with self.get_session() as sess:
                await _update(sess)

    async def delete(self, server_id: str, session=None) -> bool:
        async def _delete(sess):
            stmt = delete(LocalServerModel).where(LocalServerModel.id == server_id)
            await sess.execute(stmt)
            await sess.commit()
            return True

        if session:
            return await _delete(session)
        async with self.get_session() as sess:
            return await _delete(sess)
