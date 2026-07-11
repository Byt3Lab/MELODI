"""
core/melodi_orm/registry.py
===========================
Registre global des modèles (ModelRegistry) de MelodiORM.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Type

from core.melodi_orm.exceptions import RelationNotAvailableError

if TYPE_CHECKING:
    from core.melodi_orm.model import Model
    from core.melodi_orm.relations import BaseRelation


class ModelRegistry:
    """
    Registre global centralisé pour tous les modèles de MelodiORM.
    
    Permet de découpler les dépendances directes d'import Python entre
    les modules de l'ERP en résolvant les références de chaînes (ex: "base.Contact").
    """

    _models: dict[str, Type[Model]] = {}

    @classmethod
    def register(cls, model_cls: Type[Model]) -> None:
        """
        Enregistre un modèle dans le registre global.
        
        Parameters
        ----------
        model_cls : Type[Model]
            Classe de modèle héritant de Model.
        """
        # Le nom qualifié est par exemple "base.Contact" ou "sales.SaleOrder"
        # Il peut être spécifié via __module_name__ et __name__ ou calculé.
        module_name = getattr(model_cls, "__module_name__", "base").lower()
        model_name = model_cls.__name__
        qualified_name = f"{module_name}.{model_name}"
        
        cls._models[qualified_name] = model_cls
        cls._models[model_name] = model_cls  # Raccourci local sans préfixe
        
        # Résoudre les relations en attente
        cls.resolve()

    @classmethod
    def resolve(cls) -> None:
        """Tente de résoudre les relations de tous les modèles enregistrés."""
        for model_cls in cls._models.values():
            relations = getattr(model_cls, "__relations__", {})
            for rel in relations.values():
                if not rel.resolved:
                    try:
                        rel.resolve_target()
                    except Exception:
                        # On ignore silencieusement au démarrage
                        pass

    @classmethod
    def get_model(cls, qualified_name: str) -> Type[Model]:
        """
        Retourne la classe du modèle correspondant au nom qualifié.
        
        Raises
        ------
        KeyError
            Si le modèle n'est pas enregistré.
        """
        if qualified_name in cls._models:
            return cls._models[qualified_name]
        
        # Si le nom n'a pas de point, on cherche s'il y a une classe de ce nom
        for name, model_cls in cls._models.items():
            if name.split(".")[-1] == qualified_name:
                return model_cls
                
        raise KeyError(f"Le modèle '{qualified_name}' n'est pas enregistré.")

    @classmethod
    def has_model(cls, qualified_name: str) -> bool:
        """Indique si un modèle est enregistré."""
        try:
            cls.get_model(qualified_name)
            return True
        except KeyError:
            return False

    @classmethod
    def has_module(cls, module_name: str) -> bool:
        """Indique si un module possède des modèles enregistrés."""
        prefix = f"{module_name.lower()}."
        return any(name.startswith(prefix) for name in cls._models.keys())

    @classmethod
    def get_relations(cls, model_cls: Type[Model]) -> dict[str, BaseRelation]:
        """Retourne le dictionnaire des relations d'un modèle."""
        return getattr(model_cls, "__relations__", {})

    @classmethod
    def list_models(cls) -> list[str]:
        """Retourne la liste des noms de modèles enregistrés (uniques)."""
        return sorted(list({name for name in cls._models.keys() if "." in name}))

    @classmethod
    def list_modules(cls) -> list[str]:
        """Retourne la liste des modules enregistrés."""
        return sorted(list({name.split(".")[0] for name in cls._models.keys() if "." in name}))

    @classmethod
    def clear(cls) -> None:
        """Vide le registre (principalement pour les tests)."""
        cls._models.clear()
