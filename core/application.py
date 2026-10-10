from core.routing import Router, Dispatcher, AdminDispatcher, AdminRouter   
from core.utils import TimerManager, HookManager, MiddlewareManager, path_exist, read_file, WebSiteManager
from core.component import Registry
from core.module import ModuleManager
from core.server import Server
from core.db import DataBase
from core.config import Config
from core.file_management import Storage
from core.cache import Cache
from core.websocket import WebSocketManager
from core.email import EmailManager
from core.db.migration import Migration
from core.prefix_table import PrefixTable
from core.page_builder import ComponentRegistry

from core.tasks import TaskManager

class Application:
    def __init__(self):
        self.env = "dev"
        self.running_port = None
        self.process_manager_port = None
        self.process_manager_token = None
        self.websocket_port = None
        self.websocket_secret = None
        self.server = Server()
        self.init()

    @property
    def sidecar_port(self):
        return self.process_manager_port

    @sidecar_port.setter
    def sidecar_port(self, value):
        self.process_manager_port = value

    @property
    def sidecar_token(self):
        return self.process_manager_token

    @sidecar_token.setter
    def sidecar_token(self, value):
        self.process_manager_token = value

    def init(self):
        self.config = Config()
        self.prefix_table = PrefixTable()
        self._init_components()

    def _init_components(self):
        try:
            self.db = DataBase(self)
            self.migration = Migration(self)
        except Exception as e:
            from core.utils.log import log
            log("Database connection error: " + str(e))
            print("Database connection error:", e)
            return
        
        self.admin_router = AdminRouter(id="admin")
        self.api_admin_router = AdminRouter(id="api_admin", type_router="api")
        self.api_router = Router(id="api", type_router="api")
        self.public_router = Router(id="public")

        self.website_manager = WebSiteManager(app=self)

        self.hook_manager = HookManager()
        self.timer_manager = TimerManager()
        self.module_manager = ModuleManager(app=self)
        self.middleware_manager = MiddlewareManager()
        self.websocket_manager = WebSocketManager(app=self)
        self.email_manager = EmailManager(self)
        from core.mail import MailService
        self.mail_service = MailService(app=self)
        self.registry = Registry(app=self)
        self.storage = Storage(app=self)
        self.task_manager = TaskManager(active_backend_name=self.config.TASK_BACKEND, app=self)
        self.app_is_installed = self.config.is_installed()
        self.app_is_installing = self.config.is_installing()
        self.user_sudo_exist = False
        self.cache = Cache()
        self.list_404_pages = {}
        self.component_registry = ComponentRegistry()
        self.server.set_secret_key(self.config.secret_key)
        
        self.default_global_template_context = {
            "registry": self.registry
        }

        self.server.before_serving(self.build)
        self.server.before_serving(self.inject_org_settings)
        self.server.before_serving(self.websocket_manager.start)

    def restart(self):
        import scripts.stop
        from core.utils import get_service_name
        port = getattr(self, "running_port", 3000)
        env = getattr(self, "env", "dev")
        scripts.stop.stop(port=port, env=env, service_name=get_service_name())
        import scripts.start
        scripts.start.start(port=port, env=env, service_name=get_service_name())

    def stop(self):
        pm_enabled = getattr(self.config, "PROCESS_MANAGER_ENABLED", None)
        if pm_enabled is None:
            pm_enabled = getattr(self.config, "SIDECAR_ENABLED", "true")
        if str(pm_enabled).lower() in ["false", "0", "off", "disabled"]:
            print("[Melodi] Process Manager is disabled. Server stop from dashboard/API is prevented. Access server directly.")
            return False
        import scripts.stop
        from core.utils import get_service_name
        port = getattr(self, "running_port", 3000)
        env = getattr(self, "env", "dev")
        scripts.stop.stop(port=port, env=env, service_name=get_service_name())
        return True

    def reload(self):
        pm_enabled = getattr(self.config, "PROCESS_MANAGER_ENABLED", None)
        if pm_enabled is None:
            pm_enabled = getattr(self.config, "SIDECAR_ENABLED", "true")
        if str(pm_enabled).lower() in ["false", "0", "off", "disabled"]:
            print("[Melodi] Process Manager is disabled. Reloading from dashboard is prevented.")
            return {
                "status": "error",
                "message": "Le Process Manager est désactivé. Le rechargement et l'arrêt depuis le tableau de bord ne sont plus disponibles. Veuillez accéder directement au serveur."
            }
        from scripts.reload import reload
        port = self.process_manager_port or ((self.running_port + 1) if self.running_port else 8001)
        token = self.process_manager_token or "melodi_secret_token_123"
        return reload(port, token)

    async def inject_org_settings(self):

        logo_path = "/static/base/melodi.png"
        favicon_url = "/static/base/icon.png"
        org_name = "MELODI"
        try:
            base_module = self.module_manager.modules.get("base")
            if base_module:
                from base.repositories.setting_repository import SettingRepository
                from base.repositories.branch_repository import BranchRepository
                repo = SettingRepository(base_module)
                branch_repo = BranchRepository(base_module)
                
                settings = await repo.get_all_settings()

                # Sync advanced settings to app.config
                pm_mode = settings.get("process_manager_mode") or settings.get("sidecar_mode")
                if pm_mode:
                    self.config.PROCESS_MANAGER_MODE = pm_mode
                    self.config.SIDECAR_MODE = pm_mode

                pm_enabled = settings.get("process_manager_enabled") or settings.get("sidecar_enabled")
                if pm_enabled:
                    self.config.PROCESS_MANAGER_ENABLED = pm_enabled
                    self.config.SIDECAR_ENABLED = pm_enabled

                custom_pm_module = settings.get("custom_process_manager_module") or settings.get("custom_sidecar_module")
                if custom_pm_module:
                    self.config.CUSTOM_PROCESS_MANAGER_MODULE = custom_pm_module
                    self.config.CUSTOM_SIDECAR_MODULE = custom_pm_module

                custom_pm_url = settings.get("custom_process_manager_url") or settings.get("custom_sidecar_url")
                if custom_pm_url:
                    self.config.CUSTOM_PROCESS_MANAGER_URL = custom_pm_url
                    self.config.CUSTOM_SIDECAR_URL = custom_pm_url

                if "websocket_mode" in settings:
                    self.config.WEBSOCKET_MODE = settings["websocket_mode"]
                if "websocket_host" in settings:
                    self.config.WEBSOCKET_HOST = settings["websocket_host"]
                if "websocket_port" in settings and settings["websocket_port"].isdigit():
                    self.websocket_port = int(settings["websocket_port"])
                if "custom_websocket_module" in settings:
                    self.config.CUSTOM_WEBSOCKET_MODULE = settings["custom_websocket_module"]
                if "custom_websocket_url" in settings:
                    self.config.CUSTOM_WEBSOCKET_URL = settings["custom_websocket_url"]
                if "mode_storage" in settings:
                    self.config.TYPE_STORAGE = settings["mode_storage"]
                if "aws_access_key_id" in settings:
                    self.config.AWS_ACCESS_KEY_ID = settings["aws_access_key_id"]
                if "aws_secret_access_key" in settings:
                    self.config.AWS_SECRET_ACCESS_KEY = settings["aws_secret_access_key"]
                if "aws_bucket_name" in settings:
                    self.config.AWS_BUCKET_NAME = settings["aws_bucket_name"]
                if "aws_region" in settings:
                    self.config.AWS_REGION = settings["aws_region"]
                if "aws_endpoint_url" in settings:
                    self.config.AWS_ENDPOINT_URL = settings["aws_endpoint_url"]
                if "gcs_bucket_name" in settings:
                    self.config.GCS_BUCKET_NAME = settings["gcs_bucket_name"]
                if "gcs_credentials_path" in settings:
                    self.config.GOOGLE_APPLICATION_CREDENTIALS = settings["gcs_credentials_path"]
                if "custom_storage_module" in settings:
                    self.config.CUSTOM_STORAGE_MODULE = settings["custom_storage_module"]
                if "mode_cache" in settings:
                    self.config.MODE_CACHE = settings["mode_cache"]
                if "redis_host" in settings:
                    self.config.REDIS_HOST = settings["redis_host"]
                if "redis_port" in settings:
                    self.config.REDIS_PORT = settings["redis_port"]
                if "redis_password" in settings:
                    self.config.REDIS_PASSWORD = settings["redis_password"]
                if "redis_db" in settings:
                    self.config.REDIS_DB = settings["redis_db"]
                if "custom_cache_module" in settings:
                    self.config.CUSTOM_CACHE_MODULE = settings["custom_cache_module"]
                if "mode_email" in settings:
                    self.config.EMAIL_MODE = settings["mode_email"]
                if "custom_email_module" in settings:
                    self.config.CUSTOM_EMAIL_MODULE = settings["custom_email_module"]
                if "task_backend" in settings:
                    self.config.TASK_BACKEND = settings["task_backend"]
                if "celery_broker_url" in settings:
                    self.config.CELERY_BROKER_URL = settings["celery_broker_url"]
                if "celery_result_backend" in settings:
                    self.config.CELERY_RESULT_BACKEND = settings["celery_result_backend"]
                if "custom_task_module" in settings:
                    self.config.CUSTOM_TASK_MODULE = settings["custom_task_module"]

                self.task_manager.reload_backend(self.config.TASK_BACKEND)

                if settings.get("org_logo_url") or settings.get("org_logo_path"):
                    logo_path = settings.get("org_logo_url") or settings.get("org_logo_path")
                
                if settings.get("org_favicon_url"):
                    favicon_url = settings.get("org_favicon_url")
                elif settings.get("org_logo_url"):
                    favicon_url = settings.get("org_logo_url")
                
                org_branch_id = settings.get("org_branch_id")
                if org_branch_id:
                    branch = await branch_repo.get_branch_by_id(org_branch_id)
                    if branch:
                        org_name = branch.name

                org_theme = settings.get("org_theme", "melodi")
                from base.services.theme_service import ThemeService
                theme_service = ThemeService(base_module)
                await theme_service.sync_with_theme_manager()
        except Exception:
            org_theme = "melodi"
            pass
        self.default_global_template_context.update(dict(org_name=org_name, org_logo_path=logo_path, org_favicon_url=favicon_url, org_theme=org_theme))

    async def build(self): 
        if not self.app_is_installed:
            await self.build_installer()
            return
        
        db_connected = await self.test_database_connexion()
        if not db_connected:
            await self.build_error_database_connexion()
            return
        
        self.user_sudo_exist = await self.verify_user_sudo_exist()
        
        if not self.user_sudo_exist:
            if self.app_is_installing:
                try:
                    await self.build_finish_install()
                    return
                except Exception:
                    # self.stop()
                    return

            self.app_is_installed = False
            await self.build_installer()
            return

        self.user_sudo_exist = True

        from base.module import module as base_module

        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        
        await base_module.load()

        # Synchroniser les permissions et les catégories du module de base
        await base_module.sync_permissions()
        await base_module.sync_contact_categories()
        await base_module.sync_branch_categories()
        
        await self.module_manager.load_modules()

        base_module._run()

        self.module_manager.run_modules()
        
        # Initialiser le cache des rôles et permissions
        await self.init_rbac_cache()

        self.register_routers()

    async def build_installer(self):
        from base.module import module as base_module
        
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_installer()
        base_module._run()

        self.register_routers()

    async def build_error_database_connexion(self):
        from base.module import module as base_module
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_error_database_connexion()
        base_module._run()
        self.register_routers()
            
    async def build_finish_install(self):
        from base.module import module as base_module
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_finish_install()
        base_module._run()
        self.register_routers()
        
    @property
    def running_port(self):
        if hasattr(self, "_running_port") and self._running_port is not None:
            return self._running_port
        return self.config.PORT

    @running_port.setter
    def running_port(self, value):
        self._running_port = value

    def run(self, host="0.0.0.0", port=5000, debug=True):
        self._running_port = port
        self.server.run(host=host, port=port, debug=debug)

    def get_server(self):
        return self.server.get_app()

    def register_routers(self):
        self.public_router.add_router(self.website_manager.get_active_router())

        from base.middlewares import jwt_auth_middleware, auth_required_middleware
        self.api_admin_router.add_middleware(jwt_auth_middleware)
        # self.admin_router.add_middleware(auth_required_middleware)

        public_dispatcher = Dispatcher(self, router=self.public_router)
        admin_dispatcher = AdminDispatcher(self, admin_router=self.admin_router)
        api_dispatcher = Dispatcher(self, router=self.api_router, type_dispatcher="api")
        api_admin_dispatcher = AdminDispatcher(self, admin_router=self.api_admin_router, type_dispatcher="api_admin")
        
        self.server.set_dispatcher(public_dispatcher, "public")
        self.server.set_dispatcher(admin_dispatcher, "admin")
        self.server.set_dispatcher(api_dispatcher, "api")
        self.server.set_dispatcher(api_admin_dispatcher, "api_admin")

    def register_route_not_found(self): 
        pass

    def register_404_page(self, module_name: str, handler):
        self.list_404_pages[module_name] = handler

    async def render_404_page(self, request, response):
        active_site = self.website_manager.site_active
        handler = self.list_404_pages.get(active_site)
        if not handler:
            handler = self.list_404_pages.get("base")
        
        if callable(handler):
            return await handler(request, response)
        elif isinstance(handler, str):
            response.status = 404
            old_module = response.module
            response.module = None
            try:
                content = await response.render_template(handler)
            finally:
                response.module = old_module
            return await response.send_response(content)
            
        response.status = 404
        return await response.send_response("Page Not Found")

    async def test_database_connexion(self):
        try:
            self.db.init_database()
            async with self.db.get_session() as session:
                from sqlalchemy import text
                await session.execute(text("SELECT 1"))
            return True
        except Exception as e:
            from core.utils.log import log
            log("Database connection test failed: " + str(e))
            print("Database connection test failed:", e)
            return False

    async def verify_user_sudo_exist(self):
        from base.config import BaseTables

        try:
            query = f"SELECT user_id from {BaseTables.USERS} WHERE is_sudo = true LIMIT 1;"
            res = await self.db.execute(query)
                
            if len(res) > 0:
                return True
        except Exception as e:
            print("Database connection error:", e)
            return False
        return False

    def get_contact_roles(self):
        roles = []
        for module in self.module_manager.modules.values():
            if hasattr(module, "contact_categories") and module.contact_categories:
                roles.extend(module.contact_categories)
            elif hasattr(module, "contact_roles") and module.contact_roles:
                roles.extend(module.contact_roles)
        return roles

    def get_contact_categories(self):
        return self.get_contact_roles()

    def get_branch_types(self):
        types = []
        for module in self.module_manager.modules.values():
            if hasattr(module, "branch_categories") and module.branch_categories:
                types.extend(module.branch_categories)
            elif hasattr(module, "branch_types") and module.branch_types:
                types.extend(module.branch_types)
        return types

    def get_branch_categories(self):
        return self.get_branch_types()

    async def init_rbac_cache(self):
        """Initialise le cache des rôles et des permissions."""
        from base.models.role_model import RoleModel, RolePermissionModel, UserRoleModel, RoleInheritanceModel
        from base.models.permission_model import PermissionModel
        from core.orm import select

        role_permissions = {}
        user_permissions = {}
        role_inheritance = {} # parent -> list of children

        try:
            async with self.db.get_session() as session:
                # 1. Charger l'héritage des rôles
                stmt = select(RoleInheritanceModel)
                res = await session.execute(stmt)
                for ri in res.scalars().all():
                    if ri.parent_role_id not in role_inheritance:
                        role_inheritance[ri.parent_role_id] = []
                    role_inheritance[ri.parent_role_id].append(ri.child_role_id)

                # 2. Charger les rôles et leurs permissions directes
                stmt = select(RoleModel)
                res = await session.execute(stmt)
                roles = {r.role_id: r.slug for r in res.scalars().all()}

                stmt = select(RolePermissionModel)
                res = await session.execute(stmt)
                role_perms_list = list(res.scalars().all())

                # Mapper les permissions directes par rôle slug
                direct_role_permissions = {}
                for rp in role_perms_list:
                    role_slug = roles.get(rp.role_id)
                    if role_slug:
                        if role_slug not in direct_role_permissions:
                            direct_role_permissions[role_slug] = set()
                        direct_role_permissions[role_slug].add(rp.permission_id)

                # 3. Résoudre l'héritage (calculer toutes les permissions héritées récursivement)
                def get_all_permissions_for_role(role_id, visited=None):
                    if visited is None:
                        visited = set()
                    if role_id in visited:
                        return set()
                    visited.add(role_id)
                    
                    role_slug = roles.get(role_id)
                    perms = set(direct_role_permissions.get(role_slug, []))

                    children = role_inheritance.get(role_id, [])
                    for child_id in children:
                        perms.update(get_all_permissions_for_role(child_id, visited))
                    return perms

                # Remplir le cache des rôles
                for r_id, r_slug in roles.items():
                    role_permissions[r_slug] = list(get_all_permissions_for_role(r_id))

                # Stocker dans le cache global
                self.cache.set("role_permissions", role_permissions)

                # 4. Charger le cache utilisateur (user_id -> list of permissions)
                stmt = select(UserRoleModel)
                res = await session.execute(stmt)
                user_roles_list = list(res.scalars().all())

                for ur in user_roles_list:
                    u_id = ur.user_id
                    r_id = ur.role_id
                    r_slug = roles.get(r_id)
                    if r_slug:
                        if u_id not in user_permissions:
                            user_permissions[u_id] = set()
                        user_permissions[u_id].update(role_permissions.get(r_slug, []))

                # Convertir les sets en listes pour le stockage en cache
                final_user_permissions = {u_id: list(perms) for u_id, perms in user_permissions.items()}
                self.cache.set("user_permissions", final_user_permissions)

                # 5. Charger le cache des agences de l'utilisateur (user_id -> list of branch_ids)
                from base.models.branch_model import UserBranchModel
                user_branches = {}
                stmt = select(UserBranchModel)
                res = await session.execute(stmt)
                user_branches_list = list(res.scalars().all())
                for ub in user_branches_list:
                    if ub.user_id not in user_branches:
                        user_branches[ub.user_id] = []
                    user_branches[ub.user_id].append(ub.branch_id)
                self.cache.set("user_branches", user_branches)

                # 6. Charger le cache des rôles de l'utilisateur (user_id -> list of role slugs)
                user_roles = {}
                for ur in user_roles_list:
                    u_id = ur.user_id
                    r_slug = roles.get(ur.role_id)
                    if r_slug:
                        if u_id not in user_roles:
                            user_roles[u_id] = []
                        user_roles[u_id].append(r_slug)
                self.cache.set("user_roles", user_roles)

                print("Cache RBAC initialisé avec succès")
        except Exception as e:
            print(f"Erreur lors de l'initialisation du cache RBAC: {e}")