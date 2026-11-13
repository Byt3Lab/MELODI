from datetime import datetime
from typing import Optional
from core.orm.model import BaseModel, Mapped, mapped_column, DateTime, String, Boolean
from ..config import BaseTables

class PermissionModel(BaseModel):
    __tablename__ = BaseTables.PERMISSIONS

    permission_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    module_name: Mapped[str] = mapped_column(String(100))
    resource_name: Mapped[str] = mapped_column(String(100))
    action_name: Mapped[str] = mapped_column(String(100))
    title_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    @property
    def name(self) -> str:
        return self.description or f"{self.module_name}.{self.resource_name}:{self.action_name}"
