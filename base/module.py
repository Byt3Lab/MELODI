from core.module import ApplicationModule, Permission, ContactCategory, BranchCategory
from core.routing import Router, AdminRouter, Request, Response
from core.utils import join_paths, path_exist
import json

# Web Controllers
from base.controllers.web import (
    HomeWebController, AuthWebController, AdminWebController,
    SettingsWebController, ModulesWebController, StaticWebController,
    ContactsWebController, BranchesWebController, TaxesWebController
)

from base.controllers.api import (
    AuthAPIController, ModulesAPIController, SystemAPIController
)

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
            Permission(self, "branches:write", "Gérer les agences")
        ]

    def _get_contact_categories(self):
        return [
            ContactCategory(self, "client", "Client", icon="bi-person-check", color="success"),
            ContactCategory(self, "fournisseur", "Fournisseur", icon="bi-truck", color="warning"),
            ContactCategory(self, "prospect", "Prospect", icon="bi-funnel", color="info"),
            ContactCategory(self, "partenaire", "Partenaire", icon="bi-briefcase", color="primary"),
            ContactCategory(self, "employee", "Employé interne", icon="bi-person-badge", color="secondary"),
            ContactCategory(self, "user", "Utilisateur du système", icon="bi-shield-lock", color="dark"),
            ContactCategory(self, "sous_traitant", "Sous-traitant", icon="bi-person-gear", color="warning"),
            ContactCategory(self, "revendeur", "Revendeur", icon="bi-shop-window", color="success"),
            ContactCategory(self, "investisseur", "Investisseur", icon="bi-cash-coin", color="primary")
        ]

    def _get_branch_categories(self):
        return [
            BranchCategory(self, "head_office", "Siège social", icon="bi-building-fill"),
            BranchCategory(self, "branch", "Succursale / Agence", icon="bi-building"),
            BranchCategory(self, "warehouse", "Entrepôt", icon="bi-archive"),
            BranchCategory(self, "factory", "Usine / Production", icon="bi-cpu"),
            BranchCategory(self, "shop", "Boutique / Point de vente", icon="bi-shop"),
            BranchCategory(self, "office", "Bureau administratif", icon="bi-briefcase"),
            BranchCategory(self, "showroom", "Showroom", icon="bi-bag-check"),
            BranchCategory(self, "storage_center", "Centre de stockage", icon="bi-box-seam")
        ]

    async def run_dev_migrations(self):
        """
        Exécute la création des tables et les migrations de schéma de développement (ALTER TABLE).
        En production, la migration se fait via notre système de migration mis en place.
        """
        # Ensure new DB tables are created
        from base.models.smtp_model import SmtpAccountModel
        from base.models.currency_model import CurrencyModel, ExchangeRateModel
        from base.models import TaxZoneModel, TaxModel, TaxRuleModel
        from core.orm import select, func
        await self.app.db.create_all([SmtpAccountModel, CurrencyModel, ExchangeRateModel, TaxZoneModel, TaxModel, TaxRuleModel])

        # Run schema migrations/alter table for existing tables
        from sqlalchemy import text
        async with self.app.db.get_session() as session:
            try:
                # Add columns to branches
                await session.execute(text("ALTER TABLE m_base_company_branches ADD COLUMN IF NOT EXISTS currency_code VARCHAR(3) DEFAULT 'XAF';"))
                await session.execute(text("ALTER TABLE m_base_company_branches ADD COLUMN IF NOT EXISTS timezone VARCHAR(50) DEFAULT 'Africa/Douala';"))
                await session.execute(text("ALTER TABLE m_base_company_branches ADD COLUMN IF NOT EXISTS tax_zone_id VARCHAR(100);"))
                # Add foreign key constraint to currency_code if not already added
                try:
                    async with session.begin_nested():
                        await session.execute(text("ALTER TABLE m_base_company_branches ADD CONSTRAINT fk_branch_currency FOREIGN KEY (currency_code) REFERENCES ml_base_currencies(code);"))
                except Exception:
                    pass # Ignore if constraint already exists

                # Add foreign key constraint to tax_zone_id if not already added
                try:
                    async with session.begin_nested():
                        await session.execute(text("ALTER TABLE m_base_company_branches ADD CONSTRAINT fk_branch_tax_zone FOREIGN KEY (tax_zone_id) REFERENCES m_base_tax_zones(tax_zone_id);"))
                except Exception:
                    pass # Ignore if constraint already exists
                
                # Add columns to users
                await session.execute(text("ALTER TABLE m_base_users ADD COLUMN IF NOT EXISTS language_code VARCHAR(10) DEFAULT 'fr';"))
                await session.execute(text("ALTER TABLE m_base_users ADD COLUMN IF NOT EXISTS timezone VARCHAR(50);"))
                
                # Add columns to contacts
                await session.execute(text("ALTER TABLE m_base_contacts ADD COLUMN IF NOT EXISTS date_of_birth DATE;"))
                await session.execute(text("ALTER TABLE m_base_contacts ADD COLUMN IF NOT EXISTS url_profil_icon VARCHAR(255);"))
                
                await session.commit()

                # Populate default currencies if table is empty
                stmt = select(func.count()).select_from(CurrencyModel)
                count_res = await session.execute(stmt)
                if count_res.scalar() == 0:
                    session.add_all([
                        CurrencyModel(code='XAF', name='Franc CFA CEMAC', symbol='FCFA'),
                        CurrencyModel(code='EUR', name='Euro', symbol='€'),
                        CurrencyModel(code='USD', name='US Dollar', symbol='$'),
                        CurrencyModel(code='NGN', name='Nigerian Naira', symbol='₦')
                    ])
                    await session.commit()
            except Exception as e:
                print("Error executing migrations and population in base module load:", e)

    async def load(self):
        # En mode développement, on lance les migrations locales de développement.
        # En production, la migration se fait via notre système de migration mis en place.
        if self.app.server.app.debug:
            await self.run_dev_migrations()

        self.init_load()

        self.permissions = self._get_permissions()
        self.contact_categories = self._get_contact_categories()
        self.branch_categories = self._get_branch_categories()
        
        # 1. Register Public (Frontend) Routes
        self.router.add_route("/", HomeWebController.home, methods=["GET"])
        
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
        self.admin_router.add_route("/profile", AdminWebController.profile, methods=["GET"])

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
        self.admin_router.add_route("/branches/view", BranchesWebController.admin_view_branch, methods=["GET"])
        self.admin_router.add_route("/branches/remove-user", BranchesWebController.admin_remove_branch_user, methods=["POST"])
        
        # User active branch switch
        self.admin_router.add_route("/users/switch-branch", BranchesWebController.admin_switch_branch, methods=["POST"])
        
        self.admin_router.add_route("/settings", SettingsWebController.admin_settings, methods=["GET"])
        self.admin_router.add_route("/settings/org", SettingsWebController.admin_settings_org, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/smtp", SettingsWebController.admin_smtp_settings, methods=["GET", "POST"])
        self.admin_router.add_route("/settings/smtp/save", SettingsWebController.admin_smtp_save, methods=["POST"])
        self.admin_router.add_route("/settings/smtp/delete", SettingsWebController.admin_smtp_delete, methods=["POST"])
        self.admin_router.add_route("/settings/widgets", SettingsWebController.settings_widgets, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites", SettingsWebController.settings_web_sites, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites/on", SettingsWebController.settings_web_site_on, methods=["GET"])
        self.admin_router.add_route("/settings/web_sites_clear", SettingsWebController.settings_web_sites_clear, methods=["GET"])

        # Taxes & Fiscal Zones routes
        self.admin_router.add_route("/settings/taxes", TaxesWebController.admin_taxes, methods=["GET"])
        self.admin_router.add_route("/settings/taxes/zone/save", TaxesWebController.admin_save_tax_zone, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/zone/delete", TaxesWebController.admin_delete_tax_zone, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/tax/save", TaxesWebController.admin_save_tax, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/tax/delete", TaxesWebController.admin_delete_tax, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/rule/save", TaxesWebController.admin_save_tax_rule, methods=["POST"])
        self.admin_router.add_route("/settings/taxes/rule/delete", TaxesWebController.admin_delete_tax_rule, methods=["POST"])
        
        self.admin_router.add_route("/modules", ModulesWebController.admin_modules, methods=["GET"])
        self.admin_router.add_route("/modules/off", ModulesWebController.off_module, methods=["GET"])
        self.admin_router.add_route("/modules/on", ModulesWebController.on_module, methods=["GET"])
        self.admin_router.add_route("/modules/delete", ModulesWebController.delete_module, methods=["GET"])
        
        self.admin_router.add_route("/add_module", ModulesWebController.admin_add_module, methods=["GET"])
        self.admin_router.add_route("/notifications", AdminWebController.notifications, methods=["GET"])
        self.admin_router.add_route("/logs", AdminWebController.logs, methods=["GET"])
        self.admin_router.add_route("/update", ModulesWebController.update, methods=["GET"])
        self.admin_router.add_route("/update/module", ModulesWebController.update_module, methods=["GET"])
  
        # 3. Register Admin API Routes (mounted under /api/base)
        self.api_router.add_route("/login", AuthAPIController.login_api, methods=["GET", "POST"])
        self.api_router.add_route("/status", SystemAPIController.status, methods=["GET"])
        self.api_router.add_route("/modules", ModulesAPIController.admin_modules_api, methods=["GET"])
        
        self.api_router.add_route("/install-module", ModulesAPIController.upload_module_to_install, methods=["POST"])
        self.api_router.add_route("/update-module", ModulesAPIController.upload_module_to_update, methods=["POST"])
        self.api_router.add_route("/update-core", ModulesAPIController.upload_core_to_update, methods=["POST"])
        self.api_router.add_route("/off-module", ModulesAPIController.off_module_api, methods=["GET"])
        self.api_router.add_route("/on-module", ModulesAPIController.on_module_api, methods=["GET"])
        self.api_router.add_route("/remove-module", ModulesAPIController.remove_module_api, methods=["GET"])
        self.api_router.add_route("/restart_server", SystemAPIController.restart_server, methods=["GET"])
        
        # 4. Register Root-level Admin Web Routes (/admin/login, /admin/logout etc)
        self.register_special_routes()
        
        self.register_webSite(infos={"name": "base site web", "title": "site par defaut", "description": "site par defaut"})

    async def load_installer(self):
        self.init_load()

        # Web route
        self.router.add_route("/", HomeWebController.home_welcome, methods=["GET"])
        self.router.add_route("/install", AuthWebController.install, methods=["GET"])

        # API installer route
        self.api_router.add_route("/install", SystemAPIController.install_api, methods=["POST"])
        self.api_router.add_route("/install/init-data", SystemAPIController.install_init_data_api, methods=["GET"])

        self.register_webSite(infos={"name": "base site web", "url": "/"})

    def register_special_routes(self):
        # Dedicated router with module=self for correct template resolution
        # Mounted at root level so routes are at /admin/login, not /admin/base/login
        special_admin_router = AdminRouter(id="base_special", module=self)

        special_admin_router.add_route("/support", HomeWebController.home, methods=["GET"])
        special_admin_router.add_route("/documentation", HomeWebController.home, methods=["GET"])
        
        special_admin_router.add_route("/", AdminWebController.admin_dashboard)
        special_admin_router.add_route("/login", AuthWebController.login, methods=["GET", "POST"])
        special_admin_router.add_route("/register", AuthWebController.register, methods=["GET", "POST"])
        special_admin_router.add_route("/logout", AuthWebController.logout)
        special_admin_router.add_route("/forget-password", HomeWebController.home)
        special_admin_router.add_route("/reset-password", HomeWebController.home)
        
        self.app.admin_router.add_router(special_admin_router, url_prefix="")

        # Dedicated router for root-level web routes not belonging to admin
        special_web_router = Router(id="base_web_special", module=self)

        special_web_router.add_route("/static_base_icons", StaticWebController.static_base_icons, methods=["GET"])
        special_web_router.add_route("/static_module_img", StaticWebController.static_module_img, methods=["GET"])
        special_web_router.add_route("/static_org_img", StaticWebController.static_org_img, methods=["GET"])
        
        self.app.public_router.add_router(special_web_router, url_prefix="")

    def init_load(self):
        self.init_translation("fr")
        self.add_404_not_found()
        self.add_widgets()
        self.add_navigation()
        self.add_ws_function()
        self.add_middlewares()
        self.add_context_processor(self.inject_user_context)

    async def inject_user_context(self):
        """
        Injecte dans tous les templates Jinja2 :
            - current_user      : dict complet du payload utilisateur (ou None)
            - is_authenticated  : bool — True si une session utilisateur est active
            - user_role         : str  — rôle de l'utilisateur (ex. 'admin', 'user') ou None
            - user_permissions  : list — liste des permissions de l'utilisateur ou []
            - has_permission    : func — fonction utilitaire pour vérifier une permission
        """
        from quart import session
        from core.utils import check_user_permission
        
        raw = session.get("user_payload")
        if raw:
            try:
                user = json.loads(raw) if isinstance(raw, str) else raw
            except (ValueError, TypeError):
                user = None
        else:
            user = None

        user_perms = []
        if user and self.app and self.app.cache:
            user_permissions_cache = self.app.cache.get("user_permissions") or {}
            user_perms = user_permissions_cache.get(user.get("user_id"), [])

        def has_permission(permission: str) -> bool:
            return check_user_permission(user, permission, self.app)

        def redirect_to_login():
            return " <script> window.location.href = '/admin/login'; </script> "

        return {
            "app_version": self.app.config.APP_VERSION if self.app else "1.0",
            "current_user":          user,
            "user_is_authenticated":  user is not None,
            "user_role":             user.get("role") if user else None,
            "user_is_sudo":             user.get("is_sudo") if user else None,
            "user_permissions":      user_perms,
            "has_permission":        has_permission,
            "redirect": redirect_to_login
        }

    def add_404_not_found(self):
        PATH_DIR_BASE_MODULE = self.app.config.PATH_DIR_BASE_MODULE
        self.app.config.path_template_404_not_found = join_paths(PATH_DIR_BASE_MODULE, 'templates', 'base', '404.html')
        
    def add_widgets(self):
        self.register_dashboard_widget(
            title="Base Widget",
            component=self.render_widget_template("dashboard"),
            dimensions={"w": 4, "h": 2},
            priority=10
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
                {"label": "Tableau de bord", "icon": "name=dashboard&fill=white", "url": "/admin/base"},
                {"label": "Utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users", "children": [
                    {"label": "Tous les utilisateurs", "icon": "name=people&fill=white", "url": "/admin/base/users"},
                    {"label": "Ajouter un utilisateur", "icon": "name=person_add&fill=white", "url": "/admin/base/users/add"},
                    {"label": "Rôles et permissions", "icon": "name=security&fill=white", "url": "/admin/base/users/roles"},
                    {"label": "Sessions actives", "icon": "name=devices&fill=white", "url": "/admin/base/users/sessions"},
                    {"label": "Logs d'activité", "icon": "name=history&fill=white", "url": "/admin/base/users/activity-logs"},
                ]},
                {"label": "Contacts", "icon": "name=contact_page&fill=white", "url": "/admin/base/contacts"},
                {"label": "Agences", "icon": "name=corporate_fare&fill=white", "url": "/admin/base/branches"},
                {"label": "Modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules", "children": [
                    {"label": "Tous les modules", "icon": "name=extension&fill=white", "url": "/admin/base/modules"},
                    {"label": "Ajouter un module", "icon": "name=add&fill=white", "url": "/admin/base/add_module"},
                ]},
                {"label": "Paramètres globaux", "icon": "name=tune&fill=white", "url": "/admin/base/settings"},
                {"label": "Mise à jour de l'application", "icon": "name=update&fill=white", "url": "/admin/base/update"}
            ]
        )
        
        # System with Permissions and Sub-menus
        self.register_navigation(
            label="Système",
            icon="name=settings_applications&fill=white",
            priority=40,
            required_role="admin",
            children=[
                {"label": "Paramètres", "icon": "name=settings&fill=white", "url": "/admin/base/settings"},
                {"label": "Journaux", "icon": "name=list_alt&fill=white", "url": "/admin/base/logs"}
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
        from base.middlewares import auth_required_middleware, guest_only_middleware, admin_only_middleware

        self.register_middlewares({
            "auth_required": auth_required_middleware,
            "guest_only": guest_only_middleware,
            "admin_only": admin_only_middleware,
        })
        
module = Base(
    name="base", 
    router_name="base", 
)