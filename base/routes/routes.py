from core.routing import Router
from base.controllers.web import (
    HomeController, HomeWelcomeController,
    LoginController, RegisterController, LogoutController, InstallController,
    AdminDashboardController, BaseDashboardController,
    AdminUsersController, ProfileController, NotificationsController, LogsController,
    AdminSettingsController, SettingsWidgetsController,
    SettingsHomePageController, SettingsHomePageOnController, SettingsHomePageClearController,
    AdminModulesController, AdminAddModuleController,
    OnModuleController, OffModuleController, DeleteModuleController,
    UpdateController, UpdateModuleController,
    StaticBaseIconsController, StaticModuleImgController, StaticOrgImgController,
)


class BaseRoutes(Router):
    async def load(self):
        from base.services import HomePageService, WidgetService, InstallService

        self.home_page_service = HomePageService(module=self.module)
        self.widget_service = WidgetService(module=self.module)
        self.install_service = InstallService(module=self.module)

        self.add_route("/", methods=["GET"])(HomeController(self))
        self.add_route("/static_base_icons", methods=["GET"])(StaticBaseIconsController(self))
        self.add_route("/static_module_img", methods=["GET"])(StaticModuleImgController(self))
        self.add_route("/static_org_img", methods=["GET"])(StaticOrgImgController(self))

        self.add_many_routes([
            {"path": "/login", "methods": ["GET", "POST"], "controller": LoginController(self)},
            {"path": "/register", "methods": ["GET"], "controller": RegisterController(self)},
        ])

        self.add_many_routes([
            {"path": "/logout", "methods": ["GET"], "controller": LogoutController(self)},
            {"path": "/admin", "methods": ["GET"], "controller": AdminDashboardController(self),
                "children": [
                    {"path": "/base", "methods": ["GET"], "controller": BaseDashboardController(self)},
                    {"path": "/base/users", "methods": ["GET"], "controller": AdminUsersController(self)},
                    {"path": "/base/profile", "methods": ["GET"], "controller": ProfileController(self)},
                    {"path": "/base/settings", "methods": ["GET"], "controller": AdminSettingsController(self),
                        "children": [
                            {"path": "/widgets", "methods": ["GET"], "handler": SettingsWidgetsController(self)},
                            {"path": "/home_page", "methods": ["GET"], "controller": SettingsHomePageController(self)},
                            {"path": "/home_page/<path:home_page>/on", "methods": ["GET"], "controller": SettingsHomePageOnController(self)},
                            {"path": "/home_page_clear", "methods": ["GET"], "controller": SettingsHomePageClearController(self)},
                        ]
                    },
                    {"path": "/base/modules", "methods": ["GET"], "controller": AdminModulesController(self),
                        "children": [
                            {"path": "/<path:mod>/off", "methods": ["GET"], "controller": OffModuleController(self)},
                            {"path": "/<path:mod>/on", "methods": ["GET"], "controller": OnModuleController(self)},
                            {"path": "/<path:mod>/delete", "methods": ["GET"], "controller": DeleteModuleController(self)},
                        ]
                    },
                    {"path": "/base/add_module", "methods": ["GET"], "controller": AdminAddModuleController(self)},
                    {"path": "/base/notifications", "methods": ["GET"], "controller": NotificationsController(self)},
                    {"path": "/base/logs", "methods": ["GET"], "controller": LogsController(self)},
                    {"path": "/base/update", "methods": ["GET"], "controller": UpdateController(self),
                        "children": [
                            {"path": "/module/<path:mod>", "methods": ["GET"], "controller": UpdateModuleController(self)},
                        ]
                    },
                ]
            },
        ])

    async def load_installer(self):
        self.add_route("/", methods=["GET"])(HomeWelcomeController(self))
        self.add_route("/install", methods=["GET"])(InstallController(self))