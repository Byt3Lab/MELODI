import json
import inspect
from core.db import Repository
from base.models.setting_model import SettingModel
from core.orm import select

class SettingRepository(Repository):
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

    async def _execute_query(self, session, key: str):
        stmt = select(SettingModel).filter_by(key=key)
        res = await session.execute(stmt)
        obj = res.scalar() if hasattr(res, "scalar") else None
        if inspect.isawaitable(obj):
            obj = await obj
        return obj

    async def get_setting(self, key: str, default: str | None = None, session=None) -> str | None:
        try:
            if session is not None:
                obj = await self._execute_query(session, key)
                if isinstance(obj, SettingModel):
                    return obj.value if obj.value is not None else default
                if obj and hasattr(obj, "value") and isinstance(obj.value, str):
                    return obj.value
                return default

            async with self.get_session() as sess:
                obj = await self._execute_query(sess, key)
                if isinstance(obj, SettingModel):
                    return obj.value if obj.value is not None else default
                if obj and hasattr(obj, "value") and isinstance(obj.value, str):
                    return obj.value
                return default
        except Exception:
            return default

    async def set_setting(self, key: str, value: str | None, session=None) -> None:
        if session is not None:
            obj = await self._execute_query(session, key)
            if obj:
                obj.value = value
            else:
                obj = SettingModel(key=key, value=value)
                session.add(obj)
            await session.flush()
            return

        async with self.get_session() as sess:
            obj = await self._execute_query(sess, key)
            if obj:
                obj.value = value
            else:
                obj = SettingModel(key=key, value=value)
                sess.add(obj)
            await sess.commit()

    async def set_settings_bulk(self, items: dict[str, str | None]) -> None:
        """Enregistre plusieurs paramètres dans une seule transaction atomique avec retry anti-conflit."""
        if not items:
            return
        import asyncio
        keys = list(items.keys())
        last_exc = None
        for attempt in range(4):
            try:
                async with self.get_session() as sess:
                    stmt = select(SettingModel).where(SettingModel.key.in_(keys))
                    res = await sess.execute(stmt)
                    existing = {row.key: row for row in res.scalars().all()}
                    for k, v in items.items():
                        if k in existing:
                            existing[k].value = v
                        else:
                            sess.add(SettingModel(key=k, value=v))
                    await sess.commit()
                    return
            except Exception as exc:
                last_exc = exc
                if attempt < 3:
                    await asyncio.sleep(0.015 * (attempt + 1))
                    continue
                raise last_exc

    async def delete_setting(self, key: str, session=None) -> bool:
        try:
            if session is not None:
                obj = await self._execute_query(session, key)
                if obj:
                    await session.delete(obj)
                    await session.flush()
                    return True
                return False

            async with self.get_session() as sess:
                obj = await self._execute_query(sess, key)
                if obj:
                    await sess.delete(obj)
                    await sess.commit()
                    return True
                return False
        except Exception:
            return False

    async def has_setting(self, key: str, session=None) -> bool:
        try:
            if session is not None:
                obj = await self._execute_query(session, key)
                return obj is not None

            async with self.get_session() as sess:
                obj = await self._execute_query(sess, key)
                return obj is not None
        except Exception:
            return False

    async def get_all_settings(self, session=None) -> dict[str, str]:
        if session is not None:
            stmt = select(SettingModel)
            res = await session.execute(stmt)
            all_objs = res.scalars().all()
            return {item.key: item.value for item in all_objs}

        async with self.get_session() as sess:
            stmt = select(SettingModel)
            res = await sess.execute(stmt)
            all_objs = res.scalars().all()
            return {item.key: item.value for item in all_objs}
