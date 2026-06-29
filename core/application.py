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
from core.db.migration import Migration
from core.prefix_table import PrefixTable

class Application:
    def __init__(self):
        self.server = Server()
        self.init()

    def init(self):
        self.config = Config()
        self.prefix_table = PrefixTable()

        try:
            self.db = DataBase(self)
            self.migration = Migration(self)
        except Exception as e:
            from core.utils import log
            log("Database connection error:", e)
            print("Database connection error:", e)
            return
        
        self.admin_router = AdminRouter(id="admin")
        self.api_router = AdminRouter(id="api", type_router="api")
        self.public_router = Router(id="public")

        self.website_manager = WebSiteManager(app=self)

        self.hook_manager = HookManager()
        self.timer_manager = TimerManager()
        self.module_manager = ModuleManager(app=self)
        self.middleware_manager = MiddlewareManager()
        self.websocket_manager = WebSocketManager(app=self)
        self.registry = Registry(app=self)
        self.storage = Storage(app=self)
        self.app_is_installed = self.config.is_installed()
        self.user_sudo_exist = False
        self.cache = Cache()
        self.data_context = {}
        self.server.set_secret_key(self.config.secret_key)
        
        @self.server.context_processor
        async def inject_registry():
            return dict(registry=self.registry)
        
        self.server.before_serving(self.build)
        self.server.before_serving(self.websocket_manager.start)

    def restart(self):
        import scripts.restart

    def stop(self):
        import scripts.stop

    async def build(self):
        if not self.app_is_installed:
            await self.build_installer()
            return
        
        self.db.init_database()
        
        # Exécution des migrations avant de charger l'application
        await self.migration.run_migrations()
        
        self.user_sudo_exist = await self.verify_user_sudo_exist()
        
        if not self.user_sudo_exist:
            self.app_is_installed = False
            await self.build_installer()
            return

        self.user_sudo_exist = True

        from base.module import module as base_module

        base_module.init(app=self, dirname="base")
        
        await base_module.load()
        
        await self.module_manager.load_modules()

        base_module._run()

        self.module_manager.run_modules()
        
        self.register_routers()

    async def build_installer(self):
        from base.module import module as base_module
        
        base_module.init(app=self, dirname="base")
        await base_module.load_installer()
        base_module._run()

        self.register_routers()

    def run(self, host="0.0.0.0", port=5000, debug=True):
        self.server.run(host=host, port=port, debug=debug)

    def get_server(self):
        return self.server.get_app()

    def register_routers(self):
        self.public_router.add_router(self.website_manager.get_active_router())

        public_dispatcher = Dispatcher(self, router=self.public_router)
        admin_dispatcher = AdminDispatcher(self, admin_router=self.admin_router)
        api_dispatcher = AdminDispatcher(self, admin_router=self.api_router, type_dispatcher="api")
        
        self.server.set_dispatcher(public_dispatcher, "public")
        self.server.set_dispatcher(admin_dispatcher, "admin")
        self.server.set_dispatcher(api_dispatcher, "api")

    def register_route_not_found(self): 
        pass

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