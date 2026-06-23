from core.routing import WebController
from core.routing.request import Request
from core.routing.response import Response


class HomeController(WebController):
    async def handler(self, request: Request, response: Response):
        home_page = await self.app.home_page_manager.render_home_page()
        if home_page:
            return home_page
        return await response.render_template("base/home.html")


class HomeWelcomeController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/home_welcome.html")
