from datetime import datetime
from core.orm.model import BaseModel, Mapped, mapped_column, String, Boolean, DateTime
from ..config import BaseTables

class ContactModel(BaseModel):
    __tablename__ = BaseTables.CONTACTS

    contact_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    type: Mapped[str] = mapped_column(String(50), default="person")  # 'person' or 'company'
    parent_contact_id: Mapped[str] = mapped_column(String(100), nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(255), nullable=True)
    job_title: Mapped[str] = mapped_column(String(255), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(100), nullable=True)
    mobile: Mapped[str] = mapped_column(String(100), nullable=True)
    website: Mapped[str] = mapped_column(String(255), nullable=True)
    is_customer: Mapped[bool] = mapped_column(Boolean, default=False)
    is_supplier: Mapped[bool] = mapped_column(Boolean, default=False)
    is_employee: Mapped[bool] = mapped_column(Boolean, default=False)
    is_user: Mapped[bool] = mapped_column(Boolean, default=False)
    roles: Mapped[str] = mapped_column(String(1000), nullable=True, default="")
    notes: Mapped[str] = mapped_column(String(1000), nullable=True)
    avatar: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)

    @property
    def roles_list(self) -> list[str]:
        if not self.roles:
            return []
        return [r.strip() for r in self.roles.split(",") if r.strip()]

class ContactAddressModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_ADDRESSES

    address_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    contact_id: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50), default="office")  # 'invoice', 'delivery', etc.
    country: Mapped[str] = mapped_column(String(100), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=True)
    zip_code: Mapped[str] = mapped_column(String(20), nullable=True)
    street: Mapped[str] = mapped_column(String(255), nullable=True)
    street2: Mapped[str] = mapped_column(String(255), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

class ContactChannelModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_CHANNELS

    channel_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    contact_id: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50))  # 'email', 'phone', 'whatsapp', etc.
    value: Mapped[str] = mapped_column(String(255))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

class ContactCategoryModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_CATEGORIES

    category_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    color: Mapped[str] = mapped_column(String(50), nullable=True)
    parent_id: Mapped[str] = mapped_column(String(100), nullable=True)

class ContactCategoryRel(BaseModel):
    __tablename__ = BaseTables.CONTACT_CATEGORY_REL

    contact_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    category_id: Mapped[str] = mapped_column(String(100), primary_key=True)
