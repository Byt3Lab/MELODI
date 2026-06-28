from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response

class HomeWebController:
    @staticmethod
    async def home(request: Request, response: Response):
        return await response.render_template("home")

    @staticmethod
    async def home_welcome(request: Request, response: Response):
        return await response.render_template("home_welcome")
