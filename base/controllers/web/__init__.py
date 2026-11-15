from .home import HomeWebController
from .auth import AuthWebController
from .admin import AdminWebController
from .settings import SettingsWebController
from .modules import ModulesWebController
from .static import StaticWebController
from .design_system import DesignSystemWebController
from .languages import LanguagesWebController
from .themes import ThemesWebController

__all__ = [
    "HomeWebController",
    "AuthWebController",
    "AdminWebController",
    "SettingsWebController",
    "ModulesWebController",
    "StaticWebController",
    "DesignSystemWebController",
    "LanguagesWebController",
    "ThemesWebController",
]
