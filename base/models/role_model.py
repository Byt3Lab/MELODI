from datetime import datetime
from typing import Optional
from core.orm.model import BaseModel, Mapped, mapped_column, DateTime, String, Boolean
from ..config import BaseTables

class RoleModel(BaseModel):
    __tablename__ = BaseTables.ROLES

    role_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    title_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=True)
    module_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

class RolePermissionModel(BaseModel):
    __tablename__ = BaseTables.ROLE_PERMISSIONS

    role_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    permission_id: Mapped[str] = mapped_column(String(255), primary_key=True)

class UserRoleModel(BaseModel):
    __tablename__ = BaseTables.USER_ROLES

    user_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    role_id: Mapped[str] = mapped_column(String(100), primary_key=True)

class RoleInheritanceModel(BaseModel):
    __tablename__ = BaseTables.ROLE_INHERITANCE

    parent_role_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    child_role_id: Mapped[str] = mapped_column(String(100), primary_key=True)
