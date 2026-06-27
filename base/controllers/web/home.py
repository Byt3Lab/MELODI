from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class HomeController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("home")


class HomeWelcomeController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("home_welcome")
