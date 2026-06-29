from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, Boolean, DateTime, Float
from ..config import BaseTables

class BranchModel(BaseModel):
    __tablename__ = BaseTables.COMPANY_BRANCHES

    branch_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(String(1000), nullable=True)
    type: Mapped[str] = mapped_column(String(50), default="branch")  # 'head_office', 'branch', 'warehouse', 'factory', 'shop'
    types: Mapped[str] = mapped_column(String(1000), nullable=True, default="")
    parent_branch_id: Mapped[str] = mapped_column(String(100), nullable=True)

    @property
    def types_list(self) -> list[str]:
        if not self.types:
            return [self.type] if self.type else []
        return [t.strip() for t in self.types.split(",") if t.strip()]
    manager_contact_id: Mapped[str] = mapped_column(String(100), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=True)
    zip_code: Mapped[str] = mapped_column(String(20), nullable=True)
    street: Mapped[str] = mapped_column(String(255), nullable=True)
    street2: Mapped[str] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)

class UserBranchModel(BaseModel):
    __tablename__ = BaseTables.USER_BRANCHES

    user_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    branch_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
