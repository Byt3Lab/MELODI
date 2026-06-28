from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response

class AdminWebController:
    @staticmethod
    async def admin_dashboard(request: Request, response: Response):
        return await response.render_template("admin_dashboard")

    @staticmethod
    async def base_dashboard(request: Request, response: Response):
        return await response.render_template("base_dashboard")

    @staticmethod
    async def admin_users(request: Request, response: Response):
        return await response.render_template("admin_users")

    @staticmethod
    async def profile(request: Request, response: Response):
        return await response.render_template("profile")

    @staticmethod
    async def notifications(request: Request, response: Response):
        return await response.render_template("admin_notifications")

    @staticmethod
    async def logs(request: Request, response: Response):
        return await response.render_template("logs")
