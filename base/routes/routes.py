from core.routing import AdminRouter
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


class BaseRoutes(AdminRouter):
    async def load(self):
        # from base.services import HomePageService, WidgetService, InstallService

        # self.home_page_service = HomePageService(module=self.module)
        # self.widget_service = WidgetService(module=self.module)
        # self.install_service = InstallService(module=self.module)

        self.add_route("/", methods=["GET"])(HomeController())
        self.add_route("/static_base_icons", methods=["GET"])(StaticBaseIconsController())
        self.add_route("/static_module_img", methods=["GET"])(StaticModuleImgController())
        self.add_route("/static_org_img", methods=["GET"])(StaticOrgImgController())

        self.add_many_routes([
            {"path": "/login", "methods": ["GET", "POST"], "controller": LoginController()},
            {"path": "/register", "methods": ["GET"], "controller": RegisterController()},
        ])

        self.add_many_routes([
            {"path": "/logout", "methods": ["GET"], "controller": LogoutController()},
            {"path": "/admin", "methods": ["GET"], "controller": AdminDashboardController(),
                "children": [
                    {"path": "/base", "methods": ["GET"], "controller": BaseDashboardController()},
                    {"path": "/base/users", "methods": ["GET"], "controller": AdminUsersController()},
                    {"path": "/base/profile", "methods": ["GET"], "controller": ProfileController()},
                    {"path": "/base/settings", "methods": ["GET"], "controller": AdminSettingsController(),
                        "children": [
                            {"path": "/widgets", "methods": ["GET"], "handler": SettingsWidgetsController()},
                            {"path": "/home_page", "methods": ["GET"], "controller": SettingsHomePageController()},
                            {"path": "/home_page/<path:home_page>/on", "methods": ["GET"], "controller": SettingsHomePageOnController()},
                            {"path": "/home_page_clear", "methods": ["GET"], "controller": SettingsHomePageClearController()},
                        ]
                    },
                    {"path": "/base/modules", "methods": ["GET"], "controller": AdminModulesController(),
                        "children": [
                            {"path": "/<path:mod>/off", "methods": ["GET"], "controller": OffModuleController()},
                            {"path": "/<path:mod>/on", "methods": ["GET"], "controller": OnModuleController()},
                            {"path": "/<path:mod>/delete", "methods": ["GET"], "controller": DeleteModuleController()},
                        ]
                    },
                    {"path": "/base/add_module", "methods": ["GET"], "controller": AdminAddModuleController()},
                    {"path": "/base/notifications", "methods": ["GET"], "controller": NotificationsController()},
                    {"path": "/base/logs", "methods": ["GET"], "controller": LogsController()},
                    {"path": "/base/update", "methods": ["GET"], "controller": UpdateController(),
                        "children": [
                            {"path": "/module/<path:mod>", "methods": ["GET"], "controller": UpdateModuleController()},
                        ]
                    },
                ]
            },
        ])

    async def load_installer(self):
        self.add_route("/install", methods=["GET"])(InstallController())