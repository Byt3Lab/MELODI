from datetime import datetime
from base.config import BaseTables
from core.orm.model import BaseModel, relationship, Mapped, mapped_column, String, Boolean, DateTime, ForeignKey, Date, Integer

class ContactModel(BaseModel):
    __tablename__ = BaseTables.CONTACTS

    contact_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    is_person: Mapped[bool] = mapped_column(Boolean)
    user: Mapped["UserModel"] = relationship("UserModel", back_populates="contact", uselist=False)
    first_name: Mapped[str] = mapped_column(String(255), nullable=True)
    last_name: Mapped[str] = mapped_column(String(255), nullable=True)
    url_profil_icon: Mapped[str] = mapped_column(String(255), nullable=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(100), nullable=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    date_of_birth: Mapped[Date] = mapped_column(Date, nullable=True, index=True)
    notes: Mapped[str] = mapped_column(String(1000), nullable=True)
    website: Mapped[str] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(100), nullable=True)

    # ── Géographie normalisée (optionnelle — structure hybride) ──────────────────────────
    # Champs FK vers la hiérarchie normalisée (pour les contacts évolués)
    country_id: Mapped[str] = mapped_column(
        String(3),
        ForeignKey(f"{BaseTables.GEO_COUNTRIES}.code_iso", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    region_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_REGIONS}.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    city_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_CITIES}.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Adresse physique
    street_address: Mapped[str] = mapped_column(String(255), nullable=True)
    # Champs texte libre pour les tiers hors-zone (pas dans la base normalisée)
    free_text_city: Mapped[str] = mapped_column(String(100), nullable=True)
    free_text_state_province: Mapped[str] = mapped_column(String(100), nullable=True)

    companies = relationship(
        "ContactModel",
        secondary=BaseTables.CONTACT_COMPANY_REL,
        primaryjoin="ContactModel.contact_id == ContactCompanyRelModel.person_contact_id",
        secondaryjoin="ContactModel.contact_id == ContactCompanyRelModel.company_contact_id",
        back_populates="employees"
    )
    employees = relationship(
        "ContactModel",
        secondary=BaseTables.CONTACT_COMPANY_REL,
        primaryjoin="ContactModel.contact_id == ContactCompanyRelModel.company_contact_id",
        secondaryjoin="ContactModel.contact_id == ContactCompanyRelModel.person_contact_id",
        back_populates="companies"
    )
    categories = relationship("ContactCategoryModel", secondary=BaseTables.CONTACT_CATEGORY_REL)
    addresses = relationship("ContactAddressModel", primaryjoin="ContactModel.contact_id == ContactAddressModel.contact_id", cascade="all, delete-orphan")
    channels = relationship("ContactChannelModel", primaryjoin="ContactModel.contact_id == ContactChannelModel.contact_id", cascade="all, delete-orphan")

    # ── Géographie relationships ───────────────────────────────────────────────────
    country = relationship(
        "CountryModel",
        foreign_keys="[ContactModel.country_id]",
        primaryjoin="ContactModel.country_id == CountryModel.code_iso",
        lazy="selectin",
    )
    region = relationship(
        "RegionModel",
        foreign_keys="[ContactModel.region_id]",
        primaryjoin="ContactModel.region_id == RegionModel.id",
        lazy="selectin",
    )
    city_ref = relationship(
        "CityModel",
        foreign_keys="[ContactModel.city_id]",
        primaryjoin="ContactModel.city_id == CityModel.id",
        lazy="selectin",
    )

    @property
    def roles_list(self) -> list[str]:
        roles = [cat.slug for cat in self.categories] if self.categories else []
        if self.user and "user" not in roles:
            roles.append("user")
        return roles

    @property
    def avatar(self) -> str | None:
        return self.url_profil_icon

    @property
    def job_title(self) -> str | None:
        return None

    @property
    def mobile(self) -> str | None:
        return None

    @property
    def name(self) -> str:
        if self.is_person:
            parts = [p for p in [self.first_name, self.last_name] if p]
            return " ".join(parts) or "Individu sans nom"
        return self.company_name or "Entreprise sans nom"

    @property
    def type(self) -> str:
        return "person" if self.is_person else "company"

    @type.setter
    def type(self, value: str):
        self.is_person = (value == "person")

class ContactAddressModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_ADDRESSES

    address_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    contact_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACTS}.contact_id", ondelete="CASCADE"))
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
    contact_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACTS}.contact_id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(50))  # 'email', 'phone', 'whatsapp', etc.
    value: Mapped[str] = mapped_column(String(255))
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

class ContactCategoryModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_CATEGORIES

    category_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    color: Mapped[str] = mapped_column(String(50), nullable=True)

class ContactCategoryRel(BaseModel):
    __tablename__ = BaseTables.CONTACT_CATEGORY_REL

    contact_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACTS}.contact_id"), primary_key=True)
    category_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACT_CATEGORIES}.category_id"), primary_key=True)

class ContactCompanyRelModel(BaseModel):
    __tablename__ = BaseTables.CONTACT_COMPANY_REL

    person_contact_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACTS}.contact_id", ondelete="CASCADE"), primary_key=True)
    company_contact_id: Mapped[str] = mapped_column(String(100), ForeignKey(f"{BaseTables.CONTACTS}.contact_id", ondelete="CASCADE"), primary_key=True)
    job_title: Mapped[str] = mapped_column(String(100), nullable=True)
    is_primary_contact: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
