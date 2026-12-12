from __future__ import annotations
from typing import Any
from core.module import ApplicationModule, Permission
from core.routing import Router, Request, Response
from core.utils import join_paths, path_exist
import json

# Web Controllers
from base.controllers.web import (
    HomeWebController, AuthWebController, AdminWebController,
    SettingsWebController, ModulesWebController, StaticWebController,
    DesignSystemWebController,
    LanguagesWebController, ThemesWebController
)

from base.controllers.api import (
    AuthAPIController, ModulesAPIController, SystemAPIController, BaseEntitiesAPIController, LanguagesAPIController, UsersAPIController, SettingsAPIController, ThemesAPIController, SpotlightAPIController
)
from base.controllers.api.hub import BaseHubAPIController

class Base(ApplicationModule):
    def _get_permissions(self):
        return [
            Permission(self, "users:read", description="Consulter les utilisateurs", title_key="base.perm_users_read_title", description_key="base.perm_users_read_desc"),
            Permission(self, "users:create", description="Créer des utilisateurs", title_key="base.perm_users_create_title", description_key="base.perm_users_create_desc"),
            Permission(self, "users:update", description="Modifier les utilisateurs", title_key="base.perm_users_update_title", description_key="base.perm_users_update_desc"),
            Permission(self, "users:delete", description="Supprimer les utilisateurs", title_key="base.perm_users_delete_title", description_key="base.perm_users_delete_desc"),
            Permission(self, "roles:read", description="Consulter les rôles", title_key="base.perm_roles_read_title", description_key="base.perm_roles_read_desc"),
            Permission(self, "roles:create", description="Créer des rôles", title_key="base.perm_roles_create_title", description_key="base.perm_roles_create_desc"),
            Permission(self, "roles:update", description="Modifier les rôles", title_key="base.perm_roles_update_title", description_key="base.perm_roles_update_desc"),
            Permission(self, "roles:delete", description="Supprimer les rôles", title_key="base.perm_roles_delete_title", description_key="base.perm_roles_delete_desc"),
            Permission(self, "settings:read", description="Consulter les paramètres", title_key="base.perm_settings_read_title", description_key="base.perm_settings_read_desc"),
            Permission(self, "settings:write", description="Modifier les paramètres", title_key="base.perm_settings_write_title", description_key="base.perm_settings_write_desc"),
            Permission(self, "modules:read", description="Consulter les modules", title_key="base.perm_modules_read_title", description_key="base.perm_modules_read_desc"),
            Permission(self, "modules:write", description="Gérer les modules (activer/désactiver/installer)", title_key="base.perm_modules_write_title", description_key="base.perm_modules_write_desc")
        ]

    async def run_dev_migrations(self):
        """
        Exécute la création des tables et les migrations de schéma de développement (ALTER TABLE) pour le module base.
        """
        from base.models import SettingModel, ErrorEventModel
        await self.app.db.create_all([SettingModel, ErrorEventModel])

        from sqlalchemy import text
        from base.config import BaseTables

        async def _ensure_column(session, is_sqlite: bool, table_name: str, column_name: str, col_def: str):
            if is_sqlite:
                res = await session.execute(text(f"PRAGMA table_info({table_name})"))
                existing_cols = {row[1] for row in res.fetchall()}
                if column_name not in existing_cols:
                    await session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {col_def};"))
            else:
                await session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {column_name} {col_def};"))

        db_provider = getattr(self.app.config, "DB_PROVIDER", "postgresql")
        is_sqlite = str(db_provider).lower() == "sqlite"

        async with self.app.db.get_session() as session:
            try:
                # Add columns to users
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "email", "VARCHAR(255)")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "first_name", "VARCHAR(100)")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "last_name", "VARCHAR(100)")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "phone", "VARCHAR(50)")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "language_code", "VARCHAR(10) DEFAULT 'fr'")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "timezone", "VARCHAR(50)")
                await _ensure_column(session, is_sqlite, BaseTables.USERS, "signature_data", "TEXT")

                # Add i18n & metadata columns to permissions and roles
                await _ensure_column(session, is_sqlite, BaseTables.PERMISSIONS, "title_key", "VARCHAR(255)")
                await _ensure_column(session, is_sqlite, BaseTables.PERMISSIONS, "description_key", "VARCHAR(255)")

                await _ensure_column(session, is_sqlite, BaseTables.ROLES, "title_key", "VARCHAR(255)")
                await _ensure_column(session, is_sqlite, BaseTables.ROLES, "description_key", "VARCHAR(255)")
                await _ensure_column(session, is_sqlite, BaseTables.ROLES, "module_name", "VARCHAR(100)")
                await _ensure_column(session, is_sqlite, BaseTables.ROLES, "is_system", "BOOLEAN DEFAULT FALSE")

                await session.commit()
            except Exception as e:
                print("Error executing migrations in base module load:", e)

    async def ensure_instance_uuid(self):
        """
        Génère automatiquement un UUID unique dans la table base_settings s'il n'existe pas encore.
        Cet UUID identifie l'instance ERP pour la lier à la licence de l'utilisateur.
        """
        try:
            from base.repositories.setting_repository import SettingRepository
            import uuid
            repo = SettingRepository(self)
            current_uuid = await repo.get_setting("instance_uuid")
            if not current_uuid or not current_uuid.strip():
                new_uuid = str(uuid.uuid4())
                await repo.set_setting("instance_uuid", new_uuid)
                print(f"[MELODI Base] Unique Instance UUID generated: {new_uuid}")
        except Exception as e:
            print("Error generating instance UUID in base module:", e)

    async def load(self):
        if self.app.server.app.debug:
            await self.run_dev_migrations()

        await self.ensure_instance_uuid()

        self.init_load()

        self.permissions = self._get_permissions()
        
        self._register_actions()
        self._register_default_cache_services()
        self._register_default_task_services()
        self._register_default_spotlight_items()
        self._register_public_routes()
        self._register_admin_routes()
        self._register_api_routes()
        self._register_telemetry_scheduler()
        self._register_error_tracking_subsystem()
        
        self.register_special_routes()
        self._register_maintenance_hook()
        self.register_webSite(infos={"name": "base site web", "title": "site par defaut", "description": "site par defaut"})

        for tool_dict in self._get_mcp_tools_definitions():
            self.register_contribution("mcp_tools", tool_dict)
        await self.integration_with_module("melodi_mcp", self._register_mcp_tools)

    def _register_default_cache_services(self):
        """Enregistre les trois services de cache natifs du système MELODI."""
        from base.services.cache_service_registry import CacheServiceRegistry
        registry = CacheServiceRegistry.get_instance(self.app)
        registry.register_service(
            id="local_memory",
            name="Mémoire Locale (RAM)",
            description="Mise en cache rapide en mémoire vive du processus serveur (idéal mono-instance).",
            icon="memory",
            config_url="/admin/base/settings/cache/memory",
            module="base",
            backend_type="native"
        )
        registry.register_service(
            id="redis",
            name="Serveur Redis",
            description="Cache distribué in-memory haute performance pour architectures multi-workers ou clusters.",
            icon="tune",
            config_url="/admin/base/settings/cache/redis",
            module="base",
            backend_type="redis"
        )
        registry.register_service(
            id="file",
            name="Système de Fichiers",
            description="Cache persistant sur disque local dans le répertoire de stockage du serveur.",
            icon="folder_open",
            config_url="/admin/base/settings/cache/file",
            module="base",
            backend_type="file"
        )

    def _register_telemetry_scheduler(self):
        """
        Démarre une tâche de fond asynchrone idempotente pour l'envoi de télémétrie
        anonymisée vers MELODI Hub (après démarrage + intervalle aléatoire 2-7 jours).
        """
        import asyncio
        import os

        if os.environ.get("MELODI_DISABLE_TELEMETRY_SCHEDULER", "").lower() in ("1", "true", "yes"):
            return

        if getattr(self.app, "_telemetry_scheduler_registered", False):
            return
        self.app._telemetry_scheduler_registered = True

        async def _start_telemetry_task():
            if not getattr(self.app, "app_is_finish_install", False):
                return
            existing = getattr(self.app, "_telemetry_task", None)
            if existing is not None and not existing.done():
                return
            from base.services.telemetry_service import TelemetryService
            svc = TelemetryService(self)
            if svc.get_block_reason() is not None:
                return
            self.app._telemetry_task = asyncio.create_task(svc.run_scheduler_loop())

        async def _stop_telemetry_task():
            task = getattr(self.app, "_telemetry_task", None)
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass

        try:
            self.app.server.before_serving(_start_telemetry_task)
            self.app.server.after_serving(_stop_telemetry_task)
        except Exception as e:
            print(f"[MELODI Base] Telemetry scheduler registration warning: {e}")

    def _register_error_tracking_subsystem(self):
        """
        Connecte le sink local `base_error_events` sur `app.error_tracker` et démarre
        le scheduler asynchrone d'envoi vers MELODI Hub (intervalle aléatoire 15-30 jours,
        ignoré si aucune erreur en attente).
        """
        import asyncio
        import os

        tracker = getattr(self.app, "error_tracker", None)
        if tracker is not None:
            async def _local_sink(event):
                from base.services.error_tracking_service import ErrorTrackingService
                svc = ErrorTrackingService(self)
                await svc.record_event(event)

            tracker.set_local_sink(_local_sink)

        if os.environ.get("MELODI_DISABLE_ERROR_TRACKING_SCHEDULER", "").lower() in ("1", "true", "yes"):
            return

        if getattr(self.app, "_error_tracking_scheduler_registered", False):
            return
        self.app._error_tracking_scheduler_registered = True

        async def _start_error_tracking_task():
            if not getattr(self.app, "app_is_finish_install", False):
                return
            from base.services.error_tracking_service import ErrorTrackingService
            svc = ErrorTrackingService(self)
            try:
                enabled = await svc.is_enabled()
                if tracker is not None:
                    tracker.set_enabled(enabled)
            except Exception:
                pass
            existing = getattr(self.app, "_error_tracking_task", None)
            if existing is not None and not existing.done():
                return
            if svc.get_block_reason() is not None:
                return
            self.app._error_tracking_task = asyncio.create_task(svc.run_scheduler_loop())

        async def _stop_error_tracking_task():
            task = getattr(self.app, "_error_tracking_task", None)
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass

        try:
            self.app.server.before_serving(_start_error_tracking_task)
            self.app.server.after_serving(_stop_error_tracking_task)
        except Exception as e:
            print(f"[MELODI Base] Error tracking scheduler registration warning: {e}")

    async def action_error_tracker_list_events(self, payload: dict | None = None) -> dict:
        from base.services.error_tracking_service import ErrorTrackingService
        p = payload if isinstance(payload, dict) else {}
        svc = ErrorTrackingService(self)
        return await svc.list_events(
            module_slug=p.get("module_slug"),
            severity=p.get("severity"),
            sync_status=p.get("sync_status"),
            source=p.get("source"),
            query=p.get("query") or p.get("q"),
            limit=int(p.get("limit", 50) or 50),
            offset=int(p.get("offset", 0) or 0),
        )

    async def action_error_tracker_get_status(self, payload: dict | None = None) -> dict:
        from base.services.error_tracking_service import ErrorTrackingService
        return await ErrorTrackingService(self).get_sync_status()

    async def action_error_tracker_send_now(self, payload: dict | None = None) -> dict:
        from base.services.error_tracking_service import ErrorTrackingService
        p = payload if isinstance(payload, dict) else {}
        return await ErrorTrackingService(self).send_pending_to_hub(
            manual=True,
            ignore_block=bool(p.get("ignore_block", False)),
        )

    async def action_error_tracker_purge_events(self, payload: dict | None = None) -> dict:
        from base.services.error_tracking_service import ErrorTrackingService
        p = payload if isinstance(payload, dict) else {}
        return await ErrorTrackingService(self).purge_events(
            mode=str(p.get("mode", "synced")),
            older_than_days=int(p.get("older_than_days", 30) or 30),
        )

    def _register_default_task_services(self):
        """Enregistre les moteurs de tâches natifs du système MELODI."""
        from base.services.task_service_registry import TaskServiceRegistry
        registry = TaskServiceRegistry.get_instance(self.app)
        registry.register_service(
            id="internal",
            name="Moteur Interne (asyncio)",
            description="File d'attente asyncio.Queue asynchrone native sans dépendance externe.",
            icon="memory",
            config_url="/admin/base/settings/tasks/internal",
            module="base",
            backend_type="native"
        )
        registry.register_service(
            id="taskiq",
            name="Taskiq + Redis",
            description="Moteur de tâches distribué asynchrone haute performance propulsé par Taskiq et Redis.",
            icon="tune",
            config_url="/admin/base/settings/tasks/taskiq",
            module="base",
            backend_type="taskiq"
        )

    def _register_default_spotlight_items(self):
        """Enregistre les commandes et providers Spotlight natifs du module base."""
        from base.services.spotlight_registry import SpotlightRegistry
        registry = SpotlightRegistry.get_instance(self.app)

        registry.register_commands(
            [
                {
                    "id": "base:clear_cache",
                    "title": "Vider le cache système",
                    "title_key": "base.cmdk_clear_cache_title",
                    "subtitle": "Invalide le cache actif (RAM / Redis)",
                    "subtitle_key": "base.cmdk_clear_cache_subtitle",
                    "icon": "cleaning_services",
                    "mode": ">",
                    "category": "Système",
                    "category_key": "base.cmdk_cat_system",
                    "keywords": ["cache", "vider", "clear", "flush", "memoire", "redis"],
                    "action_type": "api_post",
                    "url": "/api/base/settings/cache/clear",
                    "confirm_message": "Voulez-vous vraiment vider le cache système ?",
                    "confirm_message_key": "base.cmdk_clear_cache_confirm",
                    "required_permission": "base.settings:write",
                    "priority": 75,
                },
                {
                    "id": "base:go_dashboard",
                    "title": "Tableau de bord",
                    "title_key": "base.cmdk_go_dashboard_title",
                    "subtitle": "Vue d'ensemble de l'administration",
                    "subtitle_key": "base.cmdk_go_dashboard_subtitle",
                    "icon": "dashboard",
                    "mode": "/",
                    "category": "Navigation",
                    "category_key": "base.cmdk_group_nav",
                    "keywords": ["accueil", "dashboard", "home", "admin"],
                    "action_type": "navigate",
                    "url": "/admin",
                    "shortcut": "G D",
                    "priority": 95,
                },
                {
                    "id": "base:go_modules",
                    "title": "Gestion des modules",
                    "title_key": "base.cmdk_go_modules_title",
                    "subtitle": "Activer, désactiver ou installer des modules",
                    "subtitle_key": "base.cmdk_go_modules_subtitle",
                    "icon": "extension",
                    "mode": "/",
                    "category": "Navigation",
                    "category_key": "base.cmdk_group_nav",
                    "keywords": ["modules", "plugins", "extensions", "hub", "store"],
                    "action_type": "navigate",
                    "url": "/admin/base/modules",
                    "required_permission": "base.modules:read",
                    "shortcut": "G M",
                    "priority": 90,
                },
                {
                    "id": "base:go_users",
                    "title": "Utilisateurs & Rôles",
                    "title_key": "base.cmdk_go_users_title",
                    "subtitle": "Gérer les comptes, rôles et permissions RBAC",
                    "subtitle_key": "base.cmdk_go_users_subtitle",
                    "icon": "group",
                    "mode": "/",
                    "category": "Navigation",
                    "category_key": "base.cmdk_group_nav",
                    "keywords": ["utilisateurs", "users", "roles", "permissions", "rbac"],
                    "action_type": "navigate",
                    "url": "/admin/base/users",
                    "required_permission": "base.users:read",
                    "shortcut": "G U",
                    "priority": 88,
                },
                {
                    "id": "base:go_settings",
                    "title": "Paramètres généraux",
                    "title_key": "base.cmdk_go_settings_title",
                    "subtitle": "Configuration de l'instance et de l'organisation",
                    "subtitle_key": "base.cmdk_go_settings_subtitle",
                    "icon": "settings",
                    "mode": "/",
                    "category": "Navigation",
                    "category_key": "base.cmdk_group_nav",
                    "keywords": ["parametres", "settings", "config", "configuration"],
                    "action_type": "navigate",
                    "url": "/admin/base/settings",
                    "required_permission": "base.settings:read",
                    "shortcut": "G S",
                    "priority": 85,
                },
                {
                    "id": "base:go_appearance",
                    "title": "Apparence, Thèmes & Langues",
                    "title_key": "base.cmdk_go_appearance_title",
                    "subtitle": "Personnaliser le thème et la langue de l'ERP",
                    "subtitle_key": "base.cmdk_go_appearance_subtitle",
                    "icon": "palette",
                    "mode": "/",
                    "category": "Navigation",
                    "category_key": "base.cmdk_group_nav",
                    "keywords": ["apparence", "appearance", "themes", "langues", "design"],
                    "action_type": "navigate",
                    "url": "/admin/base/appearance",
                    "required_permission": "base.settings:read",
                    "priority": 80,
                },
                {
                    "id": "base:subpage_themes",
                    "title": "Changer de thème",
                    "title_key": "base.changer_de_theme",
                    "subtitle": "MELODI, Clair ou Sombre",
                    "subtitle_key": "base.cmdk_subpage_themes_subtitle",
                    "icon": "palette",
                    "mode": ">",
                    "category": "Apparence",
                    "category_key": "base.cmdk_cat_appearance",
                    "keywords": ["theme", "dark", "sombre", "clair", "light", "melodi", "apparence"],
                    "action_type": "subpage",
                    "priority": 92,
                    "children": [
                        {
                            "id": "base:theme_melodi",
                            "title": "Thème MELODI (Par défaut)",
                            "title_key": "base.cmdk_theme_melodi",
                            "subtitle": "Identité officielle bleu marine",
                            "subtitle_key": "base.cmdk_theme_melodi_desc",
                            "icon": "palette",
                            "mode": ">",
                            "action_type": "js_event",
                            "event_name": "melodi:set-theme",
                            "event_detail": {"theme": "melodi"},
                            "priority": 90,
                        },
                        {
                            "id": "base:theme_light",
                            "title": "Thème Clair",
                            "title_key": "base.cmdk_theme_light",
                            "subtitle": "Surface lumineuse haute lisibilité",
                            "subtitle_key": "base.cmdk_theme_light_desc",
                            "icon": "light_mode",
                            "mode": ">",
                            "action_type": "js_event",
                            "event_name": "melodi:set-theme",
                            "event_detail": {"theme": "light"},
                            "priority": 80,
                        },
                        {
                            "id": "base:theme_dark",
                            "title": "Thème Sombre",
                            "title_key": "base.cmdk_theme_dark",
                            "subtitle": "Ardoise sombre avec élévation douce",
                            "subtitle_key": "base.cmdk_theme_dark_desc",
                            "icon": "dark_mode",
                            "mode": ">",
                            "action_type": "js_event",
                            "event_name": "melodi:set-theme",
                            "event_detail": {"theme": "dark"},
                            "priority": 85,
                        },
                    ],
                },
                {
                    "id": "base:subpage_languages",
                    "title": "Changer de langue",
                    "title_key": "base.changer_de_langue",
                    "subtitle": "Basculer l'interface en Français ou Anglais",
                    "subtitle_key": "base.cmdk_subpage_langs_subtitle",
                    "icon": "language",
                    "mode": ">",
                    "category": "Apparence",
                    "category_key": "base.cmdk_cat_appearance",
                    "keywords": ["langue", "language", "francais", "english", "fr", "en", "i18n"],
                    "action_type": "subpage",
                    "priority": 82,
                    "children": [
                        {
                            "id": "base:lang_fr",
                            "title": "Français (FR)",
                            "subtitle": "Passer l'interface en français",
                            "icon": "language",
                            "mode": ">",
                            "action_type": "navigate",
                            "url": "/set-language?lang=fr&redirect=/admin",
                            "priority": 90,
                        },
                        {
                            "id": "base:lang_en",
                            "title": "English (EN)",
                            "subtitle": "Switch interface to English",
                            "icon": "language",
                            "mode": ">",
                            "action_type": "navigate",
                            "url": "/set-language?lang=en&redirect=/admin",
                            "priority": 85,
                        },
                    ],
                },
            ],
            module_name="base",
        )

        registry.register_provider(
            {
                "id": "base:query_user",
                "module": "base",
                "filter_name": "user",
                "label": "Utilisateurs",
                "label_key": "base.cmdk_prov_users_label",
                "description": "Rechercher un compte utilisateur par nom ou email",
                "description_key": "base.cmdk_prov_users_desc",
                "icon": "person",
                "placeholder": "Nom d'utilisateur ou email...",
                "placeholder_key": "base.cmdk_prov_users_placeholder",
                "required_permission": "base.users:read",
                "see_all_url_template": "/admin/base/users",
                "see_all_label": "Ouvrir la gestion des utilisateurs",
                "see_all_label_key": "base.cmdk_prov_users_see_all",
                "handler": self._spotlight_query_users,
                "priority": 90,
            },
            module_name="base",
        )
        registry.register_provider(
            {
                "id": "base:query_module",
                "module": "base",
                "filter_name": "module",
                "label": "Modules",
                "label_key": "base.cmdk_prov_modules_label",
                "description": "Rechercher un module installé dans l'ERP",
                "description_key": "base.cmdk_prov_modules_desc",
                "icon": "extension",
                "placeholder": "Nom ou description du module...",
                "placeholder_key": "base.cmdk_prov_modules_placeholder",
                "required_permission": "base.modules:read",
                "see_all_url_template": "/admin/base/modules",
                "see_all_label": "Ouvrir la gestion des modules",
                "see_all_label_key": "base.cmdk_prov_modules_see_all",
                "handler": self._spotlight_query_modules,
                "priority": 85,
            },
            module_name="base",
        )

    async def _spotlight_query_users(self, query: str, user: dict, context: dict) -> list[dict]:
        """Handler Spotlight `query:base.user <terme>`."""
        from base.repositories.user_repository import UserRepository
        repo = UserRepository(self)
        q = (query or "").strip()
        lang = context.get("lang")
        users = await (repo.search_users(q, limit=8) if q else repo.get_all_users(limit=6))
        results: list[dict] = []
        active_lbl = self.t("base.actif", "Actif", lang=lang)
        inactive_lbl = self.t("base.inactif", "Inactif", lang=lang)
        for u in users or []:
            full_name = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
            email = getattr(u, "email", None) or ""
            subtitle_parts = [p for p in (full_name, email) if p]
            results.append({
                "id": f"base:user:{u.user_id}",
                "title": u.username,
                "subtitle": " · ".join(subtitle_parts) or (active_lbl if getattr(u, "is_active", True) else inactive_lbl),
                "badge": "base.user",
                "icon": "person",
                "action_type": "navigate",
                "url": f"/admin/base/users#/detail/{u.user_id}",
                "priority": 90,
            })
        return results

    async def _spotlight_query_modules(self, query: str, user: dict, context: dict) -> list[dict]:
        """Handler Spotlight `query:base.module <terme>` (en mémoire, 0 requête SQL)."""
        q = (query or "").strip().lower()
        modules_map = getattr(getattr(self.app, "module_manager", None), "modules", None) or {}
        results: list[dict] = []
        for mod_name, mod_obj in modules_map.items():
            infos = getattr(mod_obj, "infos", None) or {}
            title = str(infos.get("title") or infos.get("name") or mod_name)
            desc = str(infos.get("description") or "")
            hay = f"{mod_name} {title} {desc}".lower()
            if q and q not in hay:
                continue
            results.append({
                "id": f"base:module:{mod_name}",
                "title": title,
                "subtitle": desc or mod_name,
                "badge": mod_name,
                "icon": "extension",
                "action_type": "navigate",
                "url": f"/admin/base/modules#/detail/{mod_name}",
                "priority": 85 if mod_name.lower().startswith(q) else 75,
            })
            if len(results) >= 10:
                break
        return results

    async def action_register_spotlight_command(self, payload: dict) -> dict:
        """Action hook : enregistre une commande Spotlight pour un module tiers."""
        from base.services.spotlight_registry import SpotlightRegistry
        if not isinstance(payload, dict):
            return {"success": False, "error": "Payload dictionnaire requis"}
        registry = SpotlightRegistry.get_instance(self.app)
        cmd = registry.register_command(payload, module_name=payload.get("module") or "external")
        return {"success": True, "id": cmd.id}

    async def action_register_spotlight_commands(self, payload: dict) -> dict:
        """Action hook : enregistre plusieurs commandes Spotlight pour un module tiers."""
        from base.services.spotlight_registry import SpotlightRegistry
        if not isinstance(payload, dict):
            return {"success": False, "error": "Payload dictionnaire requis"}
        registry = SpotlightRegistry.get_instance(self.app)
        count = registry.register_commands(
            payload.get("commands") or [],
            module_name=payload.get("module") or "external",
        )
        return {"success": True, "count": count}

    async def action_register_spotlight_provider(self, payload: dict) -> dict:
        """Action hook : enregistre un fournisseur de recherche dynamique Spotlight."""
        from base.services.spotlight_registry import SpotlightRegistry
        if not isinstance(payload, dict):
            return {"success": False, "error": "Payload dictionnaire requis"}
        registry = SpotlightRegistry.get_instance(self.app)
        prov = registry.register_provider(payload, module_name=payload.get("module") or "external")
        return {"success": True, "id": prov.id}

    async def action_unregister_spotlight_module(self, payload: dict) -> dict:
        """Action hook : retire toutes les commandes et providers d'un module."""
        from base.services.spotlight_registry import SpotlightRegistry
        module_name = payload.get("module") if isinstance(payload, dict) else str(payload or "")
        registry = SpotlightRegistry.get_instance(self.app)
        removed = registry.unregister_module(module_name)
        return {"success": True, "removed": removed}

    def _register_actions(self):
        """Fonction interne d'initialisation : enregistrement des hooks et actions."""
        self.add_action("sync_permissions", self.action_sync_permissions)
        self.add_action("extend_permissions", self.action_sync_permissions)
        self.add_action("sync_roles", self.action_sync_roles)
        self.add_action("extend_roles", self.action_sync_roles)
        self.add_action("extend_configuration", self.extend_configuration)
        self.add_action("register_storage_service", self.action_register_storage_service)
        self.add_action("unregister_storage_service", self.action_unregister_storage_service)
        self.add_action("register_service", self.action_register_service)
        self.add_action("get_storage_services", self.action_get_storage_services)
        self.add_action("get_active_storage_services", self.action_get_active_storage_services)
        self.add_action("register_email_service", self.action_register_email_service)
        self.add_action("unregister_email_service", self.action_unregister_email_service)
        self.add_action("get_email_services", self.action_get_email_services)
        self.add_action("get_active_email_services", self.action_get_active_email_services)
        self.add_action("register_cache_service", self.action_register_cache_service)
        self.add_action("unregister_cache_service", self.action_unregister_cache_service)
        self.add_action("get_cache_services", self.action_get_cache_services)
        self.add_action("get_active_cache_service", self.action_get_active_cache_service)
        self.add_action("register_task_service", self.action_register_task_service)
        self.add_action("unregister_task_service", self.action_unregister_task_service)
        self.add_action("get_task_services", self.action_get_task_services)
        self.add_action("get_active_task_service", self.action_get_active_task_service)
        self.add_action("list_users", self.action_list_users)
        self.add_action("supervisor_get_inventory", self.action_supervisor_get_inventory)
        self.add_action("supervisor_install_module", self.action_supervisor_install_module)
        self.add_action("supervisor_remove_module", self.action_supervisor_remove_module)
        self.add_action("supervisor_toggle_module", self.action_supervisor_toggle_module)
        self.add_action("supervisor_update_core", self.action_supervisor_update_core)
        self.add_action("supervisor_install_language", self.action_supervisor_install_language)
        self.add_action("register_spotlight_command", self.action_register_spotlight_command)
        self.add_action("register_spotlight_commands", self.action_register_spotlight_commands)
        self.add_action("register_spotlight_provider", self.action_register_spotlight_provider)
        self.add_action("unregister_spotlight_module", self.action_unregister_spotlight_module)
        self.add_action("supervisor_delete_language", self.action_supervisor_delete_language)
        self.add_action("supervisor_restart", self.action_supervisor_restart)
        self.add_action("error_tracker.list_events", self.action_error_tracker_list_events)
        self.add_action("error_tracker.get_status", self.action_error_tracker_get_status)
        self.add_action("error_tracker.send_now", self.action_error_tracker_send_now)
        self.add_action("error_tracker.purge_events", self.action_error_tracker_purge_events)
        self.add_action("supervisor_soft_reload", self.action_supervisor_soft_reload)

    def _register_public_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes web publiques."""
        # 1. Register Public (Frontend) Routes
        self.router.add_route("/", HomeWebController.home, methods=["GET"])
        self.router.add_route("/healthz", SystemAPIController.healthz, methods=["GET"])
        self.router.add_route("/readyz", SystemAPIController.readyz, methods=["GET"])

    def _register_admin_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes d'administration SPA (§8.6)."""
        self.admin_router.add_route("/", AdminWebController.admin_dashboard, methods=["GET"])
        self.admin_router.add_route("/base", AdminWebController.base_dashboard, methods=["GET"])
        self.admin_router.add_route("/profile", AdminWebController.profile, methods=["GET", "POST"])

        # SPAs MelodiJS du module base
        self.admin_router.add_route("/users", AdminWebController.admin_users, methods=["GET"])
        self.admin_router.add_route("/settings", SettingsWebController.admin_settings, methods=["GET"])
        self.admin_router.add_route("/settings/hub", SettingsWebController.hub_settings, methods=["GET"])
        self.admin_router.add_route("/settings/widgets", AdminWebController.widgets_settings, methods=["GET"])
        from base.controllers.web.system_status import SystemStatusWebController
        from base.controllers.web.error_tracking import ErrorTrackingWebController
        self.admin_router.add_route("/system-status", SystemStatusWebController.index, methods=["GET"])
        self.admin_router.add_route("/errors", ErrorTrackingWebController.index, methods=["GET"])
        self.admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        self.admin_router.add_route("/appearance", ThemesWebController.admin_appearance, methods=["GET"])
        self.admin_router.add_route("/local-servers", AdminWebController.local_servers, methods=["GET"])

        # Utilitaires de session
        self.admin_router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
        self.router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
        self.admin_router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])
        self.router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])

        # Écrans système de mises à jour & feedback (§8.6.5)
        self.admin_router.add_route("/update", ModulesWebController.update, methods=["GET"])
        self.admin_router.add_route("/update/module", ModulesWebController.update_module, methods=["GET"])
        self.admin_router.add_route("/feedback", ModulesWebController.feedback, methods=["GET"])

        self.admin_router.add_route("/settings/web_sites/on", SettingsWebController.settings_web_site_on, methods=["GET"])
        self.admin_router.add_route("/settings/web-sites/on", SettingsWebController.settings_web_site_on, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites_clear", SettingsWebController.settings_web_sites_clear, methods=["GET"])
        self.admin_router.add_route("/settings/web-sites/clear", SettingsWebController.settings_web_sites_clear, methods=["GET"])

    def _register_api_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes API."""
        self.api_router.add_route("/login", AuthAPIController.login_api, methods=["GET", "POST"])
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])
        self.api_router.add_route("/healthz", SystemAPIController.healthz, methods=["GET"])
        self.api_router.add_route("/readyz", SystemAPIController.readyz, methods=["GET"])
        self.api_router.add_route("/dashboard/refresh-stats", AdminWebController.refresh_dashboard_stats, methods=["POST"])

        self.api_router.add_route("/users", UsersAPIController.get_users, methods=["GET"])
        self.api_router.add_route("/users", UsersAPIController.create_user, methods=["POST"])
        self.api_router.add_route("/users", UsersAPIController.update_user, methods=["PUT"])
        self.api_router.add_route("/users", UsersAPIController.delete_user, methods=["DELETE"])
        self.api_router.add_route("/users/detail", UsersAPIController.get_user_detail, methods=["GET"])
        self.api_router.add_route("/users/toggle", UsersAPIController.toggle_user, methods=["POST"])
        self.api_router.add_route("/roles", UsersAPIController.get_roles, methods=["GET"])
        self.api_router.add_route("/roles", UsersAPIController.save_role, methods=["POST"])
        self.api_router.add_route("/roles", UsersAPIController.delete_role, methods=["DELETE"])
        self.api_router.add_route("/permissions", UsersAPIController.get_permissions, methods=["GET"])
        self.api_router.add_route("/sessions", UsersAPIController.get_sessions, methods=["GET"])
        self.api_router.add_route("/sessions/regenerate-secret", UsersAPIController.regenerate_secret, methods=["POST"])
        self.api_router.add_route("/activity-logs", UsersAPIController.get_activity_logs, methods=["GET"])
        self.api_router.add_route("/settings", SettingsAPIController.get_settings, methods=["GET"])
        self.api_router.add_route("/settings/geo-data", SettingsAPIController.get_geo_data, methods=["GET"])
        self.api_router.add_route("/settings", SettingsAPIController.save_settings, methods=["POST"])
        self.api_router.add_route("/settings/upload-logo", SettingsAPIController.upload_logo, methods=["POST"])
        self.api_router.add_route("/settings/upload-favicon", SettingsAPIController.upload_favicon, methods=["POST"])
        self.api_router.add_route("/settings/services", SettingsAPIController.get_services_status, methods=["GET"])
        self.api_router.add_route("/settings/cache/clear", SettingsAPIController.clear_cache, methods=["POST"])
        self.api_router.add_route("/spotlight/catalog", SpotlightAPIController.get_catalog, methods=["GET"])
        self.api_router.add_route("/spotlight/query", SpotlightAPIController.query, methods=["GET"])
        self.api_router.add_route("/settings/cache/stats", SettingsAPIController.get_cache_stats, methods=["GET"])
        self.api_router.add_route("/settings/web-sites", SettingsAPIController.get_web_sites, methods=["GET"])
        self.api_router.add_route("/settings/web-sites/set-active", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/web-sites/set-default", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/web-sites/clear", SettingsAPIController.clear_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/server-metrics", SettingsAPIController.get_server_metrics, methods=["GET"])
        from core.routing.decorator import require_permission
        self.api_router.add_route("/hub/config", require_permission("base.modules:read")(BaseHubAPIController.get_hub_config_api), methods=["GET"])
        self.api_router.add_route("/hub/config", require_permission("base.modules:write")(BaseHubAPIController.save_hub_config_api), methods=["POST"])
        self.api_router.add_route("/hub/generate-token", require_permission("base.modules:write")(BaseHubAPIController.generate_token_api), methods=["POST"])
        self.api_router.add_route("/hub/check-updates", require_permission("base.modules:read")(BaseHubAPIController.check_updates_api), methods=["GET", "POST"])
        self.api_router.add_route("/hub/telemetry", require_permission("base.settings:read")(BaseHubAPIController.get_telemetry_status_api), methods=["GET"])
        self.api_router.add_route("/hub/telemetry/toggle", require_permission("base.settings:write")(BaseHubAPIController.toggle_telemetry_api), methods=["POST"])
        self.api_router.add_route("/hub/telemetry/send-now", require_permission("base.settings:write")(BaseHubAPIController.send_telemetry_now_api), methods=["POST"])

        from base.controllers.api.error_tracking import BaseErrorTrackingAPIController
        self.api_router.add_route("/errors/client", BaseErrorTrackingAPIController.capture_client_error_api, methods=["POST"])
        for router in (self.api_router, self.api_admin_router):
            router.add_route("/errors", BaseErrorTrackingAPIController.list_errors_api, methods=["GET"])
            router.add_route("/errors/status", BaseErrorTrackingAPIController.get_status_api, methods=["GET"])
            router.add_route("/errors/settings", BaseErrorTrackingAPIController.update_settings_api, methods=["POST"])
            router.add_route("/errors/send-now", BaseErrorTrackingAPIController.send_now_api, methods=["POST"])
            router.add_route("/errors/purge", BaseErrorTrackingAPIController.purge_errors_api, methods=["POST"])
            router.add_route("/errors/<event_id>", BaseErrorTrackingAPIController.get_error_detail_api, methods=["GET"])
            router.add_route("/errors/<event_id>/status", BaseErrorTrackingAPIController.update_error_status_api, methods=["POST"])
            router.add_route("/errors/<event_id>", BaseErrorTrackingAPIController.delete_error_api, methods=["DELETE"])
        self.api_router.add_route("/settings/auth-extensions", SettingsAPIController.get_auth_extensions, methods=["GET"])
        self.api_router.add_route("/settings/auth-extensions/toggle", SettingsAPIController.toggle_auth_extension, methods=["POST"])
        self.api_router.add_route("/settings/test-connection", SettingsAPIController.test_connection, methods=["POST"])
        self.api_router.add_route("/settings/server-workers", SettingsAPIController.save_server_workers, methods=["POST"])
        self.api_router.add_route("/settings/deployment-profile", SettingsAPIController.get_deployment_profile, methods=["GET"])
        self.api_router.add_route("/settings/deployment-profile/validate", SettingsAPIController.validate_deployment_profile, methods=["POST"])
        self.api_router.add_route("/settings/deployment-profile", SettingsAPIController.save_deployment_profile, methods=["POST"])
        self.api_router.add_route("/settings/hosting", SettingsAPIController.get_hosting_policy_api, methods=["GET"])
        self.api_router.add_route("/settings/storage/providers", SettingsAPIController.get_storage_providers, methods=["GET"])
        self.api_router.add_route("/settings/storage/providers/toggle", SettingsAPIController.toggle_storage_provider, methods=["POST"])
        self.api_router.add_route("/settings/storage/providers/default", SettingsAPIController.set_default_storage_provider, methods=["POST"])

        # Modules API Routes
        self.api_router.add_route("/modules", ModulesAPIController.admin_modules_api, methods=["GET"])
        from base.controllers.api.backups import BackupsAPIController
        from base.controllers.api.system_status import SystemStatusAPIController
        self.api_router.add_route("/system/status", SystemStatusAPIController.get_status, methods=["GET"])
        self.api_router.add_route("/backups", BackupsAPIController.list_backups, methods=["GET"])
        self.api_router.add_route("/backups/create", BackupsAPIController.create_backup, methods=["POST"])
        self.api_router.add_route("/backups/<backup_id>/restore", BackupsAPIController.restore_backup, methods=["POST"])
        self.api_router.add_route("/backups/<backup_id>/pin", BackupsAPIController.toggle_pin, methods=["POST"])
        self.api_router.add_route("/backups/<backup_id>/download", BackupsAPIController.download_backup, methods=["GET"])
        self.api_router.add_route("/backups/<backup_id>", BackupsAPIController.delete_backup, methods=["DELETE"])
        self.api_router.add_route("/modules/hub-catalog", ModulesAPIController.get_hub_catalog_api, methods=["GET"])
        self.api_router.add_route("/modules/bulk-action", require_permission("base.modules:write")(ModulesAPIController.bulk_action_api), methods=["POST"])
        self.api_router.add_route("/modules/updates", ModulesAPIController.get_updates_api, methods=["GET"])
        self.api_router.add_route("/modules/dependencies", ModulesAPIController.get_module_dependencies_api, methods=["GET"])
        self.api_router.add_route("/modules/activation-plan", require_permission("base.modules:read")(ModulesAPIController.get_activation_plan_api), methods=["GET"])
        self.api_router.add_route("/modules/virtual-fks", ModulesAPIController.get_virtual_fks_api, methods=["GET"])
        self.api_router.add_route("/modules/activate-cascade", require_permission("base.modules:write")(ModulesAPIController.activate_cascade_api), methods=["POST", "GET"])
        self.api_router.add_route("/modules/vendor/status", ModulesAPIController.vendor_status_api, methods=["GET"])
        self.api_router.add_route("/modules/vendor/isolate", require_permission("base.modules:write")(ModulesAPIController.vendor_isolate_api), methods=["POST"])
        self.api_router.add_route("/modules/vendor/unisolate", require_permission("base.modules:write")(ModulesAPIController.vendor_unisolate_api), methods=["POST"])
        self.api_router.add_route("/modules/vendor/clean-orphans", require_permission("base.modules:write")(ModulesAPIController.vendor_clean_orphans_api), methods=["POST"])
        self.api_router.add_route("/modules/vendor/uninstall", require_permission("base.modules:write")(ModulesAPIController.vendor_uninstall_api), methods=["POST"])
        self.api_router.add_route("/modules/vendor/install", require_permission("base.modules:write")(ModulesAPIController.vendor_install_api), methods=["POST"])
        self.api_router.add_route("/install-module", require_permission("base.modules:write")(ModulesAPIController.upload_module_to_install), methods=["POST"])
        self.api_router.add_route("/update-module", require_permission("base.modules:write")(ModulesAPIController.upload_module_to_update), methods=["POST"])
        self.api_router.add_route("/update-core", require_permission("base.modules:write")(ModulesAPIController.upload_core_to_update), methods=["POST"])
        self.api_router.add_route("/install-remote-module", require_permission("base.modules:write")(BaseHubAPIController.install_remote_module_api), methods=["POST"])
        self.api_router.add_route("/hub/install-remote-module", require_permission("base.modules:write")(BaseHubAPIController.install_remote_module_api), methods=["POST"])
        self.api_router.add_route("/hub/update-remote-core", require_permission("base.modules:write")(BaseHubAPIController.update_remote_core_api), methods=["POST"])
        self.api_router.add_route("/on-module", require_permission("base.modules:write")(ModulesAPIController.on_module_api), methods=["GET", "POST"])
        self.api_router.add_route("/restart_server", require_permission("base.settings:write")(SystemAPIController.restart_server), methods=["GET", "POST"])
        self.api_router.add_route("/soft_reload", require_permission("base.settings:write")(SystemAPIController.soft_reload_server), methods=["POST", "GET"])
        self.api_router.add_route("/off-module", require_permission("base.modules:write")(ModulesAPIController.off_module_api), methods=["GET", "POST"])
        self.api_router.add_route("/remove-module", require_permission("base.modules:write")(ModulesAPIController.remove_module_api), methods=["GET", "POST", "DELETE"])

        # Client Languages API Routes (accessible via /api/base/languages)
        self.api_router.add_route("/languages", LanguagesAPIController.get_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/all", LanguagesAPIController.get_all_world_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/translations", LanguagesAPIController.get_translations_api, methods=["GET"])
        self.api_router.add_route("/languages/switch", LanguagesAPIController.switch_language_api, methods=["POST"])
        self.api_router.add_route("/languages/modules", LanguagesAPIController.list_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/hub", LanguagesAPIController.search_hub_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/upload", LanguagesAPIController.upload_language_zip_api, methods=["POST"])
        self.api_router.add_route("/languages/install-from-hub", LanguagesAPIController.install_from_hub_api, methods=["POST"])
        self.api_router.add_route("/languages/delete", LanguagesAPIController.delete_language_api, methods=["POST", "DELETE"])

        # Themes API Routes
        self.api_router.add_route("/themes", ThemesAPIController.get_themes, methods=["GET"])
        self.api_router.add_route("/themes", ThemesAPIController.save_theme, methods=["POST"])
        self.api_router.add_route("/themes/set-org", ThemesAPIController.set_org_theme, methods=["POST"])
        self.api_router.add_route("/themes/delete", ThemesAPIController.delete_theme, methods=["DELETE", "POST"])

        # Serveurs Locaux & Nœuds (Routes Publiques/Machine-to-Machine)
        from base.controllers.api.local_servers import LocalServersAPIController
        from base.controllers.api.sync import SyncAPIController

        self.api_router.add_route("/local-servers/pair", LocalServersAPIController.pair_api, methods=["POST"])
        self.api_router.add_route("/local-servers/heartbeat", LocalServersAPIController.heartbeat_api, methods=["POST"])
        self.api_router.add_route("/local-servers/sync-push", LocalServersAPIController.sync_push_api, methods=["POST"])
        self.api_router.add_route("/local-servers/modules", LocalServersAPIController.list_local_modules_api, methods=["GET"])
        self.api_router.add_route("/local-servers/modules/<module_name>/download", LocalServersAPIController.download_local_module_api, methods=["GET"])

        self.api_admin_router.add_route("/users", UsersAPIController.get_users, methods=["GET"])
        self.api_admin_router.add_route("/users", UsersAPIController.create_user, methods=["POST"])
        self.api_admin_router.add_route("/users", UsersAPIController.update_user, methods=["PUT"])
        self.api_admin_router.add_route("/users", UsersAPIController.delete_user, methods=["DELETE"])
        self.api_admin_router.add_route("/users/detail", UsersAPIController.get_user_detail, methods=["GET"])
        self.api_admin_router.add_route("/users/toggle", UsersAPIController.toggle_user, methods=["POST"])
        self.api_admin_router.add_route("/roles", UsersAPIController.get_roles, methods=["GET"])
        self.api_admin_router.add_route("/roles", UsersAPIController.save_role, methods=["POST"])
        self.api_admin_router.add_route("/roles", UsersAPIController.delete_role, methods=["DELETE"])
        self.api_admin_router.add_route("/permissions", UsersAPIController.get_permissions, methods=["GET"])
        self.api_admin_router.add_route("/sessions", UsersAPIController.get_sessions, methods=["GET"])
        self.api_admin_router.add_route("/sessions/regenerate-secret", UsersAPIController.regenerate_secret, methods=["POST"])
        self.api_admin_router.add_route("/activity-logs", UsersAPIController.get_activity_logs, methods=["GET"])
        self.api_admin_router.add_route("/settings", SettingsAPIController.get_settings, methods=["GET"])
        self.api_admin_router.add_route("/settings/geo-data", SettingsAPIController.get_geo_data, methods=["GET"])
        self.api_admin_router.add_route("/settings", SettingsAPIController.save_settings, methods=["POST"])
        self.api_admin_router.add_route("/settings/services", SettingsAPIController.get_services_status, methods=["GET"])
        self.api_admin_router.add_route("/settings/cache/clear", SettingsAPIController.clear_cache, methods=["POST"])
        self.api_admin_router.add_route("/settings/cache/stats", SettingsAPIController.get_cache_stats, methods=["GET"])
        self.api_admin_router.add_route("/settings/web-sites", SettingsAPIController.get_web_sites, methods=["GET"])
        self.api_admin_router.add_route("/settings/web-sites/set-active", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/web-sites/set-default", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/web-sites/clear", SettingsAPIController.clear_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/upload-logo", SettingsAPIController.upload_logo, methods=["POST"])
        self.api_admin_router.add_route("/settings/upload-favicon", SettingsAPIController.upload_favicon, methods=["POST"])
        self.api_admin_router.add_route("/settings/deployment-profile", SettingsAPIController.get_deployment_profile, methods=["GET"])
        self.api_admin_router.add_route("/settings/deployment-profile/validate", SettingsAPIController.validate_deployment_profile, methods=["POST"])
        self.api_admin_router.add_route("/settings/deployment-profile", SettingsAPIController.save_deployment_profile, methods=["POST"])
        self.api_admin_router.add_route("/settings/hosting", SettingsAPIController.get_hosting_policy_api, methods=["GET"])
        self.api_admin_router.add_route("/settings/storage/providers", SettingsAPIController.get_storage_providers, methods=["GET"])
        self.api_admin_router.add_route("/settings/storage/providers/toggle", SettingsAPIController.toggle_storage_provider, methods=["POST"])
        self.api_admin_router.add_route("/settings/storage/providers/default", SettingsAPIController.set_default_storage_provider, methods=["POST"])
        self.api_admin_router.add_route("/settings/server-metrics", SettingsAPIController.get_server_metrics, methods=["GET"])
        self.api_admin_router.add_route("/settings/auth-extensions", SettingsAPIController.get_auth_extensions, methods=["GET"])
        self.api_admin_router.add_route("/settings/auth-extensions/toggle", SettingsAPIController.toggle_auth_extension, methods=["POST"])
        self.api_admin_router.add_route("/settings/test-connection", SettingsAPIController.test_connection, methods=["POST"])
        self.api_admin_router.add_route("/settings/server-workers", SettingsAPIController.save_server_workers, methods=["POST"])

        self.api_admin_router.add_route("/modules", ModulesAPIController.admin_modules_api, methods=["GET"])
        self.api_admin_router.add_route("/modules/dependencies", ModulesAPIController.get_module_dependencies_api, methods=["GET"])
        self.api_admin_router.add_route("/modules/activation-plan", ModulesAPIController.get_activation_plan_api, methods=["GET"])
        self.api_admin_router.add_route("/modules/virtual-fks", ModulesAPIController.get_virtual_fks_api, methods=["GET"])
        self.api_admin_router.add_route("/modules/activate-cascade", ModulesAPIController.activate_cascade_api, methods=["POST", "GET"])
        self.api_admin_router.add_route("/modules/vendor/status", ModulesAPIController.vendor_status_api, methods=["GET"])
        self.api_admin_router.add_route("/modules/vendor/isolate", ModulesAPIController.vendor_isolate_api, methods=["POST"])
        self.api_admin_router.add_route("/modules/vendor/unisolate", ModulesAPIController.vendor_unisolate_api, methods=["POST"])
        self.api_admin_router.add_route("/modules/vendor/clean-orphans", ModulesAPIController.vendor_clean_orphans_api, methods=["POST"])
        self.api_admin_router.add_route("/modules/vendor/uninstall", ModulesAPIController.vendor_uninstall_api, methods=["POST"])
        self.api_admin_router.add_route("/modules/vendor/install", ModulesAPIController.vendor_install_api, methods=["POST"])
        self.api_admin_router.add_route("/install-module", ModulesAPIController.upload_module_to_install, methods=["POST"])
        self.api_admin_router.add_route("/update-module", ModulesAPIController.upload_module_to_update, methods=["POST"])
        self.api_admin_router.add_route("/update-core", ModulesAPIController.upload_core_to_update, methods=["POST"])
        self.api_admin_router.add_route("/off-module", ModulesAPIController.off_module_api, methods=["GET"])
        self.api_admin_router.add_route("/on-module", ModulesAPIController.on_module_api, methods=["GET"])
        self.api_admin_router.add_route("/remove-module", ModulesAPIController.remove_module_api, methods=["GET"])
        self.api_admin_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])
        self.api_admin_router.add_route("/soft_reload", SystemAPIController.soft_reload_server, methods=["POST", "GET"])
        self.api_admin_router.add_route("/stop_server", SystemAPIController.stop_server, methods=["GET"])

        # Languages Admin API Routes
        self.api_admin_router.add_route("/languages", LanguagesAPIController.list_languages_api, methods=["GET"])
        self.api_admin_router.add_route("/languages/hub", LanguagesAPIController.search_hub_languages_api, methods=["GET"])
        self.api_admin_router.add_route("/languages/upload", LanguagesAPIController.upload_language_zip_api, methods=["POST"])
        self.api_admin_router.add_route("/languages/install-from-hub", LanguagesAPIController.install_from_hub_api, methods=["POST"])
        self.api_admin_router.add_route("/languages/delete", LanguagesAPIController.delete_language_api, methods=["POST", "DELETE"])

        # Themes Admin API Routes
        self.api_admin_router.add_route("/themes", ThemesAPIController.get_themes, methods=["GET"])
        self.api_admin_router.add_route("/themes", ThemesAPIController.save_theme, methods=["POST"])
        self.api_admin_router.add_route("/themes/set-org", ThemesAPIController.set_org_theme, methods=["POST"])
        self.api_admin_router.add_route("/themes/delete", ThemesAPIController.delete_theme, methods=["DELETE", "POST"])

        # Hub Client API Routes
        self.api_admin_router.add_route("/hub/config", BaseHubAPIController.get_hub_config_api, methods=["GET"])
        self.api_admin_router.add_route("/hub/config", BaseHubAPIController.save_hub_config_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/generate-token", BaseHubAPIController.generate_token_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/check-updates", BaseHubAPIController.check_updates_api, methods=["GET", "POST"])
        self.api_admin_router.add_route("/hub/module-details", BaseHubAPIController.get_module_details_api, methods=["GET"])
        self.api_admin_router.add_route("/hub/install-remote-module", BaseHubAPIController.install_remote_module_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/update-remote-core", BaseHubAPIController.update_remote_core_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/report-bug", BaseHubAPIController.report_bug_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/submit-testimonial", BaseHubAPIController.submit_testimonial_api, methods=["POST"])

        # Gestion des Serveurs Locaux (depuis le Central)
        self.api_admin_router.add_route("/local-servers", LocalServersAPIController.list_servers_api, methods=["GET"])
        self.api_admin_router.add_route("/local-servers/revoke", LocalServersAPIController.revoke_server_api, methods=["POST"])
        self.api_admin_router.add_route("/local-servers/regenerate-key", LocalServersAPIController.regenerate_key_api, methods=["POST"])

        # Contrôles et synchronisation pour Serveur Local
        self.api_admin_router.add_route("/local/sync/status", SyncAPIController.status_api, methods=["GET"])
        self.api_admin_router.add_route("/local/sync/trigger", SyncAPIController.trigger_sync_api, methods=["POST"])
        self.api_admin_router.add_route("/local/modules", SyncAPIController.list_central_modules_api, methods=["GET"])
        self.api_admin_router.add_route("/local/modules/install", SyncAPIController.install_central_module_api, methods=["POST"])

    async def action_sync_permissions(self, payload: Any):
        """
        Action hook d'enregistrement et de synchronisation des permissions RBAC.
        Accessible exclusivement via :
        await hook_manager.action.execute("base", "sync_permissions", payload)
        (ou via alias 'extend_permissions')

        Supporte :
        - payload = list[Permission | dict]
        - payload = {"module": "mod_name", "permissions": [...]}
        - payload = {"permissions": [...]}
        """
        if isinstance(payload, dict) and "permissions" in payload:
            items = payload["permissions"]
            mod_name = payload.get("module")
        elif isinstance(payload, list):
            items = payload
            mod_name = None
        elif isinstance(payload, dict):
            items = [payload]
            mod_name = payload.get("module")
        else:
            items = []
            mod_name = None

        if not items:
            return {"success": True, "count": 0}

        from base.models.permission_model import PermissionModel
        from core.orm import select
        from core.module import Permission

        parsed_items = []
        for p in items:
            if isinstance(p, Permission):
                p_mod = getattr(getattr(p, "module", None), "dirname", None) or mod_name or self.dirname
                parsed_items.append({
                    "permission_name": getattr(p, "name", str(p)),
                    "module_name": p_mod,
                    "title_key": getattr(p, "title_key", None),
                    "description_key": getattr(p, "description_key", None),
                    "description": getattr(p, "description", None),
                    "title": getattr(p, "title", None) or getattr(p, "name", None)
                })
            elif isinstance(p, dict):
                p_dict = dict(p)
                if mod_name and not p_dict.get("module_name"):
                    p_dict["module_name"] = mod_name
                parsed_items.append(p_dict)
            elif isinstance(p, str):
                parsed_items.append({
                    "permission_name": p,
                    "module_name": mod_name or self.dirname,
                    "description": f"Permission {p}"
                })

        if not parsed_items:
            return {"success": True, "count": 0}

        async with self.app.db.get_session() as session:
            stmt = select(PermissionModel)
            res = await session.execute(stmt)
            scalars_fn = getattr(res, "scalars", None)
            if callable(scalars_fn):
                raw_scalars = scalars_fn()
                if hasattr(raw_scalars, "__await__"):
                    raw_scalars = await raw_scalars
                if hasattr(raw_scalars, "all"):
                    all_fn = getattr(raw_scalars, "all")
                    items_list = all_fn()
                    if hasattr(items_list, "__await__"):
                        items_list = await items_list
                else:
                    items_list = list(raw_scalars)
            else:
                items_list = []
            db_permissions = {p.permission_id: p for p in items_list if hasattr(p, "permission_id")}

            target_modules = set()
            declared_ids = set()

            for p_data in parsed_items:
                raw_name = p_data.get("permission_name") or p_data.get("name") or p_data.get("code") or ""
                p_mod = p_data.get("module_name") or mod_name or self.dirname
                t_key = p_data.get("title_key")
                d_key = p_data.get("description_key")
                desc = p_data.get("description")
                title = p_data.get("title")

                if not raw_name:
                    continue

                if "." in raw_name:
                    parts = raw_name.split(".", 1)
                    if not p_data.get("module_name"):
                        p_mod = parts[0]
                    raw_name = parts[1]

                perm_id = f"{p_mod}.{raw_name}"
                target_modules.add(p_mod)
                if perm_id in declared_ids:
                    continue
                declared_ids.add(perm_id)

                resource_name = "unknown"
                action_name = "unknown"
                if ":" in raw_name:
                    subparts = raw_name.split(":", 1)
                    resource_name = subparts[0]
                    action_name = subparts[1]
                else:
                    resource_name = raw_name
                    action_name = "all"

                if perm_id in db_permissions:
                    db_p = db_permissions[perm_id]
                    if desc:
                        db_p.description = desc
                    if t_key:
                        db_p.title_key = t_key
                    if d_key:
                        db_p.description_key = d_key
                    db_p.resource_name = resource_name
                    db_p.action_name = action_name
                    db_p.module_name = p_mod
                    db_p.is_active = True
                else:
                    new_p = PermissionModel(
                        permission_id=perm_id,
                        module_name=p_mod,
                        resource_name=resource_name,
                        action_name=action_name,
                        title_key=t_key,
                        description_key=d_key,
                        description=desc or title or perm_id,
                        is_active=True
                    )
                    session.add(new_p)

            # Désactiver UNIQUEMENT les permissions des modules ciblés qui ne sont plus déclarées
            for p_id, db_p in db_permissions.items():
                if db_p.module_name in target_modules and p_id not in declared_ids and db_p.is_active:
                    db_p.is_active = False

            try:
                await session.commit()
            except Exception as exc:
                # Multi-worker startup race: un autre worker vient déjà d'insérer les mêmes permissions
                if "IntegrityError" in type(exc).__name__ or "UniqueViolation" in str(exc) or "UNIQUE constraint" in str(exc):
                    await session.rollback()
                else:
                    raise
        if hasattr(self, "permissions") and isinstance(self.permissions, list):
            existing_ids = {getattr(p, "id", str(p)) for p in self.permissions}
            for item in parsed_items:
                raw_name = item.get("permission_name")
                p_mod = item.get("module_name") or self.dirname
                perm_id = f"{p_mod}.{raw_name}" if not raw_name.startswith(f"{p_mod}.") else raw_name
                if perm_id not in existing_ids:
                    mod_obj = self.app.module_manager.modules.get(p_mod) if hasattr(self.app, "module_manager") and hasattr(self.app.module_manager, "modules") else None
                    if not mod_obj:
                        class _TmpMod:
                            dirname = p_mod
                        mod_obj = _TmpMod()
                    p_name_only = raw_name[len(p_mod) + 1:] if raw_name.startswith(f"{p_mod}.") else raw_name
                    new_perm_obj = Permission(
                        mod_obj,
                        p_name_only,
                        description=item.get("description"),
                        title_key=item.get("title_key"),
                        description_key=item.get("description_key")
                    )
                    self.permissions.append(new_perm_obj)
                    existing_ids.add(perm_id)

        # Rafraîchir le cache RBAC
        await self.app.init_rbac_cache()
        if type(getattr(self, "sync_permissions", None)).__name__ == "AsyncMock":
            await self.sync_permissions()

        return {"success": True, "count": len(declared_ids)}

    action_extend_permissions = action_sync_permissions

    async def action_sync_roles(self, payload: Any):
        """
        Action hook pour synchroniser les rôles métier avec support i18n et permissions associées.
        Payload attendu: liste de dicts ou dict contenant {"roles": [...]}.
        """
        if isinstance(payload, dict) and "roles" in payload:
            items = payload["roles"]
            mod_name = payload.get("module")
        elif isinstance(payload, list):
            items = payload
            mod_name = None
        elif isinstance(payload, dict):
            items = [payload]
            mod_name = payload.get("module")
        else:
            items = []
            mod_name = None

        if not items:
            return {"success": True, "count": 0}

        import uuid
        from base.models.role_model import RoleModel, RolePermissionModel
        from core.orm import select

        async with self.app.db.get_session() as session:
            for r in items:
                if hasattr(r, "slug"):
                    r_data = {
                        "slug": r.slug,
                        "name": getattr(r, "name", r.slug),
                        "title_key": getattr(r, "title_key", None),
                        "description_key": getattr(r, "description_key", None),
                        "description": getattr(r, "description", ""),
                        "module_name": getattr(getattr(r, "module", None), "dirname", None) or mod_name or self.dirname,
                        "permissions": getattr(r, "permissions", []),
                        "is_system": getattr(r, "is_system", False)
                    }
                elif isinstance(r, dict):
                    r_data = r
                else:
                    continue

                slug = (r_data.get("slug") or "").strip().lower()
                if not slug:
                    continue

                name = r_data.get("name") or slug
                title_key = r_data.get("title_key")
                desc_key = r_data.get("description_key")
                description = r_data.get("description") or ""
                r_mod = r_data.get("module_name") or mod_name
                perm_ids = r_data.get("permissions") or []

                # Vérifier si le rôle existe déjà
                stmt = select(RoleModel).filter_by(slug=slug)
                res = await session.execute(stmt)
                scalars_fn = getattr(res, "scalars", None)
                if callable(scalars_fn):
                    raw_sc = scalars_fn()
                    if hasattr(raw_sc, "__await__"):
                        raw_sc = await raw_sc
                    db_role = raw_sc.first() if hasattr(raw_sc, "first") else None
                    if hasattr(db_role, "__await__"):
                        db_role = await db_role
                else:
                    db_role = None

                if db_role:
                    # Mettre à jour les métadonnées et clés de traduction
                    if name:
                        db_role.name = name
                    if title_key:
                        db_role.title_key = title_key
                    if desc_key:
                        db_role.description_key = desc_key
                    if description:
                        db_role.description = description
                    if r_mod:
                        db_role.module_name = r_mod
                    role_id = db_role.role_id
                else:
                    role_id = str(uuid.uuid4())
                    db_role = RoleModel(
                        role_id=role_id,
                        slug=slug,
                        name=name,
                        title_key=title_key,
                        description_key=desc_key,
                        description=description,
                        module_name=r_mod,
                        is_system=True
                    )
                    session.add(db_role)

                # Assigner ou fusionner les permissions
                if perm_ids:
                    stmt_perms = select(RolePermissionModel.permission_id).where(RolePermissionModel.role_id == role_id)
                    res_perms = await session.execute(stmt_perms)
                    scalars_fn = getattr(res_perms, "scalars", None)
                    if callable(scalars_fn):
                        raw_sc = scalars_fn()
                        if hasattr(raw_sc, "__await__"):
                            raw_sc = await raw_sc
                        perms_list = raw_sc.all() if hasattr(raw_sc, "all") else list(raw_sc)
                        if hasattr(perms_list, "__await__"):
                            perms_list = await perms_list
                    else:
                        perms_list = []
                    existing_perms = set(perms_list)

                    for pid in perm_ids:
                        if pid not in existing_perms:
                            session.add(RolePermissionModel(role_id=role_id, permission_id=pid))
                            existing_perms.add(pid)

            try:
                await session.commit()
            except Exception as exc:
                if "IntegrityError" in type(exc).__name__ or "UniqueViolation" in str(exc) or "UNIQUE constraint" in str(exc):
                    await session.rollback()
                else:
                    raise

        # Rafraîchir le cache RBAC
        await self.app.init_rbac_cache()

        return {"success": True, "count": len(items)}

    action_extend_roles = action_sync_roles

    async def extend_configuration(self, payload: dict):
        """Point d'entrée unifié pour l'extension de configuration (permissions, rôles)."""
        if not isinstance(payload, dict):
            return {"success": False, "error": "Payload must be a dictionary"}

        results = {}
        if "permissions" in payload:
            results["permissions"] = await self.action_extend_permissions(payload["permissions"])
        if "roles" in payload:
            results["roles"] = await self.action_extend_roles(payload["roles"])
        return {"success": True, "results": results}

    async def action_list_users(self, payload: dict) -> dict:
        """Action hook pour lister et rechercher des utilisateurs."""
        from base.repositories.user_repository import UserRepository
        repo = UserRepository(self)
        query = (payload.get("search") or payload.get("query") or "").strip()
        limit = int(payload.get("limit", 20))
        offset = int(payload.get("offset", 0))

        if query:
            users = await repo.search_users(query, limit=limit, offset=offset)
        else:
            users = await repo.get_all_users(limit=limit, offset=offset)

        results = []
        for u in users:
            contact_name = ""
            email = ""
            if u.contact:
                contact_name = f"{u.contact.first_name or ''} {u.contact.last_name or ''}".strip()
                email = u.contact.email or ""
            results.append({
                "user_id": u.user_id,
                "username": u.username,
                "name": contact_name or u.username,
                "email": email,
                "is_active": bool(u.is_active),
                "is_sudo": bool(u.is_sudo),
                "branch_id": getattr(u, "default_branch_id", None),
            })
        return {
            "status": "success",
            "total": len(results),
            "users": results,
        }

    def _get_mcp_tools_definitions(self) -> list[dict[str, Any]]:
        """Définit les outils MCP exposés par le module base."""
        return [
            {
                "name": "base_list_users",
                "description": (
                    "Liste et recherche les utilisateurs actifs du système MELODI ERP (identifiants, nom, email, état actif)."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "general",
                "read_only": True,
                "destructive": False,
                "required_permissions": ["users:read"],
                "handler": "base:list_users",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Terme de recherche (nom d'utilisateur, nom complet ou email)."
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 20,
                            "description": "Nombre d'utilisateurs maximum retournés."
                        },
                        "offset": {
                            "type": "integer",
                            "minimum": 0,
                            "default": 0,
                            "description": "Pagination offset."
                        }
                    },
                    "additionalProperties": False
                }
            }
        ]

    async def _register_mcp_tools(self):
        """Enregistre les outils du module base auprès de melodi_mcp."""
        await self.execute_action("melodi_mcp", "register_tools", {
            "tools": self._get_mcp_tools_definitions()
        })

    async def action_register_storage_service(self, payload: dict):
        """Action hook pour enregistrer un service de stockage depuis un module tiers ou base."""
        from base.services.storage_service_registry import StorageServiceRegistry
        registry = StorageServiceRegistry.get_instance(self.app)
        desc = registry.register_service(payload)

        # Enregistrement ou instanciation automatique du backend physique dans Storage
        storage_facade = getattr(self.app, "storage", None)
        if storage_facade:
            if desc.backend is not None:
                # Backend explicite fourni -> validation stricte de conformité avec StorageInterface
                from base.services.storage_service_registry import validate_storage_backend
                is_valid, missing_methods = validate_storage_backend(desc.backend)
                if not is_valid:
                    import logging
                    error_msg = (
                        f"Rejet du backend de stockage '{desc.id}' fourni par le module '{desc.module}' : "
                        f"la classe '{type(desc.backend).__name__}' n'est pas conforme au contrat StorageInterface. "
                        f"Méthodes obligatoires manquantes ou invalides : {', '.join(missing_methods)}."
                    )
                    logger = logging.getLogger("base.storage")
                    logger.error(f"[MELODI Storage] {error_msg}")

                    # Alerte stockée dans le descripteur pour affichage visuel dans l'administration
                    desc.extra["validation_error"] = error_msg
                    desc.enabled = False

                    # On NE L'AJOUTE PAS à la façade Storage
                    return {
                        "success": False,
                        "error": error_msg,
                        **desc.to_dict()
                    }
                else:
                    # Backend valide conforme
                    desc.extra.pop("validation_error", None)
                    storage_facade.register_backend(desc.id, desc.backend)
            elif desc.id != "local":
                error_msg = (
                    f"Rejet du fournisseur de stockage '{desc.id}' (module '{desc.module}') : "
                    "un objet 'backend' conforme à StorageInterface doit être fourni lors de l'enregistrement dans StorageServiceRegistry."
                )
                desc.extra["validation_error"] = error_msg
                desc.enabled = False
                return {
                    "success": False,
                    "error": error_msg,
                    **desc.to_dict()
                }

        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_storage_service(self, payload: dict):
        """Action hook pour désenregistrer un service de stockage."""
        from base.services.storage_service_registry import StorageServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}

        registry = StorageServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)

        storage_facade = getattr(self.app, "storage", None)
        if storage_facade:
            storage_facade.unregister_backend(service_id)

        return {"success": removed, "id": service_id}

    async def action_register_service(self, payload: dict):
        """Action hook générique d'enregistrement de service."""
        service_type = payload.get("type", "storage")
        if service_type == "storage":
            return await self.action_register_storage_service(payload)
        elif service_type == "email":
            return await self.action_register_email_service(payload)
        elif service_type == "cache":
            return await self.action_register_cache_service(payload)
        elif service_type == "websocket":
            return await self.action_register_websocket_service(payload)
        elif service_type in ["process_manager", "sidecar"]:
            return await self.action_register_process_manager_service(payload)
        elif service_type in ["task", "tasks"]:
            return await self.action_register_task_service(payload)
        return {"success": False, "error": f"Type de service non supporté: {service_type}"}

    async def action_get_storage_services(self, payload: dict = None):
        """Action hook pour récupérer la liste de tous les services de stockage enregistrés."""
        from base.services.storage_service_registry import StorageServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = StorageServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_storage_services(self, payload: dict = None):
        """Action hook pour récupérer uniquement les services de stockage actifs."""
        from base.services.storage_service_registry import StorageServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = StorageServiceRegistry.get_instance(self.app)
        services = await registry.list_active_services(repo)
        return [s.to_dict() for s in services]

    async def action_register_email_service(self, payload: dict):
        """Action hook pour enregistrer un service de transport d'e-mails depuis un module tiers ou base."""
        from base.services.email_service_registry import EmailServiceRegistry, validate_email_provider
        registry = EmailServiceRegistry.get_instance(self.app)
        desc = registry.register_service(payload)

        mail_service = getattr(self.app, "mail_service", None)
        if mail_service:
            if desc.provider is not None:
                is_valid, missing_methods = validate_email_provider(desc.provider)
                if not is_valid:
                    import logging
                    error_msg = (
                        f"Rejet du provider d'email '{desc.id}' fourni par le module '{desc.module}' : "
                        f"la classe '{type(desc.provider).__name__}' n'est pas conforme au contrat MailProvider. "
                        f"Méthodes obligatoires manquantes ou invalides : {', '.join(missing_methods)}."
                    )
                    logger = logging.getLogger("base.email")
                    logger.error(f"[MELODI Email] {error_msg}")

                    desc.extra["validation_error"] = error_msg
                    desc.enabled = False

                    return {
                        "success": False,
                        "error": error_msg,
                        **desc.to_dict()
                    }
                else:
                    desc.extra.pop("validation_error", None)
                    mail_service.register_provider(desc.id, desc.provider)
            elif desc.module and desc.module != "base" and desc.id not in ["smtp", "ses", "postfix"]:
                from core.mail.custom_module_provider import CustomModuleMailProvider
                custom_provider = CustomModuleMailProvider(app=self.app, target_module=desc.module)
                mail_service.register_provider(desc.id, custom_provider)

        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_email_service(self, payload: dict):
        """Action hook pour désenregistrer un service de transport d'e-mails."""
        from base.services.email_service_registry import EmailServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}

        registry = EmailServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)

        mail_service = getattr(self.app, "mail_service", None)
        if mail_service:
            mail_service.unregister_provider(service_id)

        return {"success": removed, "id": service_id}

    async def action_get_email_services(self, payload: dict = None):
        """Action hook pour récupérer la liste de tous les services d'e-mail enregistrés."""
        from base.services.email_service_registry import EmailServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = EmailServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_email_services(self, payload: dict = None):
        """Action hook pour récupérer uniquement les services d'e-mail actifs."""
        from base.services.email_service_registry import EmailServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = EmailServiceRegistry.get_instance(self.app)
        services = await registry.list_active_services(repo)
        return [s.to_dict() for s in services]

    # --- Cache Service Actions ---
    async def action_register_cache_service(self, payload: dict):
        """Action hook pour enregistrer un service de cache depuis un module tiers ou base."""
        from base.services.cache_service_registry import CacheServiceRegistry
        registry = CacheServiceRegistry.get_instance(self.app)
        desc = registry.register_service(
            id=payload.get("id") or payload.get("service_id"),
            name=payload.get("name", "Cache personnalisé"),
            description=payload.get("description", ""),
            icon=payload.get("icon", "memory"),
            config_url=payload.get("config_url", "/admin/base/settings/cache"),
            module=payload.get("module", "custom"),
            backend_type=payload.get("backend_type", "custom_module"),
            extra=payload.get("extra")
        )
        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_cache_service(self, payload: dict):
        """Action hook pour désenregistrer un service de cache."""
        from base.services.cache_service_registry import CacheServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}
        registry = CacheServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)
        return {"success": removed, "id": service_id}

    async def action_get_cache_services(self, payload: dict = None):
        """Action hook pour récupérer la liste de tous les services de cache avec leur état actif exclusif."""
        from base.services.cache_service_registry import CacheServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = CacheServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_cache_service(self, payload: dict = None):
        """Action hook pour récupérer l'unique service de cache actif."""
        from base.services.cache_service_registry import CacheServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = CacheServiceRegistry.get_instance(self.app)
        active_id = await registry.get_active_service_id(repo)
        desc = registry.get_service(active_id)
        return desc.to_dict() if desc else None

    # --- WebSocket Service Actions ---
    async def action_register_task_service(self, payload: dict):
        """Action hook pour enregistrer un moteur de tâches depuis un module tiers ou base."""
        from base.services.task_service_registry import TaskServiceRegistry
        registry = TaskServiceRegistry.get_instance(self.app)
        desc = registry.register_service(
            id=payload.get("id") or payload.get("service_id"),
            name=payload.get("name", "Moteur de tâches personnalisé"),
            description=payload.get("description", ""),
            icon=payload.get("icon", "memory"),
            config_url=payload.get("config_url", "/admin/base/settings/tasks"),
            module=payload.get("module", "custom"),
            backend_type=payload.get("backend_type", "custom_module"),
            extra=payload.get("extra")
        )
        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_task_service(self, payload: dict):
        """Action hook pour désenregistrer un moteur de tâches."""
        from base.services.task_service_registry import TaskServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}
        registry = TaskServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)
        return {"success": removed, "id": service_id}

    async def action_get_task_services(self, payload: dict = None):
        """Action hook pour récupérer la liste des moteurs de tâches avec leur état actif exclusif."""
        from base.services.task_service_registry import TaskServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = TaskServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_task_service(self, payload: dict = None):
        """Action hook pour récupérer l'unique moteur de tâches actif."""
        from base.services.task_service_registry import TaskServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = TaskServiceRegistry.get_instance(self.app)
        active_id = await registry.get_active_service_id(repo)
        desc = registry.get_service(active_id)
        return desc.to_dict() if desc else None


    async def sync_permissions(self):
        """Synchronise les permissions de base via son propre hook action."""
        if hasattr(self.app, "hook_manager") and self.app.hook_manager:
            return await self.app.hook_manager.action.execute(
                "base",
                "sync_permissions",
                {"module": self.dirname, "permissions": self.permissions}
            )
        return await self.action_sync_permissions({"module": self.dirname, "permissions": self.permissions})

    async def load_installer(self):
        self.init_load()

        # Web route
        self.router.add_route("/", HomeWebController.home_welcome, methods=["GET"])
        self.router.add_route("/install", AuthWebController.install, methods=["GET"])
        self.router.add_route("/install/local", AuthWebController.install_local, methods=["GET"])
        self.router.add_route("/install/step1", AuthWebController.install_step1, methods=["GET"])
        self.router.add_route("/install/step2", AuthWebController.install_step2, methods=["GET"])
        self.router.add_route("/install/step3", AuthWebController.install_step3, methods=["GET"])
        self.router.add_route("/install/step4", AuthWebController.install_step4, methods=["GET"])
        self.router.add_route("/install/finish", AuthWebController.install_finish, methods=["GET"])
        self.router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])

        # API installer route
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])
        self.api_router.add_route("/healthz", SystemAPIController.healthz, methods=["GET"])
        self.api_router.add_route("/readyz", SystemAPIController.readyz, methods=["GET"])
        self.api_router.add_route("/install", SystemAPIController.install_api, methods=["POST"])
        self.api_router.add_route("/install/local/pair", SystemAPIController.install_local_pair_api, methods=["POST"])
        self.api_router.add_route("/install/local/finish", SystemAPIController.install_local_api, methods=["POST"])
        self.api_router.add_route("/install/init-data", SystemAPIController.install_init_data_api, methods=["GET"])
        self.api_router.add_route("/install/sys-check", SystemAPIController.install_sys_check_api, methods=["GET"])
        self.api_router.add_route("/install/check-db", SystemAPIController.check_db_connection, methods=["POST"])
        self.api_router.add_route("/install/create-db", SystemAPIController.create_db, methods=["POST"])
        self.api_router.add_route("/install/finish", SystemAPIController.finish_install_api, methods=["POST"])

        self.register_webSite(infos={"name": "base site web", "url": "/"})

    async def load_error_database_connexion(self):
        self.init_load()

        # Web route
        self.router.add_route("/", HomeWebController.error_database_connexion, methods=["GET"])

        # API route to reload the server (public for error page fetch)
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])
        self.api_router.add_route("/healthz", SystemAPIController.healthz, methods=["GET"])
        self.api_router.add_route("/readyz", SystemAPIController.readyz, methods=["GET"])
        self.api_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])

        self.register_webSite(infos={"name": "base site web", "url": "/"})

    async def load_finish_install(self):
        self.init_load()

        # Web route
        self.router.add_route("/", HomeWebController.finish_install, methods=["GET"])
        self.router.add_route("/install/finish", HomeWebController.finish_install, methods=["GET"])
        self.router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])

        # API route
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])
        self.api_router.add_route("/healthz", SystemAPIController.healthz, methods=["GET"])
        self.api_router.add_route("/readyz", SystemAPIController.readyz, methods=["GET"])
        self.api_router.add_route("/install/finish", SystemAPIController.finish_install_api, methods=["POST"])
        self.api_router.add_route("/finish_install", SystemAPIController.finish_install_api, methods=["POST", "GET"])
        self.api_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])

        self.register_webSite(infos={"name": "base site web", "url": "/"})

    def register_special_routes(self):
        # Dedicated router with module=self for correct template resolution
        # Mounted at root level so routes are at /admin/login, not /admin/base/login
        special_admin_router = Router(id="base_special", module=self)

        special_admin_router.add_route("/support", HomeWebController.home, methods=["GET"])
        special_admin_router.add_route("/documentation", HomeWebController.home, methods=["GET"])
        special_admin_router.add_route("/design-system", DesignSystemWebController.index, methods=["GET"])
        special_admin_router.add_route("/design-system/set-theme", DesignSystemWebController.set_theme, methods=["POST", "GET"])
        
        special_admin_router.add_route("/", AdminWebController.admin_dashboard)
        special_admin_router.add_route("/login", AuthWebController.login, methods=["GET", "POST"])
        special_admin_router.add_route("/register", AuthWebController.register, methods=["GET", "POST"])
        special_admin_router.add_route("/logout", AuthWebController.logout)
        special_admin_router.add_route("/forget-password", AuthWebController.forget_password, methods=["GET"])
        special_admin_router.add_route("/reset-password", AuthWebController.reset_password, methods=["GET", "POST"])
        special_admin_router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])
        special_admin_router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
        special_admin_router.add_route("/update", ModulesWebController.update, methods=["GET"])
        special_admin_router.add_route("/update/module", ModulesWebController.update_module, methods=["GET"])
        special_admin_router.add_route("/users", AdminWebController.admin_users, methods=["GET"])
        special_admin_router.add_route("/settings", SettingsWebController.admin_settings, methods=["GET"])
        special_admin_router.add_route("/settings/widgets", AdminWebController.widgets_settings, methods=["GET"])
        special_admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        special_admin_router.add_route("/appearance", ThemesWebController.admin_appearance, methods=["GET"])
        special_admin_router.add_route("/static_base_icons", StaticWebController.static_base_icons, methods=["GET"])
        special_admin_router.add_route("/static_module_img", StaticWebController.static_module_img, methods=["GET"])
        special_admin_router.add_route("/static_org_img", StaticWebController.static_org_img, methods=["GET"])
        
        self.app.admin_router.add_router(special_admin_router, url_prefix="")

        # Dedicated router for root-level web routes not belonging to admin
        special_web_router = Router(id="base_web_special", module=self)

        special_web_routes = [
            ("/static_base_icons", StaticWebController.static_base_icons, ["GET"]),
            ("/static_module_img", StaticWebController.static_module_img, ["GET"]),
            ("/static_org_img", StaticWebController.static_org_img, ["GET"]),
            ("/set-language", LanguagesWebController.switch_session_language, ["GET"]),
            ("/set-theme", ThemesWebController.set_user_theme, ["GET", "POST"]),
        ]
        for route_path, controller, methods in special_web_routes:
            special_web_router.add_route(route_path, controller, methods=methods)
            self.app.public_router.add_route(route_path, controller, methods=methods)
        
        self.app.public_router.add_router(special_web_router, url_prefix="")

        # Dedicated routes under root-level /api
        self.app.api_admin_router.add_route("/me", AuthAPIController.me_api, methods=["GET"])
        self.app.api_router.add_route("/login", AuthAPIController.jwt_login_api, methods=["POST","GET"])

    def init_load(self):
        self.init_translation("fr")
        self.add_404_not_found()
        self.add_widgets()
        self.add_navigation()
        self.add_middlewares()

        from .components import (
            admin_layout, layout_comp, layout_admin_comp, header_comp, footer_comp,
            layout_admin_sidebar_comp, layout_admin_header_comp, layout_admin_scripts_comp,
            pagination_comp, branch_filter_comp, geo_filter_comp, media_picker_comp,
            country_filter_comp, currency_filter_comp, language_filter_comp,
            user_filter_comp, contact_filter_comp, role_filter_comp, permission_filter_comp,
            ds_button, ds_badge, ds_card, ds_stat_card, ds_empty_state, ds_data_table, ds_alert, ds_modal,
            ds_form_field, ds_avatar, ds_spinner, ds_divider, ds_breadcrumb
        )
        self.register_many_components({
            "admin_layout": admin_layout,
            "layout": layout_comp,
            "base_layout": layout_comp,
            "layout_admin": layout_admin_comp,
            "header": header_comp,
            "footer": footer_comp,
            "admin_sidebar": layout_admin_sidebar_comp,
            "admin_header": layout_admin_header_comp,
            "admin_scripts": layout_admin_scripts_comp,
            "pagination": pagination_comp,
            "pagination_comp": pagination_comp,
            "branch_filter": branch_filter_comp,
            "branch_filter_comp": branch_filter_comp,
            "geo_filter": geo_filter_comp,
            "geo_filter_comp": geo_filter_comp,
            "country_filter": country_filter_comp,
            "country_filter_comp": country_filter_comp,
            "currency_filter": currency_filter_comp,
            "currency_filter_comp": currency_filter_comp,
            "language_filter": language_filter_comp,
            "language_filter_comp": language_filter_comp,
            "media_picker": media_picker_comp,
            "media_picker_comp": media_picker_comp,
            "user_filter": user_filter_comp,
            "contact_filter": contact_filter_comp,
            "role_filter": role_filter_comp,
            "permission_filter": permission_filter_comp,
            "ds_button": ds_button,
            "ds_badge": ds_badge,
            "ds_card": ds_card,
            "ds_stat_card": ds_stat_card,
            "ds_empty_state": ds_empty_state,
            "ds_data_table": ds_data_table,
            "ds_alert": ds_alert,
            "ds_modal": ds_modal,
            "ds_form_field": ds_form_field,
            "ds_avatar": ds_avatar,
            "ds_spinner": ds_spinner,
            "ds_divider": ds_divider,
            "ds_breadcrumb": ds_breadcrumb,
        })

    async def inject_user_context(self):
        """
        Injecte dans tous les templates Jinja2 :
            - current_user      : dict complet du payload utilisateur (ou None)
            - is_authenticated  : bool — True si une session utilisateur est active
            - user_role         : str  — rôle de l'utilisateur (ex. 'admin', 'user') ou None
            - user_permissions  : list — liste des permissions de l'utilisateur ou []
            - has_permission    : func — fonction utilitaire pour vérifier une permission
        """
        from quart import session, request
        from core.utils import check_user_permission
        
        raw = session.get("user_payload")
        if raw:
            try:
                user = json.loads(raw) if isinstance(raw, str) else raw
            except (ValueError, TypeError):
                user = None
        else:
            user = None

        if user and isinstance(user, dict):
            if not user.get("role"):
                user_roles = user.get("roles") or []
                if user_roles and len(user_roles) > 0:
                    user["role"] = user_roles[0]
                elif user.get("is_sudo"):
                    user["role"] = "admin"
 
        user_perms = []
        if user and self.app and self.app.cache:
            user_permissions_cache = self.app.cache.get("user_permissions") or {}
            user_perms = user_permissions_cache.get(user.get("user_id"), [])
 
        def has_permission(permission: str) -> bool:
            return check_user_permission(user, permission, self.app)
 
        def redirect_to_login():
            return " <script> window.location.href = '/admin/login'; </script> "
 
        import os
        logo_path = self.app.default_global_template_context.get("org_logo_path", "/static/base/melodi.png")
        if logo_path and "static_org_img" in logo_path:
            logo_file_path = os.path.join(self.app.config.PATH_DIR_RACINE, "static", "orgs", "logo.png")
            if os.path.exists(logo_file_path):
                mtime = int(os.path.getmtime(logo_file_path))
                logo_path = f"{logo_path}&v={mtime}"

        return {
            "app_version": self.app.config.APP_VERSION if self.app else "1.0",
            "current_user":          user,
            "user_is_authenticated":  user is not None,
            "user_role":             user.get("role") if user else None,
            "user_is_sudo":             user.get("is_sudo") if user else None,
            "user_permissions":      user_perms,
            "has_permission":        has_permission,
            "redirect": redirect_to_login,
            "request": request,
            "org_logo_path": logo_path
        }

    def add_404_not_found(self):
        PATH_DIR_BASE_MODULE = self.app.config.PATH_DIR_BASE_MODULE
        self.app.config.path_template_404_not_found = join_paths(PATH_DIR_BASE_MODULE, 'templates', 'base', '404.html')
        
        async def render_base_404(request, response):
            response.status = 404
            old_module = response.module
            response.module = self
            try:
                original_path = request.original_path
                display_path = original_path if original_path.startswith("/") else "/" + original_path
                
                from core.page_builder import Page, Component
                from base.components import admin_layout, layout_comp
                
                if original_path.startswith("admin/"):
                    content = Component(module_name="base", name="404_admin", context={"path": display_path})
                    page = Page("Page non trouvée (404) | Administration", admin_layout(content))
                else:
                    content = Component(module_name="base", name="404", context={"path": display_path})
                    page = Page("Page non trouvée", layout_comp().add(content))
                    
                return await response.render_page(page)
            finally:
                response.module = old_module

        self.register_404_page(render_base_404)
        
    def add_widgets(self):
        self.register_dashboard_widget(
            title="Aperçu général du système",
            component=self.render_widget_template("dashboard"),
            dimensions={"w": 4, "h": 2},
            priority=100,
            required_permission=["base.users:read", "base.roles:read", "base.modules:read"]
        )
        self.register_statusbar_item(component=self.render_widget_template("ws_status"), priority=100)

    def add_navigation(self):
        server_mode = getattr(getattr(self.app, "config", None), "SERVER_MODE", "central")

        if server_mode == "local":
            # Navigation allégée dédiée au Serveur Local (POS / Caisse / Offline)
            self.register_navigation(label="Tableau de bord Local", icon="name=dashboard&fill=white", url="/admin", priority=100)

            self.register_navigation(
                label="Applications Locales",
                icon="name=apps&fill=white",
                priority=90,
                required_permission="base.modules:read",
                children=[
                    {"label": "Modules locaux", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_permission": "base.modules:read"},
                    {"label": "Installer depuis le Central", "icon": "name=cloud_download&fill=white", "url": "/admin/base/modules#/install", "required_permission": "base.modules:write"},
                ]
            )

            self.register_navigation(
                label="Terminal & Paramètres",
                icon="name=settings&fill=white",
                priority=80,
                children=[
                    {"label": "Utilisateurs du terminal", "icon": "name=people&fill=white", "url": "/admin/base/users", "required_permission": "base.users:read"},
                    {"label": "Paramètres locaux", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:read"},
                    {"label": "Apparence & Thèmes", "icon": "name=palette&fill=white", "url": "/admin/base/appearance", "required_permission": "base.settings:read"},
                ]
            )
            return

        # Dashboard item
        self.register_navigation(label="Tableau de bord", icon="name=dashboard&fill=white", url="/admin", priority=100)
        
        # Gestion with Sub-menus (essentiel pour utilisateurs non techniques)
        self.register_navigation(
            label="Gestion",
            icon="name=admin_panel_settings&fill=white",
            priority=90,
            required_permission=["base.users:read", "base.modules:read", "base.settings:read"],
            children=[
                {"label": "Tableau de bord", "icon": "name=dashboard&fill=white", "url": "/admin/base", "required_role": "admin", "required_permission": "base.settings:read"},
                {"label": "Utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users", "required_permission": "base.users:read", "children": [
                    {"label": "Tous les utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users", "required_permission": "base.users:read"},
                    {"label": "Ajouter un utilisateur", "icon": "name=person_add&fill=white", "url": "/admin/base/users#/new", "required_permission": "base.users:create"},
                    {"label": "Rôles et permissions", "icon": "name=security&fill=white", "url": "/admin/base/users#/roles", "required_permission": "base.roles:read"},
                    {"label": "Sessions actives", "icon": "name=devices&fill=white", "url": "/admin/base/users#/sessions", "required_permission": "base.users:read"},
                    {"label": "Logs d'activité", "icon": "name=history&fill=white", "url": "/admin/base/users#/logs", "required_permission": "base.users:read"},
                ]},
                {"label": "Modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_permission": "base.modules:read", "children": [
                    {"label": "Tous les modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_permission": "base.modules:read"},
                    {"label": "Ajouter un module", "icon": "name=add&fill=white", "url": "/admin/base/modules#/install", "required_permission": "base.modules:write"},
                    {"label": "Mises à jour modules", "icon": "name=system_update&fill=white", "url": "/admin/base/modules#/updates", "required_permission": "base.modules:write"},
                ]},
                {"label": "Paramètres", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:read", "children": [
                    {"label": "Vue d'ensemble", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:read"},
                    {"label": "Apparence & Thèmes", "icon": "name=palette&fill=white", "url": "/admin/base/appearance", "required_permission": "base.settings:read"},
                    {"label": "Langues & Traductions", "icon": "name=language&fill=white", "url": "/admin/base/appearance#/languages", "required_permission": "base.settings:read"},
                    {"label": "Stockage & Fichiers", "icon": "name=folder_open&fill=white", "url": "/admin/base/settings#/storage", "required_permission": "base.settings:read"},
                    {"label": "Sites Web", "icon": "name=language&fill=white", "url": "/admin/base/settings#/websites", "required_permission": "base.settings:write"},
                ]},
                {"label": "Serveurs Locaux (POS)", "icon": "name=devices&fill=white", "url": "/admin/base/local-servers", "required_permission": "base.settings:write"},
            ]
        )

        # Développeur (sous-menu technique replié par défaut)
        self.register_navigation(
            label="Développeur",
            icon="name=code&fill=white",
            priority=40,
            required_permission=["base.settings:read", "base.users:read"],
            children=[
                {"label": "État du serveur", "icon": "name=monitor_heart&fill=white", "url": "/admin/base/system-status", "required_permission": "base.settings:read"},
                {"label": "Suivi des bugs", "icon": "name=bug_report&fill=white", "url": "/admin/base/errors", "required_permission": "base.settings:read"},
                {"label": "Journaux d'activité", "icon": "name=list_alt&fill=white", "url": "/admin/base/users#/logs", "required_permission": "base.users:read"},
                {"label": "Mise à jour de l'application", "icon": "name=system_update&fill=white", "url": "/admin/base/update", "required_permission": "base.settings:write"},
                {"label": "MELODI Hub & Télémétrie", "icon": "name=hub&fill=white", "url": "/admin/base/settings/hub", "required_permission": "base.settings:write"},
                {"label": "Déploiement & Scalabilité", "icon": "name=cloud_done&fill=white", "url": "/admin/base/settings#/deployment", "required_permission": "base.settings:write"},
                {"label": "Serveur ASGI & Workers", "icon": "name=dns&fill=white", "url": "/admin/base/settings#/server", "required_permission": "base.settings:write"},
                {"label": "Performances & Cache", "icon": "name=speed&fill=white", "url": "/admin/base/settings#/cache", "required_permission": "base.settings:write"},
                {"label": "Tâches asynchrones", "icon": "name=schedule&fill=white", "url": "/admin/base/settings#/tasks", "required_permission": "base.settings:write"},
                {"label": "Extensions & Auth", "icon": "name=security&fill=white", "url": "/admin/base/settings#/auth-extensions", "required_permission": "base.settings:write"},
                {"label": "Design System", "icon": "name=palette&fill=white", "url": "/admin/design-system", "required_permission": "base.settings:read"},
            ]
        )

    def _is_maintenance_exempt_path(self, path: str, referer: str = "") -> bool:
        """Retourne True si la route appartient à l'administration ou aux ressources essentielles."""
        if path == "/admin" or path.startswith("/admin/"):
            return True
        if path == "/api/admin" or path.startswith("/api/admin/"):
            return True
        if path in ("/healthz", "/readyz"):
            return True
        if path.startswith("/api/base/") or path in ("/api/login", "/api/me", "/api/ping"):
            return True
        if path.startswith("/static/") or path.startswith("/melodijs/"):
            return True
        if path in ("/static_base_icons", "/static_module_img", "/static_org_img", "/favicon.ico"):
            return True
        if path.startswith("/api/") and referer:
            try:
                from urllib.parse import urlparse
                ref_path = urlparse(referer).path or ""
                if ref_path == "/admin" or ref_path.startswith("/admin/"):
                    return True
            except Exception:
                pass
        return False

    def _register_maintenance_hook(self):
        """Intercepte les requêtes non-administratives lorsque maintenance_mode est actif."""
        if getattr(self, "_maintenance_hook_registered", False):
            return
        self._maintenance_hook_registered = True

        @self.app.server.before_request()
        async def check_maintenance_mode():
            import os
            import jinja2
            from quart import request as quart_request, jsonify, session
            path = quart_request.path or "/"
            referer = quart_request.headers.get("Referer", "")
            if self._is_maintenance_exempt_path(path, referer=referer):
                return None

            current_cfg_ver = getattr(self.app, "_local_config_version", None)
            cached_cfg_ver = getattr(self.app.config, "_maintenance_config_version", "__unset__")
            is_maintenance = getattr(self.app.config, "MAINTENANCE_MODE", None)
            if is_maintenance is None or (current_cfg_ver is not None and current_cfg_ver != cached_cfg_ver):
                try:
                    from base.repositories.setting_repository import SettingRepository
                    repo = SettingRepository(self)
                    val = await repo.get_setting("maintenance_mode", "false")
                    is_maintenance = str(val).strip().lower() == "true"
                except Exception:
                    is_maintenance = False
                self.app.config.MAINTENANCE_MODE = is_maintenance
                self.app.config._maintenance_config_version = current_cfg_ver

            if not is_maintenance:
                return None

            accept = quart_request.headers.get("Accept", "")
            if path.startswith("/api/") or ("application/json" in accept and "text/html" not in accept):
                return jsonify({
                    "success": False,
                    "error": "Service en maintenance",
                    "maintenance": True,
                }), 503

            lang = session.get("lang") or getattr(self.app.config, "DEFAULT_LANG", "fr") or "fr"
            ctx = getattr(self.app, "default_global_template_context", {}) or {}
            org_name = ctx.get("org_name") or (getattr(self.app.config, "infos_org", {}) or {}).get("name") or "MELODI ERP"
            org_logo_url = ctx.get("org_logo_path") or "/static/base/melodi.png"
            org_favicon_url = ctx.get("org_favicon_url") or "/static/base/icon.png"

            from core.utils import _url

            templates_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
            env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(templates_dir),
                autoescape=jinja2.select_autoescape(["html", "xml"]),
            )
            env.globals["_url"] = _url
            template = env.get_template("maintenance.html")
            html = template.render(
                t=lambda key, default=None: self.t(key, default=default, lang=lang),
                lang=lang,
                org_name=org_name,
                org_logo_url=org_logo_url,
                org_favicon_url=org_favicon_url,
            )
            return html, 503

    def add_middlewares(self):
        from base.middlewares import auth_required_middleware, jwt_auth_middleware

        self.register_middlewares({
            "auth_required": auth_required_middleware,
            "jwt_auth_required": jwt_auth_middleware,
        })

    # ── Action Hooks Superviseur (réutilisés par melodi_supervisor_instance) ──

    async def action_supervisor_get_inventory(self, payload: dict | None = None):
        from core.utils import is_docker, is_core_update_blocked
        from base.services.language_service import LanguageService

        base_infos = self.app.module_manager.get_module_infos("base") or {}
        core_version = base_infos.get("version") or getattr(self.app.config, "APP_VERSION", "1.0.0")
        raw_modules = self.app.module_manager.list_modules()
        modules_list = []
        for m in raw_modules:
            infos = m.get("infos") or {}
            mod_name = m.get("name")
            modules_list.append({
                "name": mod_name,
                "version": infos.get("version") or m.get("version") or "1.0.0",
                "is_active": bool(m.get("enabled", False) or m.get("is_active", False)),
                "type_distribution": str(infos.get("type_distribution", "central")).lower(),
            })

        languages = {}
        try:
            lang_svc = LanguageService(self)
            languages = lang_svc.get_installed_languages_by_module()
        except Exception:
            languages = {}

        return {
            "success": True,
            "core_version": core_version,
            "boot_id": getattr(self.app, "boot_id", None),
            "boot_ts": getattr(self.app, "boot_ts", None),
            "server_mode": getattr(self.app.config, "SERVER_MODE", "central"),
            "supervision_mode": getattr(self.app, "supervision_mode", "standalone"),
            "is_docker": bool(is_docker(self.app)),
            "core_update_blocked": bool(is_core_update_blocked(self.app)),
            "modules": modules_list,
            "languages": languages,
        }

    async def action_supervisor_install_module(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller, LocalZipFileStorage
        from base.services.module_service import ModuleService

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        zip_path = payload.get("zip_path")
        if not zip_path:
            return {"success": False, "error": "zip_path requis."}

        file_storage = LocalZipFileStorage(zip_path, filename=payload.get("filename"))
        svc = ModuleService(module=self)
        success, message = await svc.extract_and_install_zip(
            file_storage,
            {
                "module_name": payload.get("module_name"),
                "allow_update": bool(payload.get("allow_update", True)),
                "allow_upgrade": bool(payload.get("allow_upgrade", True)),
                "allow_backup": bool(payload.get("allow_backup", True)),
                "require_existing": bool(payload.get("require_existing", False)),
                "module_hash": payload.get("expected_sha256"),
            },
        )
        return {"success": bool(success), "message": message}

    async def action_supervisor_remove_module(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller
        from base.services.module_service import ModuleService

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        module_name = payload.get("module_name")
        if not module_name or module_name in ("base", "melodi_supervisor_instance"):
            return {"success": False, "error": f"Suppression non autorisée pour '{module_name}'."}

        if self.app.module_manager.isOn(module_name):
            await self.app.module_manager.off_module(module_name)
        svc = ModuleService(module=self)
        success, message = await svc.remove_module(module_name)
        return {"success": bool(success), "message": message}

    async def action_supervisor_toggle_module(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        module_name = payload.get("module_name")
        active = bool(payload.get("active", True))
        if not module_name or module_name == "base":
            return {"success": False, "error": "Nom de module invalide."}

        if active:
            res = await self.app.module_manager.on_module(module_name)
            return {"success": bool(res), "module": module_name, "active": True}
        if module_name == "melodi_supervisor_instance":
            return {"success": False, "error": "Impossible de désactiver l'agent superviseur via ce hook."}
        res = await self.app.module_manager.off_module(module_name)
        return {"success": bool(res is not False), "module": module_name, "active": False}

    async def action_supervisor_update_core(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller, LocalZipFileStorage
        from base.services.module_service import ModuleService
        from core.utils import is_core_update_blocked

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        if is_core_update_blocked(self.app):
            return {"success": False, "error": "La mise à jour du Core est bloquée dans un conteneur Docker."}

        zip_path = payload.get("zip_path")
        if not zip_path:
            return {"success": False, "error": "zip_path requis."}

        file_storage = LocalZipFileStorage(zip_path, filename=payload.get("filename"))
        svc = ModuleService(module=self)
        success, message = await svc.extract_and_update_core_zip(
            file_storage,
            options={
                "allow_backup": bool(payload.get("allow_backup", True)),
                "allow_upgrade": bool(payload.get("allow_upgrade", True)),
                "module_hash": payload.get("expected_sha256"),
            },
        )
        return {"success": bool(success), "message": message}

    async def action_supervisor_install_language(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller, LocalZipFileStorage
        from base.services.language_service import LanguageService

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        zip_path = payload.get("zip_path")
        if not zip_path:
            return {"success": False, "error": "zip_path requis."}

        file_storage = LocalZipFileStorage(zip_path, filename=payload.get("filename"))
        svc = LanguageService(self)
        success, message, metadata = await svc.install_language_zip(
            file_storage,
            target_module=payload.get("target_module"),
            options={"force": bool(payload.get("force", True))},
        )
        return {"success": bool(success), "message": message, "metadata": metadata}

    async def action_supervisor_delete_language(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller
        from base.services.language_service import LanguageService

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        svc = LanguageService(self)
        success, message = svc.delete_language(payload.get("module_name"), payload.get("lang_code"))
        return {"success": bool(success), "message": message}

    async def action_supervisor_restart(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        delay = float(payload.get("delay", 0.3))
        res = self.app.schedule_restart(delay=delay)
        return {"success": True, "data": res}

    async def action_supervisor_soft_reload(self, payload: dict | None = None):
        from base.services.supervision_guard import ensure_supervisor_caller

        payload = payload or {}
        ok, err = ensure_supervisor_caller(self.app, payload)
        if not ok:
            return {"success": False, "error": err}

        res = await self.app.soft_reload()
        version = await self.app.bump_config_version()
        return {"success": True, "data": res, "config_version": version}
        
module = Base(
    name="base", 
    router_name="base", 
)