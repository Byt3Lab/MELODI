from __future__ import annotations
from typing import Any
from core.module import ApplicationModule, Permission, ContactCategory, BranchCategory
from core.routing import Router, AdminRouter, Request, Response
from core.utils import join_paths, path_exist
import json

# Web Controllers
from base.controllers.web import (
    HomeWebController, AuthWebController, AdminWebController,
    SettingsWebController, ModulesWebController, StaticWebController,
    ContactsWebController, BranchesWebController, TaxesWebController,
    GeoWebController, MediaWebController, DesignSystemWebController,
    LanguagesWebController, ThemesWebController
)

from base.controllers.api import (
    AuthAPIController, ModulesAPIController, SystemAPIController, GeoAPIController, BranchesAPIController, MediaAPIController, BaseEntitiesAPIController, LanguagesAPIController
)
from base.controllers.api.hub import BaseHubAPIController

class Base(ApplicationModule):
    def _get_permissions(self):
        return [
            Permission(self, "users:read", "Consulter les utilisateurs"),
            Permission(self, "users:create", "Créer des utilisateurs"),
            Permission(self, "users:update", "Modifier les utilisateurs"),
            Permission(self, "users:delete", "Supprimer les utilisateurs"),
            Permission(self, "roles:read", "Consulter les rôles"),
            Permission(self, "roles:create", "Créer des rôles"),
            Permission(self, "roles:update", "Modifier les rôles"),
            Permission(self, "roles:delete", "Supprimer les rôles"),
            Permission(self, "settings:read", "Consulter les paramètres"),
            Permission(self, "settings:write", "Modifier les paramètres"),
            Permission(self, "modules:read", "Consulter les modules"),
            Permission(self, "modules:write", "Gérer les modules (activer/désactiver/installer)"),
            Permission(self, "contacts:read", "Consulter les contacts"),
            Permission(self, "contacts:write", "Gérer les contacts"),
            Permission(self, "branches:read", "Consulter les agences"),
            Permission(self, "branches:write", "Gérer les agences"),
            Permission(self, "media:read", "Consulter la médiathèque"),
            Permission(self, "media:upload", "Téléverser des médias"),
            Permission(self, "media:manage", "Gérer et modifier les métadonnées des médias"),
            Permission(self, "media:download", "Télécharger des médias"),
            Permission(self, "media:delete", "Supprimer des médias")
        ]

    def _get_contact_categories(self):
        return [
            ContactCategory(self, "client", "Client", icon="bi-person-check", color="success"),
            ContactCategory(self, "fournisseur", "Fournisseur", icon="bi-truck", color="warning"),
            ContactCategory(self, "prospect", "Prospect", icon="bi-funnel", color="info"),
            ContactCategory(self, "partenaire", "Partenaire", icon="bi-briefcase", color="primary"),
            ContactCategory(self, "user", "Utilisateur du système", icon="bi-shield-lock", color="dark"),
            ContactCategory(self, "sous_traitant", "Sous-traitant", icon="bi-person-gear", color="warning"),
            ContactCategory(self, "investisseur", "Investisseur", icon="bi-cash-coin", color="primary")
        ]

    def _get_branch_categories(self):
        return [
            BranchCategory(self, "branch", "Succursale / Agence", icon="bi-building"),
            BranchCategory(self, "office", "Bureau administratif", icon="bi-briefcase"),
        ]

    async def run_dev_migrations(self):
        """
        Exécute la création des tables et les migrations de schéma de développement (ALTER TABLE).
        En production, la migration se fait via notre système de migration mis en place.
        """
        # Ensure new DB tables are created
        from base.models.smtp_model import SmtpAccountModel
        from base.models.currency_model import CurrencyModel, ExchangeRateModel
        from base.models import TaxZoneModel, TaxModel, TaxRuleModel, SettingModel, MediaModel
        from base.models.geo_model import CountryModel, RegionModel, CityModel, GeographicZoneModel, geo_zone_country_rel_table
        from core.orm import select, func
        await self.app.db.create_all([SmtpAccountModel, CurrencyModel, ExchangeRateModel, TaxZoneModel, TaxModel, TaxRuleModel, SettingModel, MediaModel])
        # Create geographic tables (idempotent — checkfirst=True par défaut dans create_all)
        await self.app.db.create_all([CountryModel, RegionModel, CityModel, GeographicZoneModel])

        # Run schema migrations/alter table for existing tables
        from sqlalchemy import text
        from base.config import BaseTables
        async with self.app.db.get_session() as session:
            try:
                # Add columns to branches
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS currency_code VARCHAR(3) DEFAULT 'XAF';"))
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS timezone VARCHAR(50) DEFAULT 'Africa/Douala';"))
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS tax_zone_id VARCHAR(100);"))
                # Add foreign key constraint to currency_code if not already added
                try:
                    async with session.begin_nested():
                        await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD CONSTRAINT fk_branch_currency FOREIGN KEY (currency_code) REFERENCES {BaseTables.CURRENCIES}(code);"))
                except Exception:
                    pass # Ignore if constraint already exists

                # Add foreign key constraint to tax_zone_id if not already added
                try:
                    async with session.begin_nested():
                        await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD CONSTRAINT fk_branch_tax_zone FOREIGN KEY (tax_zone_id) REFERENCES {BaseTables.TAX_ZONES}(tax_zone_id);"))
                except Exception:
                    pass # Ignore if constraint already exists

                # Add geo columns to branches (nullable — backward compat)
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS city_id INTEGER;"))
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS zone_id INTEGER;"))
                try:
                    async with session.begin_nested():
                        await session.execute(text(
                            f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} "
                            f"ADD CONSTRAINT fk_branch_city_id FOREIGN KEY (city_id) "
                            f"REFERENCES {BaseTables.GEO_CITIES}(id) ON DELETE SET NULL;"
                        ))
                except Exception:
                    pass
                try:
                    async with session.begin_nested():
                        await session.execute(text(
                            f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} "
                            f"ADD CONSTRAINT fk_branch_zone_id FOREIGN KEY (zone_id) "
                            f"REFERENCES {BaseTables.GEO_ZONES}(id) ON DELETE SET NULL;"
                        ))
                except Exception:
                    pass

                # Add columns to users
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS language_code VARCHAR(10) DEFAULT 'fr';"))
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS timezone VARCHAR(50);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.USERS} ADD COLUMN IF NOT EXISTS signature_data TEXT;"))
                
                # Add columns to contacts
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS date_of_birth DATE;"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS url_profil_icon VARCHAR(255);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS notes VARCHAR(1000);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS website VARCHAR(255);"))

                # Add media columns to company branches
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS images_media_ids JSON;"))
                await session.execute(text(f"ALTER TABLE {BaseTables.COMPANY_BRANCHES} ADD COLUMN IF NOT EXISTS video_media_id VARCHAR(100);"))

                # Add geo columns to contacts (nullable — structure hybride)
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS country_id VARCHAR(3);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS region_id VARCHAR(100);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS city_id VARCHAR(100);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS street_address VARCHAR(255);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS free_text_city VARCHAR(100);"))
                await session.execute(text(f"ALTER TABLE {BaseTables.CONTACTS} ADD COLUMN IF NOT EXISTS free_text_state_province VARCHAR(100);"))
                # FK constraints on contacts (ignore if already exists)
                for col, ref_table in [
                    ("country_id", f"{BaseTables.GEO_COUNTRIES}(code_iso)"),
                    ("region_id",  f"{BaseTables.GEO_REGIONS}(id)"),
                    ("city_id",    f"{BaseTables.GEO_CITIES}(id)"),
                ]:
                    try:
                        async with session.begin_nested():
                            await session.execute(text(
                                f"ALTER TABLE {BaseTables.CONTACTS} "
                                f"ADD CONSTRAINT fk_contact_{col} FOREIGN KEY ({col}) "
                                f"REFERENCES {ref_table} ON DELETE SET NULL;"
                            ))
                    except Exception:
                        pass

                await session.commit()
            except Exception as e:
                print("Error executing migrations and population in base module load:", e)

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
        # En mode développement, on lance les migrations locales de développement.
        # En production, la migration se fait via notre système de migration mis en place.
        if self.app.server.app.debug:
            await self.run_dev_migrations()

        await self.ensure_instance_uuid()

        self.init_load()

        self.permissions = self._get_permissions()
        self.contact_categories = self._get_contact_categories()
        self.branch_categories = self._get_branch_categories()
        
        self._register_actions()
        self._register_default_storage_services()
        self._register_default_email_services()
        self._register_default_cache_services()
        self._register_default_websocket_services()
        self._register_default_process_manager_services()
        self._register_default_task_services()
        self._register_public_routes()
        self._register_admin_routes()
        self._register_api_routes()
        
        # 4. Register Root-level Admin Web Routes (/admin/login, /admin/logout etc)
        self.register_special_routes()
        
        self.register_webSite(infos={"name": "base site web", "title": "site par defaut", "description": "site par defaut"})

        # Enregistrement des outils auprès de melodi_mcp (Zone de contribution + Intégration dynamique)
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

    def _register_default_websocket_services(self):
        """Enregistre le service WebSocket natif du système MELODI."""
        from base.services.websocket_service_registry import WebSocketServiceRegistry
        registry = WebSocketServiceRegistry.get_instance(self.app)
        registry.register_service(
            id="native",
            name="Serveur WebSocket Natif",
            description="Serveur WebSocket interne haute performance (melodi_websocket) pour les notifications et flux temps réel.",
            icon="lan",
            config_url="/admin/base/settings/websocket/native",
            module="base",
            backend_type="native"
        )

    def _register_default_process_manager_services(self):
        """Enregistre le superviseur Process Manager natif du système MELODI."""
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry
        registry = ProcessManagerServiceRegistry.get_instance(self.app)
        registry.register_service(
            id="native",
            name="Superviseur Natif Autonome",
            description="Gestionnaire de processus superviseur natif MELODI pour le contrôle de cycle de vie et le rechargement à chaud.",
            icon="developer_board",
            config_url="/admin/base/settings/process-manager/native",
            module="base",
            backend_type="native"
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
        self.add_action("extend_configuration", self.extend_configuration)
        self.add_action("get_currencies_and_rates", self.get_currencies_and_rates)
        self.add_action("get_branches", self.get_branches)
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
        self.add_action("register_websocket_service", self.action_register_websocket_service)
        self.add_action("unregister_websocket_service", self.action_unregister_websocket_service)
        self.add_action("get_websocket_services", self.action_get_websocket_services)
        self.add_action("get_active_websocket_service", self.action_get_active_websocket_service)
        self.add_action("register_process_manager_service", self.action_register_process_manager_service)
        self.add_action("unregister_process_manager_service", self.action_unregister_process_manager_service)
        self.add_action("get_process_manager_services", self.action_get_process_manager_services)
        self.add_action("get_active_process_manager_service", self.action_get_active_process_manager_service)
        self.add_action("register_task_service", self.action_register_task_service)
        self.add_action("unregister_task_service", self.action_unregister_task_service)
        self.add_action("get_task_services", self.action_get_task_services)
        self.add_action("get_active_task_service", self.action_get_active_task_service)
        self.add_action("list_contacts", self.action_list_contacts)
        self.add_action("get_contact", self.action_get_contact)
        self.add_action("create_contact", self.action_create_contact)
        self.add_action("update_contact", self.action_update_contact)
        self.add_action("list_users", self.action_list_users)
        self.add_action("list_branches", self.get_branches)

    def _register_public_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes web publiques."""
        # 1. Register Public (Frontend) Routes
        self.router.add_route("/", HomeWebController.home, methods=["GET"])

    def _register_admin_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes d'administration."""
        # 2. Register Administration Web Routes (mounted under /admin/base)
        self.admin_router.add_route("/", AdminWebController.admin_dashboard, methods=["GET"])
        self.admin_router.add_route("/base", AdminWebController.base_dashboard, methods=["GET"])
        self.admin_router.add_route("/users", AdminWebController.admin_users, methods=["GET"])
        self.admin_router.add_route("/users/add", AdminWebController.admin_add_user, methods=["GET", "POST"])
        self.admin_router.add_route("/users/sessions", AdminWebController.admin_sessions, methods=["GET"])
        self.admin_router.add_route("/users/sessions/regenerate-secret", AdminWebController.admin_regenerate_secret, methods=["POST"])
        self.admin_router.add_route("/users/activity-logs", AdminWebController.admin_activity_logs, methods=["GET"])
        self.admin_router.add_route("/users/edit_roles", AdminWebController.admin_edit_user_roles, methods=["POST"])
        self.admin_router.add_route("/users/roles", AdminWebController.admin_roles, methods=["GET", "POST"])
        self.admin_router.add_route("/users/roles/edit", AdminWebController.admin_edit_role, methods=["GET", "POST"])
        self.admin_router.add_route("/users/roles/delete", AdminWebController.admin_delete_role, methods=["GET", "POST"])
        self.admin_router.add_route("/users/view", AdminWebController.admin_view_user, methods=["GET"])
        self.admin_router.add_route("/users/delete", AdminWebController.admin_delete_user, methods=["POST"])
        self.admin_router.add_route("/users/toggle-active", AdminWebController.admin_toggle_user_status, methods=["POST"])
        self.admin_router.add_route("/profile", AdminWebController.profile, methods=["GET", "POST"])

        # Contacts routes
        self.admin_router.add_route("/contacts", ContactsWebController.admin_contacts, methods=["GET", "POST"])
        self.admin_router.add_route("/contacts/add", ContactsWebController.admin_add_contact, methods=["GET", "POST"])
        self.admin_router.add_route("/contacts/edit", ContactsWebController.admin_edit_contact, methods=["GET", "POST"])
        self.admin_router.add_route("/contacts/delete", ContactsWebController.admin_delete_contact, methods=["GET", "POST"])
        self.admin_router.add_route("/contacts/view", ContactsWebController.admin_view_contact, methods=["GET"])

        # Branches routes
        self.admin_router.add_route("/branches", BranchesWebController.admin_branches, methods=["GET", "POST"])
        self.admin_router.add_route("/branches/add", BranchesWebController.admin_add_branch, methods=["GET", "POST"])
        self.admin_router.add_route("/branches/edit", BranchesWebController.admin_edit_branch, methods=["GET", "POST"])
        self.admin_router.add_route("/branches/delete", BranchesWebController.admin_delete_branch, methods=["GET", "POST"])
        self.admin_router.add_route("/branches/toggle", BranchesWebController.admin_toggle_branch, methods=["POST"])
        self.admin_router.add_route("/branches/view", BranchesWebController.admin_view_branch, methods=["GET"])
        self.admin_router.add_route("/branches/remove-user", BranchesWebController.admin_remove_branch_user, methods=["POST"])
        
        # User active branch switch
        self.admin_router.add_route("/users/switch-branch", BranchesWebController.admin_switch_branch, methods=["POST"])
        
        self.admin_router.add_route("/settings", SettingsWebController.admin_settings, methods=["GET"])
        self.admin_router.add_route("/settings/services", SettingsWebController.admin_settings_services, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/process-manager", SettingsWebController.admin_settings_process_manager, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/process-manager/activate", SettingsWebController.admin_settings_process_manager_activate, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/process-manager/native", SettingsWebController.admin_settings_process_manager_native, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/websocket", SettingsWebController.admin_settings_websocket, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/websocket/activate", SettingsWebController.admin_settings_websocket_activate, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/websocket/native", SettingsWebController.admin_settings_websocket_native, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/storage", SettingsWebController.admin_settings_storage, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/storage/local", SettingsWebController.admin_settings_storage_local, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/storage/s3", SettingsWebController.admin_settings_storage_s3, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/storage/gcs", SettingsWebController.admin_settings_storage_gcs, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/storage/toggle", SettingsWebController.admin_settings_storage_toggle, methods=["POST"])
        self.admin_router.add_route("/settings/storage/set-default", SettingsWebController.admin_settings_storage_set_default, methods=["POST"])
        self.admin_router.add_route("/settings/cache", SettingsWebController.admin_settings_cache, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/cache/activate", SettingsWebController.admin_settings_cache_activate, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/cache/memory", SettingsWebController.admin_settings_cache_memory, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/cache/redis", SettingsWebController.admin_settings_cache_redis, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/cache/file", SettingsWebController.admin_settings_cache_file, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/cache/clear", SettingsWebController.admin_settings_cache_clear, methods=["POST"])
        self.admin_router.add_route("/settings/tasks", SettingsWebController.admin_settings_tasks, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/tasks/activate", SettingsWebController.admin_settings_tasks_activate, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/tasks/internal", SettingsWebController.admin_settings_tasks_internal, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/tasks/taskiq", SettingsWebController.admin_settings_tasks_taskiq, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/tasks/celery", SettingsWebController.admin_settings_tasks_celery, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/server", SettingsWebController.admin_settings_server, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/workers", SettingsWebController.admin_settings_workers, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/email", SettingsWebController.admin_settings_email, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/email/ses", SettingsWebController.admin_settings_email_ses, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/email/postfix", SettingsWebController.admin_settings_email_postfix, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/email/toggle", SettingsWebController.admin_settings_email_toggle, methods=["POST"])
        self.admin_router.add_route("/settings/email/set-default", SettingsWebController.admin_settings_email_set_default, methods=["POST"])
        self.admin_router.add_route("/settings/test_connection", SettingsWebController.admin_settings_test_connection, methods=["POST"])

        self.admin_router.add_route("/settings/license", SettingsWebController.admin_license, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/hub", SettingsWebController.admin_hub_settings, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/org", SettingsWebController.admin_settings_org, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/smtp", SettingsWebController.admin_smtp_settings, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/smtp/save", SettingsWebController.admin_smtp_save, methods=["POST"])
        self.admin_router.add_route("/settings/smtp/delete", SettingsWebController.admin_smtp_delete, methods=["POST"])
        self.admin_router.add_route("/settings/widgets", SettingsWebController.settings_widgets, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites", SettingsWebController.settings_web_sites, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites/on", SettingsWebController.settings_web_site_on, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites_clear", SettingsWebController.settings_web_sites_clear, methods=["GET"])
        self.admin_router.add_route("/settings/currencies", SettingsWebController.admin_settings_currencies, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/currencies/delete", SettingsWebController.admin_delete_currency, methods=["POST"])
        self.admin_router.add_route("/settings/currencies/set-default", SettingsWebController.admin_set_default_currency, methods=["POST"])
        self.admin_router.add_route("/settings/currencies/rates", SettingsWebController.admin_settings_exchange_rates, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/currencies/rates/delete", SettingsWebController.admin_delete_exchange_rate, methods=["POST"])

        # Taxes & Fiscal Zones routes
        self.admin_router.add_route("/settings/taxes", TaxesWebController.admin_taxes, methods=["GET"])
        self.admin_router.add_route("/settings/taxes/zone/save", TaxesWebController.admin_save_tax_zone, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/zone/delete", TaxesWebController.admin_delete_tax_zone, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/tax/save", TaxesWebController.admin_save_tax, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/tax/delete", TaxesWebController.admin_delete_tax, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/rule/save", TaxesWebController.admin_save_tax_rule, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/rule/delete", TaxesWebController.admin_delete_tax_rule, methods=["POST"])

        # Geographic structure admin routes
        self.admin_router.add_route("/settings/geo", GeoWebController.admin_geo, methods=["GET"])
        self.admin_router.add_route("/settings/geo/country/save", GeoWebController.save_country, methods=["POST"])
        self.admin_router.add_route("/settings/geo/country/delete", GeoWebController.delete_country, methods=["POST"])
        self.admin_router.add_route("/settings/geo/region/save", GeoWebController.save_region, methods=["POST"])
        self.admin_router.add_route("/settings/geo/region/delete", GeoWebController.delete_region, methods=["POST"])
        self.admin_router.add_route("/settings/geo/city/save", GeoWebController.save_city, methods=["POST"])
        self.admin_router.add_route("/settings/geo/city/delete", GeoWebController.delete_city, methods=["POST"])
        self.admin_router.add_route("/settings/geo/zone/save", GeoWebController.save_zone, methods=["POST"])
        self.admin_router.add_route("/settings/geo/zone/delete", GeoWebController.delete_zone, methods=["POST"])
        
        self.admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        self.admin_router.add_route("/modules/off", ModulesWebController.off_module, methods=["GET"])
        self.admin_router.add_route("/modules/on", ModulesWebController.on_module, methods=["GET"])
        self.admin_router.add_route("/modules/delete", ModulesWebController.delete_module, methods=["GET"])
        self.admin_router.add_route("/modules/bulk-action", ModulesWebController.bulk_action, methods=["POST"])
        
        self.admin_router.add_route("/add_module", ModulesWebController.admin_add_module, methods=["GET"])
        self.admin_router.add_route("/feedback", ModulesWebController.feedback, methods=["GET"])
        self.admin_router.add_route("/notifications", AdminWebController.notifications, methods=["GET"])
        self.admin_router.add_route("/logs", AdminWebController.logs, methods=["GET"])
        self.admin_router.add_route("/update", ModulesWebController.update, methods=["GET"])
        self.admin_router.add_route("/update/module", ModulesWebController.update_module, methods=["GET"])

        # Media Administration Route
        self.admin_router.add_route("/media", MediaWebController.admin_media, methods=["GET"])

        # Languages Administration Routes
        self.admin_router.add_route("/languages", LanguagesWebController.admin_languages, methods=["GET"])
        self.admin_router.add_route("/languages/add", LanguagesWebController.admin_add_language, methods=["GET"])
        self.admin_router.add_route("/languages/delete", LanguagesWebController.delete_language, methods=["GET", "POST"])
        self.admin_router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])
        self.router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])

        # Themes Administration Routes
        self.admin_router.add_route("/themes", ThemesWebController.admin_themes, methods=["GET"])
        self.admin_router.add_route("/themes/customize", ThemesWebController.admin_customize_theme, methods=["GET"])
        self.admin_router.add_route("/themes/save", ThemesWebController.save_theme, methods=["POST"])
        self.admin_router.add_route("/themes/set-org-default", ThemesWebController.set_org_default_theme, methods=["GET", "POST"])
        self.admin_router.add_route("/themes/toggle", ThemesWebController.toggle_theme, methods=["GET", "POST"])
        self.admin_router.add_route("/themes/delete", ThemesWebController.delete_theme, methods=["GET", "POST"])
        self.admin_router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
        self.router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
  
    def _register_api_routes(self):
        """Fonction interne d'initialisation : enregistrement des routes API."""
        # 3. Register Admin API Routes (mounted under /api/base)

        self.api_router.add_route("/login", AuthAPIController.login_api, methods=["GET", "POST"])
        self.api_router.add_route("/ping", SystemAPIController.ping, methods=["GET"])

        self.api_router.add_route("/branches", BranchesAPIController.get_branches, methods=["GET"])

        # Geo API — filtres en cascade (public, sans auth)
        self.api_router.add_route("/geo/countries", GeoAPIController.countries, methods=["GET"])
        self.api_router.add_route("/geo/countries/<country_id>/regions", GeoAPIController.regions, methods=["GET"])
        self.api_router.add_route("/geo/regions/<region_id>/cities", GeoAPIController.cities, methods=["GET"])
        self.api_router.add_route("/geo/zones", GeoAPIController.zones, methods=["GET"])

        self.api_router.add_route("/users", BaseEntitiesAPIController.get_users_api, methods=["GET"])
        self.api_router.add_route("/contacts", BaseEntitiesAPIController.get_contacts_api, methods=["GET"])
        self.api_router.add_route("/roles", BaseEntitiesAPIController.get_roles_api, methods=["GET"])
        self.api_router.add_route("/permissions", BaseEntitiesAPIController.get_permissions_api, methods=["GET"])

        # Client Languages API Routes (accessible via /api/base/languages)
        self.api_router.add_route("/languages", LanguagesAPIController.get_languages_api, methods=["GET"])
        self.api_router.add_route("/languages/translations", LanguagesAPIController.get_translations_api, methods=["GET"])
        self.api_router.add_route("/languages/switch", LanguagesAPIController.switch_language_api, methods=["POST"])

        self.api_admin_router.add_route("/users", BaseEntitiesAPIController.get_users_api, methods=["GET"])
        self.api_admin_router.add_route("/contacts", BaseEntitiesAPIController.get_contacts_api, methods=["GET"])
        self.api_admin_router.add_route("/roles", BaseEntitiesAPIController.get_roles_api, methods=["GET"])
        self.api_admin_router.add_route("/permissions", BaseEntitiesAPIController.get_permissions_api, methods=["GET"])

        # Media API Routes (accessible via /api/base/media)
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

        # Hub Client API Routes
        self.api_admin_router.add_route("/hub/config", BaseHubAPIController.get_hub_config_api, methods=["GET"])
        self.api_admin_router.add_route("/hub/config", BaseHubAPIController.save_hub_config_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/check-updates", BaseHubAPIController.check_updates_api, methods=["GET", "POST"])
        self.api_admin_router.add_route("/hub/module-details", BaseHubAPIController.get_module_details_api, methods=["GET"])
        self.api_admin_router.add_route("/hub/report-bug", BaseHubAPIController.report_bug_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/submit-testimonial", BaseHubAPIController.submit_testimonial_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/install-remote-module", BaseHubAPIController.install_remote_module_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/update-remote-core", BaseHubAPIController.update_remote_core_api, methods=["POST"])
        self.api_admin_router.add_route("/hub/generate-token", BaseHubAPIController.generate_token_api, methods=["POST"])

    async def extend_configuration(self, payload: dict):
        updated_contact_categories = False
        updated_branch_categories = False
        updated_permissions = False
        
        contact_categories_data = payload.get("contact_categories", [])
        if contact_categories_data:
            for cat_data in contact_categories_data:
                slug = cat_data.get("slug")
                name = cat_data.get("name")
                icon = cat_data.get("icon")
                color = cat_data.get("color")
                if slug and name:
                    if not any(c.slug == slug for c in self.contact_categories):
                        self.contact_categories.append(ContactCategory(self, slug, name, icon=icon, color=color))
                        updated_contact_categories = True

        branch_categories_data = payload.get("branch_categories", [])
        if branch_categories_data:
            for br_data in branch_categories_data:
                slug = br_data.get("slug")
                name = br_data.get("name")
                icon = br_data.get("icon")
                if slug and name:
                    if not any(b.slug == slug for b in self.branch_categories):
                        self.branch_categories.append(BranchCategory(self, slug, name, icon=icon))
                        updated_branch_categories = True

        permissions_data = payload.get("permissions", [])
        if permissions_data:
            for perm_data in permissions_data:
                permission_name = perm_data.get("permission_name")
                module_name = perm_data.get("module_name")
                description = perm_data.get("description")
                
                module_instance = self.app.module_manager.get_module(module_name) if module_name else self
                if not module_instance:
                    # Fallback to a mock module object with a dirname attribute if not loaded yet
                    from collections import namedtuple
                    MockModule = namedtuple('MockModule', ['dirname'])
                    module_instance = MockModule(dirname=module_name)
                
                if permission_name:
                    perm = Permission(module_instance, permission_name, description)
                    if not any(p.id == perm.id for p in self.permissions):
                        self.permissions.append(perm)
                        updated_permissions = True

        if updated_contact_categories:
            await self.sync_contact_categories()
        if updated_branch_categories:
            await self.sync_branch_categories()
        if updated_permissions:
            await self.sync_permissions()

    async def get_currencies_and_rates(self, payload: dict):
        """Action pour exposer les devises et taux de change aux autres modules."""
        from base.models.currency_model import CurrencyModel, ExchangeRateModel
        from core.orm import select
        async with self.app.db.get_session() as session:
            currencies = list((await session.execute(select(CurrencyModel))).scalars().all())
            rates_list = list((await session.execute(select(ExchangeRateModel))).scalars().all())
            
            currencies_data = [{"code": c.code, "symbol": c.symbol, "name": c.name} for c in currencies]
            rates_data = {}
            for r in rates_list:
                if r.from_currency not in rates_data:
                    rates_data[r.from_currency] = {}
                rates_data[r.from_currency][r.to_currency] = float(r.rate)
                
            return {
                "currencies": currencies_data,
                "rates": rates_data,
                "local_currency": getattr(self.app.config, "CURRENCY", "XAF")
            }

    async def get_branches(self, payload: dict):
        """Action pour exposer la liste des agences aux autres modules."""
        from base.models.branch_model import BranchModel
        from core.orm import select
        async with self.app.db.get_session() as session:
            branches = list((await session.execute(select(BranchModel))).scalars().all())
            return [{"branch_id": b.branch_id, "name": b.name, "code": getattr(b, 'code', None)} for b in branches]

    async def action_list_contacts(self, payload: dict) -> dict:
        """Action hook pour rechercher et lister les contacts."""
        from base.repositories.contact_repository import ContactRepository
        repo = ContactRepository(self)
        contacts = await repo.get_all_contacts()

        query = (payload.get("search") or payload.get("query") or "").lower().strip()
        c_type = payload.get("type")
        limit = int(payload.get("limit", 20))
        offset = int(payload.get("offset", 0))

        results = []
        for c in contacts:
            name = f"{c.first_name or ''} {c.last_name or ''}".strip() if c.is_person else (c.company_name or "")
            email = c.email or ""
            phone = c.phone or ""

            if c_type == "person" and not c.is_person:
                continue
            if c_type == "company" and c.is_person:
                continue

            if query:
                match = (query in name.lower() or query in email.lower() or query in phone.lower())
                if not match:
                    continue

            results.append({
                "contact_id": c.contact_id,
                "name": name,
                "is_person": bool(c.is_person),
                "email": email,
                "phone": phone,
                "company_name": c.company_name or "",
                "job_position": c.job_position or "",
            })

        paginated = results[offset : offset + limit]
        return {
            "status": "success",
            "total": len(results),
            "contacts": paginated,
        }

    async def action_get_contact(self, payload: dict) -> dict:
        """Action hook pour consulter une fiche contact détaillée."""
        contact_id = payload.get("contact_id")
        if not contact_id:
            return {"status": "error", "message": "contact_id obligatoire."}

        from base.repositories.contact_repository import ContactRepository
        repo = ContactRepository(self)
        c = await repo.get_contact_by_id(contact_id)
        if not c:
            return {"status": "error", "message": f"Contact '{contact_id}' introuvable."}

        name = f"{c.first_name or ''} {c.last_name or ''}".strip() if c.is_person else (c.company_name or "")
        addresses = [{"label": a.label, "street": a.street, "city": a.city, "country": a.country} for a in (c.addresses or [])]
        channels = [{"type": ch.type, "value": ch.value} for ch in (c.channels or [])]

        return {
            "status": "success",
            "contact": {
                "contact_id": c.contact_id,
                "name": name,
                "first_name": c.first_name or "",
                "last_name": c.last_name or "",
                "company_name": c.company_name or "",
                "is_person": bool(c.is_person),
                "email": c.email or "",
                "phone": c.phone or "",
                "job_position": c.job_position or "",
                "addresses": addresses,
                "channels": channels,
            }
        }

    async def action_create_contact(self, payload: dict) -> dict:
        """Action hook pour créer un contact."""
        from base.repositories.contact_repository import ContactRepository
        repo = ContactRepository(self)
        contact_data = {
            "type": payload.get("type", "person"),
            "name": payload.get("name"),
            "email": payload.get("email"),
            "phone": payload.get("phone"),
            "company_name": payload.get("company_name"),
            "job_position": payload.get("job_position"),
        }
        contact_data = {k: v for k, v in contact_data.items() if v is not None}
        c = await repo.create_contact(contact_data)
        name = f"{c.first_name or ''} {c.last_name or ''}".strip() if c.is_person else (c.company_name or "")
        return {
            "status": "success",
            "contact_id": c.contact_id,
            "name": name,
            "message": f"Contact '{name}' créé avec succès."
        }

    async def action_update_contact(self, payload: dict) -> dict:
        """Action hook pour modifier un contact existant."""
        contact_id = payload.get("contact_id")
        if not contact_id:
            return {"status": "error", "message": "contact_id obligatoire."}

        from base.repositories.contact_repository import ContactRepository
        repo = ContactRepository(self)
        update_data = {k: v for k, v in payload.items() if k not in ("contact_id", "_context")}
        c = await repo.update_contact(contact_id, update_data)
        if not c:
            return {"status": "error", "message": f"Contact '{contact_id}' introuvable."}

        name = f"{c.first_name or ''} {c.last_name or ''}".strip() if c.is_person else (c.company_name or "")
        return {
            "status": "success",
            "contact_id": c.contact_id,
            "name": name,
            "message": f"Contact '{name}' mis à jour avec succès."
        }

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
        """Définit les outils MCP exposés par le module base (CRM, annuaire, agences)."""
        return [
            {
                "name": "base_list_contacts",
                "description": (
                    "Recherche et liste les contacts de l'ERP (clients, fournisseurs, partenaires) "
                    "avec filtres optionnels par mot-clé et type (personne physique ou entreprise)."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "crm",
                "read_only": True,
                "destructive": False,
                "required_permissions": ["contacts:read"],
                "handler": "base:list_contacts",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Terme recherché dans le nom, prénom, raison sociale, email ou téléphone."
                        },
                        "type": {
                            "type": "string",
                            "enum": ["person", "company"],
                            "description": "Filtre par type de contact ('person' pour individu, 'company' pour société)."
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 20,
                            "description": "Nombre maximum de résultats retournés."
                        },
                        "offset": {
                            "type": "integer",
                            "minimum": 0,
                            "default": 0,
                            "description": "Indice de départ pour pagination."
                        }
                    },
                    "additionalProperties": False
                }
            },
            {
                "name": "base_get_contact",
                "description": (
                    "Consulte la fiche détaillée d'un contact ERP via son ID (nom, emails, téléphones, adresses, entreprise)."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "crm",
                "read_only": True,
                "destructive": False,
                "required_permissions": ["contacts:read"],
                "handler": "base:get_contact",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "contact_id": {
                            "type": "string",
                            "description": "Identifiant unique du contact (ex: 'cont-01')."
                        }
                    },
                    "required": ["contact_id"],
                    "additionalProperties": False
                }
            },
            {
                "name": "base_create_contact",
                "description": (
                    "Crée une nouvelle fiche contact (personne ou entreprise) dans le carnet d'adresses / CRM de MELODI ERP."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "crm",
                "read_only": False,
                "destructive": False,
                "required_permissions": ["contacts:write"],
                "handler": "base:create_contact",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "minLength": 2,
                            "description": "Nom complet du contact ou raison sociale de l'entreprise."
                        },
                        "type": {
                            "type": "string",
                            "enum": ["person", "company"],
                            "default": "person",
                            "description": "Nature du contact ('person' ou 'company')."
                        },
                        "email": {
                            "type": "string",
                            "description": "Adresse email de contact."
                        },
                        "phone": {
                            "type": "string",
                            "description": "Numéro de téléphone principal."
                        },
                        "company_name": {
                            "type": "string",
                            "description": "Nom de l'entreprise (si personne employée)."
                        },
                        "job_position": {
                            "type": "string",
                            "description": "Fonction ou poste occupé."
                        }
                    },
                    "required": ["name"],
                    "additionalProperties": False
                }
            },
            {
                "name": "base_update_contact",
                "description": (
                    "Met à jour les informations d'un contact existant (nom, coordonnées, poste)."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "crm",
                "read_only": False,
                "destructive": False,
                "required_permissions": ["contacts:write"],
                "handler": "base:update_contact",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "contact_id": {
                            "type": "string",
                            "description": "Identifiant unique du contact à modifier."
                        },
                        "name": {
                            "type": "string",
                            "description": "Nouveau nom complet ou raison sociale."
                        },
                        "email": {
                            "type": "string",
                            "description": "Nouvelle adresse email."
                        },
                        "phone": {
                            "type": "string",
                            "description": "Nouveau numéro de téléphone."
                        },
                        "company_name": {
                            "type": "string",
                            "description": "Nouvelle entreprise de rattachement."
                        },
                        "job_position": {
                            "type": "string",
                            "description": "Nouveau poste / fonction."
                        }
                    },
                    "required": ["contact_id"],
                    "additionalProperties": False
                }
            },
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
            },
            {
                "name": "base_list_branches",
                "description": (
                    "Liste toutes les succursales / agences de l'organisation configurées dans MELODI ERP."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "general",
                "read_only": True,
                "destructive": False,
                "required_permissions": ["branches:read"],
                "handler": "base:get_branches",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False
                }
            },
            {
                "name": "base_get_currencies_and_rates",
                "description": (
                    "Consulte les devises actives configurées dans l'ERP, la devise locale et la grille des taux de change."
                ),
                "module": "base",
                "version": "1.0.0",
                "category": "general",
                "read_only": True,
                "destructive": False,
                "required_permissions": ["settings:read"],
                "handler": "base:get_currencies_and_rates",
                "input_schema": {
                    "type": "object",
                    "properties": {},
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
    async def action_register_websocket_service(self, payload: dict):
        """Action hook pour enregistrer un service WebSocket depuis un module tiers ou base."""
        from base.services.websocket_service_registry import WebSocketServiceRegistry
        registry = WebSocketServiceRegistry.get_instance(self.app)
        desc = registry.register_service(
            id=payload.get("id") or payload.get("service_id"),
            name=payload.get("name", "Serveur WebSocket personnalisé"),
            description=payload.get("description", ""),
            icon=payload.get("icon", "lan"),
            config_url=payload.get("config_url", "/admin/base/settings/websocket"),
            module=payload.get("module", "custom"),
            backend_type=payload.get("backend_type", "custom_module"),
            extra=payload.get("extra")
        )
        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_websocket_service(self, payload: dict):
        """Action hook pour désenregistrer un service WebSocket."""
        from base.services.websocket_service_registry import WebSocketServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}
        registry = WebSocketServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)
        return {"success": removed, "id": service_id}

    async def action_get_websocket_services(self, payload: dict = None):
        """Action hook pour récupérer la liste de tous les services WebSocket avec leur état actif exclusif."""
        from base.services.websocket_service_registry import WebSocketServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = WebSocketServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_websocket_service(self, payload: dict = None):
        """Action hook pour récupérer l'unique service WebSocket actif."""
        from base.services.websocket_service_registry import WebSocketServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = WebSocketServiceRegistry.get_instance(self.app)
        active_id = await registry.get_active_service_id(repo)
        desc = registry.get_service(active_id)
        return desc.to_dict() if desc else None

    # --- Process Manager Service Actions ---
    async def action_register_process_manager_service(self, payload: dict):
        """Action hook pour enregistrer un superviseur Process Manager depuis un module tiers ou base."""
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry
        registry = ProcessManagerServiceRegistry.get_instance(self.app)
        desc = registry.register_service(
            id=payload.get("id") or payload.get("service_id"),
            name=payload.get("name", "Superviseur Process Manager personnalisé"),
            description=payload.get("description", ""),
            icon=payload.get("icon", "developer_board"),
            config_url=payload.get("config_url", "/admin/base/settings/process-manager"),
            module=payload.get("module", "custom"),
            backend_type=payload.get("backend_type", "custom_module"),
            extra=payload.get("extra")
        )
        res = desc.to_dict()
        res["success"] = True
        return res

    async def action_unregister_process_manager_service(self, payload: dict):
        """Action hook pour désenregistrer un superviseur Process Manager."""
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry
        service_id = payload.get("id") or payload.get("service_id")
        if not service_id:
            return {"success": False, "error": "L'identifiant du service ('id') est requis."}
        registry = ProcessManagerServiceRegistry.get_instance(self.app)
        removed = registry.unregister_service(service_id)
        return {"success": removed, "id": service_id}

    async def action_get_process_manager_services(self, payload: dict = None):
        """Action hook pour récupérer la liste des superviseurs Process Manager avec leur état actif exclusif."""
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = ProcessManagerServiceRegistry.get_instance(self.app)
        services = await registry.list_services_enriched(repo)
        return [s.to_dict() for s in services]

    async def action_get_active_process_manager_service(self, payload: dict = None):
        """Action hook pour récupérer l'unique superviseur Process Manager actif."""
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        repo = SettingRepository(self)
        registry = ProcessManagerServiceRegistry.get_instance(self.app)
        active_id = await registry.get_active_service_id(repo)
        desc = registry.get_service(active_id)
        return desc.to_dict() if desc else None

    # --- Task Engine Actions ---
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
                        if db_p.description != description or not db_p.is_active or db_p.resource_name != resource_name or db_p.action_name != action_name or db_p.module_name != actual_module_name:
                            db_p.description = description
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

    async def sync_contact_categories(self):
        """Synchronise les catégories de contacts déclarées avec la base de données."""
        import uuid
        if self.contact_categories:
            from base.models.contact_model import ContactCategoryModel
            from core.orm import select
            
            try:
                async with self.app.db.get_session() as session:
                    stmt = select(ContactCategoryModel)
                    result = await session.execute(stmt)
                    db_cats = {c.slug: c for c in result.scalars().all()}
                    
                    for c in self.contact_categories:
                        slug = c.slug
                        if slug in db_cats:
                            db_c = db_cats[slug]
                            if db_c.name != c.name or db_c.color != c.color:
                                db_c.name = c.name
                                db_c.color = c.color
                        else:
                            new_c = ContactCategoryModel(
                                category_id=str(uuid.uuid4()),
                                slug=slug,
                                name=c.name,
                                color=c.color
                            )
                            session.add(new_c)
                    await session.commit()
                    print(f"Catégories de contact synchronisées avec succès pour {self.dirname}")
            except Exception as e:
                print(f"Erreur lors de la synchronisation des catégories de contact pour {self.dirname}: {e}")

    async def sync_branch_categories(self):
        """Synchronise les catégories d'agences déclarées avec la base de données."""
        import uuid
        if self.branch_categories:
            from base.models.branch_model import BranchCategoryModel
            from core.orm import select
            
            try:
                async with self.app.db.get_session() as session:
                    stmt = select(BranchCategoryModel)
                    result = await session.execute(stmt)
                    db_branches = {b.slug: b for b in result.scalars().all()}
                    
                    for b in self.branch_categories:
                        slug = b.slug
                        if slug in db_branches:
                            db_b = db_branches[slug]
                            if db_b.name != b.name or db_b.description != b.icon:
                                db_b.name = b.name
                                db_b.description = b.icon
                        else:
                            new_b = BranchCategoryModel(
                                branch_category_id=str(uuid.uuid4()),
                                slug=slug,
                                name=b.name,
                                description=b.icon
                            )
                            session.add(new_b)
                    await session.commit()
                    print(f"Catégories d'agence synchronisées avec succès pour {self.dirname}")
            except Exception as e:
                print(f"Erreur lors de la synchronisation des catégories d'agences pour {self.dirname}: {e}")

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
        
        self.app.admin_router.add_router(special_admin_router, url_prefix="")

        # Dedicated router for root-level web routes not belonging to admin
        special_web_router = Router(id="base_web_special", module=self)

        special_web_router.add_route("/static_base_icons", StaticWebController.static_base_icons, methods=["GET"])
        special_web_router.add_route("/static_module_img", StaticWebController.static_module_img, methods=["GET"])
        special_web_router.add_route("/static_org_img", StaticWebController.static_org_img, methods=["GET"])
        special_web_router.add_route("/media/<path:relative_path>", MediaWebController.serve_media, methods=["GET"])
        special_web_router.add_route("/set-language", LanguagesWebController.switch_session_language, methods=["GET"])
        special_web_router.add_route("/set-theme", ThemesWebController.set_user_theme, methods=["GET", "POST"])
        
        self.app.public_router.add_router(special_web_router, url_prefix="")

        # Dedicated routes under root-level /api
        self.app.api_admin_router.add_route("/me", AuthAPIController.me_api, methods=["GET"])
        self.app.api_router.add_route("/login", AuthAPIController.jwt_login_api, methods=["POST","GET"])

    def init_load(self):
        self.init_translation("fr")
        self.add_404_not_found()
        self.add_widgets()
        self.add_navigation()
        self.add_ws_function()
        self.add_middlewares()

        from .components import (
            admin_layout, layout_comp, layout_admin_comp, header_comp, footer_comp,
            layout_admin_sidebar_comp, layout_admin_header_comp, layout_admin_scripts_comp,
            pagination_comp, branch_filter_comp, geo_filter_comp, media_picker_comp,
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
                    {"label": "Ajouter un utilisateur", "icon": "name=person_add&fill=white", "url": "/admin/base/users/add", "required_permission": "base.users:create"},
                    {"label": "Rôles et permissions", "icon": "name=security&fill=white", "url": "/admin/base/users/roles", "required_permission": "base.roles:read"},
                    {"label": "Sessions actives", "icon": "name=devices&fill=white", "url": "/admin/base/users/sessions", "required_permission": "base.users:read"},
                    {"label": "Logs d'activité", "icon": "name=history&fill=white", "url": "/admin/base/users/activity-logs", "required_permission": "base.users:read"},
                ]},
                {"label": "Contacts", "icon": "name=contact_page&fill=white", "url": "/admin/base/contacts", "required_permission": "base.contacts:read"},
                {"label": "Agences", "icon": "name=corporate_fare&fill=white", "url": "/admin/base/branches", "required_permission": "base.branches:read"},
                {"label": "Médiathèque", "icon": "name=perm_media&fill=white", "url": "/admin/base/media", "required_permission": "base.media:read"},
                {"label": "Modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_role": "admin", "children": [
                    {"label": "Tous les modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "required_role": "admin"},
                    {"label": "Ajouter un module", "icon": "name=add&fill=white", "url": "/admin/base/add_module", "required_role": "admin"},
                ]},
                {"label": "Paramètres globaux", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:write", "children": [
                    {"label": "Vue d'ensemble", "icon": "name=tune&fill=white", "url": "/admin/base/settings", "required_permission": "base.settings:write"},
                    {"label": "Licence ERP", "icon": "name=key&fill=white", "url": "/admin/base/settings/license", "required_permission": "base.settings:write"},
                    {"label": "Organisation", "icon": "name=business&fill=white", "url": "/admin/base/settings/org", "required_permission": "base.settings:write"},
                    {"label": "Serveurs SMTP", "icon": "name=mail&fill=white", "url": "/admin/base/settings/smtp", "required_permission": "base.settings:write"},
                    {"label": "Devises", "icon": "name=payments&fill=white", "url": "/admin/base/settings/currencies", "required_permission": "base.settings:write"},
                    {"label": "Taux de change", "icon": "name=currency_exchange&fill=white", "url": "/admin/base/settings/currencies/rates", "required_permission": "base.settings:write"},
                    {"label": "Taxes & Fiscalité", "icon": "name=receipt_long&fill=white", "url": "/admin/base/settings/taxes", "required_permission": "base.settings:write"},
                    {"label": "Géographie", "icon": "name=public&fill=white", "url": "/admin/base/settings/geo", "required_permission": "base.settings:write"},
                    {"label": "Widgets", "icon": "name=widgets&fill=white", "url": "/admin/base/settings/widgets", "required_permission": "base.settings:write"},
                    {"label": "Sites web", "icon": "name=language&fill=white", "url": "/admin/base/settings/web_sites", "required_permission": "base.settings:write"},
                    {"label": "Langues & Traductions", "icon": "name=language&fill=white", "url": "/admin/base/languages", "required_permission": "base.settings:write"},
                    {"label": "Thèmes & Apparence", "icon": "name=palette&fill=white", "url": "/admin/base/themes", "required_permission": "base.settings:write"},
                    {"label": "Serveur Hub MELODI", "icon": "name=cloud_sync&fill=white", "url": "/admin/base/settings/hub", "required_permission": "base.settings:write"},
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
                {"label": "Journaux", "icon": "name=list_alt&fill=white", "url": "/admin/base/logs", "required_role": "admin"},
                {"label": "Design System", "icon": "name=palette&fill=white", "url": "/admin/design-system", "required_role": "admin"}
            ]
        )

    def add_ws_function(self):
        @self.register_ws_function()
        async def ping(params, client):
            import asyncio
            await asyncio.sleep(2)
            await self.app.websocket_manager.broadcast(f"Ping received from client {client.id}")
            await asyncio.sleep(2)
            await self.app.websocket_manager.send_to(client.id, f"Direct response to client {client.id}")
            return {"message": "pong", "received": params}

        @self.register_ws_function("base.ping")
        async def base_ping(params, client):
            import asyncio
            await asyncio.sleep(2)
            await self.app.websocket_manager.broadcast(f"Ping received from client {client.id}")
            await asyncio.sleep(2)
            await self.app.websocket_manager.send_to(client.id, f"Direct response to client {client.id}")
            return {"message": "pong", "received": params}
        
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