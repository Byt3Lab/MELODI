from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class AdminSettingsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_settings.html")


class SettingsWidgetsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/admin_widgets.html")


class SettingsHomePageController(Controller):
    async def handler(self, request: Request, response: Response):
        home_page_on = self.app.home_page_manager.home_page_on
        home_pages = self.app.home_page_manager.list_home_pages()
        return await response.render_template(
            "base/admin_home_page.html",
            home_pages=home_pages,
            home_pages_len=len(home_pages),
            home_page_on=home_page_on,
        )


class SettingsHomePageOnController(Controller):
    async def handler(self, request: Request, response: Response):
        home_page = request.params.get("home_page")
        self.app.home_page_manager.on(home_page)
        return await response.redirect("/admin/base/settings/home_page")


class SettingsHomePageClearController(Controller):
    async def handler(self, request: Request, response: Response):
        self.app.home_page_manager.clear()
        return await response.redirect("/admin/base/settings/home_page")
