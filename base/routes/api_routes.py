from core.routing import AdminRouter
from base.controllers.api import (
    LoginAPIController,
    AdminModulesAPIController, UploadModuleToInstallController, UploadModuleToUpdateController,
    UploadCoreToUpdateController, OnModuleAPIController, OffModuleAPIController, RemoveModuleAPIController,
    SettingsHomePageOnAPIController, SettingsHomePageClearAPIController,
    StatusController, InstallAPIController, NotFoundAPIController,
    RestartServerController, TestAsyncController,
)


class BaseApiRoutes(AdminRouter):
    async def load(self):
        # from base.services import HomePageService, WidgetService

        # self.home_page_service = HomePageService(module=self.module)
        # self.widget_service = WidgetService(module=self.module)

        self.add_route(path="/login", controller=LoginAPIController())
        self.add_route(path="/status", controller=StatusController())
        self.add_route(path="/modules", controller=AdminModulesAPIController())
        self.add_route(path="/install-module", methods=["POST"], controller=UploadModuleToInstallController())
        self.add_route(path="/update-module", methods=["POST"], controller=UploadModuleToUpdateController())
        self.add_route(path="/off-module", methods=["GET"], controller=OffModuleAPIController())
        self.add_route(path="/on-module", methods=["GET"], controller=OnModuleAPIController())
        self.add_route(path="/remove-module", methods=["GET"], controller=RemoveModuleAPIController())
        self.add_route(path="/update-core", methods=["POST"], controller=UploadCoreToUpdateController())
        self.add_route(path="/restart_server", methods=["GET"], controller=RestartServerController())

    async def load_installer(self):
        self.add_route(path="/install", controller=InstallAPIController())