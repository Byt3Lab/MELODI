"""
tests/test_vfk_modules_a_b.py
=============================
Tests d'intégration et mode interactif pour les clés étrangères virtuelles
entre `vfk_module_a` (parent) et `vfk_module_b` (enfant).

Usage :
  Tests automatisés :
    venv/bin/python -m unittest tests/test_vfk_modules_a_b.py -v

  Test interactif CLI :
    venv/bin/python tests/test_vfk_modules_a_b.py --interactive
"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import sys
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from base.controllers.api.modules import ModulesAPIController
from core.db.virtual_fk import VirtualFKRegistry
from core.module.module_manager import ModuleManager
from core.routing import Request, Response
from core.utils import HookManager
from modules.vfk_module_a.module import VfkModuleA
from modules.vfk_module_a.services.vfk_a_service import (
    CannotDeleteEntityError,
    VfkAService,
)
from modules.vfk_module_b.module import VfkModuleB


class _SQLiteCursorResult:
    def __init__(self, cursor: sqlite3.Cursor):
        self._rows = cursor.fetchall()

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)


class _SQLiteSession:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    async def execute(self, stmt, params=None):
        sql = getattr(stmt, "text", str(stmt))
        cur = self.conn.execute(sql, params or {})
        return _SQLiteCursorResult(cur)


class _TransactionalSQLiteDB:
    """Base SQLite en mémoire avec support réel de BEGIN / COMMIT / ROLLBACK."""

    def __init__(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.conn.execute("CREATE TABLE vfk_a_entities (id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT)")
        self.conn.execute("CREATE TABLE vfk_b_restrict_refs (id TEXT PRIMARY KEY, parent_id TEXT NOT NULL, label TEXT NOT NULL)")
        self.conn.execute("CREATE TABLE vfk_b_cascade_refs (id TEXT PRIMARY KEY, parent_id TEXT NOT NULL, label TEXT NOT NULL)")
        self.conn.execute("CREATE TABLE vfk_b_setnull_refs (id TEXT PRIMARY KEY, parent_id TEXT, label TEXT NOT NULL)")

    @asynccontextmanager
    async def transaction(self):
        self.conn.execute("BEGIN")
        session = _SQLiteSession(self.conn)
        try:
            yield session
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def seed_demo_data(self):
        self.conn.execute("DELETE FROM vfk_b_restrict_refs")
        self.conn.execute("DELETE FROM vfk_b_cascade_refs")
        self.conn.execute("DELETE FROM vfk_b_setnull_refs")
        self.conn.execute("DELETE FROM vfk_a_entities")

        parents = [
            ("p_restrict", "Parent Protégé (RESTRICT)", "active"),
            ("p_cascade", "Parent Cascade (CASCADE)", "active"),
            ("p_setnull", "Parent Détachable (SET_NULL)", "active"),
            ("p_mixed", "Parent Mixte (CASCADE + RESTRICT)", "active"),
            ("p_orphan", "Parent Sans Enfant", "active"),
        ]
        self.conn.executemany("INSERT INTO vfk_a_entities VALUES (?, ?, ?)", parents)

        self.conn.executemany(
            "INSERT INTO vfk_b_restrict_refs VALUES (?, ?, ?)",
            [
                ("r1", "p_restrict", "Facture critique #1"),
                ("r2", "p_mixed", "Facture critique mixte"),
            ],
        )
        self.conn.executemany(
            "INSERT INTO vfk_b_cascade_refs VALUES (?, ?, ?)",
            [
                ("c1", "p_cascade", "Log éphémère #1"),
                ("c2", "p_cascade", "Log éphémère #2"),
                ("c3", "p_mixed", "Log mixte (doit être restauré si rollback)"),
            ],
        )
        self.conn.executemany(
            "INSERT INTO vfk_b_setnull_refs VALUES (?, ?, ?)",
            [
                ("s1", "p_setnull", "Historique détachable #1"),
            ],
        )

    def snapshot(self) -> dict:
        return {
            "vfk_a_entities": self.conn.execute("SELECT id, name, status FROM vfk_a_entities ORDER BY id").fetchall(),
            "vfk_b_restrict_refs": self.conn.execute("SELECT id, parent_id, label FROM vfk_b_restrict_refs ORDER BY id").fetchall(),
            "vfk_b_cascade_refs": self.conn.execute("SELECT id, parent_id, label FROM vfk_b_cascade_refs ORDER BY id").fetchall(),
            "vfk_b_setnull_refs": self.conn.execute("SELECT id, parent_id, label FROM vfk_b_setnull_refs ORDER BY id").fetchall(),
        }

    def close(self):
        self.conn.close()


async def build_test_environment():
    """Instancie l'application mockée, les 2 modules A & B et le registre VirtualFK."""
    db = _TransactionalSQLiteDB()
    db.seed_demo_data()

    hook_manager = HookManager()
    virtual_fks = VirtualFKRegistry()

    app = SimpleNamespace(
        hook_manager=hook_manager,
        virtual_fks=virtual_fks,
        db=db,
        module_manager=None,
    )

    mod_a = VfkModuleA(name="vfk_module_a", router_name="vfk_module_a")
    mod_a.app = app
    mod_a.dirname = "vfk_module_a"

    mod_b = VfkModuleB(name="vfk_module_b", router_name="vfk_module_b")
    mod_b.app = app
    mod_b.dirname = "vfk_module_b"

    # Simuler un ModuleManager minimal compatible avec integration_with_module
    async def integration_with_module(target_module: str, func, contraints: str | None = None):
        if target_module in ("vfk_module_a", "vfk_module_b"):
            await func()

    mod_a.integration_with_module = integration_with_module  # type: ignore[method-assign]
    mod_b.integration_with_module = integration_with_module  # type: ignore[method-assign]

    app.module_manager = SimpleNamespace(
        modules={"vfk_module_a": mod_a, "vfk_module_b": mod_b},
        modules_on=["vfk_module_a", "vfk_module_b"],
    )

    await mod_a.load()
    await mod_b.load()

    service_a = VfkAService(mod_a)
    return db, app, mod_a, mod_b, service_a


