"""
core/melodi_orm/query.py
========================
QueryBuilder et SQLCompiler pour MelodiORM.
Gère la génération des requêtes PostgreSQL, les jointures automatiques,
les alias uniques (t1, t2...) et les filtres.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Type

from core.melodi_orm.exceptions import RelationNotAvailableError

if TYPE_CHECKING:
    from core.melodi_orm.model import Model


class Query:
    """Représente une requête en cours de construction dans MelodiORM."""

    def __init__(self, model_cls: Type[Model]) -> None:
        self.model_cls = model_cls
        self.joins: list[tuple[str, str]] = []  # (relation_name, join_type)
        self.eager_loads: list[str] = []
        self.filters: dict[str, Any] = {}
        self.orders: list[str] = []
        self.groups: list[str] = []

    def join(self, relation_name: str, join_type: str = "JOIN") -> Query:
        """Ajoute une jointure (INNER, LEFT, RIGHT, FULL) à la requête."""
        self.joins.append((relation_name, join_type))
        return self

    def left_join(self, relation_name: str) -> Query:
        return self.join(relation_name, "LEFT JOIN")

    def right_join(self, relation_name: str) -> Query:
        return self.join(relation_name, "RIGHT JOIN")

    def full_join(self, relation_name: str) -> Query:
        return self.join(relation_name, "FULL JOIN")

    def with_(self, *relation_names: str) -> Query:
        """Configure le chargement immédiat (eager loading) des relations."""
        self.eager_loads.extend(relation_names)
        return self

    def where(self, **filters: Any) -> Query:
        """Ajoute des clauses WHERE. Gère la syntaxe relation__champ."""
        self.filters.update(filters)
        return self

    def order_by(self, *fields: str) -> Query:
        """Ajoute des tris (ex: 'customer.name')."""
        self.orders.extend(fields)
        return self

    def group_by(self, *fields: str) -> Query:
        """Ajoute des regroupements."""
        self.groups.extend(fields)
        return self

    def compile(self) -> tuple[str, dict[str, Any]]:
        """Compile la requête en SQL PostgreSQL avec les paramètres associés."""
        compiler = SQLCompiler(self)
        return compiler.compile()

    async def execute(self, app: Any = None) -> list[Model]:
        """Exécute la requête SQL compilée et retourne les instances de Modèle."""
        sql, params = self.compile()
        
        # Récupérer l'instance app
        actual_app = app or getattr(self.model_cls, "app", None)
        if not actual_app:
            # Fallback temporaire/mock pour tests
            return []

        rows = await actual_app.db.execute(sql, params, query_type="read")
        
        # Instancier les modèles
        instances = []
        for row in rows:
            # Instancier le modèle principal
            inst = self.model_cls.from_row(row)
            
            # Gérer l'eager loading si demandé
            if self.eager_loads:
                for rel_name in self.eager_loads:
                    rel = self.model_cls.__relations__.get(rel_name)
                    if rel and rel.is_available():
                        # Chercher les données préfixées dans le row
                        target_cls = rel.target_model_cls
                        # Ex: relation_name = 'customer' -> préfixe 'customer__'
                        prefix = f"{rel_name}__"
                        sub_row = {k[len(prefix):]: v for k, v in row.items() if k.startswith(prefix)}
                        if sub_row and any(sub_row.values()):
                            related_inst = target_cls.from_row(sub_row)
                            setattr(inst, f"_cache_{rel_name}", related_inst)
            
            instances.append(inst)
            
        return instances


class SQLCompiler:
    """Compilateur SQL pour convertir un Query en chaîne SQL PostgreSQL."""

    def __init__(self, query: Query) -> None:
        self.query = query
        self.params: dict[str, Any] = {}
        self.param_counter = 1
        
        # Gestion des alias de tables
        self.table_aliases: dict[str, str] = {
            self.query.model_cls.table_name(): "t0"
        }
        self.alias_counter = 1

    def _get_alias(self, table_name: str) -> str:
        if table_name not in self.table_aliases:
            self.table_aliases[table_name] = f"t{self.alias_counter}"
            self.alias_counter += 1
        return self.table_aliases[table_name]

    def _add_param(self, value: Any) -> str:
        name = f"p{self.param_counter}"
        self.param_counter += 1
        self.params[name] = value
        return f":{name}"

    def compile(self) -> tuple[str, dict[str, Any]]:
        model_cls = self.query.model_cls
        main_table = model_cls.table_name()
        t0 = self._get_alias(main_table)

        # 1. Générer les colonnes SELECT
        select_cols = [f"{t0}.{col} AS {col}" for col in model_cls.columns()]
        
        # 2. Gérer le eager loading (sélectionner aussi les colonnes des relations)
        join_clauses = []
        processed_joins = set()

        # Fusionner joins explicites et eager loads
        all_joins = list(self.query.joins)
        for rel_name in self.query.eager_loads:
            if not any(j[0] == rel_name for j in all_joins):
                all_joins.append((rel_name, "LEFT JOIN"))

        # Gérer aussi les joins implicites venant des filtres (relation__champ)
        for filter_key in self.query.filters.keys():
            if "__" in filter_key:
                rel_name = filter_key.split("__")[0]
                if not any(j[0] == rel_name for j in all_joins):
                    all_joins.append((rel_name, "LEFT JOIN"))

        for rel_name, join_type in all_joins:
            if rel_name in processed_joins:
                continue
                
            rel = model_cls.__relations__.get(rel_name)
            if not rel:
                continue

            if not rel.is_available():
                raise RelationNotAvailableError(
                    model_name=model_cls.__name__,
                    relation_name=rel_name,
                    target_model=rel.target_model_name
                )

            target_cls = rel.target_model_cls
            target_table = target_cls.table_name()
            t_alias = self._get_alias(target_table)

            # Ajouter le JOIN clause
            # local_field et remote_field de la relation
            local_col = rel.local_field
            remote_col = rel.remote_field
            
            join_clauses.append(
                f"{join_type} {target_table} AS {t_alias} "
                f"ON {t0}.{local_col} = {t_alias}.{remote_col}"
            )

            # Si la relation est dans eager_loads, on ajoute ses colonnes dans SELECT avec préfixe relation__
            if rel_name in self.query.eager_loads:
                for col in target_cls.columns():
                    select_cols.append(f"{t_alias}.{col} AS {rel_name}__{col}")

            processed_joins.add(rel_name)

        # 3. Clauses WHERE
        where_clauses = []
        for key, val in self.query.filters.items():
            if "__" in key:
                # Filtrage sur relation (ex: customer__country="CM" ou customer__name__icontains="Gaetan")
                parts = key.split("__")
                rel_name = parts[0]
                
                rel = model_cls.__relations__.get(rel_name)
                if not rel or not rel.is_available():
                    raise RelationNotAvailableError(
                        model_name=model_cls.__name__,
                        relation_name=rel_name,
                        target_model=rel.target_model_name if rel else "unknown"
                    )

                target_cls = rel.target_model_cls
                target_table = target_cls.table_name()
                t_alias = self._get_alias(target_table)

                # Reste de la chaîne (ex: ["country"] ou ["name", "icontains"])
                field_name = parts[1]
                op = "="
                if len(parts) > 2:
                    op_type = parts[2]
                    if op_type == "icontains":
                        op = "ILIKE"
                        val = f"%{val}%"
                    elif op_type == "contains":
                        op = "LIKE"
                        val = f"%{val}%"
                    elif op_type == "gt":
                        op = ">"
                    elif op_type == "lt":
                        op = "<"

                p_placeholder = self._add_param(val)
                where_clauses.append(f"{t_alias}.{field_name} {op} {p_placeholder}")
            else:
                # Filtrage sur table principale
                p_placeholder = self._add_param(val)
                where_clauses.append(f"{t0}.{key} = {p_placeholder}")

        # 4. Tris ORDER BY
        order_clauses = []
        for order_field in self.query.orders:
            direction = "ASC"
            if order_field.startswith("-"):
                direction = "DESC"
                order_field = order_field[1:]
                
            if "." in order_field:
                rel_name, field = order_field.split(".", 1)
                rel = model_cls.__relations__.get(rel_name)
                if rel and rel.is_available():
                    target_table = rel.target_model_cls.table_name()
                    t_alias = self._get_alias(target_table)
                    order_clauses.append(f"{t_alias}.{field} {direction}")
            else:
                order_clauses.append(f"{t0}.{order_field} {direction}")

        # 5. Regroupements GROUP BY
        group_clauses = []
        for group_field in self.query.groups:
            if "." in group_field:
                rel_name, field = group_field.split(".", 1)
                rel = model_cls.__relations__.get(rel_name)
                if rel and rel.is_available():
                    target_table = rel.target_model_cls.table_name()
                    t_alias = self._get_alias(target_table)
                    group_clauses.append(f"{t_alias}.{field}")
            else:
                group_clauses.append(f"{t0}.{group_field}")

        # Assemblage final de la requête SQL
        sql = f"SELECT {', '.join(select_cols)} FROM {main_table} AS {t0}"
        if join_clauses:
            sql += " " + " ".join(join_clauses)
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        if group_clauses:
            sql += " GROUP BY " + ", ".join(group_clauses)
        if order_clauses:
            sql += " ORDER BY " + ", ".join(order_clauses)

        return sql, self.params
