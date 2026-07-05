from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, DateTime
from sqlalchemy import Text
from ..config import BaseTables

class SettingModel(BaseModel):
    __tablename__ = BaseTables.SETTINGS

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
