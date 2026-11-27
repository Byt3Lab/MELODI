"""
tests/test_virtual_fk.py
========================
Tests unitaires et d'intégration pour le registre en RAM des clés étrangères virtuelles.
"""

from __future__ import annotations

import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from core.db.virtual_fk import VirtualFKRegistry, validate_sql_identifier
from core.module import ApplicationModule
from core.routing import Request, Response
from core.utils import HookManager
from base.controllers.api.modules import ModulesAPIController


class _SQLiteAsyncResult:
    def __init__(self, cursor: sqlite3.Cursor):
        self._rows = cursor.fetchall()

    def first(self):
        return self._rows[0] if self._rows else None


class _SQLiteAsyncSession:
    """Adaptateur async léger autour de sqlite3 en mémoire pour tester les requêtes SQL réelles."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    async def execute(self, stmt, params=None):
        sql = getattr(stmt, "text", str(stmt))
        # Conversion des paramètres nommés :param -> :param (natif dans sqlite3)
        cur = self.conn.execute(sql, params or {})
        return _SQLiteAsyncResult(cur)


class TestVirtualFKRegistry(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE base_contacts (id TEXT PRIMARY KEY, name TEXT)")
        self.conn.execute(
            "CREATE TABLE invoicing_invoices (id TEXT PRIMARY KEY, customer_id TEXT)"
        )
        self.conn.execute(
            "CREATE TABLE project_tasks (id TEXT PRIMARY KEY, assignee_id TEXT)"
        )
        self.conn.execute(
            "CREATE TABLE crm_notes (id TEXT PRIMARY KEY, contact_id TEXT)"
        )

        self.conn.execute("INSERT INTO base_contacts VALUES ('c1', 'Alice')")
        self.conn.execute("INSERT INTO base_contacts VALUES ('c2', 'Bob')")
        self.conn.execute("INSERT INTO base_contacts VALUES ('c3', 'Charlie')")
        self.conn.execute("INSERT INTO invoicing_invoices VALUES ('inv1', 'c1')")
        self.conn.execute("INSERT INTO project_tasks VALUES ('t1', 'c2')")
        self.conn.execute("INSERT INTO crm_notes VALUES ('n1', 'c3')")
        self.conn.commit()

        self.session = _SQLiteAsyncSession(self.conn)
        self.registry = VirtualFKRegistry()

    def tearDown(self):
        self.conn.close()

    def test_sql_identifier_validation(self):
        self.assertEqual(validate_sql_identifier("melodi_invoice_1"), "melodi_invoice_1")
        with self.assertRaises(ValueError):
            validate_sql_identifier("users; DROP TABLE users;--")
        with self.assertRaises(ValueError):
            validate_sql_identifier("123invalid")
        with self.assertRaises(ValueError):
            validate_sql_identifier("")

    def test_register_deduplication_and_graph(self):
        self.registry.register(
            source_module="melodi_invoicing",
            source_table="invoicing_invoices",
            source_column="customer_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="RESTRICT",
            hook_name="contact.before_delete",
        )
        # Doublon ignoré
        self.registry.register(
            source_module="melodi_invoicing",
            source_table="invoicing_invoices",
            source_column="customer_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="RESTRICT",
            hook_name="contact.before_delete",
        )
        self.registry.register(
            source_module="melodi_project",
            source_table="project_tasks",
            source_column="assignee_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="SET_NULL",
            hook_name="contact.before_delete",
        )

        graph = self.registry.get_graph()
        self.assertEqual(graph["stats"]["total_relations"], 2)
        self.assertEqual(graph["stats"]["total_modules"], 3)
        self.assertEqual(graph["stats"]["restrict_count"], 1)
        self.assertEqual(graph["stats"]["set_null_count"], 1)
        self.assertEqual(graph["stats"]["cascade_count"], 0)

        removed = self.registry.unregister_module("melodi_project")
        self.assertEqual(removed, 1)
        self.assertEqual(len(self.registry.list_all()), 1)

    async def test_restrict_handler_blocks_when_referenced(self):
        fk = self.registry.register(
            source_module="melodi_invoicing",
            source_table="invoicing_invoices",
            source_column="customer_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="RESTRICT",
        )
        handler = self.registry.build_delete_handler(fk)

        # c1 a une facture -> doit bloquer
        payload_blocked = {"entity_id": "c1", "session": self.session, "allowed": True}
        res_blocked = await handler(payload_blocked)
        self.assertFalse(res_blocked["allowed"])
        self.assertIn("melodi_invoicing", res_blocked["reason"])

        # c2 n'a pas de facture -> doit autoriser
        payload_ok = {"entity_id": "c2", "session": self.session, "allowed": True}
        res_ok = await handler(payload_ok)
        self.assertTrue(res_ok["allowed"])

    async def test_set_null_handler_detaches_rows(self):
        fk = self.registry.register(
            source_module="melodi_project",
            source_table="project_tasks",
            source_column="assignee_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="SET_NULL",
        )
        handler = self.registry.build_delete_handler(fk)
        payload = {"entity_id": "c2", "session": self.session, "allowed": True}
        res = await handler(payload)
        self.assertTrue(res["allowed"])

        row = self.conn.execute(
            "SELECT assignee_id FROM project_tasks WHERE id = 't1'"
        ).fetchone()
        self.assertIsNone(row[0])

    async def test_cascade_handler_deletes_rows(self):
        fk = self.registry.register(
            source_module="melodi_crm",
            source_table="crm_notes",
            source_column="contact_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="CASCADE",
        )
        handler = self.registry.build_delete_handler(fk)
        payload = {"entity_id": "c3", "session": self.session, "allowed": True}
        res = await handler(payload)
        self.assertTrue(res["allowed"])

        row = self.conn.execute(
            "SELECT COUNT(*) FROM crm_notes WHERE contact_id = 'c3'"
        ).fetchone()
        self.assertEqual(row[0], 0)

    async def test_application_module_register_virtual_fk_integration(self):
        """Vérifie le câblage complet ApplicationModule.register_virtual_fk -> HookManager."""
        hook_manager = HookManager()

        async def _run_when_loaded(func, module_name):
            await func()

        app = SimpleNamespace(
            hook_manager=hook_manager,
            virtual_fks=self.registry,
            module_manager=SimpleNamespace(
                run_func_when_module_loaded=_run_when_loaded,
                isInstall=lambda name: True,
                isOn=lambda name: True,
                isLoad=lambda name: True,
                get_module_infos=lambda name: {"version": "1.0.0"},
            ),
        )

        mod_invoicing = ApplicationModule.__new__(ApplicationModule)
        mod_invoicing.app = app
        mod_invoicing.dirname = "melodi_invoicing"
        mod_invoicing.integration = {}

        await mod_invoicing.register_virtual_fk(
            target_module="melodi_contacts",
            hook_name="contact.before_delete",
            source_table="invoicing_invoices",
            source_column="customer_id",
            target_table="base_contacts",
            on_delete="RESTRICT",
        )

        # Exécution du filtre depuis le module cible
        result = await hook_manager.filter.execute(
            "melodi_contacts",
            "contact.before_delete",
            {"entity_id": "c1", "session": self.session, "allowed": True},
        )
        self.assertFalse(result["allowed"])

    async def test_api_endpoint_get_virtual_fks(self):
        self.registry.register(
            source_module="melodi_invoicing",
            source_table="invoicing_invoices",
            source_column="customer_id",
            target_module="melodi_contacts",
            target_table="base_contacts",
            on_delete="RESTRICT",
        )
        req = MagicMock(spec=Request)
        req.app = SimpleNamespace(virtual_fks=self.registry)
        req.query = {}

        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        data, status = await ModulesAPIController.get_virtual_fks_api(req, res)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["edges"]), 1)
        self.assertEqual(data["stats"]["restrict_count"], 1)


if __name__ == "__main__":
    unittest.main()
