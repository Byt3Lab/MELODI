from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any, Callable, TypedDict
from core.routing import Router
from core.utils import join_paths, path_exist, Translation, read_file
from core.utils.log import log

if TYPE_CHECKING:
    from core.application import Application

class IntegrationInfo(TypedDict):
    is_installed: bool
    is_active: bool
    is_loaded: bool
    is_compatible: bool
    constraints: str | None
    integration_is_done: bool

class Permission:
    def __init__(
        self,
        module: Module,
        permission_name: str,
        description: str | None = None,
        title_key: str | None = None,
        description_key: str | None = None,
        title: str | None = None
    ):
        self.module = module
        self.name = permission_name
        self.id = f"{module.dirname}.{permission_name}" if getattr(module, "dirname", None) else permission_name
        self.title_key = title_key
        self.description_key = description_key
        self.title = title or permission_name
        self.description = description if description is not None else ("Permission " + self.id)

class RoleDefinition:
    def __init__(
        self,
        module: Module,
        slug: str,
        name: str | None = None,
        description: str | None = None,
        title_key: str | None = None,
        description_key: str | None = None,
        permissions: list[str] | None = None,
        is_system: bool = False
    ):
        self.module = module
        self.slug = slug
        self.name = name or slug
        self.description = description or ""
        self.title_key = title_key
        self.description_key = description_key
        self.permissions = permissions or []
        self.is_system = is_system

# Alias pour flexibilité
Role = RoleDefinition

class ContactCategory:
    def __init__(self, module: Module, slug: str, name: str, icon: str | None = None, color: str | None = None):
        self.module = module
        self.slug = slug
        self.name = name
        self.icon = icon
        self.color = color or "secondary"

class BranchCategory:
    def __init__(
        self,
        module: Module,
        slug: str,
        name: str,
        icon: str | None = None,
        title_key: str | None = None,
        description_key: str | None = None,
        description: str | None = None
    ):
        self.module = module
        self.slug = slug
        self.name = name
        self.icon = icon
        self.title_key = title_key
        self.description_key = description_key
        self.description = description or ""

