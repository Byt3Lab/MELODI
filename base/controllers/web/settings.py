from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response


class AdminSettingsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_settings")


class SettingsWidgetsController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("admin_widgets")


class SettingsWebSitesController(Controller):
    async def handler(self, request: Request, response: Response):
        site_active = self.app.website_manager.site_active
        sites = self.app.website_manager.get_sites()
        return await response.render_template(
            "admin_web_sites",
            sites=sites,
            sites_len=len(sites),
            site_active=site_active,
        )


class SettingsWebSiteOnController(Controller):
    async def handler(self, request: Request, response: Response):
        web_site = request.params.get("web_site")
        try:
            self.app.website_manager.set_site_active(web_site)
        except Exception as e:
            print(f"Error activating site {web_site}: {e}")
        return response.redirect("/admin/base/settings/web_sites")


class SettingsWebSitesClearController(Controller):
    async def handler(self, request: Request, response: Response):
        self.app.website_manager.clear()
        return response.redirect("/admin/base/settings/web_sites")
