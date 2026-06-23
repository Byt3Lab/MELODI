from core.routing import APIController
from core.routing.request import Request
from core.routing.response import Response


class SettingsHomePageOnAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        home_page = request.params.get("home_page")
        self.app.home_page_manager.on(home_page)
        return self.router.render_json({"status": "ok"})


class SettingsHomePageClearAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        self.app.home_page_manager.clear()
        return self.router.render_json({"status": "ok"})
