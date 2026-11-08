from __future__ import annotations
from typing import Any, Callable
from core.page_builder import Component


class AuthManager:
    """
    Gestionnaire central des surcouches et hooks d'authentification pour MELODI ERP.

    Permet aux modules :
    1. D'insérer des composants/widgets dans des slots d'interface des pages d'authentification
       (ex: before_submit pour reCAPTCHA, after_submit pour SSO, form_top, footer).
    2. D'enregistrer des Filter Hooks natifs ('auth.before_login', 'auth.after_login',
       'auth.before_register', 'auth.after_register', 'auth.before_reset_password',
       'auth.after_reset_password', 'auth.before_forget_password', 'auth.after_forget_password')
       pour inspecter, enrichir, valider ou opposer un veto (annuler avec message d'erreur ou redirection).
    3. D'activer ou désactiver sélectivement chaque extension ou filtre à la volée.
    """

    def __init__(self, app: Any = None):
        self.app = app
        # Format: {hook_name: [ {"id": str, "callable": Callable, "priority": int, "label": str, "enabled": bool, "module": str} ]}
        self._filters: dict[str, list[dict]] = {}
        # Format: {action: {slot: [ {"id": str, "component": Any, "scripts": list, "styles": list, "priority": int, "label": str, "enabled": bool, "module": str} ]}}
        self._extensions: dict[str, dict[str, list[dict]]] = {}
        # Surcharges complètes optionnelles par action
        self._page_factories: dict[str, Callable] = {}
        # Identifiants explicitement activés / désactivés (persistance)
        self._enabled_filter_ids: set[str] = set()
        self._disabled_filter_ids: set[str] = set()
        self._enabled_extension_ids: set[str] = set()
        self._disabled_extension_ids: set[str] = set()

    # ── 1. Gestion des Filter Hooks d'Authentification ───────────────────────────

    def register_filter(
        self,
        id: str,
        hook_name: str,
        func: Callable,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True,
        module_name: str = "",
    ):
        """
        Enregistre un Filter Hook contrôlable pour l'authentification
        (ex: 'auth.before_login', 'auth.after_login', 'auth.before_register', etc.).
        Le filtre est enregistré dans le FilterManager de MELODI pour le module 'base'.
        """
        clean_id = id.strip()
        hook_key = hook_name.strip()

        # Initialiser l'état actif par défaut si non configuré
        if clean_id not in self._enabled_filter_ids and clean_id not in self._disabled_filter_ids:
            if default_enabled:
                self._enabled_filter_ids.add(clean_id)
            else:
                self._disabled_filter_ids.add(clean_id)

        items = self._filters.setdefault(hook_key, [])
        items = [it for it in items if it["id"] != clean_id]
        meta = {
            "id": clean_id,
            "hook_name": hook_key,
            "callable": func,
            "priority": priority,
            "label": label or clean_id,
            "default_enabled": default_enabled,
            "module": module_name,
        }
        items.append(meta)
        items.sort(key=lambda x: x["priority"])
        self._filters[hook_key] = items

        # Enregistrement du wrapper dans le FilterManager natif de MELODI
        if self.app and hasattr(self.app, "hook_manager") and hasattr(self.app.hook_manager, "filter"):
            async def _filter_wrapper(payload: dict) -> dict:
                if not self.is_filter_enabled(clean_id):
                    return payload
                return await func(payload)

            # Enregistrer sous le module 'base'
            self.app.hook_manager.filter.register("base", hook_key, _filter_wrapper)

    # Rétrocompatibilité alias register_middleware -> register_filter
    def register_middleware(
        self,
        id: str,
        action: str,
        middleware: Callable,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True,
        module_name: str = "",
    ):
        """Rétrocompatibilité : mappe une action (ex: 'login') vers le hook 'auth.before_{action}'."""
        hook_name = f"auth.before_{action.strip().lower()}" if not action.startswith("auth.") else action.strip().lower()
        
        async def _middleware_to_filter(payload: dict) -> dict:
            request = payload.get("request")
            response = payload.get("response")
            res = await middleware(request, response)
            if res is not None:
                payload["allowed"] = False
                if isinstance(res, dict) and "error" in res:
                    payload["error"] = res["error"]
                elif hasattr(res, "status_code") or hasattr(res, "headers"):
                    payload["redirect"] = res
                else:
                    payload["error"] = str(res)
            return payload

        self.register_filter(
            id=id,
            hook_name=hook_name,
            func=_middleware_to_filter,
            priority=priority,
            label=label,
            default_enabled=default_enabled,
            module_name=module_name,
        )

    def is_filter_enabled(self, id: str) -> bool:
        clean_id = id.strip()
        if clean_id in self._disabled_filter_ids:
            return False
        if clean_id in self._enabled_filter_ids:
            return True
        return True

    def is_middleware_enabled(self, id: str) -> bool:
        return self.is_filter_enabled(id)

    def enable_filter(self, id: str):
        clean_id = id.strip()
        self._disabled_filter_ids.discard(clean_id)
        self._enabled_filter_ids.add(clean_id)
        self._persist_states()

    def enable_middleware(self, id: str):
        self.enable_filter(id)

    def disable_filter(self, id: str):
        clean_id = id.strip()
        self._enabled_filter_ids.discard(clean_id)
        self._disabled_filter_ids.add(clean_id)
        self._persist_states()

    def disable_middleware(self, id: str):
        self.disable_filter(id)

    async def run_middlewares(self, action: str, request: Any, response: Any) -> Any | None:
        """
        Exécute la chaîne des filtres before pour l'action donnée.
        Renvoie None si tout est validé, ou dict/response en cas d'erreur.
        """
        hook_name = f"auth.before_{action.strip().lower()}"
        payload = {
            "action": action,
            "request": request,
            "response": response,
            "allowed": True,
            "error": None,
            "redirect": None,
            "data": {}
        }
        if self.app and hasattr(self.app, "hook_manager") and hasattr(self.app.hook_manager, "filter"):
            payload = await self.app.hook_manager.filter.execute("base", hook_name, payload)

        if not payload.get("allowed", True) or payload.get("error"):
            return {"error": payload.get("error", "Opération non autorisée.")}
        if payload.get("redirect"):
            return payload.get("redirect")
        return None

        return None

    # ── 2. Gestion des Extensions d'Interface (Slots) ─────────────────────────────

    def register_extension(
        self,
        id: str,
        action: str,
        slot: str,
        component: Any,
        scripts: list[str] | None = None,
        styles: list[str] | None = None,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True,
        module_name: str = "",
    ):
        """
        Enregistre un widget d'interface à injecter dans un slot d'une page d'authentification.
        Slots standards : 'before_submit', 'after_submit', 'form_top', 'form_fields', 'footer'.
        """
        clean_id = id.strip()
        action_key = action.strip().lower()
        slot_key = slot.strip().lower()

        if clean_id not in self._enabled_extension_ids and clean_id not in self._disabled_extension_ids:
            if default_enabled:
                self._enabled_extension_ids.add(clean_id)
            else:
                self._disabled_extension_ids.add(clean_id)

        action_dict = self._extensions.setdefault(action_key, {})
        slot_items = action_dict.setdefault(slot_key, [])
        slot_items = [it for it in slot_items if it["id"] != clean_id]
        slot_items.append({
            "id": clean_id,
            "action": action_key,
            "slot": slot_key,
            "component": component,
            "scripts": list(scripts or []),
            "styles": list(styles or []),
            "priority": priority,
            "label": label or clean_id,
            "default_enabled": default_enabled,
            "module": module_name,
        })
        slot_items.sort(key=lambda x: x["priority"])
        action_dict[slot_key] = slot_items

    def is_extension_enabled(self, id: str) -> bool:
        clean_id = id.strip()
        if clean_id in self._disabled_extension_ids:
            return False
        if clean_id in self._enabled_extension_ids:
            return True
        return True

    def enable_extension(self, id: str):
        clean_id = id.strip()
        self._disabled_extension_ids.discard(clean_id)
        self._enabled_extension_ids.add(clean_id)
        self._persist_states()

    def disable_extension(self, id: str):
        clean_id = id.strip()
        self._enabled_extension_ids.discard(clean_id)
        self._disabled_extension_ids.add(clean_id)
        self._persist_states()

    def register_page_override(self, action: str, component_factory: Callable):
        """Enregistre une usine de remplacement complet de la page pour une action."""
        self._page_factories[action.strip().lower()] = component_factory

    def get_auth_page(self, action: str, **context) -> Component:
        """
        Résout le composant de la page d'authentification enrichi de toutes
        les extensions actives injectées dans leurs slots respectifs.
        """
        from base.components import (
            login_page_comp,
            register_page_comp,
            forget_password_page_comp,
            reset_password_page_comp,
        )

        defaults = {
            "login": login_page_comp,
            "register": register_page_comp,
            "forget_password": forget_password_page_comp,
            "reset_password": reset_password_page_comp,
        }
        action_key = action.strip().lower()
        factory = self._page_factories.get(action_key, defaults.get(action_key, login_page_comp))

        if callable(factory):
            base_comp = factory(**context)
        elif isinstance(factory, Component):
            base_comp = factory
        else:
            base_comp = login_page_comp(**context)

        # Injection des extensions actives dans leurs slots
        action_extensions = self._extensions.get(action_key, {})
        for slot, items in action_extensions.items():
            for item in items:
                if not self.is_extension_enabled(item["id"]):
                    continue

                raw_child = item["component"]
                if callable(raw_child) and not isinstance(raw_child, Component):
                    child_comp = raw_child(**context)
                else:
                    child_comp = raw_child

                if child_comp is not None:
                    base_comp.add(child_comp, slot=slot)

                for s in item["scripts"]:
                    base_comp.require_js(s)
                for css in item["styles"]:
                    base_comp.require_css(css)

        return base_comp

    # ── 3. Catalogue & Persistance des États Actifs ───────────────────────────────

    def list_available_filters(self) -> list[dict]:
        """Retourne la liste de tous les filtres d'authentification enregistrés avec leur statut."""
        results = []
        seen = set()
        for hook, items in self._filters.items():
            for it in items:
                fid = it["id"]
                if fid in seen:
                    continue
                seen.add(fid)
                results.append({
                    "id": fid,
                    "hook_name": it["hook_name"],
                    "label": it["label"],
                    "priority": it["priority"],
                    "module": it["module"],
                    "enabled": self.is_filter_enabled(fid),
                })
        return results

    def list_available_middlewares(self) -> list[dict]:
        """Alias pour rétrocompatibilité : retourne la liste des filtres."""
        return self.list_available_filters()

    def list_available_extensions(self) -> list[dict]:
        """Retourne la liste de toutes les extensions d'interface avec leur statut."""
        results = []
        seen = set()
        for act, slot_dict in self._extensions.items():
            for slot, items in slot_dict.items():
                for it in items:
                    ext_id = it["id"]
                    if ext_id in seen:
                        continue
                    seen.add(ext_id)
                    results.append({
                        "id": ext_id,
                        "action": it["action"],
                        "slot": it["slot"],
                        "label": it["label"],
                        "priority": it["priority"],
                        "module": it["module"],
                        "enabled": self.is_extension_enabled(ext_id),
                    })
        return results

    def sync_active_states_from_settings(self, settings: dict):
        """Initialise les états actifs/inactifs à partir du dictionnaire de configuration."""
        import json

        # 1. Filtres d'authentification
        raw_m = settings.get("auth_active_filters") or settings.get("auth_active_middlewares")
        if raw_m:
            try:
                active_list = json.loads(raw_m) if isinstance(raw_m, str) else raw_m
                if isinstance(active_list, list):
                    self._enabled_filter_ids = set(active_list)
            except Exception:
                pass

        raw_m_dis = settings.get("auth_disabled_filters") or settings.get("auth_disabled_middlewares")
        if raw_m_dis:
            try:
                dis_list = json.loads(raw_m_dis) if isinstance(raw_m_dis, str) else raw_m_dis
                if isinstance(dis_list, list):
                    self._disabled_filter_ids = set(dis_list)
            except Exception:
                pass

        # 2. Extensions d'interface
        raw_e = settings.get("auth_active_extensions")
        if raw_e:
            try:
                active_exts = json.loads(raw_e) if isinstance(raw_e, str) else raw_e
                if isinstance(active_exts, list):
                    self._enabled_extension_ids = set(active_exts)
            except Exception:
                pass

        raw_e_dis = settings.get("auth_disabled_extensions")
        if raw_e_dis:
            try:
                dis_exts = json.loads(raw_e_dis) if isinstance(raw_e_dis, str) else raw_e_dis
                if isinstance(dis_exts, list):
                    self._disabled_extension_ids = set(dis_exts)
            except Exception:
                pass

    def _persist_states(self):
        """Sauvegarde les listes d'identifiants activés/désactivés en arrière-plan."""
        import json
        from core.utils import save_config, save_config_db, run_background

        f_active = list(self._enabled_filter_ids)
        f_dis = list(self._disabled_filter_ids)
        e_active = list(self._enabled_extension_ids)
        e_dis = list(self._disabled_extension_ids)

        save_config("auth_active_filters", json.dumps(f_active))
        save_config("auth_disabled_filters", json.dumps(f_dis))
        save_config("auth_active_extensions", json.dumps(e_active))
        save_config("auth_disabled_extensions", json.dumps(e_dis))

        if self.app:
            try:
                run_background(save_config_db("auth_active_filters", json.dumps(f_active), app=self.app))
                run_background(save_config_db("auth_disabled_filters", json.dumps(f_dis), app=self.app))
                run_background(save_config_db("auth_active_extensions", json.dumps(e_active), app=self.app))
                run_background(save_config_db("auth_disabled_extensions", json.dumps(e_dis), app=self.app))
            except Exception:
                pass
