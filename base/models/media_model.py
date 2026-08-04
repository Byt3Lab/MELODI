from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, DateTime
from sqlalchemy import Text, Integer, BigInteger, JSON
from ..config import BaseTables

class MediaModel(BaseModel):
    __tablename__ = BaseTables.MEDIA

    media_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=True)
    path_dir: Mapped[str] = mapped_column(String(500), default="")
    file_size: Mapped[int] = mapped_column(BigInteger, default=0)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=True)
    media_type: Mapped[str] = mapped_column(String(50), default="other")  # image, document, video, audio, archive, other
    width: Mapped[int] = mapped_column(Integer, nullable=True)
    height: Mapped[int] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=True)
    alt_text: Mapped[str] = mapped_column(String(255), nullable=True)
    caption: Mapped[str] = mapped_column(Text, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    variants: Mapped[dict] = mapped_column(JSON, nullable=True)
    module_name: Mapped[str] = mapped_column(String(100), nullable=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=True)
    entity_id: Mapped[str] = mapped_column(String(100), nullable=True)
    storage_backend: Mapped[str] = mapped_column(String(50), default="local")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    created_by_user_id: Mapped[str] = mapped_column(String(100), nullable=True)
