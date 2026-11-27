"""
core/db/virtual_fk.py
=====================
Registre centralisé en RAM des clés étrangères virtuelles inter-modules.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Literal

from core.orm.model import text

if TYPE_CHECKING:
    from core.application import Application

_SQL_IDENTIFIER_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
OnDeleteAction = Literal["RESTRICT", "SET_NULL", "CASCADE"]
_VALID_ON_DELETE: set[str] = {"RESTRICT", "SET_NULL", "CASCADE"}


def validate_sql_identifier(identifier: str, label: str = "identifier") -> str:
    """Valide qu'un nom de table ou de colonne est un identifiant SQL sûr."""
    if not isinstance(identifier, str) or not _SQL_IDENTIFIER_RE.match(identifier):
        raise ValueError(
            f"Identifiant SQL invalide pour {label}: {identifier!r}. "
            "Seuls les caractères alphanumériques et '_' sont autorisés."
        )
    return identifier


@dataclass(frozen=True)
class VirtualForeignKey:
    """Représentation en mémoire d'une clé étrangère virtuelle entre deux modules."""

    source_module: str
    source_table: str
    source_column: str
    target_module: str
    target_table: str
    target_column: str = "id"
    on_delete: OnDeleteAction = "RESTRICT"
    hook_name: str = ""
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class VirtualFKRegistry:
    """
    Registre global en RAM des clés étrangères virtuelles inter-modules.

    Permet d'automatiser les vérifications/actions transactionnelles `before_delete`
    (`RESTRICT`, `SET_NULL`, `CASCADE`) et d'exposer le graphe de dépendances
    dans l'administration sans créer de table supplémentaire en base de données.
    """

    def __init__(self, app: Application | None = None) -> None:
        self.app = app
        self._relations: list[VirtualForeignKey] = []

    def register(
        self,
        source_module: str,
        source_table: str,
        source_column: str,
        target_module: str,
        target_table: str,
        target_column: str = "id",
        on_delete: str = "RESTRICT",
        hook_name: str = "",
        description: str = "",
    ) -> VirtualForeignKey:
        """Enregistre une clé étrangère virtuelle en mémoire après validation."""
        validate_sql_identifier(source_table, "source_table")
        validate_sql_identifier(source_column, "source_column")
        validate_sql_identifier(target_table, "target_table")
        validate_sql_identifier(target_column, "target_column")

        action = on_delete.upper()
        if action not in _VALID_ON_DELETE:
            raise ValueError(
                f"Action on_delete invalide: {on_delete!r}. "
                f"Valeurs autorisées: {sorted(_VALID_ON_DELETE)}"
            )

        fk = VirtualForeignKey(
            source_module=source_module,
            source_table=source_table,
            source_column=source_column,
            target_module=target_module,
            target_table=target_table,
            target_column=target_column,
            on_delete=action,  # type: ignore[arg-type]
            hook_name=hook_name,
            description=description,
        )

        # Éviter les doublons sur la même clé logique
        self._relations = [
            existing
            for existing in self._relations
            if not (
                existing.source_module == fk.source_module
                and existing.source_table == fk.source_table
                and existing.source_column == fk.source_column
                and existing.target_module == fk.target_module
                and existing.target_table == fk.target_table
                and existing.target_column == fk.target_column
            )
        ]
        self._relations.append(fk)
        return fk

    def unregister_module(self, module_name: str) -> int:
        """Retire toutes les relations déclarées par un module donné."""
        before = len(self._relations)
        self._relations = [
            fk for fk in self._relations if fk.source_module != module_name
        ]
        return before - len(self._relations)

    def list_all(self) -> list[VirtualForeignKey]:
        """Retourne une copie de toutes les relations enregistrées."""
        return list(self._relations)

    def get_dependents(self, target_module: str) -> list[VirtualForeignKey]:
        """Retourne les relations pointant vers un module cible."""
        return [fk for fk in self._relations if fk.target_module == target_module]

    def get_dependencies(self, source_module: str) -> list[VirtualForeignKey]:
        """Retourne les relations déclarées par un module source."""
        return [fk for fk in self._relations if fk.source_module == source_module]

    def get_graph(self, module_filter: str | None = None) -> dict[str, Any]:
        """
        Construit le graphe des dépendances (nœuds, arêtes, statistiques)
        pour l'API et l'aperçu visuel d'administration.
        """
        filtered = self._relations
        if module_filter:
            q = module_filter.strip().lower()
            filtered = [
                fk
                for fk in self._relations
                if q in fk.source_module.lower()
                or q in fk.target_module.lower()
                or q in fk.source_table.lower()
                or q in fk.target_table.lower()
            ]

        module_stats: dict[str, dict[str, int]] = {}
        for fk in filtered:
            module_stats.setdefault(fk.source_module, {"outgoing": 0, "incoming": 0})
            module_stats.setdefault(fk.target_module, {"outgoing": 0, "incoming": 0})
            module_stats[fk.source_module]["outgoing"] += 1
            module_stats[fk.target_module]["incoming"] += 1

        nodes = [
            {
                "id": mod_name,
                "label": mod_name,
                "outgoing": counts["outgoing"],
                "incoming": counts["incoming"],
            }
            for mod_name, counts in sorted(module_stats.items())
        ]

        edges = [
            {
                **fk.to_dict(),
                "id": f"{fk.source_module}.{fk.source_table}.{fk.source_column}->{fk.target_module}.{fk.target_table}.{fk.target_column}",
            }
            for fk in filtered
        ]

        stats = {
            "total_relations": len(filtered),
            "total_modules": len(nodes),
            "restrict_count": sum(1 for fk in filtered if fk.on_delete == "RESTRICT"),
            "set_null_count": sum(1 for fk in filtered if fk.on_delete == "SET_NULL"),
            "cascade_count": sum(1 for fk in filtered if fk.on_delete == "CASCADE"),
        }

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": stats,
        }

    def build_delete_handler(
        self, fk: VirtualForeignKey
    ) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
        """
        Génère un callback asynchrone pour `before_delete` exécutant l'action
        (`RESTRICT`, `SET_NULL`, `CASCADE`) dans la session SQL du payload.
        """
        table = validate_sql_identifier(fk.source_table, "source_table")
        column = validate_sql_identifier(fk.source_column, "source_column")

        async def _virtual_fk_delete_handler(payload: dict[str, Any]) -> dict[str, Any]:
            if not isinstance(payload, dict):
                return payload

            # Si déjà bloqué par un filtre précédent, ne pas effectuer de mutations
            if payload.get("allowed", True) is False:
                return payload

            session = payload.get("session")
            entity_id = payload.get("entity_id")
            if session is None or entity_id is None:
                return payload

            if fk.on_delete == "RESTRICT":
                stmt = text(
                    f"SELECT 1 FROM {table} WHERE {column} = :entity_id LIMIT 1"
                )
                result = await session.execute(stmt, {"entity_id": entity_id})
                if result.first() is not None:
                    payload["allowed"] = False
                    payload["reason"] = (
                        f"Suppression bloquée par {fk.source_module} "
                        f"({fk.source_table}.{fk.source_column} référence cet enregistrement)."
                    )
            elif fk.on_delete == "SET_NULL":
                stmt = text(
                    f"UPDATE {table} SET {column} = NULL WHERE {column} = :entity_id"
                )
                await session.execute(stmt, {"entity_id": entity_id})
            elif fk.on_delete == "CASCADE":
                stmt = text(
                    f"DELETE FROM {table} WHERE {column} = :entity_id"
                )
                await session.execute(stmt, {"entity_id": entity_id})

            return payload

        return _virtual_fk_delete_handler
