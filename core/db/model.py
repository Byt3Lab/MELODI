# core/db.py
from sqlalchemy import Integer, String, Float, Boolean, DateTime
from sqlalchemy.orm import DeclarativeBase, mapped_column, Mapped

# 1. On définit la classe de base standard de l'ERP
class Model(DeclarativeBase):
    pass

# 2. On exporte les alias directement au niveau du module pour un import groupé
# (C'est la méthode standard en Python pour créer un "Façade Pattern")
__all__ = [
    "Model",
    "Mapped",
    "mapped_column",
    "Integer",
    "String",
    "Float",
    "Boolean",
    "DateTime"
]