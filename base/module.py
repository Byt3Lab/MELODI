from __future__ import annotations
from typing import Any
from core.module import ApplicationModule, Permission
from core.routing import Router, AdminRouter, Request, Response
from core.utils import join_paths, path_exist
import json

# Web Controllers
from base.controllers.web import (
    HomeWebController, AuthWebController, AdminWebController,
    SettingsWebController, ModulesWebController, StaticWebController,
    MediaWebController, DesignSystemWebController,
    LanguagesWebController, ThemesWebController
)

from base.controllers.api import (
    AuthAPIController, ModulesAPIController, SystemAPIController, MediaAPIController, BaseEntitiesAPIController, LanguagesAPIController, UsersAPIController, SettingsAPIController, ThemesAPIController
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
            Permission(self, "modules:write", description="Gérer les modules (activer/désactiver/installer)", title_key="base.perm_modules_write_title", description_key="base.perm_modules_write_desc"),
            Permission(self, "media:read", description="Consulter la médiathèque", title_key="base.perm_media_read_title", description_key="base.perm_media_read_desc"),
            Permission(self, "media:upload", description="Téléverser des médias", title_key="base.perm_media_upload_title", description_key="base.perm_media_upload_desc"),
            Permission(self, "media:manage", description="Gérer et modifier les métadonnées des médias", title_key="base.perm_media_manage_title", description_key="base.perm_media_manage_desc"),
            Permission(self, "media:download", description="Télécharger des médias", title_key="base.perm_media_download_title", description_key="base.perm_media_download_desc"),
            Permission(self, "media:delete", description="Supprimer des médias", title_key="base.perm_media_delete_title", description_key="base.perm_media_delete_desc")
        ]

    async def run_dev_migrations(self):
        """
        Exécute la création des tables et les migrations de schéma de développement (ALTER TABLE) pour le module base.
        """
        from base.models.smtp_model import SmtpAccountModel
        from base.models import SettingModel, MediaModel
        await self.app.db.create_all([SmtpAccountModel, SettingModel, MediaModel])

        from sqlalchemy import text
        from base.config import BaseTables
        async with self.app.db.get_session() as session:
            try:
                # Add columns to users
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS language_code VARCHAR(10) DEFAULT 'fr';"))
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS timezone VARCHAR(50);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS signature_data TEXT;"))

                # Add i18n & metadata columns to permissions and roles
                await session.execute(text(f"ALTER TABLE {BaseTables.PERMISSIONS} ADD COLUMN IF NOT EXISTS title_key VARCHAR(255);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.PERMISSIONS} ADD COLUMN IF NOT EXISTS description_key VARCHAR(255);"))

                await session.execute(text(f"ALTER TABLE {BaseTables.ROLES} ADD COLUMN IF NOT EXISTS title_key VARCHAR(255);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.ROLES} ADD COLUMN IF NOT EXISTS description_key VARCHAR(255);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.ROLES} ADD COLUMN IF NOT EXISTS module_name VARCHAR(100);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.ROLES} ADD COLUMN IF NOT EXISTS is_system BOOLEAN DEFAULT FALSE;"))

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
        self._register_default_storage_services()
        self._register_default_email_services()
        self._register_default_cache_services()
        self._register_default_task_services()
        self._register_public_routes()
        self._register_admin_routes()
        self._register_api_routes()
        
        self.register_special_routes()
        self.register_webSite(infos={"name": "base site web", "title": "site par defaut", "description": "site par defaut"})

        for tool_dict in self._get_mcp_tools_definitions():
            self.register_contribution("mcp_tools", tool_dict)
        await self.integration_with_module("melodi_mcp", self._register_mcp_tools)

    def _register_default_storage_services(self):
        """Enregistre les trois services de stockage natifs du système MELODI."""
        from base.services.storage_service_registry import StorageServiceRegistry
        registry = StorageServiceRegistry.get_instance(self.app)
        registry.register_service({
            "id": "local",
            "name": "Stockage Local",
            "description": "Stockage physique direct des fichiers et médias sur le disque du serveur.",
            "icon": "folder_open",
            "config_url": "/admin/base/settings/storage/local",
            "module": "base"
        })
        registry.register_service({
            "id": "s3",
            "name": "Amazon S3",
            "description": "Stockage d'objets cloud haute disponibilité Amazon Web Services S3.",
            "icon": "cloud_upload",
            "config_url": "/admin/base/settings/storage/s3",
            "module": "base"
        })
        registry.register_service({
            "id": "gcstorage",
            "name": "Google Cloud Storage",
            "description": "Stockage d'objets sécurisé haute performance Google Cloud Storage (GCS).",
            "icon": "cloud",
            "config_url": "/admin/base/settings/storage/gcs",
            "module": "base"
        })

    def _register_default_email_services(self):
        """Enregistre les trois services de transport d'e-mails natifs du système MELODI."""
        from base.services.email_service_registry import EmailServiceRegistry
        registry = EmailServiceRegistry.get_instance(self.app)
        registry.register_service({
            "id": "smtp",
            "name": "Serveurs SMTP Multi-comptes",
            "description": "Transport SMTP natif avec quotas mensuels et rotation de serveurs.",
            "icon": "email",
            "config_url": "/admin/base/settings/smtp",
            "module": "base"
        })
        registry.register_service({
            "id": "ses",
            "name": "Amazon Simple Email Service (SES)",
            "description": "Envoi d'e-mails haute délivrabilité dans le cloud AWS via API/boto3.",
            "icon": "cloud_upload",
            "config_url": "/admin/base/settings/email/ses",
            "module": "base"
        })
        registry.register_service({
            "id": "postfix",
            "name": "Postfix / Sendmail Local",
            "description": "Agent de transfert de courrier local (MTA) sur le serveur.",
            "icon": "dns",
            "config_url": "/admin/base/settings/email/postfix",
            "module": "base"
        })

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

    def _register_actions(self):
        """Fonction interne d'initialisation : enregistrement des hooks et actions."""
        self.add_action("extend_permissions", self.action_extend_permissions)
        self.add_action("extend_roles", self.action_extend_roles)
        self.add_action("extend_configuration", self.extend_configuration)
        self.add_action("get_media_info", self.action_get_media_info)
        self.add_action("get_media_url", self.action_get_media_url)
        self.add_action("resolve_media_batch", self.action_resolve_media_batch)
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

    def _register_public_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes web publiques."""
        # 1. Register Public (Frontend) Routes
        self.router.add_route("/", HomeWebController.home, methods=["GET"])

    def _register_admin_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes d'administration SPA (§8.6)."""
        self.admin_router.add_route("/", AdminWebController.admin_dashboard, methods=["GET"])
        self.admin_router.add_route("/base", AdminWebController.base_dashboard, methods=["GET"])
        self.admin_router.add_route("/profile", AdminWebController.profile, methods=["GET", "POST"])

        # SPAs MelodiJS du module base
        self.admin_router.add_route("/users", AdminWebController.admin_users, methods=["GET"])
        self.admin_router.add_route("/settings", SettingsWebController.admin_settings, methods=["GET"])
        self.admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        self.admin_router.add_route("/appearance", ThemesWebController.admin_appearance, methods=["GET"])

        # Media & Utilitaires de session
        self.admin_router.add_route("/media", MediaWebController.admin_media, methods=["GET"])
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
        self.api_router.add_route("/settings", SettingsAPIController.save_settings, methods=["POST"])
        self.api_router.add_route("/settings/upload-logo", SettingsAPIController.upload_logo, methods=["POST"])
        self.api_router.add_route("/settings/upload-favicon", SettingsAPIController.upload_favicon, methods=["POST"])
        self.api_router.add_route("/settings/services", SettingsAPIController.get_services_status, methods=["GET"])
        self.api_router.add_route("/settings/cache/clear", SettingsAPIController.clear_cache, methods=["POST"])
        self.api_router.add_route("/settings/cache/stats", SettingsAPIController.get_cache_stats, methods=["GET"])
        self.api_router.add_route("/settings/email/test", SettingsAPIController.test_email, methods=["POST"])
        self.api_router.add_route("/settings/web-sites", SettingsAPIController.get_web_sites, methods=["GET"])
        self.api_router.add_route("/settings/web-sites/set-active", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/web-sites/set-default", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/web-sites/clear", SettingsAPIController.clear_active_web_site, methods=["POST"])
        self.api_router.add_route("/settings/smtp-accounts", SettingsAPIController.get_smtp_accounts, methods=["GET"])
        self.api_router.add_route("/settings/smtp-accounts", SettingsAPIController.save_smtp_account, methods=["POST"])
        self.api_router.add_route("/settings/smtp-accounts/delete", SettingsAPIController.delete_smtp_account, methods=["POST", "DELETE"])
        self.api_router.add_route("/settings/storage", SettingsAPIController.get_storage_settings, methods=["GET"])
        self.api_router.add_route("/settings/storage", SettingsAPIController.save_storage_settings, methods=["POST"])
        self.api_router.add_route("/settings/server-metrics", SettingsAPIController.get_server_metrics, methods=["GET"])
        self.api_router.add_route("/settings/license", SettingsAPIController.get_license, methods=["GET"])
        self.api_router.add_route("/settings/license/activate", SettingsAPIController.activate_license, methods=["POST"])
        self.api_router.add_route("/settings/hub/sync", SettingsAPIController.sync_hub, methods=["POST"])
        self.api_router.add_route("/settings/auth-extensions", SettingsAPIController.get_auth_extensions, methods=["GET"])
        self.api_router.add_route("/settings/auth-extensions/toggle", SettingsAPIController.toggle_auth_extension, methods=["POST"])
        self.api_router.add_route("/settings/test-connection", SettingsAPIController.test_connection, methods=["POST"])
        self.api_router.add_route("/settings/server-workers", SettingsAPIController.save_server_workers, methods=["POST"])

        self.api_router.add_route("/roles", BaseEntitiesAPIController.get_roles_api, methods=["GET"])
        self.api_router.add_route("/permissions", BaseEntitiesAPIController.get_permissions_api, methods=["GET"])

        # Modules API Routes
        self.api_router.add_route("/modules", ModulesAPIController.admin_modules_api, methods=["GET"])
        self.api_router.add_route("/modules/hub-catalog", ModulesAPIController.get_hub_catalog_api, methods=["GET"])
        self.api_router.add_route("/modules/bulk-action", ModulesAPIController.bulk_action_api, methods=["POST"])
        self.api_router.add_route("/modules/updates", ModulesAPIController.get_updates_api, methods=["GET"])
        self.api_router.add_route("/on-module", ModulesAPIController.on_module_api, methods=["GET", "POST"])
        self.api_router.add_route("/off-module", ModulesAPIController.off_module_api, methods=["GET", "POST"])
        self.api_router.add_route("/remove-module", ModulesAPIController.remove_module_api, methods=["GET", "POST", "DELETE"])

        # Client Languages API Routes (accessible via /api/base/languages)
        self.api_router.add_route("/languages", LanguagesAPIController.get_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/all", LanguagesAPIController.get_all_world_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/translations", LanguagesAPIController.get_translations_api, methods=["GET"])
        self.api_router.add_route("/languages/switch", LanguagesAPIController.switch_language_api, methods=["POST"])

        # Themes API Routes
        self.api_router.add_route("/themes", ThemesAPIController.get_themes, methods=["GET"])
        self.api_router.add_route("/themes", ThemesAPIController.save_theme, methods=["POST"])
        self.api_router.add_route("/themes/set-org", ThemesAPIController.set_org_theme, methods=["POST"])
        self.api_router.add_route("/themes/delete", ThemesAPIController.delete_theme, methods=["DELETE", "POST"])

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
        self.api_admin_router.add_route("/settings", SettingsAPIController.save_settings, methods=["POST"])
        self.api_admin_router.add_route("/settings/services", SettingsAPIController.get_services_status, methods=["GET"])
        self.api_admin_router.add_route("/settings/cache/clear", SettingsAPIController.clear_cache, methods=["POST"])
        self.api_admin_router.add_route("/settings/cache/stats", SettingsAPIController.get_cache_stats, methods=["GET"])
        self.api_admin_router.add_route("/settings/email/test", SettingsAPIController.test_email, methods=["POST"])
        self.api_admin_router.add_route("/settings/web-sites", SettingsAPIController.get_web_sites, methods=["GET"])
        self.api_admin_router.add_route("/settings/web-sites/set-active", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/web-sites/set-default", SettingsAPIController.set_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/web-sites/clear", SettingsAPIController.clear_active_web_site, methods=["POST"])
        self.api_admin_router.add_route("/settings/upload-logo", SettingsAPIController.upload_logo, methods=["POST"])
        self.api_admin_router.add_route("/settings/upload-favicon", SettingsAPIController.upload_favicon, methods=["POST"])
        self.api_admin_router.add_route("/settings/smtp-accounts", SettingsAPIController.get_smtp_accounts, methods=["GET"])
        self.api_admin_router.add_route("/settings/smtp-accounts", SettingsAPIController.save_smtp_account, methods=["POST"])
        self.api_admin_router.add_route("/settings/smtp-accounts/delete", SettingsAPIController.delete_smtp_account, methods=["POST", "DELETE"])
        self.api_admin_router.add_route("/settings/storage", SettingsAPIController.get_storage_settings, methods=["GET"])
        self.api_admin_router.add_route("/settings/storage", SettingsAPIController.save_storage_settings, methods=["POST"])
        self.api_admin_router.add_route("/settings/server-metrics", SettingsAPIController.get_server_metrics, methods=["GET"])
        self.api_admin_router.add_route("/settings/license", SettingsAPIController.get_license, methods=["GET"])
        self.api_admin_router.add_route("/settings/license/activate", SettingsAPIController.activate_license, methods=["POST"])
        self.api_admin_router.add_route("/settings/hub/sync", SettingsAPIController.sync_hub, methods=["POST"])
        self.api_admin_router.add_route("/settings/auth-extensions", SettingsAPIController.get_auth_extensions, methods=["GET"])
        self.api_admin_router.add_route("/settings/auth-extensions/toggle", SettingsAPIController.toggle_auth_extension, methods=["POST"])
        self.api_admin_router.add_route("/settings/test-connection", SettingsAPIController.test_connection, methods=["POST"])
        self.api_admin_router.add_route("/settings/server-workers", SettingsAPIController.save_server_workers, methods=["POST"])

        self.api_admin_router.add_route("/roles", BaseEntitiesAPIController.get_roles_api, methods=["GET"])
        self.api_admin_router.add_route("/permissions", BaseEntitiesAPIController.get_permissions_api, methods=["GET"])

        # Media API Routes
        self.api_router.add_route("/media", MediaAPIController.list_media_api, methods=["GET"])
        self.api_router.add_route("/media/storage-services", MediaAPIController.list_storage_services_api, methods=["GET"])
        self.api_router.add_route("/media/<media_id>", MediaAPIController.get_media_api, methods=["GET"])
        self.api_router.add_route("/media/upload", MediaAPIController.upload_media_api, methods=["POST"])
        self.api_router.add_route("/media/<media_id>/update", MediaAPIController.update_media_api, methods=["POST"])
        self.api_router.add_route("/media/<media_id>/delete", MediaAPIController.delete_media_api, methods=["POST", "DELETE"])

        self.api_admin_router.add_route("/media", MediaAPIController.list_media_api, methods=["GET"])
        self.api_admin_router.add_route("/media/storage-services", MediaAPIController.list_storage_services_api, methods=["GET"])
        self.api_admin_router.add_route("/media/<media_id>", MediaAPIController.get_media_api, methods=["GET"])
        self.api_admin_router.add_route("/media/upload", MediaAPIController.upload_media_api, methods=["POST"])
        self.api_admin_router.add_route("/media/<media_id>/update", MediaAPIController.update_media_api, methods=["POST"])
        self.api_admin_router.add_route("/media/<media_id>/delete", MediaAPIController.delete_media_api, methods=["POST", "DELETE"])
        
        self.api_admin_router.add_route("/modules", ModulesAPIController.admin_modules_api, methods=["GET"])
        self.api_admin_router.add_route("/install-module", ModulesAPIController.upload_module_to_install, methods=["POST"])
        self.api_admin_router.add_route("/update-module", ModulesAPIController.upload_module_to_update, methods=["POST"])
        self.api_admin_router.add_route("/update-core", ModulesAPIController.upload_core_to_update, methods=["POST"])
        self.api_admin_router.add_route("/off-module", ModulesAPIController.off_module_api, methods=["GET"])
        self.api_admin_router.add_route("/on-module", ModulesAPIController.on_module_api, methods=["GET"])
        self.api_admin_router.add_route("/remove-module", ModulesAPIController.remove_module_api, methods=["GET"])
        self.api_admin_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])
        self.api_admin_router.add_route("/stop_server", SystemAPIController.stop_server, methods=["GET"])

        # Languages Admin API Routes
        self.api_admin_router.add_route("/languages", LanguagesAPIController.list_languages_api, methods=["GET"])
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
        self.api_admin_router.add_route("/hub/check-updates", BaseHubAPIController.check_updates_api, methods=["GET", "POST"])
        self.api_admin_router.add_route("/hub/module-details", BaseHubAPIController.get_module_details_api, methods=["GET"])
        self.api_admin_router.add_route("/hub/report-bug", BaseHubAPIController.report_bug_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/submit-testimonial", BaseHubAPIController.submit_testimonial_api, methods=["POST"])

    async def action_extend_permissions(self, payload: Any):
        """
        Action hook pour étendre les permissions du système avec support i18n.
        Payload attendu: liste de dicts ou dict contenant {"permissions": [...]}.
        Chaque item :
        - permission_name (ou name, ou code) : ex "vehicles:read"
        - module_name : nom du module propriétaire (ex "fleet", optionnel si préfixé)
        - title_key : clé i18n du titre (ex "fleet.perm_vehicles_read_title")
        - description_key : clé i18n de la description (ex "fleet.perm_vehicles_read_desc")
        - title : libellé de secours (optionnel)
        - description : description de secours (optionnel)
        """
        if isinstance(payload, dict) and "permissions" in payload:
            items = payload["permissions"]
        elif isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            items = [payload]
        else:
            items = []

        if not items:
            return {"success": True, "count": 0}

        updated = False
        from collections import namedtuple
        MockModule = namedtuple('MockModule', ['dirname'])

        for p_data in items:
            if not isinstance(p_data, dict):
                continue
            perm_name = p_data.get("permission_name") or p_data.get("name") or p_data.get("code")
            mod_name = p_data.get("module_name")
            title_key = p_data.get("title_key")
            desc_key = p_data.get("description_key")
            title = p_data.get("title")
            description = p_data.get("description")

            if not perm_name:
                continue

            # Si perm_name contient déjà le point de module (ex: 'fleet.vehicles:read')
            if "." in perm_name:
                parts = perm_name.split(".", 1)
                if not mod_name:
                    mod_name = parts[0]
                perm_name = parts[1]

            mod_instance = None
            if self.app and hasattr(self.app, "module_manager"):
                if hasattr(self.app.module_manager, "modules") and isinstance(self.app.module_manager.modules, dict):
                    mod_instance = self.app.module_manager.modules.get(mod_name)
                elif hasattr(self.app.module_manager, "get_module"):
                    mod_instance = self.app.module_manager.get_module(mod_name)

            if not mod_instance or not getattr(mod_instance, "dirname", None) or not isinstance(getattr(mod_instance, "dirname", None), str):
                mod_instance = MockModule(dirname=mod_name or self.dirname)

            perm = Permission(
                mod_instance,
                perm_name,
                description=description,
                title_key=title_key,
                description_key=desc_key,
                title=title
            )

            # Recherche existant pour mise à jour
            existing = next((p for p in self.permissions if p.id == perm.id), None)
            if existing:
                existing.title_key = title_key or existing.title_key
                existing.description_key = desc_key or existing.description_key
                if description:
                    existing.description = description
                if title:
                    existing.title = title
            else:
                self.permissions.append(perm)
            updated = True

        if updated:
            await self.sync_permissions()

        return {"success": True, "count": len(items)}

    async def action_extend_roles(self, payload: Any):
        """
        Action hook pour étendre les rôles métier avec support i18n et permissions associées.
        Payload attendu: liste de dicts ou dict contenant {"roles": [...]}.
        Chaque item :
        - slug : identifiant unique (ex: "fleet_manager")
        - name : nom convivial de secours (ex: "Gestionnaire de flotte")
        - title_key : clé i18n du titre (ex: "fleet.role_manager_title")
        - description_key : clé i18n de la description (ex: "fleet.role_manager_desc")
        - description : description de secours (optionnel)
        - module_name : nom du module propriétaire (optionnel)
        - permissions : liste des IDs de permissions à attribuer par défaut
        """
        if isinstance(payload, dict) and "roles" in payload:
            items = payload["roles"]
        elif isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            items = [payload]
        else:
            items = []

        if not items:
            return {"success": True, "count": 0}

        import uuid
        from base.models.role_model import RoleModel, RolePermissionModel
        from core.orm import select

        async with self.app.db.get_session() as session:
            for r_data in items:
                if not isinstance(r_data, dict):
                    continue
                slug = (r_data.get("slug") or "").strip().lower()
                if not slug:
                    continue

                name = r_data.get("name") or slug
                title_key = r_data.get("title_key")
                desc_key = r_data.get("description_key")
                description = r_data.get("description") or ""
                mod_name = r_data.get("module_name")
                perm_ids = r_data.get("permissions") or []

                # Vérifier si le rôle existe déjà
                stmt = select(RoleModel).filter_by(slug=slug)
                res = await session.execute(stmt)
                db_role = res.scalars().first()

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
                    if mod_name:
                        db_role.module_name = mod_name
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
                        module_name=mod_name,
                        is_system=True
                    )
                    session.add(db_role)

                # Assigner ou fusionner les permissions
                if perm_ids:
                    stmt_perms = select(RolePermissionModel.permission_id).where(RolePermissionModel.role_id == role_id)
                    res_perms = await session.execute(stmt_perms)
                    existing_perms = set(res_perms.scalars().all())

                    for pid in perm_ids:
                        if pid not in existing_perms:
                            session.add(RolePermissionModel(role_id=role_id, permission_id=pid))
                            existing_perms.add(pid)

            await session.commit()

        # Rafraîchir le cache RBAC
        await self.app.init_rbac_cache()

        return {"success": True, "count": len(items)}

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

    async def action_get_media_info(self, payload: dict):
        """Action pour exposer les infos d'un média aux autres modules."""
        from base.services.media_service import MediaService
        media_id = payload.get("media_id") if isinstance(payload, dict) else payload
        if not media_id:
            return None
        service = MediaService(self)
        return await service.get_media_by_id(media_id)

    async def action_get_media_url(self, payload: dict):
        """Action pour exposer l'URL publique d'un média aux autres modules."""
        from base.services.media_resolver import MediaResolver
        media_id = payload.get("media_id") if isinstance(payload, dict) else payload
        if not media_id:
            return None
        return await MediaResolver.get_url(self.app, media_id)

    async def action_resolve_media_batch(self, payload: dict):
        """Action pour résoudre les URLs d'un lot d'entités en 1 requête SQL (Anti-N+1)."""
        from base.services.media_resolver import MediaResolver
        entities = payload.get("entities", [])
        fields = payload.get("fields", {})
        return await MediaResolver.resolve(self.app, entities, fields)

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
            elif desc.module and desc.module != "base" and desc.id not in ["local", "s3", "gcstorage"]:
                # Service tiers sans backend direct -> Instanciation automatique de CustomModuleStorage
                from core.file_management.custom_module_storage import CustomModuleStorage
                custom_backend = CustomModuleStorage(app=self.app, target_module=desc.module)
                storage_facade.register_backend(desc.id, custom_backend)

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
        """Synchronise les permissions de la base de données."""
        if not self.permissions:
            return

        from base.models.permission_model import PermissionModel
        from core.orm import select

        try:
            async with self.app.db.get_session() as session:
                # 1. Récupérer toutes les permissions existantes en base (centralisé pour base)
                stmt = select(PermissionModel)
                result = await session.execute(stmt)
                db_permissions = {p.permission_id: p for p in result.scalars().all()}

                # 2. Synchroniser les permissions déclarées
                declared_permission_ids = set()
                for p in self.permissions:
                    permission_id = p.id
                    description = p.description
                    title_key = getattr(p, "title_key", None)
                    description_key = getattr(p, "description_key", None)
                    declared_permission_ids.add(permission_id)

                    # Parser l'ID pour extraire la ressource et l'action
                    # Format attendu : <module>.<resource>:<action>
                    # Ex : base.users:read
                    resource_name = "unknown"
                    action_name = "unknown"
                    
                    parts = permission_id.split(".")
                    actual_module_name = self.dirname
                    if len(parts) >= 2:
                        actual_module_name = parts[0]
                        subparts = parts[1].split(":")
                        if len(subparts) == 2:
                            resource_name = subparts[0]
                            action_name = subparts[1]

                    if permission_id in db_permissions:
                        # Mettre à jour si nécessaire
                        db_p = db_permissions[permission_id]
                        if (
                            db_p.description != description
                            or db_p.title_key != title_key
                            or db_p.description_key != description_key
                            or not db_p.is_active
                            or db_p.resource_name != resource_name
                            or db_p.action_name != action_name
                            or db_p.module_name != actual_module_name
                        ):
                            db_p.description = description
                            db_p.title_key = title_key
                            db_p.description_key = description_key
                            db_p.resource_name = resource_name
                            db_p.action_name = action_name
                            db_p.module_name = actual_module_name
                            db_p.is_active = True
                    else:
                        # Créer une nouvelle permission
                        new_p = PermissionModel(
                            permission_id=permission_id,
                            module_name=actual_module_name,
                            resource_name=resource_name,
                            action_name=action_name,
                            title_key=title_key,
                            description_key=description_key,
                            description=description,
                            is_active=True
                        )
                        session.add(new_p)

                # 3. Désactiver les permissions qui ne sont plus déclarées
                for p_id, db_p in db_permissions.items():
                    if p_id not in declared_permission_ids and db_p.is_active:
                        db_p.is_active = False

                await session.commit()
                print(f"Permissions synchronisées avec succès pour le module {self.dirname}")
        except Exception as e:
            print(f"Erreur lors de la synchronisation des permissions pour {self.dirname}: {e}")

    async def load_installer(self):
        self.init_load()

        # Web route
        self.router.add_route("/", HomeWebController.home_welcome, methods=["GET"])
        self.router.add_route("/install", AuthWebController.install, methods=["GET"])
        self.router.add_route("/install/step1", AuthWebController.install_step1, methods=["GET"])
        self.router.add_route("/install/step2", AuthWebController.install_step2, methods=["GET"])
        self.router.add_route("/install/step3", AuthWebController.install_step3, methods=["GET"])
        self.router.add_route("/install/step4", AuthWebController.install_step4, methods=["GET"])
        self.router.add_route("/install/finish", AuthWebController.install_finish, methods=["GET"])
        self.router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])

        # API installer route
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])
        self.api_router.add_route("/install", SystemAPIController.install_api, methods=["POST"])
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
        self.api_router.add_route("/install/finish", SystemAPIController.finish_install_api, methods=["POST"])
        self.api_router.add_route("/finish_install", SystemAPIController.finish_install_api, methods=["POST", "GET"])
        self.api_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])

        self.register_webSite(infos={"name": "base site web", "url": "/"})

    def register_special_routes(self):
        # Dedicated router with module=self for correct template resolution
        # Mounted at root level so routes are at /admin/login, not /admin/base/login
        special_admin_router = AdminRouter(id="base_special", module=self)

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
        special_admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        special_admin_router.add_route("/appearance", ThemesWebController.admin_appearance, methods=["GET"])
        special_admin_router.add_route("/media", MediaWebController.admin_media, methods=["GET"])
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
            ("/media/<path:relative_path>", MediaWebController.serve_media, ["GET"]),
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
            priority=100
        )
        self.register_statusbar_item(component=self.render_widget_template("ws_status"), priority=100)

    def add_navigation(self):
        # Dashboard item
        self.register_navigation(label="Tableau de bord", icon="name=dashboard&fill=white", url="/admin", priority=100)
        
        # Gestion with Sub-menus
        self.register_navigation(
            label="Gestion",
            icon="name=admin_panel_settings&fill=white",
            priority=90,
            children=[
                {"label": "Tableau de bord", "icon": "name=dashboard&fill=white", "url": "/admin/base", "required_role": "admin"},
                {"label": "Utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users", "required_permission": "base.users:read", "children": [
                    {"label": "Tous les utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users", "required_permission": "base.users:read"},
                    {"label": "Ajouter un utilisateur", "icon": "name=person_add&fill=white", "url": "/admin/base/users#/new", "required_permission": "base.users:create"},
                    {"label": "Rôles et permissions", "icon": "name=security&fill=white", "url": "/admin/base/users#/roles", "required_permission": "base.roles:read"},
                    {"label": "Sessions actives", "icon": "name=devices&fill=white", "url": "/admin/base/users#/sessions", "required_permission": "base.users:read"},
                    {"label": "Logs d'activité", "icon": "name=history&fill=white", "url": "/admin/base/users#/logs", "required_permission": "base.users:read"},
                ]},
                {"label": "Médiathèque", "icon": "name=perm_media&fill=white", "url": "/admin/base/media", "required_permission": "base.media:read"},
                {"label": "Modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_role": "admin", "children": [
                    {"label": "Tous les modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_role": "admin"},
                    {"label": "Ajouter un module", "icon": "name=add&fill=white", "url": "/admin/base/modules#/install", "required_role": "admin"},
                    {"label": "Mises à jour modules", "icon": "name=system_update&fill=white", "url": "/admin/base/modules#/updates", "required_role": "admin"},
                ]},
                {"label": "Paramètres globaux", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:write", "children": [
                    {"label": "Vue d'ensemble", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:write"},
                    {"label": "MELODI Hub & Distribution", "icon": "name=cloud_download&fill=white", "url": "/admin/base/settings#/hub", "required_permission": "base.settings:write"},
                    {"label": "Organisation", "icon": "name=business&fill=white", "url": "/admin/base/settings#/organization", "required_permission": "base.settings:write"},
                    {"label": "Sites Web", "icon": "name=web&fill=white", "url": "/admin/base/settings#/websites", "required_permission": "base.settings:write"},
                    {"label": "Sécurité & Auth", "icon": "name=security&fill=white", "url": "/admin/base/settings#/auth-extensions", "required_permission": "base.settings:write"},
                    {"label": "Serveurs SMTP", "icon": "name=mail&fill=white", "url": "/admin/base/settings#/email", "required_permission": "base.settings:write"},
                    {"label": "Stockage", "icon": "name=inventory_2&fill=white", "url": "/admin/base/settings#/storage", "required_permission": "base.settings:write"},
                    {"label": "Performances & Cache", "icon": "name=speed&fill=white", "url": "/admin/base/settings#/cache", "required_permission": "base.settings:write"},
                    {"label": "Tâches planifiées", "icon": "name=schedule&fill=white", "url": "/admin/base/settings#/tasks", "required_permission": "base.settings:write"},
                    {"label": "Serveur ASGI & Workers", "icon": "name=dns&fill=white", "url": "/admin/base/settings#/server", "required_permission": "base.settings:write"},
                    {"label": "Thèmes & Apparence", "icon": "name=palette&fill=white", "url": "/admin/base/appearance", "required_permission": "base.settings:write"},
                    {"label": "Langues & Traductions", "icon": "name=language&fill=white", "url": "/admin/base/appearance#/languages", "required_permission": "base.settings:write"},
                    {"label": "Serveur Hub MELODI", "icon": "name=cloud_sync&fill=white", "url": "/admin/base/settings#/hub", "required_permission": "base.settings:write"},
                ]},
                {"label": "Mise à jour de l'application", "icon": "name=update&fill=white", "url": "/admin/base/update", "required_role": "admin"}
            ]
        )
        
        # System with Permissions and Sub-menus
        self.register_navigation(
            label="Système",
            icon="name=settings_applications&fill=white",
            priority=40,
            required_role="admin",
            children=[
                {"label": "Paramètres", "icon": "name=settings&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:write"},
                {"label": "Journaux", "icon": "name=list_alt&fill=white", "url": "/admin/base/users#/logs", "required_role": "admin"},
                {"label": "Design System", "icon": "name=palette&fill=white", "url": "/admin/design-system", "required_role": "admin"}
            ]
        )

    def add_middlewares(self):
        from base.middlewares import auth_required_middleware, jwt_auth_middleware

        self.register_middlewares({
            "auth_required": auth_required_middleware,
            "jwt_auth_required": jwt_auth_middleware,
        })
        
module = Base(
    name="base", 
    router_name="base", 
)