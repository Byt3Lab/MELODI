from datetime import datetime
from sqlalchemy.orm import relationship
from core.orm.model import BaseModel, Mapped, mapped_column, DateTime, String, Boolean, ForeignKey
from core.utils import run_sync
from sqlalchemy import Text
from ..config import BaseTables  

class UserModel(BaseModel):
    __tablename__ = BaseTables.USERS

    user_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str] = mapped_column(String(100), nullable=True)
    phone: Mapped[str] = mapped_column(String(50), nullable=True)
    contact_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=True)
    is_person: Mapped[bool] = mapped_column(Boolean, default=True)
    
    @property
    def contact(self):
        return getattr(self, "_contact", None)

    @contact.setter
    def contact(self, value):
        self._contact = value
    password: Mapped[str] = mapped_column(String(255))
    is_sudo: Mapped[bool] = mapped_column(Boolean)
    is_active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    last_login_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(100), nullable=True)
    language_code: Mapped[str] = mapped_column(String(10), default='fr')
    timezone: Mapped[str] = mapped_column(String(50), nullable=True)
    signature_data: Mapped[str] = mapped_column(Text, nullable=True)
    
    def __repr__(self):
        return f"<UserModel(id={self.user_id}, username={self.username}, is_sudo={self.is_sudo})>"

    async def verify_password(self, password: str) -> bool:
        from core.utils.password import verify_password
        return await run_sync(verify_password, password, self.password)