from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, DateTime, String, Boolean
from core.utils import run_sync
from ..config import BaseTables  

class UserModel(BaseModel):
    __tablename__ = BaseTables.USERS

    user_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(100), unique=True)
    is_sudo: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[DateTime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    def __repr__(self):
        return f"<UserModel(id={self.user_id}, username={self.username}, email={self.email}, is_sudo={self.is_sudo})>"

    async def verify_password(self, password: str) -> bool:
        from core.utils.password import verify_password
        return await run_sync(verify_password, password, self.password)