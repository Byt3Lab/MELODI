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
                    "type": "trigger",
                    "name": "Order Created Event",
                    "configuration": {"module": "commerce", "event": "order.created"},
                },
                {
                    "id": "node_condition",
                    "type": "condition",
                    "name": "Check order total >= 500000",
                    "configuration": {"field": "order.total", "operator": ">=", "value": 500000},
                },
                {
                    "id": "node_action",
                    "type": "action",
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
                {"source_node": "node_trigger", "source_output": "default", "target_node": "node_condition"},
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
        self.assertEqual(len(logs), 3)  # trigger, condition, action

        # Vérification du masquage des données sensibles
        action_log = next(l for l in logs if l.node_id == "node_trigger")
        self.assertEqual(action_log.output_data["payload"]["password"], "********")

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

        # Seuls le trigger et la condition ont été exécutés, l'action a été sautée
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
                {"id": "t1", "type": "trigger", "name": "Trigger", "configuration": {}},
                {"id": "a1", "type": "action", "name": "Broken Action", "configuration": {"module": "broken_mod", "action": "send_mail"}},
            ],
            connections=[{"source_node": "t1", "source_output": "default", "target_node": "a1"}],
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
                {"id": "t1", "type": "trigger", "name": "Trigger", "configuration": {}},
                {
                    "id": "w1",
                    "type": "webhook",
                    "name": "Send To External API",
                    "configuration": {
                        "url": "https://api.external.com/orders/{order.id}",
                        "method": "POST",
                        "headers": {"X-Custom": "MELODI-Outbound"},
                        "json": {"order_ref": "{order.id}", "total": "{order.total}"},
                    },
                },
            ],
            connections=[{"source_node": "t1", "source_output": "default", "target_node": "w1"}],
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
                {"id": "t1", "type": "trigger", "name": "Trigger", "configuration": {}},
                {
                    "id": "c1",
                    "type": "condition",
                    "name": "Multi Block Conditions",
                    "configuration": {
                        "logic": "AND",
                        "rules": [
                            {
                                "logic": "OR",
                                "rules": [
                                    {"field": "order.total", "operator": ">=", "value": 500000},
                                    {"field": "order.customer.tags", "operator": "contains", "value": "vip"},
                                ],
                            },
                            {
                                "logic": "OR",
                                "rules": [
                                    {"field": "order.currency", "operator": "==", "value": "XAF"},
                                    {"field": "order.currency", "operator": "==", "value": "EUR"},
                                ],
                            },
                        ],
                    },
                },
                {
                    "id": "a1",
                    "type": "action",
                    "name": "Action",
                    "configuration": {
                        "module": "notification",
                        "action": "create",
                        "parameters": {"title": "Succès multi-blocs"},
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "default", "target_node": "c1"},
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
                {"id": "t1", "type": "trigger", "name": "Webhook Trigger", "configuration": {}},
                {
                    "id": "c1",
                    "type": "condition",
                    "name": "Multi-Conditions",
                    "configuration": {
                        "logic": "AND",
                        "rules": [
                            {"field": "webhook.body.amount", "operator": ">=", "value": 1000},
                            {"field": "webhook.body.status", "operator": "==", "value": "paid"},
                        ],
                    },
                },
                {
                    "id": "a1",
                    "type": "action",
                    "name": "Notify Action",
                    "configuration": {
                        "module": "notification",
                        "action": "notify",
                        "parameters": {
                            "amount": "{webhook.body.amount}",
                            "customer": "{webhook.body.customer}",
                        },
                    },
                },
            ],
            connections=[
                {"source_node": "t1", "source_output": "default", "target_node": "c1"},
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
                "body": {"amount": 2500, "status": "paid", "customer": "Acme Corp"},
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
                "body": {"amount": 2500, "status": "pending", "customer": "Acme Corp"},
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

        # Modification du nom seul -> version inchangée
        await WorkflowRepository.update_workflow(session, wf.id, name="Renamed WF")
        self.assertEqual(wf.version, 1)

        # Modification structurelle des nodes -> version incrémentée à 2
        await WorkflowRepository.update_workflow(session, wf.id, nodes=[{"id": "n1"}, {"id": "n2"}])
        self.assertEqual(wf.version, 2)


if __name__ == "__main__":
    unittest.main()

