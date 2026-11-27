from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, DateTime, Text, Integer
from ..config import BaseTables

class SyncQueueModel(BaseModel):
    __tablename__ = BaseTables.SYNC_QUEUE

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)  # "pending", "syncing", "synced", "failed"
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
