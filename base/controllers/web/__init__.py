from .home import HomeWebController
from .auth import AuthWebController
from .admin import AdminWebController
from .settings import SettingsWebController
from .modules import ModulesWebController
from .static import StaticWebController
from .contacts import ContactsWebController
from .branches import BranchesWebController
from .taxes import TaxesWebController
from .geo import GeoWebController
from .media import MediaWebController

__all__ = [
    "HomeWebController",
    "AuthWebController",
    "AdminWebController",
    "SettingsWebController",
    "ModulesWebController",
    "StaticWebController",
    "ContactsWebController",
    "BranchesWebController",
    "TaxesWebController",
    "GeoWebController",
    "MediaWebController",
]