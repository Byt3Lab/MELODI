from __future__ import annotations
import os
from core.orm import create_async_engine, AsyncSession
from sqlalchemy import event as sqla_event
from sqlalchemy.ext.asyncio import async_sessionmaker
from core.orm.model import BaseModel, text
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from core.application import Application

_DDL_ADVISORY_LOCK_KEY = 74829104


class DataBase():
    def __init__(self, app:Application):
        self.app = app
        self.engine = None
        self._session_factory = None

    def init_database(self):
        url = self.app.config.get_db_url()
        # Ensure the URL uses an async driver
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://")

        if "sqlite" in url:
            self.engine = create_async_engine(
                url,
                connect_args={"check_same_thread": False, "timeout": 15},
            )

            @sqla_event.listens_for(self.engine.sync_engine, "connect")
            def _configure_sqlite_pragmas(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                try:
                    cursor.execute("PRAGMA journal_mode=WAL;")
                    cursor.execute("PRAGMA synchronous=NORMAL;")
                    cursor.execute("PRAGMA busy_timeout=5000;")
                    cursor.execute("PRAGMA cache_size=-32000;")
                    cursor.execute("PRAGMA temp_store=MEMORY;")
                finally:
                    cursor.close()
        else:
            from core.deployment.hosting import get_hosting_policy
            policy = get_hosting_policy(self.app)
            pool_size = int(os.environ.get("MELODI_DB_POOL_SIZE", "10"))
            max_overflow = int(os.environ.get("MELODI_DB_MAX_OVERFLOW", "20"))
            if policy.enabled:
                enforced_pool = policy.get_enforced_int("db_pool_size", default=None, min_val=1, max_val=200)
                enforced_overflow = policy.get_enforced_int("db_max_overflow", default=None, min_val=0, max_val=200)
                if enforced_pool is not None:
                    pool_size = min(pool_size, enforced_pool) if "MELODI_DB_POOL_SIZE" in os.environ else enforced_pool
                if enforced_overflow is not None:
                    max_overflow = min(max_overflow, enforced_overflow) if "MELODI_DB_MAX_OVERFLOW" in os.environ else enforced_overflow
            pool_recycle = int(os.environ.get("MELODI_DB_POOL_RECYCLE", "1800"))
            pool_timeout = int(os.environ.get("MELODI_DB_POOL_TIMEOUT", "10"))
            command_timeout = int(os.environ.get("MELODI_DB_COMMAND_TIMEOUT", "30"))
            self.engine = create_async_engine(
                url,
                pool_size=pool_size,
                max_overflow=max_overflow,
                pool_pre_ping=True,
                pool_recycle=pool_recycle,
                pool_timeout=pool_timeout,
                connect_args={"command_timeout": command_timeout},
            )
        self._session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_all(self, model:BaseModel|list[BaseModel]):
        models = model if isinstance(model, list) else [model]
        # Dédupliquer les objets metadata pour éviter N× exécutions redondantes sur BaseModel.metadata
        seen_meta_ids: set[int] = set()
        unique_metadatas = []
        for m in models:
            meta = getattr(m, "metadata", None)
            if meta is not None and id(meta) not in seen_meta_ids:
                seen_meta_ids.add(id(meta))
                unique_metadatas.append(meta)

        if not unique_metadatas:
            return

        is_pg = bool(self.engine is not None and "postgresql" in str(getattr(self.engine, "url", "")))
        async with self.engine.begin() as conn:
            if is_pg:
                await conn.execute(text(f"SELECT pg_advisory_lock({_DDL_ADVISORY_LOCK_KEY})"))
            try:
                for meta in unique_metadatas:
                    await conn.run_sync(meta.create_all)
            finally:
                if is_pg:
                    await conn.execute(text(f"SELECT pg_advisory_unlock({_DDL_ADVISORY_LOCK_KEY})"))

    async def drop_all(self, model:BaseModel|list[BaseModel]):
        async with self.engine.begin() as conn:
            if isinstance(model, list):
                for m in model:
                    await conn.run_sync(m.metadata.drop_all)
            else:
                await conn.run_sync(model.metadata.drop_all)

    async def execute(self, query: str | Any, params: dict = None, query_type: str = "read", session:AsyncSession|None=None):
        if isinstance(query, str):
            query = text(query)

        if session is not None:
            result = await session.execute(query, params or {})
            if query_type == "read":
                return [dict(row._mapping) for row in result]
            return result

        async with self.get_session() as new_session:
            result = await new_session.execute(query, params or {})
            if query_type == "read":
                return [dict(row._mapping) for row in result]
            await new_session.commit()
            return result
        
    async def close_engine(self):
        if self.engine:
            await self.engine.dispose()
            self.engine = None
            
    def get_engime(self):
        return self.engine
    
    def get_session(self) -> AsyncSession:
        if self._session_factory is not None:
            return self._session_factory()
        return AsyncSession(self.engine, expire_on_commit=False)

    
    def migrations():
        pass