class Module:
    def __init__(self, name:str, type_module:str, router_name:str):
        self.name: str = name
        self.dirname: str = ""
        self.type_module:str = type_module
        self.app:Application | None = None
        self.translation = None
        self.router_name = router_name
        self.admin_router:Router | None = None
        self.api_admin_router:Router | None = None
        self.api_router:Router | None = None
        self.router:Router | None = None
        self.prefix_table = ""
        self.integration:dict[str, IntegrationInfo] = {}
        self.data_context = {}
        self.module_template_context = {}

    def module_is_installed(self, module_name:str|None=None) -> bool:
        return self.app.module_manager.isInstall(module_name)
    
    def module_is_active(self, module_name:str|None=None) -> bool:
        return self.app.module_manager.isOn(module_name)

    def module_is_loaded(self, module_name:str|None=None) -> bool:
        return self.app.module_manager.isLoad(module_name)

    async def run_func_when_module_loaded(self, func:Callable, module_name:str):
        async def wrapper():
            if module_name in self.integration:
                self.integration[module_name]["is_loaded"] = True
                self.integration[module_name]["integration_is_done"] = True
            
            if inspect.iscoroutinefunction(func):
                await func()
            else:
                func()

        await self.app.module_manager.run_func_when_module_loaded(wrapper, module_name)

    async def integration_with_module(self, module_name:str, func:Callable, contraints:str|None=None):
        if module_name not in self.integration:
            self.integration[module_name] = {
                "is_installed": self.module_is_installed(module_name),
                "is_active": self.module_is_active(module_name),
                "is_loaded": self.module_is_loaded(module_name),
                "is_compatible": self.check_compatibility_module_version(module_name, contraints) if contraints is not None else True,
                "contraints": contraints,
                "integration_is_done": False
            }

        if self.integration[module_name]["is_installed"] and self.integration[module_name]["is_active"] and self.integration[module_name]["is_compatible"]:
            print(f"Integration request with module: {module_name}")

            await self.run_func_when_module_loaded(func, module_name)

    def get_module_infos(self, module_name:str|None=None) -> dict:
        if module_name is None:
            module_name = self.dirname
        return self.app.module_manager.get_module_infos(module_name)

    def check_compatibility_module_version(self, module_name:str|None=None, contraints:str|None=None) -> bool:
        if module_name is None:
            module_name = self.dirname
        
        infos = self.get_module_infos(module_name)
        if infos is None:
            return False
            
        version_module = infos.get("version", None)
        if version_module is None:
            return False

        return self.app.module_manager.check_compatibility(contraints, version_module)

    def init_translation(self, default_lang:str):
        path_dir = []

        if self.dirname == "base":
            path_dir = [self.app.config.PATH_DIR_BASE_MODULE, "langs"]
        else:
            path_dir = [self.app.config.PATH_DIR_MODULES, self.dirname, "langs"]

        self.translation = Translation(path_dir, default_lang)

    def load(self):
        pass

    def stop(self):
        print(f"Stopping module {self.name}")
        pass

    def init(self, app:Application, dirname:str):
        self.app = app
        self.dirname = dirname
        self.prefix_table = app.prefix_table.get(module_name=self.dirname)
        self.init_translation(default_lang=self.app.config.LANG)
        
        if self.dirname == "base":
            path_template_folder = join_paths(self.app.config.PATH_DIR_BASE_MODULE, "templates")
        else:
            path_template_folder = join_paths(self.app.config.PATH_DIR_MODULES, self.dirname, "templates")

        if not path_exist(path_template_folder):
            path_template_folder = None

        router_name = f'{self.type_module}_{self.dirname}'
        self.router = Router(id=router_name, module=self)
        self.admin_router = Router(id=f'{self.router_name}_admin', module=self)
        self.api_router = Router(id=f'{self.router_name}_api', module=self)
        self.api_admin_router = Router(id=f'{self.router_name}_api_admin', type_router="api", module=self)

    def _run(self): 
        if self.app is None:
            raise ValueError("Application instance is not set for the module.")
        prefix_url = self.dirname
        
        self.app.api_router.add_router(self.api_router, url_prefix=prefix_url)
        self.app.api_admin_router.add_router(self.api_admin_router, url_prefix=prefix_url)
        self.app.admin_router.add_router(self.admin_router, url_prefix=prefix_url)
        if hasattr(self.app, 'public_router') and self.app.public_router is not None:
            self.app.public_router.add_router(self.router, url_prefix=prefix_url)

        if self.dirname == "base":
            path_dir_static = join_paths(self.app.config.PATH_DIR_BASE_MODULE, "static")
            path_dir_melodijs = join_paths(self.app.config.PATH_DIR_BASE_MODULE, "melodijs")
        else:
            path_dir_static = join_paths(self.app.config.PATH_DIR_MODULES, self.dirname, "static")
            path_dir_melodijs = join_paths(self.app.config.PATH_DIR_MODULES, self.dirname, "melodijs")

        if path_exist(path_dir_melodijs):
            self.app.server.serve_static_templates_melodijs_directory(name=f'{self.type_module}_{self.dirname}', prefix_path=prefix_url, path_directory=path_dir_templates_melodijs)

        if path_exist(path_dir_static):    
            self.app.server.serve_static_directory(name=f'{self.type_module}_{self.dirname}', prefix_path=prefix_url, path_directory=path_dir_static)


    def get_router(self)->Router:
        return self.router
    
    def get_api_router(self)->Router:
        return self.api_router
    
    def get_admin_router(self)->Router:
        return self.admin_router
    
    def register_webSite(self, infos:dict|None=None):
        self.app.website_manager.register_site(module_name=self.dirname, router=self.router, infos=infos)

    def register_auth_filter(
        self,
        id: str,
        hook_name: str,
        func: Callable,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True
    ):
        """Enregistre un filter hook d'authentification contrôlable (activable/désactivable) pour une action d'auth (ex: auth.before_login, auth.after_login)."""
        if hasattr(self.app, "auth_manager") and self.app.auth_manager:
            self.app.auth_manager.register_filter(
                id=id,
                hook_name=hook_name,
                func=func,
                priority=priority,
                label=label,
                default_enabled=default_enabled,
                module_name=self.dirname
            )

    def register_auth_middleware(
        self,
        id: str,
        action: str,
        middleware: Callable,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True
    ):
        """Enregistre un middleware de sécurité/validation pour une action d'authentification (ex: login, register)."""
        if hasattr(self.app, "auth_manager") and self.app.auth_manager:
            self.app.auth_manager.register_middleware(
                id=id,
                action=action,
                middleware=middleware,
                priority=priority,
                label=label,
                default_enabled=default_enabled,
                module_name=self.dirname
            )

    def register_auth_extension(
        self,
        id: str,
        action: str,
        slot: str,
        component: Any,
        scripts: list[str] | None = None,
        styles: list[str] | None = None,
        priority: int = 10,
        label: str = "",
        default_enabled: bool = True
    ):
        """Enregistre un composant/widget injecté dans un slot d'une page d'authentification (ex: before_submit, after_submit)."""
        if hasattr(self.app, "auth_manager") and self.app.auth_manager:
            self.app.auth_manager.register_extension(
                id=id,
                action=action,
                slot=slot,
                component=component,
                scripts=scripts,
                styles=styles,
                priority=priority,
                label=label,
                default_enabled=default_enabled,
                module_name=self.dirname
            )

    def register_404_page(self, handler):
        self.app.register_404_page(self.dirname, handler)

    def register_middlewares(self, middlewares:dict[str, Callable]):
        self.app.middleware_manager.register_middlewares(module_name=self.dirname, middlewares=middlewares)
        
    def get_middlewares(self, module_name:str|None=None) -> dict[str, Callable]|None:
        if module_name is None:
            module_name = self.dirname
        return self.app.middleware_manager.get_module_middlewares(module_name=module_name)
    
    def get_middleware(self, middleware:str, module_name:str|None=None) -> Callable|None:
        if module_name is None:
            module_name = self.dirname
        return self.app.middleware_manager.get_middleware(module_name=module_name, middleware=middleware)

    def add_event_listener(self, target_module: str, event_name: str, listener: Callable):
        """S'abonne à un événement émis par un autre module."""
        if target_module == self.dirname:
            raise ValueError("Un module ne peut pas s'abonner à ses propres événements.")
        self.app.hook_manager.event_listener.add(target_module, event_name, listener)

    async def notify_event_listener(self, event_name: str, data: Any = None):
        """Déclenche un événement propre à ce module."""
        await self.app.hook_manager.event_listener.notify(self.dirname, event_name, data)

    def add_filter(self, target_module: str, hook_name: str, hook: Callable):
        """S'abonne à un hook exposé par un autre module."""
        if target_module == self.dirname:
            raise ValueError("Un module ne peut pas s'abonner à ses propres hooks.")
        self.app.hook_manager.filter.register(target_module, hook_name, hook)

    async def execute_filter(self, hook_name: str, payload=None):
        """Déclenche un hook pour informer le reste de l'application."""
        # Un module déclenche toujours ses propres hooks
        return await self.app.hook_manager.filter.execute(self.dirname, hook_name, payload)

    def add_action(self, action_name: str, action: Callable):
        """Enregistre une nouvelle action disponible pour ce module."""
        # Un module ne devrait enregistrer des actions que pour lui-même
        self.app.hook_manager.action.register(self.dirname, action_name, action)

    async def execute_action(self, target_module: str, action_name: str, payload:dict):
        """Demande l'exécution d'une action appartenant à un autre module."""
        if target_module == self.dirname:
            raise ValueError("Un module ne peut pas exécuter ses propres actions.")
        # On exige le module cible
        return await self.app.hook_manager.action.execute(target_module, action_name, payload)

    async def register_virtual_fk(
        self,
        target_module: str,
        hook_name: str,
        source_table: str,
        source_column: str,
        target_table: str = "",
        target_column: str = "id",
        on_delete: str = "RESTRICT",
        description: str = "",
        contraints: str | None = None,
    ) -> None:
        """
        Déclare une clé étrangère virtuelle en RAM vers un autre module et
        attache automatiquement le Filter Hook transactionnel `before_delete`.
        """
        if target_module == self.dirname:
            raise ValueError("Une clé étrangère virtuelle inter-modules doit cibler un autre module.")

        if not hasattr(self.app, "virtual_fks") or self.app.virtual_fks is None:
            from core.db.virtual_fk import VirtualFKRegistry
            self.app.virtual_fks = VirtualFKRegistry(self.app)

        resolved_target_table = target_table or hook_name.split(".")[0]
        fk = self.app.virtual_fks.register(
            source_module=self.dirname,
            source_table=source_table,
            source_column=source_column,
            target_module=target_module,
            target_table=resolved_target_table,
            target_column=target_column,
            on_delete=on_delete,
            hook_name=hook_name,
            description=description,
        )
        handler = self.app.virtual_fks.build_delete_handler(fk)

        async def _attach_virtual_fk():
            self.add_filter(target_module, hook_name, handler)

        await self.integration_with_module(target_module, _attach_virtual_fk, contraints=contraints)

    def translate(self, filename:list[str]|str, keys:list[str]|str, lang:str|None = None, ):
        if self.translation == None:
            return {}
        return self.translation.translate(filename, keys, lang)

    def t(self, key: str, default: str | None = None, filename: str | None = None, lang: str | None = None, context: dict | None = None) -> str:
        """Traduit une clé unique avec fallback et interpolation de context [cle]."""
        if self.translation is None:
            from core.utils.translation import interpolate
            fallback_val = default if default is not None else key
            return interpolate(str(fallback_val), context)
        return self.translation.t(key, default=default, filename=filename, lang=lang, context=context)
    
    def run_background_task(self, func:Callable, *args, **kwargs):
        self.app.server.app.add_background_task(func, *args, **kwargs)

    # ------------------------------------------------------------------
    # Contribution Registry (Plugin-Base architecture)
    # ------------------------------------------------------------------

    def register_contribution(self, zone: str, item: dict | Callable):
        """Registers a raw dictionary configuration or a Callable to a specific zone."""
        if hasattr(self.app, 'registry'):
            self.app.registry.register(zone, self.dirname, item)
            
    def register_navigation(self, label: str, icon: str | None = None, icon_url: str | None = None, url: str | None = None, priority: int = 0, required_role: str | None = None, required_permission: str | list[str] | None = None, children: list[dict] | None = None, id: str | None = None, parent_id: str | None = None):
        """
        Registers a navigation item (Sidebar)
        - label: The display name (e.g. 'Tableau de bord')
        - icon: FontAwesome classes (e.g. 'fas fa-chart-pie'). Used if icon_url is not provided.
        - icon_url: Path to an image or SVG (e.g. '/static/mod/icon.svg'). Overrides 'icon'.
        - url: The route to navigate to (can be None if it's a parent menu with children)
        - priority: Display order (higher appears first)
        - required_role: Permission required to view this item (e.g., 'admin')
        - required_permission: Specific permission or list of permissions required (e.g., 'base.contacts:read')
        - children: A list of dicts for sub-menus. Format: [{"label": "Child", "url": "/child", "icon": "..."}]
        - id: A unique identifier for this item, used as a hook anchor by other modules (e.g., 'stock_root').
        - parent_id: If set, this item will be injected into the 'children' of the item with matching 'id' (cross-module hook).
        """
        self.register_contribution("navigation", {
            "id": id,
            "parent_id": parent_id,
            "label": label,
            "icon": icon,
            "icon_url": icon_url,
            "url": url,
            "priority": priority,
            "required_role": required_role,
            "required_permission": required_permission,
            "children": children or []
        })

    def register_dashboard_widget(self, title: str, component: str | Callable, dimensions: dict | None = None, priority: int = 0, required_role: str | None = None, required_permission: str | list[str] | None = None):
        """
        Registers a widget to be rendered on the Dashboard.
        - title: Name of the widget
        - component: HTML string or a Callable (function) that generates the HTML.
        - dimensions: Dict for grid sizing, e.g. {"w": 4, "h": 2}
        - priority: Display order
        - required_role: Role required to view this widget (e.g., 'admin')
        - required_permission: Permission or list of permissions (ANY) required to view this widget (e.g., 'base.users:read')
        """
        self.register_contribution("dashboard", {
            "title": title,
            "component": component,
            "dimensions": dimensions or {},
            "priority": priority,
            "required_role": required_role,
            "required_permission": required_permission
        })

    def register_statusbar_item(self, component: str, priority: int = 0, required_role: str | None = None, required_permission: str | list[str] | None = None):
        """
        Registers an item/widget to be rendered in the top Status Bar.
        - component: The HTML/Widget to render
        - priority: Display order
        - required_role: Role required to view this item (e.g., 'admin')
        - required_permission: Permission or list of permissions (ANY) required to view this item
        """
        self.register_contribution("statusbar", {
            "component": component,
            "priority": priority,
            "required_role": required_role,
            "required_permission": required_permission
        })

    def add_registry_zone(self, zone: str):
        """
        Add a new zone to the registry.
        """
        self.app.registry.add_zone(zone)

    # ------------------------------------------------------------------
    # Widgets
    # ------------------------------------------------------------------

    def render_widget_template(self, name: str, options:dict|None=None) -> str:
        # A simple helper since render_widget_template is not defined in ApplicationModule
        # We read the widget template file directly
        try:
            if self.dirname == "base":
                path_dir = [self.app.config.PATH_DIR_BASE_MODULE, "widgets"]
            else:
                path_dir = [self.app.config.PATH_DIR_MODULES, self.dirname, "widgets"]

            file_path = join_paths(path_dir, f'{name}.html')
            if path_exist(file_path):
                return read_file(file_path)
            else:
                self.log(f"Error: Could not read widget template {name}", options={"module": self.dirname, "file_path": file_path})
                return ""
        except Exception as e:
            self.log(f"Error: Could not read widget template {name}", options={"module": self.dirname, "file_path": file_path, "error": str(e)})
            return ""

    def log(self,message:str, options:dict|None=None):
        log(message=message, module_name=self.dirname, options=options)

    async def get_config_db(self, param_name: str, prefix: str | None = None, default: Any = None, session: Any = None, auto_json: bool = False) -> Any:
        from core.utils import get_config_db
        effective_prefix = prefix if prefix is not None else getattr(self, "dirname", None)
        return await get_config_db(param_name, prefix=effective_prefix, default=default, app=getattr(self, "app", None), session=session, auto_json=auto_json)

    async def save_config_db(self, param_name: str, param_value: Any, prefix: str | None = None, session: Any = None) -> None:
        from core.utils import save_config_db
        effective_prefix = prefix if prefix is not None else getattr(self, "dirname", None)
        return await save_config_db(param_name, param_value, prefix=effective_prefix, app=getattr(self, "app", None), session=session)

    async def delete_config_db(self, param_name: str, prefix: str | None = None, session: Any = None) -> bool:
        from core.utils import delete_config_db
        effective_prefix = prefix if prefix is not None else getattr(self, "dirname", None)
        return await delete_config_db(param_name, prefix=effective_prefix, app=getattr(self, "app", None), session=session)

    async def config_exists_db(self, param_name: str, prefix: str | None = None, session: Any = None) -> bool:
        from core.utils import config_exists_db
        effective_prefix = prefix if prefix is not None else getattr(self, "dirname", None)
        return await config_exists_db(param_name, prefix=effective_prefix, app=getattr(self, "app", None), session=session)
