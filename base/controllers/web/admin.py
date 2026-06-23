from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class AdminDashboardController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_dashboard.html")


class BaseDashboardController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/base_dashboard.html")


class AdminUsersController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_users.html")


class ProfileController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/profile.html")


class NotificationsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_notifications.html")


class LogsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_logs.html")
