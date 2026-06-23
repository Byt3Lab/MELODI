from .home import HomeController, HomeWelcomeController
from .auth import LoginController, RegisterController, LogoutController, InstallController
from .admin import (
    AdminDashboardController, BaseDashboardController,
    AdminUsersController, ProfileController,
    NotificationsController, LogsController,
)
from .settings import (
    AdminSettingsController, SettingsWidgetsController,
    SettingsHomePageController, SettingsHomePageOnController, SettingsHomePageClearController,
)
from .modules import (
    AdminModulesController, AdminAddModuleController,
    OnModuleController, OffModuleController, DeleteModuleController,
    UpdateController, UpdateModuleController,
)
from .static import StaticBaseIconsController, StaticModuleImgController, StaticOrgImgController