class TestVfkModulesAB(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db, self.app, self.mod_a, self.mod_b, self.service_a = await build_test_environment()

    async def asyncTearDown(self):
        self.db.close()

    async def test_01_naming_and_virtual_fk_graph_api(self):
        """Vérifie la conformité editeur_nom et l'exposition du graphe via /api/base/modules/virtual-fks."""
        mgr = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mgr.is_valid_module_name("vfk_module_a"))
        self.assertTrue(mgr.is_valid_module_name("vfk_module_b"))

        graph = self.app.virtual_fks.get_graph()
        self.assertEqual(graph["stats"]["total_relations"], 3)
        self.assertEqual(graph["stats"]["total_modules"], 2)
        self.assertEqual(graph["stats"]["restrict_count"], 1)
        self.assertEqual(graph["stats"]["cascade_count"], 1)
        self.assertEqual(graph["stats"]["set_null_count"], 1)

        req = MagicMock(spec=Request)
        req.app = self.app
        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        payload, status = await ModulesAPIController.get_virtual_fks_api(req, res)
        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.assertEqual(len(payload["edges"]), 3)

    async def test_02_restrict_veto_and_rollback(self):
        """RESTRICT bloque la suppression et préserve parent + enfant."""
        with self.assertRaises(CannotDeleteEntityError) as ctx:
            await self.service_a.delete_entity("p_restrict", self.db)

        self.assertIn("vfk_module_b", str(ctx.exception))
        snap = self.db.snapshot()
        parent_ids = [r[0] for r in snap["vfk_a_entities"]]
        self.assertIn("p_restrict", parent_ids)
        self.assertEqual(len([r for r in snap["vfk_b_restrict_refs"] if r[1] == "p_restrict"]), 1)

    async def test_03_cascade_deletes_children_and_parent(self):
        """CASCADE supprime les lignes enfants puis le parent dans la même transaction."""
        res = await self.service_a.delete_entity("p_cascade", self.db)
        self.assertTrue(res["deleted"])

        snap = self.db.snapshot()
        parent_ids = [r[0] for r in snap["vfk_a_entities"]]
        self.assertNotIn("p_cascade", parent_ids)
        self.assertEqual([r for r in snap["vfk_b_cascade_refs"] if r[1] == "p_cascade"], [])

    async def test_04_set_null_detaches_children_and_deletes_parent(self):
        """SET_NULL passe parent_id à NULL sur les enfants et supprime le parent."""
        res = await self.service_a.delete_entity("p_setnull", self.db)
        self.assertTrue(res["deleted"])

        snap = self.db.snapshot()
        parent_ids = [r[0] for r in snap["vfk_a_entities"]]
        self.assertNotIn("p_setnull", parent_ids)
        s1 = [r for r in snap["vfk_b_setnull_refs"] if r[0] == "s1"][0]
        self.assertIsNone(s1[1])

    async def test_05_mixed_cascade_and_restrict_atomic_rollback(self):
        """Si CASCADE passe avant RESTRICT et que RESTRICT bloque, le ROLLBACK restaure la ligne CASCADE."""
        with self.assertRaises(CannotDeleteEntityError):
            await self.service_a.delete_entity("p_mixed", self.db)

        snap = self.db.snapshot()
        parent_ids = [r[0] for r in snap["vfk_a_entities"]]
        self.assertIn("p_mixed", parent_ids)
        # La ligne c3 (CASCADE) doit toujours être présente grâce au ROLLBACK !
        cascade_ids = [r[0] for r in snap["vfk_b_cascade_refs"]]
        self.assertIn("c3", cascade_ids)

    async def test_06_unreferenced_parent_deletes_cleanly(self):
        """Un parent sans aucune référence est supprimé sans erreur."""
        res = await self.service_a.delete_entity("p_orphan", self.db)
        self.assertTrue(res["deleted"])
        snap = self.db.snapshot()
        self.assertNotIn("p_orphan", [r[0] for r in snap["vfk_a_entities"]])


