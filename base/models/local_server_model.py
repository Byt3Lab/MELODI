from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, DateTime, Text
from ..config import BaseTables

class LocalServerModel(BaseModel):
    __tablename__ = BaseTables.LOCAL_SERVERS

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    api_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    jwt_token: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)  # "active", "inactive", "revoked"
    branch_id: Mapped[str] = mapped_column(String(100), nullable=True)
    ip_address: Mapped[str] = mapped_column(String(100), nullable=True)
    last_sync_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    installed_modules: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON string
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)
