from core.routing import Router
from base.controllers.api import (
    LoginAPIController,
    AdminModulesAPIController, UploadModuleToInstallController, UploadModuleToUpdateController,
    UploadCoreToUpdateController, OnModuleAPIController, OffModuleAPIController, RemoveModuleAPIController,
    SettingsHomePageOnAPIController, SettingsHomePageClearAPIController,
    StatusController, InstallAPIController, NotFoundAPIController,
    RestartServerController, TestAsyncController,
)


class BaseApiRoutes(Router):
    async def load(self):
        from base.services import HomePageService, WidgetService

        self.home_page_service = HomePageService(module=self.module)
        self.widget_service = WidgetService(module=self.module)

        self.add_route(path="/login", methods=["POST"], controller=LoginAPIController(self))

        self.add_many_routes([
            {"path": "/status", "methods": ["GET"], "controller": StatusController(self)},
            {"path": "/test_async", "methods": ["GET"], "controller": TestAsyncController(self)},
            {"path": "/settings/home_page/<path:home_page>/on", "methods": ["GET"], "controller": SettingsHomePageOnAPIController(self)},
            {"path": "/settings/home_page_clear", "methods": ["GET"], "controller": SettingsHomePageClearAPIController(self)},
            {"path": "/modules", "methods": ["GET"], "controller": AdminModulesAPIController(self),
                "children": [
                    {"path": "/install/upload", "methods": ["POST"], "controller": UploadModuleToInstallController(self)},
                    {"path": "/update/upload", "methods": ["POST"], "controller": UploadModuleToUpdateController(self)},
                    {"path": "/<path:mod>/off", "methods": ["GET"], "controller": OffModuleAPIController(self)},
                    {"path": "/<path:mod>/on", "methods": ["GET"], "controller": OnModuleAPIController(self)},
                    {"path": "/<path:mod>/remove", "methods": ["GET"], "controller": RemoveModuleAPIController(self)},
                ]
            },
            {"path": "/core/upload", "methods": ["POST"], "controller": UploadCoreToUpdateController(self)},
            {"path": "/restart_server", "methods": ["GET"], "controller": RestartServerController(self)},
            {"path": "/<path:path>", "methods": ["GET"], "controller": NotFoundAPIController(self)},
        ])

    async def load_installer(self):
        self.add_many_routes([
            {"path": "/install", "methods": ["POST"], "handler": InstallAPIController(self)},
            {"path": "/<path:path>", "methods": ["GET"], "handler": NotFoundAPIController(self)},
        ])