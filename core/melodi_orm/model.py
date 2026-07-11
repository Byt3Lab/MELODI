"""
core/melodi_orm/model.py
========================
Définition de la classe Model racine de MelodiORM.
"""

from __future__ import annotations

from typing import Any, Type

from core.melodi_orm.query import Query
from core.melodi_orm.registry import ModelRegistry
from core.melodi_orm.relations import BaseRelation, RelationDescriptor


class ModelMeta(type):
    """
    Métaclasse pour enregistrer automatiquement les modèles dans ModelRegistry
    et attacher les descripteurs de relations logiques, physiques et virtuelles.
    """

    def __new__(mcs, name: str, bases: tuple[type, ...], namespace: dict[str, Any]) -> Any:
        # Ne pas appliquer au modèle racine "Model" lui-même
        if name == "Model":
            return super().__new__(mcs, name, bases, namespace)

        # Analyser et extraire les relations définies dans la classe
        relations: dict[str, BaseRelation] = {}
        for key, val in list(namespace.items()):
            if isinstance(val, BaseRelation):
                relations[key] = val
                # Remplacer la relation par son descripteur de lazy-loading
                namespace[key] = RelationDescriptor(key, val)

        # Récupérer les relations des classes parentes si existantes
        parent_relations: dict[str, BaseRelation] = {}
        for base in bases:
            if hasattr(base, "__relations__"):
                parent_relations.update(getattr(base, "__relations__"))

        parent_relations.update(relations)
        namespace["__relations__"] = parent_relations

        # Déterminer le nom de la table
        module_name = namespace.get("__module_name__", "base").lower()
        # Ex: SaleOrder -> sales_sale_order si module_name = sales, sinon base_sale_order
        table_name = namespace.get("__table_name__")
        if not table_name:
            # Conversion CamelCase en snake_case
            snake_name = "".join(
                [f"_{c.lower()}" if c.isupper() else c for c in name]
            ).lstrip("_")
            table_name = f"{module_name}_{snake_name}"
        namespace["__table_name__"] = table_name

        cls = super().__new__(mcs, name, bases, namespace)
        
        # Enregistrer dans le registre global
        ModelRegistry.register(cls)
        return cls


class Model(metaclass=ModelMeta):
    """
    Classe de base pour tous les modèles de MelodiORM.
    """

    __relations__: dict[str, BaseRelation] = {}
    __table_name__: str = ""
    __module_name__: str = "base"

    def __init__(self, **kwargs: Any) -> None:
        # Initialiser les attributs et colonnes
        for key, val in kwargs.items():
            setattr(self, key, val)

    @classmethod
    def table_name(cls) -> str:
        """Retourne le nom de table PostgreSQL correspondant."""
        return cls.__table_name__

    @classmethod
    def columns(cls) -> list[str]:
        """Retourne la liste des colonnes du modèle (attributs non-relations)."""
        # Pour les besoins de l'ORM, on retourne les attributs définis sur l'instance
        # excluant les relations (descripteurs) et les attributs privés/méthodes.
        cols = []
        for key, val in cls.__dict__.items():
            if (
                not key.startswith("_")
                and not isinstance(val, RelationDescriptor)
                and not callable(val)
                and not isinstance(val, classmethod)
                and not isinstance(val, staticmethod)
            ):
                cols.append(key)
        # S'assurer que 'id' est présent par défaut
        if "id" not in cols:
            cols.insert(0, "id")
        return cols

    @classmethod
    def from_row(cls: Type[Model], row: dict[str, Any]) -> Model:
        """Instancie un modèle à partir d'un enregistrement (row/dictionnaire) DB."""
        return cls(**row)

    @classmethod
    def select(cls: Type[Model]) -> Query:
        """Crée une instance de Query pour ce modèle."""
        return Query(cls)

    @classmethod
    def where(cls: Type[Model], **filters: Any) -> Query:
        """Crée une instance de Query filtrée pour ce modèle."""
        return Query(cls).where(**filters)

    def __repr__(self) -> str:
        fields = ", ".join(
            f"{k}={getattr(self, k)!r}"
            for k in self.columns()
            if hasattr(self, k)
        )
        return f"{self.__class__.__name__}({fields})"
