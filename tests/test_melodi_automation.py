import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime
from decimal import Decimal

from core.utils.hook_manager import HookManager
from modules.melodi_automation.models.automation_models import (
    WorkflowModel,
    ExecutionModel,
    ExecutionLogModel,
    ExecutionStatus,
)
from modules.melodi_automation.services.condition_engine import ConditionEngine
from modules.melodi_automation.services.action_registry_service import ActionRegistryService
from modules.melodi_automation.services.execution_engine import ExecutionEngine
from modules.melodi_automation.services.automation_service import AutomationService
from modules.melodi_automation.services.executor_interface import AsyncInternalExecutor


class InMemoryAsyncSession:
    """Session asynchrone légère en mémoire pour tester les repositories et l'engine sans PostgreSQL."""

    def __init__(self, db_store):
        self.db_store = db_store
        self._new_objects = []

    def add(self, obj):
        if not hasattr(obj, "id") or obj.id is None:
            table_name = getattr(obj, "__tablename__", type(obj).__name__)
            self.db_store["_sequences"].setdefault(table_name, 1)
            obj.id = self.db_store["_sequences"][table_name]
            self.db_store["_sequences"][table_name] += 1
        self._new_objects.append(obj)

    async def flush(self):
        for obj in self._new_objects:
            table = self.db_store["tables"].setdefault(type(obj), {})
            table[obj.id] = obj
        self._new_objects.clear()

    async def commit(self):
        await self.flush()

    async def delete(self, obj):
        table = self.db_store["tables"].get(type(obj), {})
        table.pop(obj.id, None)

    async def execute(self, stmt):
        mock_result = MagicMock()
        stmt_str = str(stmt)
        for model_cls, table in self.db_store["tables"].items():
            if model_cls.__name__ in stmt_str or getattr(model_cls, "__tablename__", "xyz") in stmt_str:
                items = list(table.values())
                mock_result.scalars = MagicMock(return_value=MagicMock(all=lambda it=items: it))
                mock_result.scalar_one_or_none = MagicMock(side_effect=lambda it=items: it[0] if it else None)
                mock_result.scalar = MagicMock(return_value=len(items))
                return mock_result
        mock_result.scalars = MagicMock(return_value=MagicMock(all=lambda: []))
        mock_result.scalar = MagicMock(return_value=0)
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        return mock_result

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


class MockApp:
    """Mock léger de l'Application MELODI avec HookManager et base en mémoire."""

    def __init__(self):
        self.hook_manager = HookManager()
        self.db_store = {
            "_sequences": {},
            "tables": {
                WorkflowModel: {},
                ExecutionModel: {},
                ExecutionLogModel: {},
            },
        }

        class MockDB:
            def __init__(inner_self, store):
                inner_self.store = store

            def get_session(inner_self):
                return InMemoryAsyncSession(inner_self.store)

        self.db = MockDB(self.db_store)


class TestConditionEngine(unittest.TestCase):
    """1. Tests du moteur de conditions : Opérateurs, Logique AND/OR/NOT, Sécurité."""

    def setUp(self):
        self.context = {
            "order": {
                "id": 101,
                "total": 500000,
                "currency": "XAF",
                "customer": {
                    "type": "company",
                    "tags": ["vip", "b2b"],
                },
                "empty_notes": "",
                "null_discount": None,
            },
            "payload": {
                "status": "confirmed",
                "score": 85.5,
            },
        }

    def test_numeric_comparisons(self):
        # == et !=
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "==", "value": 500000}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "==", "value": "500000"}, self.context))
        self.assertFalse(ConditionEngine.evaluate({"field": "order.total", "operator": "!=", "value": 500000}, self.context))

        # >= et >
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": ">=", "value": 500000}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": ">=", "value": 100000}, self.context))
        self.assertFalse(ConditionEngine.evaluate({"field": "order.total", "operator": ">", "value": 500000}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": ">", "value": 499999}, self.context))

        # <= et <
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "<=", "value": 500000}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "<=", "value": 600000}, self.context))
        self.assertFalse(ConditionEngine.evaluate({"field": "order.total", "operator": "<", "value": 500000}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "<", "value": 500001}, self.context))

    def test_string_and_collection_operators(self):
        # contains / not_contains
        self.assertTrue(ConditionEngine.evaluate({"field": "order.customer.tags", "operator": "contains", "value": "vip"}, self.context))
        self.assertFalse(ConditionEngine.evaluate({"field": "order.customer.tags", "operator": "contains", "value": "guest"}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.customer.tags", "operator": "not_contains", "value": "guest"}, self.context))

        # in / not_in
        self.assertTrue(ConditionEngine.evaluate({"field": "order.currency", "operator": "in", "value": ["EUR", "USD", "XAF"]}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.currency", "operator": "not_in", "value": ["EUR", "USD"]}, self.context))

        # is_empty / is_not_empty
        self.assertTrue(ConditionEngine.evaluate({"field": "order.empty_notes", "operator": "is_empty"}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.null_discount", "operator": "is_empty"}, self.context))
        self.assertTrue(ConditionEngine.evaluate({"field": "order.total", "operator": "is_not_empty"}, self.context))

    def test_logical_combinators(self):
        # AND
        rule_and = {
            "logic": "AND",
            "rules": [
                {"field": "order.total", "operator": ">=", "value": 500000},
                {"field": "order.customer.type", "operator": "==", "value": "company"},
            ],
        }
        self.assertTrue(ConditionEngine.evaluate(rule_and, self.context))

        rule_and_fail = {
            "logic": "AND",
            "rules": [
                {"field": "order.total", "operator": ">=", "value": 500000},
                {"field": "order.customer.type", "operator": "==", "value": "individual"},
            ],
        }
        self.assertFalse(ConditionEngine.evaluate(rule_and_fail, self.context))

        # OR
        rule_or = {
            "logic": "OR",
            "rules": [
                {"field": "order.customer.type", "operator": "==", "value": "individual"},
                {"field": "order.total", "operator": ">=", "value": 100000},
            ],
        }
        self.assertTrue(ConditionEngine.evaluate(rule_or, self.context))

        # NOT
        rule_not = {
            "logic": "NOT",
            "rule": {"field": "order.customer.type", "operator": "==", "value": "individual"},
        }
        self.assertTrue(ConditionEngine.evaluate(rule_not, self.context))

    def test_multi_block_cnf_logic(self):
        """
        Vérifie la logique multi-blocs (forme normale conjonctive / CNF) :
        Chaque bloc utilise la logique interne OU (OR),
        et l'ensemble des blocs est relié par la logique ET (AND).
        (Bloc 1: Cond A OU Cond B) ET (Bloc 2: Cond C OU Cond D)
        """
        # Scénario 1: Les deux blocs sont satisfaits (Bloc 1 via Cond B, Bloc 2 via Cond D)
        multi_block_rule = {
            "logic": "AND",
            "rules": [
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.total", "operator": ">=", "value": 1000000},  # Faux (500000 < 1000000)
                        {"field": "order.customer.type", "operator": "==", "value": "company"},  # Vrai
                    ],
                },
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.currency", "operator": "==", "value": "USD"},  # Faux
                        {"field": "order.currency", "operator": "==", "value": "XAF"},  # Vrai
                    ],
                },
            ],
        }
        self.assertTrue(ConditionEngine.evaluate(multi_block_rule, self.context))

        # Scénario 2: Bloc 1 valide, mais Bloc 2 échoue (aucune condition vraie dans le Bloc 2)
        multi_block_fail_block2 = {
            "logic": "AND",
            "rules": [
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.total", "operator": ">=", "value": 1000000},  # Faux
                        {"field": "order.customer.type", "operator": "==", "value": "company"},  # Vrai
                    ],
                },
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.currency", "operator": "==", "value": "USD"},  # Faux
                        {"field": "order.currency", "operator": "==", "value": "EUR"},  # Faux
                    ],
                },
            ],
        }
        self.assertFalse(ConditionEngine.evaluate(multi_block_fail_block2, self.context))

        # Scénario 3: Bloc 1 échoue, Bloc 2 valide
        multi_block_fail_block1 = {
            "logic": "AND",
            "rules": [
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.total", "operator": ">=", "value": 1000000},  # Faux
                        {"field": "order.customer.type", "operator": "==", "value": "individual"},  # Faux
                    ],
                },
                {
                    "logic": "OR",
                    "rules": [
                        {"field": "order.currency", "operator": "==", "value": "XAF"},  # Vrai
                    ],
                },
            ],
        }
        self.assertFalse(ConditionEngine.evaluate(multi_block_fail_block1, self.context))


    def test_security_guarantee_no_eval(self):
        """Vérifie qu'aucune injection Python / eval n'est possible."""
        malicious_rule = {
            "field": "__import__('os').system('echo hacked')",
            "operator": "==",
            "value": "hacked",
        }
        # Ne doit pas lever de syntax error ni exécuter de code, doit retourner False car le champ n'existe pas
        res = ConditionEngine.evaluate(malicious_rule, self.context)
        self.assertFalse(res)

    def test_webhook_path_resolution(self):
        """Vérifie la résolution des chemins spécifiques aux webhooks (webhook.body, body, query, headers)."""
        webhook_context = {
            "payload": {
                "webhook": {
                    "body": {"event": "payment_received", "amount": 750000, "currency": "XAF"},
                    "headers": {"content-type": "application/json", "x-signature": "sig123"},
                    "query": {"env": "production"},
                }
            }
        }
        # 1. Via webhook.body.*
        rule1 = {"field": "webhook.body.amount", "operator": ">=", "value": 500000}
        self.assertTrue(ConditionEngine.evaluate(rule1, webhook_context))

        # 2. Via body.* direct
        rule2 = {"field": "body.event", "operator": "==", "value": "payment_received"}
        self.assertTrue(ConditionEngine.evaluate(rule2, webhook_context))

        # 3. Via headers.*
        rule3 = {"field": "webhook.headers.x-signature", "operator": "is_not_empty"}
        self.assertTrue(ConditionEngine.evaluate(rule3, webhook_context))

        # 4. Multi-conditions combinées sur webhook (AND)
        multi_rule = {
            "logic": "AND",
            "rules": [
                {"field": "webhook.body.amount", "operator": ">=", "value": 500000},
                {"field": "webhook.body.currency", "operator": "==", "value": "XAF"},
                {"field": "webhook.query.env", "operator": "==", "value": "production"},
            ],
        }
        self.assertTrue(ConditionEngine.evaluate(multi_rule, webhook_context))



