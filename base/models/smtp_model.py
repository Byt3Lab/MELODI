from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, Boolean, DateTime, Integer
from ..config import BaseTables

class SmtpAccountModel(BaseModel):
    __tablename__ = BaseTables.SMTP_ACCOUNTS

    smtp_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    host: Mapped[str] = mapped_column(String(255))
    port: Mapped[int] = mapped_column(Integer)
    username: Mapped[str] = mapped_column(String(255), nullable=True)
    password: Mapped[str] = mapped_column(String(255), nullable=True)
    encryption: Mapped[str] = mapped_column(String(50), default="tls") # none, ssl, tls
    from_email: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    max_per_month: Mapped[int] = mapped_column(Integer, default=1000)
    sent_this_month: Mapped[int] = mapped_column(Integer, default=0)
    last_reset_month: Mapped[str] = mapped_column(String(7), nullable=True) # YYYY-MM
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
