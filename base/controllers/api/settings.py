from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class SettingsHomePageOnAPIController(Controller):
    async def handler(self, request: Request, response: Response):
        home_page = request.params.get("home_page")
        self.app.home_page_manager.on(home_page)
        return response.render_json({"status": "ok"})


class SettingsHomePageClearAPIController(Controller):
    async def handler(self, request: Request, response: Response):
        self.app.home_page_manager.clear()
        return response.render_json({"status": "ok"})