class TestActionRegistryService(unittest.IsolatedAsyncioTestCase):
    """2. Tests du service d'introspection des Actions et Événements."""

    async def test_action_and_event_discovery(self):
        app = MockApp()

        async def sample_action(payload: dict) -> dict:
            """Action de test d'encaissement."""
            return {"status": "ok"}

        app.hook_manager.action.register("test_mod", "process_payment", sample_action)

        actions = ActionRegistryService.get_available_actions(app)
        action_ids = [a["id"] for a in actions]
        self.assertIn("test_mod.process_payment", action_ids)

        events = ActionRegistryService.get_available_events(app)
        event_ids = [e["id"] for e in events]
        self.assertIn("commerce.order.created", event_ids)


class TestExecutionEngineAndCommerceScenario(unittest.IsolatedAsyncioTestCase):
    """3. Tests de l'ExecutionEngine, isolation des erreurs et Démonstration Commerce (Section 17)."""

    def setUp(self):
        self.app = MockApp()
        self.notification_created = False
        self.last_notification_payload = None

        # Enregistrement de l'action notification.create
        async def mock_notification_create(payload: dict) -> dict:
            self.notification_created = True
            self.last_notification_payload = payload
            return {"id": 999, "status": "sent", "recipient": payload.get("recipient", "admin")}

        self.app.hook_manager.action.register("notification", "create", mock_notification_create)

        # Création du workflow Commerce :
        # Trigger: commerce.order.created
        # Condition: order.total >= 500000
        # Action: notification.create
        self.workflow = WorkflowModel(
            name="Commerce Alert Workflow",
            description="Alerte pour les commandes >= 500000",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[
                {
                    "id": "node_trigger",
                    "type": "core.trigger_event",
                    "name": "Order Created Event",
                    "configuration": {},
                },
                {
                    "id": "node_condition",
                    "type": "core.if_else",
                    "name": "Check order total >= 500000",
                    "configuration": {
                        "logic": "AND",
                        "rules": [{"field": "payload.order.total", "operator": ">=", "value": 500000}],
                    },
                },
                {
                    "id": "node_action",
                    "type": "core.module_action",
                    "name": "Create Notification",
                    "configuration": {
                        "module": "notification",
                        "action": "create",
                        "parameters": {
                            "title": "Commande Importante",
                            "message": "Commande {order.id} d'un montant de {order.total}",
                            "recipient": "admin",
                        },
                    },
                },
            ],
            connections=[
                {"source_node": "node_trigger", "source_output": "main", "target_node": "node_condition"},
                {"source_node": "node_condition", "source_output": "true", "target_node": "node_action"},
            ],
        )
        self.workflow.id = 1

    async def test_commerce_scenario_condition_met(self):
        """Scénario 17.A : order.total >= 500000 -> Notification exécutée avec succès."""
        context = {
            "event": {"module": "commerce", "name": "order.created"},
            "payload": {
                "order": {"id": 101, "total": 650000, "customer": "Acme Corp"},
                "password": "secret_dont_log_me",
            },
            "steps": {},
            "variables": {},
        }

        result = await ExecutionEngine.execute(self.workflow, context, self.app)

        self.assertEqual(result["status"], "success")
        self.assertTrue(self.notification_created)
        self.assertEqual(self.last_notification_payload["title"], "Commande Importante")
        self.assertEqual(self.last_notification_payload["message"], "Commande 101 d'un montant de 650000")

        # Vérification des logs
        logs = list(self.app.db_store["tables"][ExecutionLogModel].values())
        self.assertEqual(len(logs), 3)

        # Vérification du masquage des données sensibles
        action_log = next(l for l in logs if l.node_id == "node_trigger")
        self.assertEqual(action_log.output_data["password"], "********")

    async def test_commerce_scenario_condition_not_met(self):
        """Scénario 17.B : order.total < 500000 -> Notification non exécutée."""
        context = {
            "event": {"module": "commerce", "name": "order.created"},
            "payload": {
                "order": {"id": 102, "total": 250000, "customer": "Small Corp"},
            },
            "steps": {},
            "variables": {},
        }

        result = await ExecutionEngine.execute(self.workflow, context, self.app)

        self.assertEqual(result["status"], "success")
        self.assertFalse(self.notification_created)

        # Seuls le déclencheur et la condition ont été exécutés.
        logs = list(self.app.db_store["tables"][ExecutionLogModel].values())
        self.assertEqual(len(logs), 2)
        node_ids = [l.node_id for l in logs]
        self.assertIn("node_trigger", node_ids)
        self.assertIn("node_condition", node_ids)
        self.assertNotIn("node_action", node_ids)

    async def test_error_isolation(self):
        """Vérifie qu'une exception dans une action (ex: SMTP) est isolée et n'arrête pas MELODI."""
        async def failing_action(payload: dict):
            raise ConnectionError("SMTP Server unreachable: timeout")

        self.app.hook_manager.action.register("broken_mod", "send_mail", failing_action)

        failing_workflow = WorkflowModel(
            name="Failing Workflow",
            active=True,
            version=1,
            trigger_module="test",
            trigger_event="error_test",
            nodes=[
                {"id": "t1", "type": "core.trigger_event", "name": "Trigger", "configuration": {}},
                {"id": "a1", "type": "core.module_action", "name": "Broken Action", "configuration": {"module": "broken_mod", "action": "send_mail"}},
            ],
            connections=[{"source_node": "t1", "source_output": "main", "target_node": "a1"}],
        )
        failing_workflow.id = 2

        context = {"payload": {"data": "test"}, "steps": {}, "variables": {}}
        # L'appel execute ne doit PAS lever d'exception non gérée
        result = await ExecutionEngine.execute(failing_workflow, context, self.app)

        self.assertEqual(result["status"], "failed")
        self.assertIn("SMTP Server unreachable", result["error"])

        # Le log du node contient l'erreur
        logs = [l for l in self.app.db_store["tables"][ExecutionLogModel].values() if l.workflow_id == 2]
        action_log = next(l for l in logs if l.node_id == "a1")
        self.assertEqual(action_log.status, ExecutionStatus.FAILED)
        self.assertIn("SMTP Server unreachable", action_log.error)

    async def test_outbound_webhook_node_execution(self):
        """Vérifie l'exécution d'un nœud d'action de type Webhook sortant (HTTP Request)."""
        from unittest.mock import patch, AsyncMock

        webhook_workflow = WorkflowModel(
            name="Outbound Webhook Workflow",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[
                {"id": "t1", "type": "core.trigger_event", "name": "Trigger", "configuration": {}},
                {
                    "id": "w1",
                    "type": "core.http_request",
                    "name": "Send To External API",
                    "configuration": {
                        "url": "https://api.external.com/orders/{order.id}",
                        "method": "POST",
                        "body_type": "json",
                        "headers": {"X-Custom": "MELODI-Outbound"},
                        "body": {"order_ref": "{payload.order.id}", "total": "{payload.order.total}"},
                    },
                },
            ],
            connections=[{"source_node": "t1", "source_output": "main", "target_node": "w1"}],
        )
        webhook_workflow.id = 5

        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.headers = {"content-type": "application/json"}
        mock_resp.json = MagicMock(return_value={"result": "received", "external_id": 9999})
        mock_resp.text = '{"result": "received", "external_id": 9999}'

        mock_client = AsyncMock()
        mock_client.request = AsyncMock(return_value=mock_resp)
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None

        context = {
            "payload": {"order": {"id": 105, "total": 250000}},
            "steps": {},
            "variables": {},
        }

        with patch("httpx.AsyncClient", return_value=mock_client):
            result = await ExecutionEngine.execute(webhook_workflow, context, self.app)

        self.assertEqual(result["status"], "success")
        self.assertIn("w1", result["steps"])
        step_result = result["steps"]["w1"]
        self.assertEqual(step_result["status_code"], 201)
        self.assertEqual(step_result["body"]["external_id"], 9999)

        # Vérification des arguments d'appel
        mock_client.request.assert_called_once()
        call_kwargs = mock_client.request.call_args.kwargs
        self.assertEqual(call_kwargs["url"], "https://api.external.com/orders/105")
        self.assertEqual(call_kwargs["method"], "POST")
        self.assertEqual(call_kwargs["json"]["order_ref"], 105)
        self.assertEqual(call_kwargs["json"]["total"], 250000)

    async def test_multi_block_condition_workflow_execution(self):
        """Vérifie l'exécution d'un workflow complet avec blocs de conditions multiples (OR interne, AND global)."""
        multi_block_wf = WorkflowModel(
            name="Multi Block WF",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[
                {"id": "t1", "type": "core.trigger_event", "name": "Trigger", "configuration": {}},
                {
                    "id": "c1",
                    "type": "core.if_else",
                    "name": "Multi Block Conditions",
                    "configuration": {
                        "logic": "AND",
                        "rules": [
                            {
                                "logic": "OR",
                                "rules": [
                                    {"field": "payload.order.total", "operator": ">=", "value": 500000},
                                    {"field": "payload.order.customer.tags", "operator": "contains", "value": "vip"},
                                ],
                            },
                            {
                                "logic": "OR",
                                "rules": [
                                    {"field": "payload.order.currency", "operator": "==", "value": "XAF"},
                                    {"field": "payload.order.currency", "operator": "==", "value": "EUR"},
                                ],
                            },
                        ],
                    },
                },
                {
                    "id": "a1",
                    "type": "core.module_action",
                    "name": "Action",
                    "configuration": {
                        "module": "notification",
                        "action": "create",
                        "parameters": {"title": "Succès multi-blocs"},
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "main", "target_node": "c1"},
                {"source_node": "c1", "source_output": "true", "target_node": "a1"},
            ],
        )
        multi_block_wf.id = 99

        # Cas 1: Total bas (<500000) mais tag 'vip' (Bloc 1 validé via 2e règle OR) ET Devise 'XAF' (Bloc 2 validé)
        ctx_pass = {
            "payload": {
                "order": {"total": 10000, "customer": {"tags": ["vip"]}, "currency": "XAF"}
            },
            "steps": {},
            "variables": {},
        }
        res_pass = await ExecutionEngine.execute(multi_block_wf, ctx_pass, self.app)
        self.assertEqual(res_pass["status"], "success")
        self.assertTrue(self.notification_created)
        self.assertIn("a1", res_pass["steps"])

        # Reset flag
        self.notification_created = False

        # Cas 2: Bloc 1 valide (tag 'vip'), mais Devise 'USD' (Bloc 2 échoue) -> Action non exécutée
        ctx_fail = {
            "payload": {
                "order": {"total": 10000, "customer": {"tags": ["vip"]}, "currency": "USD"}
            },
            "steps": {},
            "variables": {},
        }
        res_fail = await ExecutionEngine.execute(multi_block_wf, ctx_fail, self.app)
        self.assertEqual(res_fail["status"], "success")
        self.assertFalse(self.notification_created)
        self.assertNotIn("a1", res_fail["steps"])



class TestAutomationServiceAndDynamicTriggers(unittest.IsolatedAsyncioTestCase):
    """4. Tests de l'AutomationService : écoute dynamique des hooks et gestion des workflows."""

    async def test_event_listener_dispatch(self):
        app = MockApp()
        executed_workflows = []

        class MockExecutor:
            async def run(self, engine, workflow, context, current_app):
                executed_workflows.append(workflow.id)

        service = AutomationService(app, executor=MockExecutor())

        # Création de deux workflows : un actif et un inactif
        wf_active = WorkflowModel(
            name="Active WF",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.paid",
            nodes=[],
            connections=[],
        )
        wf_active.id = 10

        wf_inactive = WorkflowModel(
            name="Inactive WF",
            active=False,
            version=1,
            trigger_module="commerce",
            trigger_event="order.paid",
            nodes=[],
            connections=[],
        )
        wf_inactive.id = 11

        app.db_store["tables"][WorkflowModel][10] = wf_active
        app.db_store["tables"][WorkflowModel][11] = wf_inactive

        # Souscription aux événements
        service._subscribe_event("commerce", "order.paid")

        # Patch simple de WorkflowRepository pour le test en mémoire
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        orig_get = WorkflowRepository.get_active_workflows_for_event
        WorkflowRepository.get_active_workflows_for_event = AsyncMock(return_value=[wf_active])

        try:
            # Émission de l'événement sur le système de hooks de MELODI
            await app.hook_manager.event_listener.notify("commerce", "order.paid", {"order_id": 999})
            await asyncio.sleep(0.01)

            # Vérifie que seul le workflow actif a été exécuté
            self.assertIn(10, executed_workflows)
            self.assertNotIn(11, executed_workflows)
        finally:
            WorkflowRepository.get_active_workflows_for_event = orig_get

    async def test_event_and_webhook_triggers_share_payload_contract(self):
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        from modules.melodi_automation.nodes.builtin.trigger_nodes import EventTriggerNode, WebhookTriggerNode

        app = MockApp()
        captured_contexts = []

        class MockExecutor:
            async def run(self, engine, workflow, context, current_app):
                captured_contexts.append(context)

        service = AutomationService(app, executor=MockExecutor())
        payload = {"order": {"id": "order-123"}}
        event_workflow = WorkflowModel(
            name="Event payload contract",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[],
            connections=[],
        )
        webhook_workflow = WorkflowModel(
            name="Webhook payload contract",
            active=True,
            version=1,
            trigger_type="webhook",
            webhook_token="payload-contract-token",
            trigger_module="webhook",
            trigger_event="inbound",
            nodes=[],
            connections=[],
        )
        original_get_events = WorkflowRepository.get_active_workflows_for_event
        original_get_webhook = WorkflowRepository.get_active_workflow_by_webhook_token

        try:
            WorkflowRepository.get_active_workflows_for_event = AsyncMock(return_value=[event_workflow])
            await service.handle_event_notification("commerce", "order.created", payload)

            WorkflowRepository.get_active_workflow_by_webhook_token = AsyncMock(return_value=webhook_workflow)
            request_data = {
                "body": {"payload": payload},
                "headers": {"content-type": "application/json"},
                "query": {},
                "method": "POST",
            }
            await service.handle_webhook_trigger("payload-contract-token", request_data)

            with self.assertRaisesRegex(ValueError, "objet JSON 'payload'"):
                await service.handle_webhook_trigger(
                    "payload-contract-token",
                    {"body": payload, "headers": {}, "query": {}, "method": "POST"},
                )

            event_context, webhook_context = captured_contexts
            self.assertEqual(event_context["payload"], payload)
            self.assertEqual(webhook_context["payload"], payload)
            self.assertEqual(event_context["event"]["payload"], webhook_context["event"]["payload"])

            event_node_result = await EventTriggerNode().execute({}, {}, event_context, app)
            webhook_node_result = await WebhookTriggerNode().execute({}, {}, webhook_context, app)
            self.assertEqual(event_node_result.output_data, payload)
            self.assertEqual(webhook_node_result.output_data, payload)
            self.assertEqual(webhook_context["webhook"], request_data)
        finally:
            WorkflowRepository.get_active_workflows_for_event = original_get_events
            WorkflowRepository.get_active_workflow_by_webhook_token = original_get_webhook

    async def test_webhook_simulation_uses_canonical_payload_context(self):
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository

        app = MockApp()
        workflow = WorkflowModel(
            name="Webhook simulation",
            trigger_type="webhook",
            trigger_module="webhook",
            trigger_event="inbound",
            nodes=[],
            connections=[],
        )
        payload = {"amount": 550000, "customer": "Client Externe", "status": "paid"}
        captured = {}

        async def capture_execution(wf, context, current_app):
            captured.update(context)
            return {"status": "success"}

        original_get = WorkflowRepository.get_workflow_by_id
        original_execute = ExecutionEngine.execute
        try:
            WorkflowRepository.get_workflow_by_id = AsyncMock(return_value=workflow)
            ExecutionEngine.execute = AsyncMock(side_effect=capture_execution)
            await AutomationService(app).test_workflow("workflow-id", payload)
        finally:
            WorkflowRepository.get_workflow_by_id = original_get
            ExecutionEngine.execute = original_execute

        self.assertEqual(captured["payload"], payload)
        self.assertEqual(captured["webhook"]["body"], {"payload": payload})
        self.assertEqual(captured["webhook"]["method"], "POST")

    async def test_multiple_workflows_same_event(self):
        """Vérifie que plusieurs workflows actifs sur le même événement s'exécutent indépendamment."""
        app = MockApp()
        executed_workflows = []

        class MockExecutor:
            async def run(self, engine, workflow, context, current_app):
                executed_workflows.append(workflow.id)

        service = AutomationService(app, executor=MockExecutor())

        wf1 = WorkflowModel(name="WF 1", active=True, version=1, trigger_module="commerce", trigger_event="order.created", nodes=[], connections=[])
        wf1.id = 21
        wf2 = WorkflowModel(name="WF 2", active=True, version=1, trigger_module="commerce", trigger_event="order.created", nodes=[], connections=[])
        wf2.id = 22

        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        orig_get = WorkflowRepository.get_active_workflows_for_event
        WorkflowRepository.get_active_workflows_for_event = AsyncMock(return_value=[wf1, wf2])

        try:
            service._subscribe_event("commerce", "order.created")
            await app.hook_manager.event_listener.notify("commerce", "order.created", {"order": {"id": 1}})
            await asyncio.sleep(0.01)

            self.assertIn(21, executed_workflows)
            self.assertIn(22, executed_workflows)
        finally:
            WorkflowRepository.get_active_workflows_for_event = orig_get

    async def test_only_internal_event_workflows_are_subscribed(self):
        app = MockApp()
        event_workflow = WorkflowModel(
            name="Internal event",
            active=True,
            trigger_type="event",
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[],
            connections=[],
        )
        webhook_workflow = WorkflowModel(
            name="Webhook",
            active=True,
            trigger_type="webhook",
            trigger_module="webhook",
            trigger_event="inbound",
            nodes=[],
            connections=[],
        )
        app.db_store["tables"][WorkflowModel].update({event_workflow.id: event_workflow, webhook_workflow.id: webhook_workflow})

        service = AutomationService(app)
        await service.register_all_active_triggers()

        self.assertEqual(
            set(app.hook_manager.event_listener._events["commerce"]),
            {"order.created"},
        )
        self.assertNotIn("webhook", app.hook_manager.event_listener._events)

    async def test_inbound_webhook_trigger_execution(self):
        """Vérifie le déclenchement d'un workflow via Webhook HTTP entrant avec multi-conditions."""
        app = MockApp()
        notification_called = []

        async def mock_notif(payload: dict) -> dict:
            notification_called.append(payload)
            return {"status": "ok"}

        app.hook_manager.action.register("notification", "notify", mock_notif)

        wf_webhook = WorkflowModel(
            name="Inbound Webhook WF",
            active=True,
            version=1,
            trigger_type="webhook",
            webhook_token="tok_test_webhook_123",
            trigger_module="webhook",
            trigger_event="inbound",
            nodes=[
                {"id": "t1", "type": "core.trigger_webhook", "name": "Webhook Trigger", "configuration": {}},
                {
                    "id": "c1",
                    "type": "core.if_else",
                    "name": "Multi-Conditions",
                    "configuration": {
                        "logic": "AND",
                        "rules": [
                            {"field": "payload.amount", "operator": ">=", "value": 1000},
                            {"field": "payload.status", "operator": "==", "value": "paid"},
                        ],
                    },
                },
                {
                    "id": "a1",
                    "type": "core.module_action",
                    "name": "Notify Action",
                    "configuration": {
                        "module": "notification",
                        "action": "notify",
                        "parameters": {
                            "amount": "{payload.amount}",
                            "customer": "{payload.customer}",
                        },
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "main", "target_node": "c1"},
                {"source_node": "c1", "source_output": "true", "target_node": "a1"},
            ],
        )
        wf_webhook.id = 30
        app.db_store["tables"][WorkflowModel][30] = wf_webhook

        service = AutomationService(app)

        # Patch get_active_workflow_by_webhook_token sur le repository
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        orig_get_wh = WorkflowRepository.get_active_workflow_by_webhook_token
        WorkflowRepository.get_active_workflow_by_webhook_token = AsyncMock(return_value=wf_webhook)

        try:
            # 1. Payload qui remplit les 2 conditions (amount >= 1000 et status == 'paid')
            req_data = {
                "body": {"payload": {"amount": 2500, "status": "paid", "customer": "Acme Corp"}},
                "headers": {"content-type": "application/json"},
                "query": {},
                "method": "POST",
            }
            res = await service.handle_webhook_trigger("tok_test_webhook_123", req_data, sync_wait=True)

            self.assertEqual(res["status"], "success")
            self.assertIn("execution_id", res)
            self.assertEqual(len(notification_called), 1)
            self.assertEqual(notification_called[0]["customer"], "Acme Corp")
            self.assertEqual(notification_called[0]["amount"], 2500)

            # 2. Payload qui ne remplit PAS les conditions (status != 'paid')
            req_data_fail = {
                "body": {"payload": {"amount": 2500, "status": "pending", "customer": "Acme Corp"}},
                "headers": {"content-type": "application/json"},
                "query": {},
                "method": "POST",
            }
            res_fail = await service.handle_webhook_trigger("tok_test_webhook_123", req_data_fail, sync_wait=True)
            self.assertEqual(res_fail["status"], "success")
            self.assertIn("execution_id", res_fail)
            # L'action n'a pas été appelée une seconde fois car condition était fausse
            self.assertEqual(len(notification_called), 1)

        finally:
            WorkflowRepository.get_active_workflow_by_webhook_token = orig_get_wh

    async def test_inbound_webhook_invalid_token(self):
        """Vérifie le rejet d'un webhook avec un token inexistant ou invalide."""
        app = MockApp()
        service = AutomationService(app)

        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        orig_get_wh = WorkflowRepository.get_active_workflow_by_webhook_token
        WorkflowRepository.get_active_workflow_by_webhook_token = AsyncMock(return_value=None)

        try:
            with self.assertRaises(ValueError) as ctx:
                await service.handle_webhook_trigger("unknown_token", {"body": {}}, sync_wait=True)
            self.assertIn("unknown_token", str(ctx.exception))
        finally:
            WorkflowRepository.get_active_workflow_by_webhook_token = orig_get_wh

    async def test_regenerate_webhook_token(self):
        """Vérifie la régénération sécurisée du token webhook."""
        app = MockApp()
        wf = WorkflowModel(name="WF Token", active=True, version=1, trigger_type="webhook", webhook_token="old_token_123", trigger_module="webhook", trigger_event="inbound", nodes=[], connections=[])
        wf.id = 55
        app.db_store["tables"][WorkflowModel][55] = wf

        service = AutomationService(app)
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        orig_get_wf = WorkflowRepository.get_workflow_by_id
        WorkflowRepository.get_workflow_by_id = AsyncMock(return_value=wf)
        orig_upd_wf = WorkflowRepository.update_workflow
        WorkflowRepository.update_workflow = AsyncMock(return_value=wf)

        try:
            new_token = await service.regenerate_webhook_token(55)
            self.assertNotEqual(new_token, "old_token_123")
            self.assertTrue(len(new_token) >= 16)
        finally:
            WorkflowRepository.get_workflow_by_id = orig_get_wf
            WorkflowRepository.update_workflow = orig_upd_wf


class TestWorkflowRepositoryAndVersioning(unittest.IsolatedAsyncioTestCase):
    """5. Tests du repository et de l'incrémentation de version automatique."""

    async def test_version_increment_on_definition_change(self):
        from modules.melodi_automation.models.automation_models import WorkflowVersionModel
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        store = {"_sequences": {}, "tables": {WorkflowModel: {}}}
        session = InMemoryAsyncSession(store)

        wf = await WorkflowRepository.create_workflow(
            session=session,
            name="Version Test WF",
            trigger_module="test",
            trigger_event="event",
            nodes=[{"id": "n1"}],
            connections=[],
        )
        self.assertEqual(wf.version, 1)

        # Les métadonnées et la structure font partie de la définition versionnée.
        await WorkflowRepository.update_workflow(session, wf.id, name="Renamed WF")
        self.assertEqual(wf.version, 2)

        # Une modification des nœuds crée une nouvelle révision.
        await WorkflowRepository.update_workflow(session, wf.id, nodes=[{"id": "n1"}, {"id": "n2"}])
        self.assertEqual(wf.version, 3)

        versions = await WorkflowRepository.list_workflow_versions(session, wf.id)
        self.assertEqual([item.version for item in versions], [3, 2, 1])
        self.assertEqual(versions[-1].snapshot["nodes"], [{"id": "n1"}])

        restored = await WorkflowRepository.restore_workflow_version(session, wf.id, 1)
        self.assertEqual(restored.version, 4)
        self.assertEqual(restored.name, "Version Test WF")
        self.assertEqual(restored.nodes, [{"id": "n1"}])
        self.assertEqual(
            [item.version for item in await WorkflowRepository.list_workflow_versions(session, wf.id)],
            [4, 3, 2, 1],
        )

    async def test_trigger_type_switch_manages_webhook_token(self):
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository

        store = {"_sequences": {}, "tables": {WorkflowModel: {}}}
        session = InMemoryAsyncSession(store)
        workflow = await WorkflowRepository.create_workflow(
            session=session,
            name="Trigger switch",
            trigger_module="commerce",
            trigger_event="order.created",
        )

        await WorkflowRepository.update_workflow(session, workflow.id, trigger_type="webhook")
        self.assertTrue(workflow.webhook_token)
        webhook_node = {
            "id": "trigger",
            "type": "core.trigger_webhook",
            "configuration": {"webhook_token": workflow.webhook_token},
        }
        await WorkflowRepository.update_workflow(session, workflow.id, nodes=[webhook_node])
        latest = await WorkflowRepository.get_workflow_version(session, workflow.id, workflow.version)
        self.assertNotIn("webhook_token", latest.snapshot["nodes"][0]["configuration"])
        await WorkflowRepository.update_workflow(
            session,
            workflow.id,
            trigger_type="event",
            trigger_module="commerce",
            trigger_event="order.paid",
        )
        self.assertIsNone(workflow.webhook_token)
        self.assertEqual(workflow.version, 4)


class TestAdvancedNodesAndDAGExecution(unittest.IsolatedAsyncioTestCase):
    """6. Tests du système de nœuds avancé (n8n-style), multi-ports et découverte de nœuds tiers."""

    def setUp(self):
        from modules.melodi_automation.nodes.registry import NodeRegistry
        NodeRegistry.clear()
        NodeRegistry.register_default_nodes()

    async def test_node_registry_and_third_party_discovery(self):
        from modules.melodi_automation.nodes.registry import NodeRegistry
        from modules.melodi_automation.services.action_registry_service import ActionRegistryService

        # 1. Vérification des nœuds natifs
        nodes = NodeRegistry.list_nodes()
        node_ids = {n["id"] for n in nodes}
        self.assertIn("core.trigger_event", node_ids)
        self.assertIn("core.trigger_webhook", node_ids)
        self.assertIn("core.if_else", node_ids)
        self.assertIn("core.switch", node_ids)
        self.assertIn("core.set_fields", node_ids)
        self.assertIn("core.code_transform", node_ids)
        self.assertIn("core.http_request", node_ids)

        # 2. Simulation d'un module tiers 'commerce' qui expose un nœud personnalisé via l'action automation.register_nodes
        app = MockApp()
        async def mock_commerce_nodes(payload):
            return [
                {
                    "id": "commerce.create_invoice",
                    "name": "Créer une Facture",
                    "action": "create_invoice",
                    "description": "Génère une facture pour un client",
                    "inputs": [{"id": "main", "label": "Entrée"}],
                    "outputs": [{"id": "main", "label": "Facture générée"}],
                    "schema": {"customer_id": {"type": "string", "required": True}},
                }
            ]

        app.hook_manager.action.register("commerce", "automation.register_nodes", mock_commerce_nodes)

        # Découverte par le NodeRegistry
        await NodeRegistry.discover_module_nodes(app)
        updated_nodes = NodeRegistry.list_nodes()
        updated_ids = {n["id"] for n in updated_nodes}

        self.assertIn("commerce.create_invoice", updated_ids)
        comm_node = NodeRegistry.get("commerce.create_invoice")
        self.assertEqual(comm_node.name, "Créer une Facture")
        self.assertEqual(comm_node.module_name, "commerce")

    async def test_module_dependency_metadata_formats(self):
        from core.module.module_manager import ModuleManager

        self.assertEqual(
            ModuleManager.get_module_dependencies({"depends": ["base", "melodi_automation"]}),
            ["base", "melodi_automation"],
        )
        self.assertEqual(
            ModuleManager.get_module_dependencies({"depends": {"modules": ["base"]}}),
            ["base"],
        )

    async def test_dag_branching_if_else_execution(self):
        """Vérifie le routage multi-sorties d'un nœud If/Else : branche Vrai vs Faux."""
        app = MockApp()

        vip_action_called = []
        std_action_called = []

        async def mock_vip(payload):
            vip_action_called.append(payload)
            return {"vip_discount": 20}

        async def mock_std(payload):
            std_action_called.append(payload)
            return {"vip_discount": 0}

        app.hook_manager.action.register("crm", "apply_vip", mock_vip)
        app.hook_manager.action.register("crm", "apply_std", mock_std)

        # Graphe DAG :
        # Trigger -> If/Else (amount >= 1000)
        #   [true]  -> Action VIP
        #   [false] -> Action Standard
        dag_wf = WorkflowModel(
            name="DAG If/Else Workflow",
            active=True,
            version=1,
            trigger_module="commerce",
            trigger_event="order.created",
            nodes=[
                {"id": "n_trig", "type": "core.trigger_event", "name": "Trigger", "configuration": {}},
                {
                    "id": "n_if",
                    "type": "core.if_else",
                    "name": "Check VIP Amount",
                    "configuration": {
                        "logic": "AND",
                        "rules": [{"field": "payload.amount", "operator": ">=", "value": 1000}],
                    },
                },
                {
                    "id": "n_vip",
                    "type": "core.module_action",
                    "name": "Action VIP",
                    "configuration": {"module": "crm", "action": "apply_vip", "parameters": {"order_id": "{payload.order_id}"}},
                },
                {
                    "id": "n_std",
                    "type": "core.module_action",
                    "name": "Action Standard",
                    "configuration": {"module": "crm", "action": "apply_std", "parameters": {"order_id": "{payload.order_id}"}},
                },
            ],
            connections=[
                {"source_node": "n_trig", "source_output": "main", "target_node": "n_if", "target_input": "main"},
                {"source_node": "n_if", "source_output": "true", "target_node": "n_vip", "target_input": "main"},
                {"source_node": "n_if", "source_output": "false", "target_node": "n_std", "target_input": "main"},
            ],
        )
        dag_wf.id = 88
        app.db_store["tables"][WorkflowModel][88] = dag_wf

        # Cas 1 : Montant 1500 >= 1000 -> Branche 'true' activée, 'false' ignorée
        vip_action_called.clear()
        std_action_called.clear()
        ctx_vip = {"payload": {"order_id": "CMD-001", "amount": 1500}, "steps": {}}
        res_vip = await ExecutionEngine.execute(dag_wf, ctx_vip, app)

        self.assertEqual(res_vip["status"], "success")
        self.assertEqual(len(vip_action_called), 1)
        self.assertEqual(len(std_action_called), 0)
        self.assertIn("n_vip", res_vip["steps"])
        self.assertNotIn("n_std", res_vip["steps"])

        # Cas 2 : Montant 400 < 1000 -> Branche 'false' activée, 'true' ignorée
        vip_action_called.clear()
        std_action_called.clear()
        ctx_std = {"payload": {"order_id": "CMD-002", "amount": 400}, "steps": {}}
        res_std = await ExecutionEngine.execute(dag_wf, ctx_std, app)

        self.assertEqual(res_std["status"], "success")
        self.assertEqual(len(vip_action_called), 0)
        self.assertEqual(len(std_action_called), 1)
        self.assertNotIn("n_vip", res_std["steps"])
        self.assertIn("n_std", res_std["steps"])

    async def test_legacy_node_type_is_rejected(self):
        app = MockApp()
        workflow = WorkflowModel(
            name="Legacy node type",
            active=True,
            version=1,
            trigger_module="test",
            trigger_event="legacy",
            nodes=[{"id": "legacy_trigger", "type": "trigger", "name": "Legacy Trigger"}],
            connections=[],
        )
        workflow.id = "legacy-workflow"

        result = await ExecutionEngine.execute(workflow, {"payload": {}, "steps": {}}, app)

        self.assertEqual(result["status"], "failed")
        self.assertIn("Type de nœud non enregistré", result["error"])

    async def test_switch_node_multi_branching_execution(self):
        """Vérifie le routage multi-branches du nœud Switch."""
        app = MockApp()

        handled_cases = []
        async def mock_handler(payload):
            handled_cases.append(payload.get("status"))
            return {"ok": True}

        app.hook_manager.action.register("order", "handle_status", mock_handler)

        switch_wf = WorkflowModel(
            name="Switch Workflow",
            active=True,
            version=1,
            trigger_module="order",
            trigger_event="status_changed",
            nodes=[
                {"id": "trig", "type": "core.trigger_event", "name": "Trigger"},
                {
                    "id": "switch_node",
                    "type": "core.switch",
                    "name": "Switch Status",
                    "configuration": {
                        "field": "payload.status",
                        "cases": [
                            {"id": "paid_branch", "operator": "==", "value": "paid"},
                            {"id": "cancelled_branch", "operator": "==", "value": "cancelled"},
                        ],
                    },
                },
                {
                    "id": "act_paid",
                    "type": "core.module_action",
                    "configuration": {"module": "order", "action": "handle_status", "parameters": {"status": "paid"}},
                },
                {
                    "id": "act_cancelled",
                    "type": "core.module_action",
                    "configuration": {"module": "order", "action": "handle_status", "parameters": {"status": "cancelled"}},
                },
            ],
            connections=[
                {"source_node": "trig", "source_output": "main", "target_node": "switch_node", "target_input": "main"},
                {"source_node": "switch_node", "source_output": "paid_branch", "target_node": "act_paid", "target_input": "main"},
                {"source_node": "switch_node", "source_output": "cancelled_branch", "target_node": "act_cancelled", "target_input": "main"},
            ],
        )
        switch_wf.id = 89
        app.db_store["tables"][WorkflowModel][89] = switch_wf

        # Test statut "paid"
        handled_cases.clear()
        res_paid = await ExecutionEngine.execute(switch_wf, {"payload": {"status": "paid"}}, app)
        self.assertEqual(res_paid["status"], "success")
        self.assertEqual(handled_cases, ["paid"])

        # Test statut "cancelled"
        handled_cases.clear()
        res_canc = await ExecutionEngine.execute(switch_wf, {"payload": {"status": "cancelled"}}, app)
        self.assertEqual(res_canc["status"], "success")
        self.assertEqual(handled_cases, ["cancelled"])

    async def test_set_fields_and_code_transform_execution(self):
        """Vérifie la création de variables (Set Fields) et le calcul sécurisé (Code Transform)."""
        app = MockApp()

        pipeline_wf = WorkflowModel(
            name="Data Pipeline WF",
            active=True,
            version=1,
            trigger_module="test",
            trigger_event="calc",
            nodes=[
                {"id": "t1", "type": "core.trigger_event", "name": "Trigger"},
                {
                    "id": "set1",
                    "type": "core.set_fields",
                    "name": "Set VAT and Tag",
                    "configuration": {
                        "mode": "merge",
                        "fields": [
                            {"key": "tag", "value": "PROMO2026", "type": "string"},
                            {"key": "tax_rate", "value": "0.1925", "type": "number"},
                        ],
                    },
                },
                {
                    "id": "calc1",
                    "type": "core.code_transform",
                    "name": "Calculate Total TTC",
                    "configuration": {
                        "expression": "{'ttc': round(payload.get('amount', 0) * (1 + input.get('tax_rate', 0)), 2), 'tag': input.get('tag')}",
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "main", "target_node": "set1", "target_input": "main"},
                {"source_node": "set1", "source_output": "main", "target_node": "calc1", "target_input": "main"},
            ],
        )
        pipeline_wf.id = 90
        app.db_store["tables"][WorkflowModel][90] = pipeline_wf

        ctx = {"payload": {"amount": 1000}, "steps": {}}
        res = await ExecutionEngine.execute(pipeline_wf, ctx, app)

        self.assertEqual(res["status"], "success")
        self.assertIn("calc1", res["steps"])
        calc_out = res["steps"]["calc1"]
        self.assertEqual(calc_out["ttc"], 1192.5)
        self.assertEqual(calc_out["tag"], "PROMO2026")

    async def test_set_fields_accepts_serialized_configuration(self):
        """Accepte les champs sérialisés sans traiter les chaînes comme des dictionnaires."""
        import json
        from modules.melodi_automation.nodes.builtin.data_nodes import SetFieldsNode

        app = MockApp()
        node = SetFieldsNode()
        field = {"key": "label", "value": "ready", "type": "string"}

        for fields in (json.dumps([field]), [json.dumps(field), "invalid"]):
            result = await node.execute({}, {"fields": fields}, {}, app)
            self.assertEqual(result.output_data, {"label": "ready"})


class TestV2ImprovementsAndExportImport(unittest.IsolatedAsyncioTestCase):
    """
    Tests unitaires des améliorations v2 :
    - Non-régression datetime naive (absence de tzinfo pour compatibilité PostgreSQL TIMESTAMP WITHOUT TIME ZONE)
    - Exportation et Importation de workflows
    - Exposition explicite des nœuds via le hook 'automation.expose_nodes' et propagation des résultats au contexte
    """

    async def asyncSetUp(self):
        import json
        from modules.melodi_automation.nodes.registry import NodeRegistry
        NodeRegistry.clear()
        NodeRegistry.ensure_initialized()

    async def test_workflow_naive_datetimes(self):
        """Vérifie que les dates créées sont bien tz-naive (sans tzinfo) pour éviter le crash PostgreSQL."""
        from modules.melodi_automation.repositories.workflow_repository import WorkflowRepository
        app = MockApp()
        async with app.db.get_session() as session:
            wf = await WorkflowRepository.create_workflow(
                session=session,
                name="Naive Date Test WF",
                trigger_module="commerce",
                trigger_event="order.created",
            )
            await session.commit()

            self.assertIsNone(wf.created_at.tzinfo, "created_at ne doit pas avoir de tzinfo pour PostgreSQL")
            self.assertIsNone(wf.updated_at.tzinfo, "updated_at ne doit pas avoir de tzinfo pour PostgreSQL")

    async def test_workflow_export_and_import(self):
        """Vérifie la sérialisation pour l'export et la réimportation correcte."""
        import json
        app = MockApp()
        service = AutomationService(app)

        # 1. Création d'un workflow source
        wf = await service.create_workflow(
            name="Workflow Original",
            description="Description test",
            trigger_type="event",
            trigger_module="commerce",
            trigger_event="order.paid",
            nodes=[
                {"id": "trig_1", "type": "core.trigger_event", "name": "Déclencheur"},
                {"id": "node_log", "type": "core.logger", "name": "Log 1", "configuration": {"message": "Test"}},
            ],
            connections=[
                {"source_node": "trig_1", "source_output": "main", "target_node": "node_log", "target_input": "main"}
            ],
        )

        # 2. Simulation de l'export JSON
        export_dict = {
            "melodi_automation_version": "1.0",
            "name": wf.name,
            "description": wf.description,
            "trigger_type": wf.trigger_type,
            "trigger_module": wf.trigger_module,
            "trigger_event": wf.trigger_event,
            "nodes": wf.nodes,
            "connections": wf.connections,
        }
        json_str = json.dumps(export_dict)
        imported_data = json.loads(json_str)

        # 3. Simulation de l'importation
        imported_wf = await service.create_workflow(
            name=(imported_data.get("name") or "") + " (Importé)",
            description=imported_data.get("description"),
            trigger_type=imported_data.get("trigger_type", "event"),
            trigger_module=imported_data.get("trigger_module", ""),
            trigger_event=imported_data.get("trigger_event", ""),
            nodes=imported_data.get("nodes", []),
            connections=imported_data.get("connections", []),
            active=False,
        )

        self.assertIn("Importé", imported_wf.name)
        self.assertFalse(imported_wf.active)
        self.assertEqual(len(imported_wf.nodes), 2)
        self.assertEqual(imported_wf.nodes[1]["id"], "node_log")
        self.assertEqual(len(imported_wf.connections), 1)

    async def test_expose_nodes_hook_and_result_propagation(self):
        """
        Vérifie qu'un module tiers déclarant 'automation.expose_nodes' :
        1. A ses nœuds automatiquement découverts dans NodeRegistry
        2. Renvoie un résultat qui est injecté dans le contexte d'exécution pour les étapes suivantes
        """
        from modules.melodi_automation.nodes.registry import NodeRegistry

        app = MockApp()

        # 1. Enregistrement du hook 'automation.expose_nodes' par le module tiers 'melodi_wallet'
        async def mock_wallet_expose_nodes(payload):
            return [
                {
                    "id": "melodi_wallet.pay_invoice",
                    "name": "Payer Facture",
                    "action": "pay_invoice",
                    "module": "melodi_wallet",
                    "schema": {
                        "wallet_id": {"type": "string", "required": True},
                        "amount": {"type": "number", "required": True},
                    },
                }
            ]

        # Simulation de l'action métier 'pay_invoice' retournant un résultat métier
        async def mock_pay_invoice_action(payload):
            return {
                "transaction_id": "tx_998877",
                "debited_amount": payload.get("amount"),
                "status": "completed",
            }

        app.hook_manager.action.register("melodi_wallet", "automation.expose_nodes", mock_wallet_expose_nodes)
        app.hook_manager.action.register("melodi_wallet", "pay_invoice", mock_pay_invoice_action)

        # Découverte par le NodeRegistry
        await NodeRegistry.discover_module_nodes(app)
        self.assertIsNotNone(NodeRegistry.get("melodi_wallet.pay_invoice"))

        # 2. Construction d'un workflow utilisant ce nœud personnalisé puis un nœud de calcul
        wf = WorkflowModel(
            name="Wallet Payment Workflow",
            trigger_module="commerce",
            trigger_event="order.created",
            trigger_type="event",
            active=True,
            nodes=[
                {"id": "t1", "type": "core.trigger_event", "name": "Trigger"},
                {
                    "id": "pay1",
                    "type": "melodi_wallet.pay_invoice",
                    "name": "Paiement Portefeuille",
                    "configuration": {"amount": 25000, "wallet_id": "w_123"},
                },
                {
                    "id": "transf1",
                    "type": "core.code_transform",
                    "name": "Vérifier statut paiement",
                    "configuration": {
                        "expression": "{'confirmed_tx': input.get('transaction_id'), 'is_done': input.get('status') == 'completed'}",
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "main", "target_node": "pay1", "target_input": "main"},
                {"source_node": "pay1", "source_output": "main", "target_node": "transf1", "target_input": "main"},
            ],
        )
        wf.id = 99
        app.db_store["tables"][WorkflowModel][99] = wf

        # 3. Exécution
        ctx = {"payload": {"order_id": "ord_55"}, "steps": {}}
        res = await ExecutionEngine.execute(wf, ctx, app)

        self.assertEqual(res["status"], "success")
        self.assertIn("pay1", res["steps"])
        self.assertEqual(res["steps"]["pay1"]["transaction_id"], "tx_998877")
        self.assertEqual(res["steps"]["pay1"]["status"], "completed")

        # Vérification que le nœud aval (transf1) a bien reçu les données du nœud tiers
        self.assertIn("transf1", res["steps"])
        self.assertEqual(res["steps"]["transf1"]["confirmed_tx"], "tx_998877")
class TestV3Features(unittest.IsolatedAsyncioTestCase):
    """Tests des fonctionnalités V3 : Inversion hook action, Export/Download avec Query Param, HttpRequestNode avancé."""

    async def test_action_hook_node_registration_inversion(self):
        """Vérifie qu'un module tiers expose son nœud en exécutant le hook action de melodi_automation."""
        from modules.melodi_automation.module import MelodiAutomationModule
        from modules.melodi_automation.nodes.registry import NodeRegistry

        app = MockApp()
        mod = MelodiAutomationModule()
        mod.app = app
        mod.dirname = "melodi_automation"
        mod._register_actions()

        # Un module tiers (ex: 'shipping_pro') exécute l'action 'register_node'
        custom_node_def = {
            "id": "shipping_pro.create_label",
            "name": "Créer bordereau d'envoi",
            "description": "Génère une étiquette de transporteur",
            "module": "shipping_pro",
            "action": "generate_label",
            "category": "business",
            "schema": {
                "weight_kg": {"type": "number", "required": True},
                "destination": {"type": "string", "required": True},
            },
            "outputs": [{"id": "main", "label": "Bordereau créé"}],
        }

        # Exécution du hook action
        result = await app.hook_manager.action.execute(
            "melodi_automation",
            "register_node",
            custom_node_def,
        )
        self.assertEqual(result.get("status"), "success")
        self.assertEqual(result.get("node_id"), "shipping_pro.create_label")

        # Le nœud doit être présent dans le registre
        node_instance = NodeRegistry.get("shipping_pro.create_label")
        self.assertIsNotNone(node_instance)
        self.assertEqual(node_instance.name, "Créer bordereau d'envoi")
        self.assertEqual(node_instance.category.value, "module")

        # Test batch avec register_nodes
        batch_result = await app.hook_manager.action.execute(
            "melodi_automation",
            "register_nodes",
            [
                {"id": "batch.node1", "name": "Node 1", "module": "batch"},
                {"id": "batch.node2", "name": "Node 2", "module": "batch"},
            ],
        )
        self.assertEqual(batch_result.get("status"), "success")
        self.assertEqual(batch_result.get("count"), 2)
        self.assertIsNotNone(NodeRegistry.get("batch.node1"))
        self.assertIsNotNone(NodeRegistry.get("batch.node2"))

    async def test_api_export_and_download_with_query_params(self):
        """Vérifie l'export et le téléchargement de workflow avec les paramètres query (?id=...)."""
        from modules.melodi_automation.controllers.api import AutomationAPIController

        app = MockApp()
        # Création d'un workflow en base
        wf = WorkflowModel(
            name="Workflow Test Export",
            description="Workflow export test",
            trigger_module="commerce",
            trigger_event="order.created",
            trigger_type="event",
            active=True,
            nodes=[{"id": "n1", "type": "core.trigger_event", "name": "Trigger"}],
            connections=[],
        )
        wf.id = "550e8400-e29b-41d4-a716-446655440000"
        app.db_store["tables"][WorkflowModel][wf.id] = wf

        # Mock Request & Response pour export_workflow
        class MockRequest:
            def __init__(self, query_params):
                self.query = query_params
                self.params = {}
                self.module = MagicMock(app=app)

        class MockResponse:
            def render_json(self, data, status_code=200):
                return {"json": data, "status_code": status_code}

        # 1. Test export avec ?id=42
        req_export = MockRequest({"id": wf.id})
        resp_export = await AutomationAPIController.export_workflow(req_export, MockResponse())
        self.assertEqual(resp_export["status_code"], 200)
        json_data = resp_export["json"]
        self.assertEqual(json_data["status"], "success")
        self.assertEqual(json_data["workflow_id"], wf.id)
        self.assertEqual(json_data["download_url"], f"/api/melodi_automation/workflows/download?id={wf.id}")
        self.assertIn("data", json_data)
        self.assertEqual(json_data["data"]["name"], "Workflow Test Export")

        # 2. Test download avec ?id=42
        req_dl = MockRequest({"id": wf.id})
        resp_dl = await AutomationAPIController.download_workflow_file(req_dl, MockResponse())
        # QuartResponse
        self.assertEqual(resp_dl.status_code, 200)
        self.assertIn("attachment; filename=", resp_dl.headers.get("Content-Disposition", ""))
        self.assertIn("workflow_Workflow_Test_Export.json", resp_dl.headers.get("Content-Disposition", ""))

    async def test_admin_builder_saves_event_trigger_from_trigger_node(self):
        import json
        from types import SimpleNamespace
        from modules.melodi_automation.controllers.web import AutomationWebController

        workflow_service = MagicMock()
        workflow_service.create_workflow = AsyncMock(return_value=SimpleNamespace(id="workflow-id"))
        app = SimpleNamespace(automation_service=workflow_service)
        request = SimpleNamespace(
            method="POST",
            query={},
            form={
                "name": "Event trigger test",
                "trigger_type": "event",
                "trigger": "commerce.order.created",
                "nodes_json": json.dumps([
                    {
                        "id": "node_trigger_1",
                        "type": "core.trigger_event",
                        "configuration": {
                            "trigger_module": "sales",
                            "trigger_event": "order.confirmed",
                        },
                    }
                ]),
                "connections_json": "[]",
            },
            module=SimpleNamespace(app=app, automation_service=workflow_service),
        )
        response = SimpleNamespace(redirect=MagicMock(return_value="redirected"))

        result = await AutomationWebController.admin_workflow_builder(request, response)

        self.assertEqual(result, "redirected")
        workflow_service.create_workflow.assert_awaited_once()
        saved_values = workflow_service.create_workflow.await_args.kwargs
        self.assertEqual(saved_values["trigger_module"], "sales")
        self.assertEqual(saved_values["trigger_event"], "order.confirmed")

    async def test_http_request_node_advanced_multipart_and_auth(self):
        """Vérifie le nœud HttpRequestNode avec authentification et pièces jointes multipart."""
        import tempfile
        import base64
        from pathlib import Path
        from modules.melodi_automation.nodes.builtin.integration_nodes import HttpRequestNode

        app = MockApp()
        node = HttpRequestNode()

        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
            tf.write(b"Contenu du fichier test disque")
            temp_path = tf.name

        try:
            # 1. Test Multipart avec fichier disque, base64 et contenu brut
            b64_content = base64.b64encode(b"Binaire base64").decode("utf-8")
            config = {
                "method": "POST",
                "url": "https://api.example.com/upload",
                "auth_type": "bearer",
                "auth_token": "my_secret_token_123",
                "body_type": "form_data",
                "form_fields": {
                    "client_name": "ACME Corp",
                    "ref": "{payload.order_id}",
                },
                "files": [
                    {
                        "field_name": "file_disk",
                        "file_source": "path",
                        "file_path": temp_path,
                        "filename": "custom_name.txt",
                    },
                    {
                        "field_name": "file_b64",
                        "file_source": "base64",
                        "base64_data": b64_content,
                        "filename": "image.png",
                        "content_type": "image/png",
                    },
                    {
                        "field_name": "file_raw",
                        "file_source": "content",
                        "content": "Texte généré dynamiquement",
                        "filename": "notes.txt",
                    },
                ],
            }

            captured_calls = []

            async def mock_request(self_client, method, url, **kwargs):
                captured_calls.append({"method": method, "url": url, "kwargs": kwargs})
                mock_resp = MagicMock()
                mock_resp.status_code = 200
                mock_resp.json = MagicMock(return_value={"uploaded": True, "files_count": 3})
                mock_resp.headers = {"Content-Type": "application/json"}
                return mock_resp

            with unittest.mock.patch("httpx.AsyncClient.request", new=mock_request):
                context = {"payload": {"order_id": "ORD-7788"}}
                result = await node.execute({}, config, context, app)

            self.assertEqual(result.output_data["status_code"], 200)
            self.assertTrue(result.output_data["body"]["uploaded"])

            # Vérification des paramètres envoyés à httpx
            self.assertEqual(len(captured_calls), 1)
            call = captured_calls[0]
            self.assertEqual(call["method"], "POST")
            self.assertEqual(call["url"], "https://api.example.com/upload")
            self.assertEqual(call["kwargs"]["headers"]["Authorization"], "Bearer my_secret_token_123")
            self.assertEqual(call["kwargs"]["data"]["client_name"], "ACME Corp")
            self.assertEqual(call["kwargs"]["data"]["ref"], "ORD-7788")

            # Vérifier les 3 fichiers
            files = call["kwargs"]["files"]
            self.assertEqual(len(files), 3)

            # file_disk
            f0_field, (f0_name, f0_bytes, f0_ctype) = files[0]
            self.assertEqual(f0_field, "file_disk")
            self.assertEqual(f0_name, "custom_name.txt")
            self.assertEqual(f0_bytes, b"Contenu du fichier test disque")

            # file_b64
            f1_field, (f1_name, f1_bytes, f1_ctype) = files[1]
            self.assertEqual(f1_field, "file_b64")
            self.assertEqual(f1_name, "image.png")
            self.assertEqual(f1_bytes, b"Binaire base64")
            self.assertEqual(f1_ctype, "image/png")

            # file_raw
            f2_field, (f2_name, f2_bytes, f2_ctype) = files[2]
            self.assertEqual(f2_field, "file_raw")
            self.assertEqual(f2_name, "notes.txt")
            self.assertEqual(f2_bytes, b"Texte g\xc3\xa9n\xc3\xa9r\xc3\xa9 dynamiquement")

        finally:
            Path(temp_path).unlink(missing_ok=True)

    async def test_http_request_node_basic_auth_and_header_auth(self):
        """Vérifie HttpRequestNode avec Basic Auth et API Key header."""
        from modules.melodi_automation.nodes.builtin.integration_nodes import HttpRequestNode

        app = MockApp()
        node = HttpRequestNode()

        captured_calls = []

        async def mock_request(self_client, method, url, **kwargs):
            captured_calls.append({"method": method, "url": url, "kwargs": kwargs})
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json = MagicMock(return_value={"ok": True})
            mock_resp.headers = {}
            return mock_resp

        with unittest.mock.patch("httpx.AsyncClient.request", new=mock_request):
            # Test Basic Auth
            await node.execute(
                {},
                {
                    "method": "GET",
                    "url": "https://api.example.com/protected",
                    "auth_type": "basic",
                    "auth_username": "admin",
                    "auth_password": "secret_pwd",
                },
                {},
                app,
            )
            self.assertEqual(captured_calls[-1]["kwargs"]["auth"], ("admin", "secret_pwd"))

            # Test Header Auth (API Key)
            await node.execute(
                {},
                {
                    "method": "GET",
                    "url": "https://api.example.com/data",
                    "auth_type": "header",
                    "auth_header_name": "X-API-KEY",
                    "auth_header_value": "custom_key_999",
                },
                {},
                app,
            )
            self.assertEqual(captured_calls[-1]["kwargs"]["headers"]["X-API-KEY"], "custom_key_999")


class TestV4Features(unittest.IsolatedAsyncioTestCase):
    """Tests unitaires pour les fonctionnalités V4 (UUID, demo nodes context_dump et sum)."""

    async def test_uuid_workflow_id_generation(self):
        """Vérifie que les workflows reçoivent un ID au format UUID string par défaut."""
        import uuid
        wf = WorkflowModel(
            name="Workflow UUID",
            trigger_module="commerce",
            trigger_event="order.created",
        )
        self.assertIsInstance(wf.id, str)
        # Validation du format UUID (doit pouvoir être parsé sans erreur)
        parsed = uuid.UUID(wf.id)
        self.assertEqual(str(parsed), wf.id)

    async def test_demo_sum_node_execution(self):
        """Vérifie le nœud de calcul demo.sum avec expressions Jinja."""
        from modules.melodi_automation_demo.nodes.sum_node import SumNode

        app = MockApp()
        node = SumNode()

        # Config avec valeurs fixes et templates Jinja
        config = {
            "a": "{{ payload.amount }}",
            "b": "15.5",
        }
        context = {
            "payload": {
                "amount": "24.5",
            }
        }

        res = await node.execute({}, config, context, app)
        self.assertEqual(res.output_data["a"], 24.5)
        self.assertEqual(res.output_data["b"], 15.5)
        self.assertEqual(res.output_data["r"], 40.0)

    async def test_demo_context_dump_node_execution(self):
        """Vérifie le nœud demo.context_dump qui génère un fichier JSON sur le disque."""
        import os
        import json
        from pathlib import Path
        from modules.melodi_automation_demo.nodes.context_dump_node import ContextDumpNode

        app = MockApp()
        app.config = {"STORAGE_DIR": "storage"}
        node = ContextDumpNode()

        config = {"label": "Test Dump Direct"}
        context = {
            "steps": {"n1": {"total": 500}},
            "payload": {"customer": "Demo Corp"},
        }
        input_data = {"item_id": 101}

        res = await node.execute(input_data, config, context, app)
        out = res.output_data

        self.assertIn("dump_id", out)
        self.assertIn("file_path", out)
        self.assertTrue(os.path.exists(out["file_path"]))

        try:
            with open(out["file_path"], "r", encoding="utf-8") as f:
                dump_json = json.load(f)

            self.assertEqual(dump_json["label"], "Test Dump Direct")
            self.assertEqual(dump_json["input_data"]["item_id"], 101)
            self.assertEqual(dump_json["context"]["payload"]["customer"], "Demo Corp")
        finally:
            if os.path.exists(out["file_path"]):
                os.remove(out["file_path"])


if __name__ == "__main__":
    unittest.main()


