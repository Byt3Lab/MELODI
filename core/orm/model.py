# core/db.py
from sqlalchemy import Integer, String, Float, Boolean, DateTime, text, Text, ForeignKey, Date, Numeric, Enum
from sqlalchemy.orm import DeclarativeBase, mapped_column, Mapped, relationship

# 1. On définit la classe de base standard de l'ERP

class BaseModel(DeclarativeBase):
    pass

# 2. On exporte les alias directement au niveau du module pour un import groupé
# (C'est la méthode standard en Python pour créer un "Façade Pattern")
__all__ = [
    "BaseModel",
    "Mapped",
    "mapped_column",
    "Integer",
    "String",
    "Float",
    "Boolean",
    "DateTime",
    "Date",
    "text",
    "ForeignKey",
    "relationship",
    "Numeric",
    "Enum",
    "Text"
]