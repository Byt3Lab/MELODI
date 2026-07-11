"""
core/melodi_orm/__init__.py
===========================
Exports publics du package MelodiORM.
"""

from core.melodi_orm.exceptions import (
    MelodiORMException,
    RelationNotAvailableError,
)
from core.melodi_orm.model import Model
from core.melodi_orm.query import Query, SQLCompiler
from core.melodi_orm.registry import ModelRegistry
from core.melodi_orm.relations import (
    BaseRelation,
    ForeignKey,
    Relation,
    VirtualRelation,
    RelationDescriptor,
)

__all__ = [
    # Modèle et base
    "Model",
    "ModelRegistry",
    # Relations
    "BaseRelation",
    "ForeignKey",
    "Relation",
    "VirtualRelation",
    "RelationDescriptor",
    # Query et Compilation
    "Query",
    "SQLCompiler",
    # Exceptions
    "MelodiORMException",
    "RelationNotAvailableError",
]
