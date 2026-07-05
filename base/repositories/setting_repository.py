import json
from core.db import Repository
from base.models.setting_model import SettingModel
from core.orm import select

class SettingRepository(Repository):
    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        async with self.get_session() as session:
            stmt = select(SettingModel).filter_by(key=key)
            res = await session.execute(stmt)
            obj = res.scalar()
            return obj.value if obj else default

    async def set_setting(self, key: str, value: str | None) -> None:
        async with self.get_session() as session:
            stmt = select(SettingModel).filter_by(key=key)
            res = await session.execute(stmt)
            obj = res.scalar()
            if obj:
                obj.value = value
            else:
                obj = SettingModel(key=key, value=value)
                session.add(obj)
            await session.commit()

    async def get_all_settings(self) -> dict[str, str]:
        async with self.get_session() as session:
            stmt = select(SettingModel)
            res = await session.execute(stmt)
            all_objs = res.scalars().all()
            return {item.key: item.value for item in all_objs}