async def run_interactive_cli():
    """Mode interactif permettant de tester les 3 modes FK virtuelles en direct."""
    db, app, _, _, service_a = await build_test_environment()
    print("\n=== TEST INTERACTIF VIRTUAL FK (vfk_module_a <-> vfk_module_b) ===")
    try:
        while True:
            print("\nActions disponibles :")
            print("  1) Afficher l'état des tables (A & B)")
            print("  2) Afficher le graphe VirtualFK (JSON)")
            print("  3) Tenter de supprimer un parent (delete_entity)")
            print("  4) Réinitialiser les données de démonstration")
            print("  q) Quitter")
            choice = input("Choix > ").strip().lower()

            if choice == "1":
                snap = db.snapshot()
                for tbl, rows in snap.items():
                    print(f"\n[{tbl}] ({len(rows)} ligne(s))")
                    for row in rows:
                        print(f"  - {row}")
            elif choice == "2":
                print(json.dumps(app.virtual_fks.get_graph(), indent=2, ensure_ascii=False))
            elif choice == "3":
                pid = input("ID du parent à supprimer (ex: p_restrict, p_cascade, p_setnull, p_mixed, p_orphan) > ").strip()
                try:
                    out = await service_a.delete_entity(pid, db)
                    print(f"✅ COMMIT : {out}")
                except CannotDeleteEntityError as exc:
                    print(f"🛑 ROLLBACK (RESTRICT) : {exc}")
                except LookupError as exc:
                    print(f"⚠️ {exc}")
            elif choice == "4":
                db.seed_demo_data()
                print("🔄 Données réinitialisées.")
            elif choice == "q":
                break
    finally:
        db.close()


if __name__ == "__main__":
    if "--interactive" in sys.argv:
        asyncio.run(run_interactive_cli())
    else:
        unittest.main()
