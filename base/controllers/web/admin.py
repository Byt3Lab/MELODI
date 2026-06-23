from core.routing import WebController
from core.routing.request import Request
from core.routing.response import Response


class AdminDashboardController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_dashboard.html")


class BaseDashboardController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/base_dashboard.html")


class AdminUsersController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_users.html")


class ProfileController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/profile.html")


class NotificationsController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_notifications.html")


class LogsController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_logs.html")
