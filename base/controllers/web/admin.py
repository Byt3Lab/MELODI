from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class AdminDashboardController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_dashboard")


class BaseDashboardController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base_dashboard")


class AdminUsersController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_users")


class ProfileController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("profile")


class NotificationsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_notifications")


class LogsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("logs")
