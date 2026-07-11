"""
core/melodi_orm/relations.py
============================
Définition des relations (BaseRelation, ForeignKey, Relation, VirtualRelation)
et de leur descripteur de lazy-loading pour MelodiORM.
"""

from __future__ import annotations

import asyncio
from abc import ABC
from typing import TYPE_CHECKING, Any, Callable, Type

from core.melodi_orm.exceptions import RelationNotAvailableError
from core.melodi_orm.registry import ModelRegistry

if TYPE_CHECKING:
    from core.melodi_orm.model import Model


class RelationDescriptor:
    """
    Descripteur Python pour gérer le chargement à la demande (lazy loading)
    des relations logiques, physiques ou virtuelles.
    """

    def __init__(self, name: str, relation: BaseRelation) -> None:
        self.name = name
        self.relation = relation
        self.cache_key = f"_cache_{name}"

    def __get__(self, instance: Model | None, owner: Type[Model]) -> Any:
        if instance is None:
            return self.relation

        # Si déjà en cache dans l'instance
        if hasattr(instance, self.cache_key):
            return getattr(instance, self.cache_key)

        # Si le modèle cible n'est pas disponible, lever l'exception requise
        if not self.relation.is_available():
            raise RelationNotAvailableError(
                model_name=owner.__name__,
                relation_name=self.name,
                target_model=self.relation.target_model_name,
            )

        # On effectue le chargement. Puisqu'on est dans une propriété synchrone,
        # on lance une boucle d'événement asynchrone synchrone si possible,
        # ou on stocke une fonction/un awaitable. Mais pour le pattern d'accès synchrone
        # `order.customer`, on doit résoudre la relation de façon asynchrone dans Quart
        # en utilisant un helper synchrone d'attente (run_sync), ou simplement en chargeant
        # la valeur. Pour correspondre au besoin d'accès direct standard `order.customer`,
        # nous retournons la valeur résolue.
        
        # En contexte asynchrone Quart, les attributs d'objets sont souvent pré-chargés (eager loading)
        # ou résolus de manière synchrone via une boucle d'exécution bloquante contrôlée si nécessaire.
        # Implémentons la résolution synchrone/asynchrone.
        try:
            val = self.relation.load_lazy(instance)
            setattr(instance, self.cache_key, val)
            return val
        except Exception as exc:
            raise RuntimeError(f"Erreur de lazy loading sur la relation '{self.name}': {exc}") from exc


class BaseRelation(ABC):
    """Classe de base abstraite pour toutes les relations de MelodiORM."""

    def __init__(
        self,
        model: str,
        local_field: str | None = None,
        remote_field: str = "id",
    ) -> None:
        self.target_model_name = model
        self.local_field = local_field
        self.remote_field = remote_field
        self.target_model_cls: Type[Model] | None = None
        self.resolved = False

    def resolve_target(self) -> None:
        """Tente de résoudre la classe de modèle cible."""
        if not self.resolved:
            try:
                self.target_model_cls = ModelRegistry.get_model(self.target_model_name)
                self.resolved = True
            except KeyError:
                self.resolved = False

    def is_available(self) -> bool:
        """Indique si la relation est disponible (le modèle cible est enregistré)."""
        self.resolve_target()
        return self.resolved

    def load_lazy(self, instance: Model) -> Any:
        """Charge la relation de façon synchrone pour le descripteur."""
        # Pour le lazy loading asynchrone dans Quart :
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                future = asyncio.run_coroutine_threadsafe(self.load_lazy_async(instance), loop)
                return future.result()
        except RuntimeError:
            pass
        return asyncio.run(self.load_lazy_async(instance))

    async def load_lazy_async(self, instance: Model) -> Any:
        """Méthode asynchrone de chargement différé."""
        raise NotImplementedError


class ForeignKey(BaseRelation):
    """
    Relation physique (Foreign Key SQL).
    Utilisée au sein d'un même module.
    """

    def __init__(
        self,
        model: str,
        local_field: str | None = None,
        remote_field: str = "id",
        on_delete: str = "CASCADE",
        on_update: str = "CASCADE",
    ) -> None:
        super().__init__(model, local_field, remote_field)
        self.on_delete = on_delete
        self.on_update = on_update

    async def load_lazy_async(self, instance: Model) -> Any:
        local_val = getattr(instance, self.local_field)
        if local_val is None:
            return None
        target_cls = self.target_model_cls
        if target_cls is None:
            raise RelationNotAvailableError(
                model_name=type(instance).__name__,
                relation_name="foreign_key",
                target_model=self.target_model_name,
            )
        # Exécuter la requête select
        result = await target_cls.where(**{self.remote_field: local_val})
        return result[0] if result else None


class Relation(BaseRelation):
    """
    Relation logique inter-module.
    Ne génère aucune contrainte SQL/FOREIGN KEY dans PostgreSQL.
    """

    async def load_lazy_async(self, instance: Model) -> Any:
        local_val = getattr(instance, self.local_field)
        if local_val is None:
            return None
        target_cls = self.target_model_cls
        if target_cls is None:
            raise RelationNotAvailableError(
                model_name=type(instance).__name__,
                relation_name="relation",
                target_model=self.target_model_name,
            )
        result = await target_cls.where(**{self.remote_field: local_val})
        return result[0] if result else None


class VirtualRelation(BaseRelation):
    """
    Relation virtuelle qui n'existe pas en DB, résolue via un provider,
    une requête personnalisée, un callback, etc.
    """

    def __init__(
        self,
        model: str | None = None,
        provider: str | Callable | None = None,
        query: Type[Any] | None = None,
    ) -> None:
        super().__init__(model or "base.Virtual", None, "id")
        self.provider = provider
        self.query_cls = query
        # Une relation virtuelle est toujours considérée comme résolue
        self.resolved = True

    def is_available(self) -> bool:
        return True

    async def load_lazy_async(self, instance: Model) -> Any:
        if self.provider:
            if callable(self.provider):
                if asyncio.iscoroutinefunction(self.provider):
                    return await self.provider(instance)
                return self.provider(instance)
            # Si provider sous forme de chaîne (ex: "crm.statistics_provider")
            # on peut appeler une action ou un helper dynamique de MELODI
            app = getattr(instance, "app", None)
            if app and hasattr(app, "hook_manager"):
                # Déclencher le hook
                res = await app.hook_manager.trigger(self.provider, instance=instance)
                return res[0] if res else None
            return None
        elif self.query_cls:
            # Exécuter la classe Query personnalisée
            q = self.query_cls(instance)
            if hasattr(q, "execute"):
                if asyncio.iscoroutinefunction(q.execute):
                    return await q.execute()
                return q.execute()
        return None
